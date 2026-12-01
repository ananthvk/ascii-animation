"""Pure keyframe interpolation and cue detection on simulation time."""

import math
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field

from .easing import EasingCurve, linear, weight


def lerp(start: float, end: float, fraction: float) -> float:
    """Interpolate a scalar using an already normalized fraction."""
    return start + (end - start) * fraction


def progress(
    seconds: float, start: float, duration: float, curve: EasingCurve = linear
) -> float:
    """Measure eased progress through a timed interval, clamped at either end."""
    if not all(map(math.isfinite, (seconds, start, duration))) or duration <= 0:
        raise ValueError("Progress requires finite times and a positive duration")
    return weight((seconds - start) / duration, curve)


@dataclass(frozen=True)
class Keyframe[T]:
    """A timed value with the easing used to leave it for the next key."""

    at: float
    value: T
    ease: EasingCurve = linear

    def __post_init__(self) -> None:
        """Require a finite key time."""
        if not math.isfinite(self.at):
            raise ValueError("Key time must be finite")


@dataclass(frozen=True)
class Timeline[T]:
    """Read a typed value track or find crossed keys without consuming state."""

    keys: tuple[Keyframe[T], ...]
    interpolate: Callable[[T, T, float], T]
    _times: tuple[float, ...] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Cache ordered timestamps so sampling uses a binary search."""
        times = tuple(key.at for key in self.keys)
        if not times or any(a >= b for a, b in zip(times, times[1:], strict=False)):
            raise ValueError("Timeline keys must be nonempty and strictly increasing")
        object.__setattr__(self, "_times", times)

    def sample(self, seconds: float) -> T:
        """Interpolate inside the track and hold its endpoint values outside it."""
        if not math.isfinite(seconds):
            raise ValueError("Sample time must be finite")
        index = bisect_right(self._times, seconds)
        if index == 0:
            return self.keys[0].value
        if index == len(self.keys):
            return self.keys[-1].value
        first, second = self.keys[index - 1], self.keys[index]
        if seconds == first.at:
            return first.value
        t = progress(seconds, first.at, second.at - first.at, first.ease)
        return self.interpolate(first.value, second.value, t)

    def crossed(self, previous: float, current: float) -> tuple[Keyframe[T], ...]:
        """Return keys in (previous, current], including an exact landing."""
        _check_interval(previous, current)
        return self.keys[
            bisect_right(self._times, previous) : bisect_right(self._times, current)
        ]


def _check_interval(previous: float, current: float) -> None:
    """Validate that a cue query moves forward through finite times."""
    if not all(map(math.isfinite, (previous, current))) or current < previous:
        raise ValueError("Cue times must be finite and move forward")


def periodic_between(
    previous: float, current: float, period: float, *, phase: float = 0
) -> tuple[float, ...]:
    """Return periodic cue times in (previous, current], starting at phase."""
    _check_interval(previous, current)
    if not math.isfinite(period) or period <= 0 or not math.isfinite(phase):
        raise ValueError("Period must be positive and phase finite")

    def index(at: float) -> int:
        """Include nominal beat boundaries despite one rounding step."""
        return math.floor(math.nextafter((at - phase) / period, math.inf))

    # Basing cues on integer indices avoids accumulating error over time.
    return tuple(
        min(current, phase + i * period)
        for i in range(max(0, index(previous) + 1), index(current) + 1)
    )
