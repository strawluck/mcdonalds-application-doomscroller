from __future__ import annotations

import json
import platform
import re
import shutil
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service

# Straight to the live nationwide job listings — Google's local jobs pack
# shows your city/neighborhood via IP-based geolocation regardless of
# incognito mode, so a search query can't hide it. This McHire listing page
# shows real open "Apply Now" postings with no location input required.
APPLICATION_URL = "https://jobs.mchire.com/jobs"

# Window fraction of screen: width x height, anchored to the top-right so
# the webcam preview stays visible in the remaining space.
WIDTH_FRACTION = 1 / 2
HEIGHT_FRACTION = 1

# Small buffer for the page's client-side rendering to kick in before we
# start scrolling — most of the wait is now handled by page_load_strategy
# "eager" below instead of a long fixed sleep.
PAGE_LOAD_WAIT_SECONDS = 0.4

# Fast, steady auto-scroll down the listings so open positions scroll into
# view on their own. Stops once it hits the bottom, or after ~5s regardless
# (the McHire page is a React app — right after navigation its content may
# not be rendered yet, so checking scrollHeight immediately could read as
# "already at the bottom" and stop before anything's actually loaded).
AUTOSCROLL_JS = """
(function() {
    var step = 8;
    var ticks = 0;
    var maxTicks = 125;  // ~5s at 40ms/tick
    var timer = setInterval(function() {
        window.scrollBy(0, step);
        ticks++;
        var atBottom = document.body && (window.innerHeight + window.scrollY) >= document.body.scrollHeight;
        if (ticks >= maxTicks || atBottom) {
            clearInterval(timer);
        }
    }, 40);
})();
"""

DRIVER_CACHE_DIR = Path(__file__).parent / ".driver"
MILESTONES_URL = "https://googlechromelabs.github.io/chrome-for-testing/latest-versions-per-milestone-with-downloads.json"

CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",  # macOS
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",  # Windows
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",  # Windows
]


def _chrome_major_version() -> str | None:
    for path in CHROME_PATHS:
        if not Path(path).exists():
            continue
        try:
            out = subprocess.check_output([path, "--version"], text=True, timeout=5)
        except Exception:
            continue
        m = re.search(r"(\d+)\.\d+\.\d+\.\d+", out)
        if m:
            return m.group(1)
    return None


def _driver_platform_key() -> str:
    system = platform.system()
    machine = platform.machine().lower()
    if system == "Darwin":
        return "mac-arm64" if machine in ("arm64", "aarch64") else "mac-x64"
    if system == "Windows":
        return "win64" if "64" in machine or machine == "amd64" else "win32"
    return "linux64"


def _ensure_chromedriver() -> str | None:
    """Returns a path to a working chromedriver binary, downloading and
    caching one that matches the installed Chrome version if needed.

    Bypasses Selenium's bundled auto-driver-manager, which has a known crash
    on some macOS point releases — this does the same job (match installed
    Chrome's major version, fetch the right platform's driver) directly
    against Google's own Chrome-for-Testing index.
    """
    exe_name = "chromedriver.exe" if platform.system() == "Windows" else "chromedriver"
    cached = DRIVER_CACHE_DIR / exe_name
    if cached.exists():
        return str(cached)

    major = _chrome_major_version()
    if major is None:
        return None

    try:
        with urllib.request.urlopen(MILESTONES_URL, timeout=10) as resp:
            data = json.load(resp)
        milestone = data["milestones"][major]
        platform_key = _driver_platform_key()
        url = next(
            d["url"] for d in milestone["downloads"]["chromedriver"]
            if d["platform"] == platform_key
        )
    except Exception as e:
        print(f"Could not resolve a matching chromedriver download: {e}")
        return None

    try:
        with tempfile.TemporaryDirectory() as tmp:
            zip_path = Path(tmp) / "chromedriver.zip"
            urllib.request.urlretrieve(url, zip_path)
            with zipfile.ZipFile(zip_path) as zf:
                zf.extractall(tmp)
            extracted = next(Path(tmp).rglob(exe_name))
            DRIVER_CACHE_DIR.mkdir(exist_ok=True)
            shutil.copy(extracted, cached)
        cached.chmod(0o755)
    except Exception as e:
        print(f"Could not download chromedriver: {e}")
        return None

    return str(cached)


def open_mcdonalds_application() -> webdriver.Chrome | None:
    """Opens a fresh Chrome window (via Selenium, so this works on macOS and
    Windows) on live McDonald's job listings, sized to a corner of the screen
    so the webcam preview stays visible, then auto-scrolls it.

    Returns the Selenium driver so it can be closed later via
    close_application_window — quit() closes only this automated window,
    never any other Chrome window you have open. Returns None if Chrome/the
    driver couldn't be started.
    """
    options = Options()
    # "eager" makes driver.get() return once the DOM is ready instead of
    # waiting for every image/analytics script to finish loading — the
    # single biggest speedup for opening the window.
    options.page_load_strategy = "eager"
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-background-networking")
    options.add_argument("--disable-sync")
    options.add_argument("--disable-default-apps")
    options.add_argument("--no-first-run")
    # Best-effort: suppresses some of Chrome's "controlled by automated
    # software" indicators. Chrome may still show a small banner regardless.
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)

    driver_path = _ensure_chromedriver()
    service = Service(executable_path=driver_path) if driver_path else Service()

    try:
        driver = webdriver.Chrome(service=service, options=options)
    except Exception as e:
        print(f"Could not start Chrome via Selenium: {e}")
        return None

    # Ask the browser itself for the usable screen size (accounts for the
    # menu bar / taskbar) rather than a separate OS-level lookup.
    sw = driver.execute_script("return window.screen.availWidth")
    sh = driver.execute_script("return window.screen.availHeight")
    width = round(sw * WIDTH_FRACTION)
    height = round(sh * HEIGHT_FRACTION)
    left = sw - width
    driver.set_window_rect(x=left, y=0, width=width, height=height)

    driver.get(APPLICATION_URL)
    time.sleep(PAGE_LOAD_WAIT_SECONDS)
    try:
        driver.execute_script(AUTOSCROLL_JS)
    except Exception:
        pass
    return driver


def close_application_window(driver: webdriver.Chrome | None) -> None:
    """Closes the Chrome window opened by open_mcdonalds_application, if it
    still exists. Only touches that specific automated window — never other
    Chrome windows/tabs you might have open.
    """
    if driver is None:
        return
    try:
        driver.quit()
    except Exception:
        pass
