"""Capture presented scene frames on a constant-rate timeline."""

import math
from collections.abc import Iterator
from dataclasses import dataclass
from enum import Enum, auto

from .frame import Frame
from .looping import Sample
from .playback import Player

BYTES_PER_MIB = 1024**2


class CaptureState(Enum):
    """Describe whether a recorder is idle, active, paused, or stopped."""

    IDLE = auto()
    RECORDING = auto()
    PAUSED = auto()
    STOPPED = auto()


class Recording:
    """Capture presented frames on a constant-rate timeline."""

    def __init__(self, fps: int) -> None:
        """Start an empty buffer at the requested capture FPS."""
        if fps <= 0:
            raise ValueError("Recording FPS must be positive")
        self.fps = fps
        self.state = CaptureState.IDLE
        self.frames: list[Frame] = []
        self._held: Frame | None = None
        self._seconds = 0.0
        self.bytes = 0

    def start(self) -> None:
        """Clear old frames and begin a fresh capture."""
        self.frames.clear()
        self._held = None
        self._seconds = 0
        self.bytes = 0
        self.state = CaptureState.RECORDING

    def pause_resume(self) -> None:
        """Pause or resume the presented-frame clock."""
        if self.state is CaptureState.RECORDING:
            self.state = CaptureState.PAUSED
        elif self.state is CaptureState.PAUSED:
            self.state = CaptureState.RECORDING

    def stop(self) -> None:
        """Stop capture while keeping frames available for export."""
        if self.active:
            self.state = CaptureState.STOPPED
            self._held = None

    @property
    def active(self) -> bool:
        """Check whether a capture can still be resumed or stopped."""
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
        """Fill presentation slots while sharing repeated frame objects."""
        if copies > 0:
            if frame is not self.frames[-1]:
                self.bytes += frame.nbytes
            self.frames.extend([frame] * copies)


@dataclass(frozen=True)
class _Checkpoint[M]:
    """Pair an immutable playback checkpoint with its capture timestamp."""

    seconds: float
    player: Player[M]


class ReplayRecording[M]:
    """Journal scene states at input and transport changes, then redraw offline."""

    def __init__(self, fps: int) -> None:
        """Start with an empty journal and a fixed replay FPS."""
        if fps <= 0:
            raise ValueError("Recording FPS must be positive")
        self.fps = fps
        self.state = CaptureState.IDLE
        self.seconds = 0.0
        self._checkpoints: list[_Checkpoint[M]] = []

    @property
    def available(self) -> bool:
        """Check whether the journal has a starting checkpoint."""
        return bool(self._checkpoints)

    @property
    def active(self) -> bool:
        """Check whether capture is running or paused."""
        return self.state in (CaptureState.RECORDING, CaptureState.PAUSED)

    @property
    def frame_count(self) -> int:
        """Count output samples before any loop overlap is applied."""
        return (
            max(1, math.ceil(self.seconds * self.fps - 1e-9)) if self.available else 0
        )

    def start(self, player: Player[M]) -> None:
        """Reset the journal and capture the starting state."""
        self._checkpoints.clear()
        self.seconds = 0
        self.state = CaptureState.RECORDING
        self.checkpoint(player)

    def pause_resume(self, player: Player[M]) -> None:
        """Exclude paused capture time and resume from the live state."""
        if self.state is CaptureState.RECORDING:
            self.state = CaptureState.PAUSED
        elif self.state is CaptureState.PAUSED:
            self.state = CaptureState.RECORDING
            self.checkpoint(player)

    def stop(self) -> None:
        """Freeze capture time and retain the journal for replay."""
        if self.active:
            self.state = CaptureState.STOPPED

    def elapse(self, elapsed: float) -> None:
        """Accumulate wall time only during active capture."""
        if self.state is CaptureState.RECORDING:
            self.seconds += elapsed

    def checkpoint(self, player: Player[M]) -> None:
        """Snapshot a changed model or transport at the current clip time."""
        if self.state is not CaptureState.RECORDING:
            return
        snapshot = _Checkpoint(self.seconds, player.fork())
        if self._checkpoints and self._checkpoints[-1].seconds == self.seconds:
            self._checkpoints[-1] = snapshot
        else:
            self._checkpoints.append(snapshot)

    def frames(self) -> Iterator[Sample]:
        """Regenerate samples from the journal at exact output timestamps."""
        checkpoints = iter(self._checkpoints)
        first = next(checkpoints, None)
        if first is None:
            return
        player, previous = first.player.fork(), 0.0
        checkpoint = next(checkpoints, None)
        for index in range(self.frame_count):
            seconds = index / self.fps
            while checkpoint is not None and checkpoint.seconds <= seconds:
                player = checkpoint.player.fork()
                previous = checkpoint.seconds
                checkpoint = next(checkpoints, None)
            # Recompute every export timestamp even if the preview could only
            # present a frame on either side of it.
            player.advance(seconds - previous)
            previous = seconds
            yield player.sample()
