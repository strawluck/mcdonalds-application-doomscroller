from __future__ import annotations

from pathlib import Path

import pygame


class SoundLoop:
    """Loops a short clip for as long as play() keeps being called, using
    pygame's mixer (cross-platform: macOS and Windows).

    Calling play() every frame while doomscrolling naturally re-triggers the
    clip once the previous cycle finishes, giving a looping alarm effect.
    """

    def __init__(self, sound_path: Path):
        pygame.mixer.init()
        self._sound = pygame.mixer.Sound(str(sound_path.resolve()))
        self._channel: pygame.mixer.Channel | None = None

    def play(self) -> None:
        if self._channel is not None and self._channel.get_busy():
            return  # still playing this cycle
        self._channel = self._sound.play()

    def stop(self) -> None:
        if self._channel is not None:
            self._channel.stop()
            self._channel = None
