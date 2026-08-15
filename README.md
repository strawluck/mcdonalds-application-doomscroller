# McDonald's Doomscroll Tracker

A Python script that watches your eyes through your webcam. Look down at your phone for too long and it pops open a small Chrome window that auto-scrolls through live McDonald's job listings, plus a looping beep, until you look back up. The point: make doomscrolling embarrassing enough that you stop.

Sibling project to [`gut-genug-doomscroller-tracker`](../gut-genug-doomscroller-tracker) — same eye-tracking detection, different punishment. Works on **macOS and Windows**.

---

## How it works

Same three-step loop, ~30 times a second:

1. **Grab a frame** from your webcam.
2. **Find your eyes** and check where your iris sits — near the top of the eye opening means you're looking down (at your phone).
3. **Decide what to do.** If you've been looking down for `grace_seconds` (0.75s by default), trigger. Look back up and it stops.

A small state machine (`IDLE → SUSPECT → DOOMSCROLLING`) means a quick glance doesn't trigger anything — only sustained looking-down counts.

| File | Job |
|---|---|
| `main.py` | Webcam loop, preview UI, glues everything together |
| `gaze.py` | Looking-down detection + state machine (same logic as `gut-genug`) |
| `browser.py` | Opens a Chrome window to live McDonald's job listings and auto-scrolls it |
| `sound.py` | Loops the beep clip via `pygame` while you're doomscrolling |

**On entering DOOMSCROLLING:** opens one new Chrome window (won't spam more windows while you keep looking down) and starts looping the beep.
**On leaving it:** beep stops immediately, the Chrome window closes automatically, and the trigger re-arms for next time.

**Why `jobs.mchire.com/jobs` and not a Google search:** Google's "jobs near me" local pack pulls your city/neighborhood from IP-based geolocation, which incognito mode doesn't hide. McDonald's own McHire listings page shows real, live "Apply Now" postings nationwide with no location input required — no location shown, and it's a more direct hit than a search results page. The window opens in a regular (non-incognito) profile.

**Window placement:** the Chrome window opens sized to half the width and the full height of your screen, anchored to the top-right corner, so the webcam preview stays visible in the rest of the screen. Tweak `WIDTH_FRACTION` / `HEIGHT_FRACTION` in `browser.py` if you want it a different size.

**Auto-scroll:** once the page loads, `browser.py` runs a JavaScript loop (via Selenium's `execute_script`) that scrolls down the listings so more open positions keep coming into view — it stops once it hits the bottom, or after ~5s regardless. Chrome is launched with `page_load_strategy="eager"` (returns as soon as the DOM is ready instead of waiting on every image/script) plus a few flags that trim cold-start overhead, so the window opens and starts scrolling in roughly half the time.

**Under the hood:** `browser.py` drives Chrome via [Selenium](https://www.selenium.dev/), which works identically on macOS and Windows — no AppleScript, no OS-specific window automation. The first time it runs, it auto-downloads a `chromedriver` binary matching your installed Chrome version (from Google's official Chrome-for-Testing index) and caches it in `.driver/` inside this folder, so it only happens once. Chrome will show a small "controlled by automated software" indicator while the window is open — that's Selenium, not a bug.

---

## About the sound

`assets/mcdonalds-beep.wav` is your screen-recorded clip — `main.py` points at it via `SOUND_PATH`. It loops for as long as you stay in the DOOMSCROLLING state (replays from the start each time it finishes), so no need to trim it, though a shorter clip will loop more often and feel more alarm-like.

Needs to be `.wav`, `.mp3`, or `.ogg` — pygame's mixer can't decode `.m4a`/AAC. (`assets/mcdonalds-beep.m4a` is kept around as the original source recording; it was converted to `.wav` with macOS's built-in `afconvert`. On Windows, use any audio editor or an online converter to make a `.wav`/`.mp3` version instead.)

---

## How to run it

### One-time setup — macOS

This machine has Python 3.9 available via Xcode Command Line Tools (mediapipe doesn't support 3.12+ yet), at:
```
/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9
```

1. From this folder, create the venv with that interpreter:
   ```
   /Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9 -m venv .venv
   source .venv/bin/activate
   ```
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. **Grant camera permission** to whatever app runs this (Terminal, iTerm, VS Code): System Settings → Privacy & Security → Camera → toggle on the app, then fully quit (Cmd+Q) and reopen it.

### One-time setup — Windows

1. Install **Python 3.9, 3.10, or 3.11** (mediapipe doesn't support 3.12+ yet) and **Google Chrome**, if you don't already have them.
2. From this folder, create and activate a venv:
   ```
   py -3.11 -m venv .venv
   .venv\Scripts\activate
   ```
3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
4. **Grant camera permission**: Settings → Privacy & Security → Camera → make sure "Let apps access your camera" and access for your terminal/IDE are both on.
5. Convert your beep clip to `.wav` or `.mp3` and drop it at `assets/mcdonalds-beep.wav` (or update `SOUND_PATH` in `main.py`) — see "About the sound" above.

### Every time you want to run it

macOS:
```
cd "path/to/mcdonalds-doomscroll-tracker"
source .venv/bin/activate
python main.py
```

Windows:
```
cd path\to\mcdonalds-doomscroll-tracker
.venv\Scripts\activate
python main.py
```

Look at the screen — nothing happens. Look down at your phone for ~1 second — a small Chrome window pops open in the top-right corner of your screen on live McDonald's job listings and starts auto-scrolling, and the beep starts. Look back up and both stop.

**To quit:** click the preview window and press **ESC**.

---

## Calibration

The preview window shows a live `iris ratio`. If the trigger feels too sensitive or too sluggish, tweak these in `gaze.py`:

```python
grace_seconds: float = 0.75      # how long you must look down before it triggers
iris_down_enter: float = 0.42    # below this = "looking down", starts the timer
iris_down_exit: float = 0.55     # above this = "looking up again", resets
```

Look at the screen, note the ratio; look down at your phone, note the ratio; set `iris_down_enter` roughly halfway between the two, and `iris_down_exit` a bit higher so it doesn't flicker at the boundary.
