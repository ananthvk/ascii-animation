"""Capture presented scene frames on a constant-rate timeline."""

import math
from enum import Enum, auto

from .frame import Frame

BYTES_PER_MIB = 1024**2


class CaptureState(Enum):
    IDLE = auto()
    RECORDING = auto()
    PAUSED = auto()
    STOPPED = auto()


class Recording:
    def __init__(self, fps: int) -> None:
        if fps <= 0:
            raise ValueError("Recording FPS must be positive")
        self.fps = fps
        self.state = CaptureState.IDLE
        self.frames: list[Frame] = []
        self._held: Frame | None = None
        self._seconds = 0.0
        self.bytes = 0

    def start(self) -> None:
        self.frames.clear()
        self._held = None
        self._seconds = 0
        self.bytes = 0
        self.state = CaptureState.RECORDING

    def pause_resume(self) -> None:
        if self.state is CaptureState.RECORDING:
            self.state = CaptureState.PAUSED
        elif self.state is CaptureState.PAUSED:
            self.state = CaptureState.RECORDING

    def stop(self) -> None:
        if self.active:
            self.state = CaptureState.STOPPED
            self._held = None

    @property
    def active(self) -> bool:
        return self.state in (CaptureState.RECORDING, CaptureState.PAUSED)

    def sample(self, frame: Frame, elapsed: float) -> None:
        """Fill missed slots with the image that was on screen until this sample."""
        if self.state is not CaptureState.RECORDING:
            return
        if self._held is None and not self.frames:
            self.frames.append(frame)
            self._held = frame
            self.bytes += frame.nbytes
            return
        self._seconds += elapsed
        slot = self._seconds * self.fps
        before = math.ceil(slot - 1e-9)
        if self._held is not None:
            self._append(self._held, before - len(self.frames))
        through = math.floor(slot + 1e-9) + 1
        self._append(frame, through - len(self.frames))
        self._held = frame

    def _append(self, frame: Frame, copies: int) -> None:
        if copies > 0:
            if frame is not self.frames[-1]:
                self.bytes += frame.nbytes
            self.frames.extend([frame] * copies)
