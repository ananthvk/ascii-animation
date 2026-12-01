"""Scene transport independent of window events and export timing."""

import math
from dataclasses import dataclass, field

from .looping import BlendSample, LoopSeam, Sample
from .runtime import Runtime


@dataclass
class Player[M]:
    """Advance one model continuously or crossfade into a fresh cycle."""

    runtime: Runtime[M]
    duration: float
    loop: LoopSeam | None = None
    seconds: float = 0
    paused: bool = False
    speed: float = 1
    _head: Runtime[M] | None = field(init=False, default=None)

    def __post_init__(self) -> None:
        """Validate the nominal scene duration and playback speed."""
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("Playback duration must be finite and positive")
        if not math.isfinite(self.speed) or self.speed <= 0:
            raise ValueError("Playback speed must be finite and positive")

    @property
    def cycle_seconds(self) -> float | None:
        """Return wall seconds between joins, excluding the overlapped opening."""
        if self.loop is None:
            return None
        return (self.duration - self.loop.overlap(self.duration)) / self.speed

    def fork(self) -> Player[M]:
        """Take a reusable checkpoint of both sides of playback."""
        snapshot = Player(
            self.runtime.fork(),
            self.duration,
            self.loop,
            self.seconds,
            self.paused,
            self.speed,
        )
        if self._head is not None:
            snapshot._head = self._head.fork()
        return snapshot

    def restart(self) -> None:
        """Return to the scene initial state and clear the loop head."""
        self.runtime.reset()
        self.seconds = 0
        self._head = None

    def set_loop(self, seam: LoopSeam | None) -> None:
        """Enable or disable repeat while keeping an in-range playhead."""
        self.loop = seam
        self._head = None
        if seam is not None and self.seconds >= self.duration:
            self.restart()

    def _next_cycle(self) -> Runtime[M]:
        """Reuse or build the fresh model needed for the incoming cycle."""
        head = self._head
        if (
            head is None
            or head.ctx != self.runtime.ctx
            or head.viewport != self.runtime.viewport
        ):
            head = self.runtime.fork()
            head.reset()
            self._head = head
        return head

    def advance(self, elapsed: float) -> bool:
        """Advance relative time and report whether the current cycle wrapped."""
        if not math.isfinite(elapsed) or elapsed < 0:
            raise ValueError("Elapsed time must be finite and nonnegative")
        if self.paused:
            return False
        seconds = self.seconds + elapsed * self.speed
        wrapped = self.loop is not None and seconds >= self.duration
        if wrapped and self.loop is not None:
            overlap = self.loop.overlap(self.duration)
            period = self.duration - overlap
            # The head has already been shown during the overlap. Continue it
            # at the first unseen moment after the join.
            seconds = overlap + (seconds - self.duration) % period
            self.runtime = self._next_cycle()
            self._head = None
        self.seconds = seconds
        self.runtime.advance(seconds)
        return wrapped

    def sample(self) -> Sample:
        """Render the current model and, inside the overlap, the next cycle."""
        main = self.runtime.frame()
        if self.loop is None:
            return main
        overlap = self.loop.overlap(self.duration)
        into_overlap = self.seconds - (self.duration - overlap)
        if overlap == 0 or into_overlap <= 0:
            return main
        head = self._next_cycle()
        head.advance(into_overlap)
        return BlendSample(main, head.frame(), self.loop.weight(into_overlap / overlap))
