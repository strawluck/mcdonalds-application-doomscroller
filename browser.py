from __future__ import annotations

import subprocess

# Straight to the live nationwide job listings — Google's local jobs pack
# shows your city/neighborhood via IP-based geolocation regardless of
# incognito mode, so a search query can't hide it. This McHire listing page
# shows real open "Apply Now" postings with no location input required.
APPLICATION_URL = "https://jobs.mchire.com/jobs"

# Window fraction of screen: width x height, anchored to the top-right so
# the webcam preview stays visible in the remaining space.
WIDTH_FRACTION = 3 / 8
HEIGHT_FRACTION = 2 / 3

# Give the page a moment to finish loading before we start scrolling it.
PAGE_LOAD_WAIT_SECONDS = 2.5

# Slow, steady auto-scroll down the listings so open positions scroll into
# view on their own. Single line — AppleScript string literals can't safely
# span multiple lines when passed through `osascript -e`.
AUTOSCROLL_JS = (
    "(function(){var step=8;var timer=setInterval(function(){"
    "window.scrollBy(0,step);"
    "if((window.innerHeight+window.scrollY)>=document.body.scrollHeight){clearInterval(timer);}"
    "},40);})();"
)


def _run_osa(script: str) -> None:
    subprocess.run(
        ["osascript", "-e", script],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def _screen_size() -> tuple[int, int]:
    script = 'tell application "Finder" to get bounds of window of desktop'
    try:
        out = subprocess.check_output(
            ["osascript", "-e", script], stderr=subprocess.DEVNULL, text=True
        ).strip()
        parts = [int(p.strip()) for p in out.split(",")]
        return parts[2], parts[3]
    except Exception:
        return 1440, 900  # safe fallback


def open_mcdonalds_application() -> int | None:
    """Opens a fresh, regular (non-incognito) Chrome window on live McDonald's
    job listings, sized to a corner of the screen so the webcam preview stays
    visible, then slowly auto-scrolls it to show more open positions.

    Returns the new window's Chrome window id (so it can be closed later via
    close_application_window), or None if the id couldn't be determined.
    """
    sw, sh = _screen_size()
    left = round(sw * (1 - WIDTH_FRACTION))
    bottom = round(sh * HEIGHT_FRACTION)
    script = f'''
    tell application "Google Chrome"
        activate
        set newWindow to make new window
        set bounds of newWindow to {{{left}, 0, {sw}, {bottom}}}
        set URL of active tab of newWindow to "{APPLICATION_URL}"
        delay {PAGE_LOAD_WAIT_SECONDS}
        tell active tab of newWindow
            try
                execute javascript "{AUTOSCROLL_JS}"
            end try
        end tell
        return id of newWindow
    end tell
    '''
    try:
        out = subprocess.check_output(
            ["osascript", "-e", script], stderr=subprocess.DEVNULL, text=True
        ).strip()
        return int(out)
    except Exception:
        return None


def close_application_window(window_id: int | None) -> None:
    """Closes the Chrome window opened by open_mcdonalds_application, if it
    still exists. Only touches that specific window — never other Chrome
    windows/tabs you might have open.
    """
    if window_id is None:
        return
    script = f'''
    tell application "Google Chrome"
        try
            close window id {window_id}
        end try
    end tell
    '''
    _run_osa(script)
