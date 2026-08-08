from __future__ import annotations

import time
from dataclasses import dataclass
from enum import Enum, auto

import mediapipe as mp


# FaceMesh landmark indices
L_LID_TOP, L_LID_BOTTOM = 159, 145
R_LID_TOP, R_LID_BOTTOM = 386, 374
L_IRIS, R_IRIS = 468, 473


class State(Enum):
    IDLE = auto()
    SUSPECT = auto()
    DOOMSCROLLING = auto()


@dataclass
class GazeConfig:
    grace_seconds: float = 0.75
    # Iris vertical ratio = (iris.y - top_lid.y) / (bottom_lid.y - top_lid.y).
    # SMALLER ratio = looking down. Hysteresis: harder to enter the down-state
    # than to leave it, so we don't flicker on the boundary.
    iris_down_enter: float = 0.42
    iris_down_exit: float = 0.55


class GazeWatcher:
    def __init__(self, config: GazeConfig | None = None):
        self.cfg = config or GazeConfig()
        self.mesh = mp.solutions.face_mesh.FaceMesh(refine_landmarks=True)
        self.state = State.IDLE
        self._suspect_since: float | None = None

    def _eye_metrics(self, lm):
        def ratio(top_i, bot_i, iris_i):
            top, bot, iris = lm[top_i], lm[bot_i], lm[iris_i]
            denom = (bot.y - top.y) or 1e-6
            return (iris.y - top.y) / denom

        l = ratio(L_LID_TOP, L_LID_BOTTOM, L_IRIS)
        r = ratio(R_LID_TOP, R_LID_BOTTOM, R_IRIS)
        return l, r, (l + r) / 2.0

    def update(self, rgb_frame) -> tuple[State, dict]:
        """Process one frame and return current state + debug info."""
        result = self.mesh.process(rgb_frame)
        debug = {"face": False, "iris_ratio": None}

        if not result.multi_face_landmarks:
            self._reset()
            return self.state, debug

        lm = result.multi_face_landmarks[0].landmark
        _, _, iris_ratio = self._eye_metrics(lm)
        debug.update(face=True, iris_ratio=iris_ratio, landmarks=lm)

        now = time.time()
        cfg = self.cfg

        if self.state is State.DOOMSCROLLING:
            looking_down = iris_ratio < cfg.iris_down_exit
            if not looking_down:
                self._reset()
        else:
            looking_down = iris_ratio < cfg.iris_down_enter
            if looking_down:
                if self.state is State.IDLE:
                    self.state = State.SUSPECT
                    self._suspect_since = now
                elif self.state is State.SUSPECT and (now - self._suspect_since) >= cfg.grace_seconds:
                    self.state = State.DOOMSCROLLING
            else:
                self._reset()

        return self.state, debug

    def _reset(self) -> None:
        self.state = State.IDLE
        self._suspect_since = None
