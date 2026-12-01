"""Pure keyframe interpolation and cue detection on simulation time."""

import math
from bisect import bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field
from itertools import accumulate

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

    def as_clip(self) -> Clip[T]:
        """Treat the first key as time zero for composition with other clips."""
        origin = self._times[0]
        return Clip(
            self._times[-1] - origin, lambda seconds: self.sample(origin + seconds)
        )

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


@dataclass(frozen=True)
class Clip[T]:
    """A pure value animation sampled in local seconds."""

    duration: float
    _sample: Callable[[float], T] = field(repr=False)

    def __post_init__(self) -> None:
        """Allow finite durations or a continuous clip with infinite duration."""
        if math.isnan(self.duration) or self.duration < 0:
            raise ValueError("Clip duration must be nonnegative")

    def sample(self, seconds: float) -> T:
        """Prevent negative times and hold the final value after a finite clip."""
        if not math.isfinite(seconds):
            raise ValueError("Sample time must be finite")
        return self._sample(min(self.duration, max(0, seconds)))

    def delay(self, seconds: float) -> Clip[T]:
        """Hold the opening value for a delay before starting this clip."""
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Delay must be finite and nonnegative")
        return Clip(self.duration + seconds, lambda t: self.sample(t - seconds))

    def then(self, following: Clip[T]) -> Clip[T]:
        """Play this clip followed by another of the same value type."""
        return sequence(self, following)

    def pair[U](self, other: Clip[U]) -> Clip[tuple[T, U]]:
        """Sample two possibly different value types on the same clock."""
        return Clip(
            max(self.duration, other.duration),
            lambda t: (self.sample(t), other.sample(t)),
        )

    def map[U](self, convert: Callable[[T], U]) -> Clip[U]:
        """Convert samples to another type without changing clip timing."""
        return Clip(self.duration, lambda t: convert(self.sample(t)))

    def repeat(self, count: int | None = None, *, ping_pong: bool = False) -> Clip[T]:
        """Repeat indefinitely or a fixed number of forward or round trips."""
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValueError("Repeating requires a finite, nonempty clip")
        if count is not None and count < 1:
            raise ValueError("Repeat count must be positive")
        period = self.duration * (2 if ping_pong else 1)
        duration = math.inf if count is None else period * count

        def sample(seconds: float) -> T:
            """At the final boundary hold the last pose of the last trip."""
            if seconds == duration:
                return self.sample(0 if ping_pong else self.duration)
            phase = seconds % period
            if ping_pong and phase > self.duration:
                phase = period - phase
            return self.sample(phase)

        return Clip(duration, sample)


def tween[T](
    start: T,
    end: T,
    duration: float,
    interpolate: Callable[[T, T, float], T],
    *,
    ease: EasingCurve = linear,
) -> Clip[T]:
    """Create a timed transition for any type with an interpolation function."""
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Tween duration must be finite and positive")
    return Timeline(
        (Keyframe(0, start, ease), Keyframe(duration, end)), interpolate
    ).as_clip()


def hold[T](value: T, duration: float) -> Clip[T]:
    """Keep a pose unchanged for a timed part of a sequence."""
    return Clip(duration, lambda _: value)


def sequence[T](*clips: Clip[T]) -> Clip[T]:
    """Play successive clips, starting the next at the previous end time."""
    if not clips or any(math.isinf(clip.duration) for clip in clips[:-1]):
        raise ValueError(
            "Sequence needs clips, with an infinite clip allowed only last"
        )
    ends = tuple(accumulate(clip.duration for clip in clips))

    def sample(seconds: float) -> T:
        """Find the active clip and sample it at its own local time."""
        index = min(len(clips) - 1, bisect_right(ends, seconds))
        start = ends[index - 1] if index else 0
        return clips[index].sample(seconds - start)

    return Clip(ends[-1], sample)


def parallel[T](*clips: Clip[T]) -> Clip[tuple[T, ...]]:
    """Sample tracks together, holding any that finish early."""
    if not clips:
        raise ValueError("Parallel animation needs at least one clip")
    return Clip(
        max(clip.duration for clip in clips),
        lambda t: tuple(clip.sample(t) for clip in clips),
    )
