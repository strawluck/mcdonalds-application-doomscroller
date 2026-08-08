from __future__ import annotations

import subprocess
from pathlib import Path


class SoundLoop:
    """Loops a short clip via afplay for as long as play() keeps getting called.

    Calling play() every frame while doomscrolling naturally re-triggers the
    clip once the previous cycle finishes, giving a looping alarm effect
    without needing a background thread.
    """

    def __init__(self, sound_path: Path):
        self.sound_path = sound_path.resolve()
        self._proc: subprocess.Popen | None = None

    def play(self) -> None:
        if self._proc is not None and self._proc.poll() is None:
            return  # still playing this cycle
        self._proc = subprocess.Popen(
            ["afplay", str(self.sound_path)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    def stop(self) -> None:
        if self._proc is None:
            return
        if self._proc.poll() is None:
            self._proc.terminate()
        self._proc = None
