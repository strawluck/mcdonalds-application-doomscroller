from pathlib import Path

import cv2

from gaze import GazeWatcher, State, L_LID_TOP, L_LID_BOTTOM, R_LID_TOP, R_LID_BOTTOM
from browser import open_mcdonalds_application, close_application_window
from sound import SoundLoop


SOUND_PATH = Path(__file__).parent / "assets" / "mcdonalds-beep.m4a"

# colors are BGR (OpenCV's convention), not RGB
EYE_COLOR = (140, 50, 20)        # deep navy blue
BANNER_FILL = (30, 30, 200)      # McDonald's red
BANNER_ACCENT = (0, 215, 255)    # golden arches yellow


def draw_banner(frame, text: str) -> None:
    h, w = frame.shape[:2]
    bar_h = 64
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, bar_h), BANNER_FILL, -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)
    cv2.rectangle(frame, (0, bar_h), (w, bar_h + 4), BANNER_ACCENT, -1)

    font = cv2.FONT_HERSHEY_TRIPLEX
    label = f">>  {text.lower()}"
    (tw, th), _ = cv2.getTextSize(label, font, 0.95, 2)
    cv2.putText(
        frame, label, (24, (bar_h + th) // 2),
        font, 0.95, (240, 240, 255), 2, cv2.LINE_AA,
    )


def draw_eye_boxes(frame, lm) -> None:
    h, w = frame.shape[:2]
    for top_i, bot_i in [(L_LID_TOP, L_LID_BOTTOM), (R_LID_TOP, R_LID_BOTTOM)]:
        cx = int((lm[top_i].x + lm[bot_i].x) / 2 * w)
        cy = int((lm[top_i].y + lm[bot_i].y) / 2 * h)
        s, c = 45, 12  # half-size, corner length
        for dx in (-s, s):
            for dy in (-s, s):
                cv2.line(frame, (cx + dx, cy + dy), (cx + dx - c if dx > 0 else cx + dx + c, cy + dy), EYE_COLOR, 5)
                cv2.line(frame, (cx + dx, cy + dy), (cx + dx, cy + dy - c if dy > 0 else cy + dy + c), EYE_COLOR, 2)


def main() -> None:
    if not SOUND_PATH.exists():
        print(f"Missing sound: {SOUND_PATH}")
        print("Run `python make_beep.py` to generate a placeholder, or drop your own clip there.")
        return

    cam = cv2.VideoCapture(0)
    if not cam.isOpened():
        print("Could not open webcam")
        return

    watcher = GazeWatcher()
    sound = SoundLoop(SOUND_PATH)
    browser_triggered = False
    browser_window_id = None

    try:
        while True:
            ok, frame = cam.read()
            if not ok:
                continue
            frame = cv2.flip(frame, 1)
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

            state, debug = watcher.update(rgb)

            if debug.get("face"):
                draw_eye_boxes(frame, debug["landmarks"])
                ratio = debug["iris_ratio"]
                cv2.putText(
                    frame, f"iris ratio: {ratio:.3f}  state: {state.name}",
                    (20, frame.shape[0] - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (60, 220, 255), 2, cv2.LINE_AA,
                )

            if state is State.DOOMSCROLLING:
                sound.play()
                if not browser_triggered:
                    browser_window_id = open_mcdonalds_application()
                    browser_triggered = True
                draw_banner(frame, "not focused... applying to mcdonald's")
            else:
                sound.stop()
                if browser_triggered:
                    close_application_window(browser_window_id)
                    browser_triggered = False
                    browser_window_id = None
                if state is State.SUSPECT:
                    draw_banner(frame, "eyes up...")

            cv2.imshow("mcdonalds doomscroll tracker", frame)
            if cv2.waitKey(1) == 27:  # ESC
                break
    finally:
        sound.stop()
        close_application_window(browser_window_id)
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
