"""Timing shared by continuous playback and finite clips with an overlap."""

import math
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass
from typing import Literal

from .easing import CURVES, linear, weight
from .easing import EasingCurve as EasingCurve
from .frame import Frame

DEFAULT_FADE_SECONDS = 0.5
type Easing = Literal["sine", "linear", "smoothstep", "cut"]
EASINGS: tuple[Easing, ...] = ("sine", "linear", "smoothstep", "cut")


@dataclass(frozen=True)
class LoopSeam:
    """Crossfade the end of a clip into its beginning over a time interval."""

    seconds: float = DEFAULT_FADE_SECONDS
    easing: str = "sine"
    curve: EasingCurve | None = None

    def __post_init__(self) -> None:
        """Validate the overlap duration and easing name."""
        if not math.isfinite(self.seconds) or self.seconds < 0:
            raise ValueError("Loop fade must be finite and nonnegative")
        if self.easing not in EASINGS and self.curve is None:
            raise ValueError("Unknown loop easing")

    @classmethod
    def named(
        cls,
        seconds: float,
        name: str,
        curves: Mapping[str, EasingCurve],
    ) -> LoopSeam:
        """Resolve a scene-provided curve or a built-in easing by name."""
        return cls(seconds, name, curves.get(name))

    def overlap(self, duration: float) -> float:
        """Clamp the overlap so the beginning and end remain disjoint."""
        return 0 if self.easing == "cut" else min(self.seconds, duration / 2)

    def weight(self, progress: float) -> float:
        """Map seam progress to incoming image weight."""
        return weight(progress, self.curve or CURVES.get(self.easing, linear))


@dataclass(frozen=True)
class BlendSample:
    """Two rendered samples with a weight for the incoming image."""

    outgoing: Sample
    incoming: Sample
    weight: float


type Sample = Frame | BlendSample


def loop_frames(
    frames: Iterable[Sample], count: int, fps: int, seam: LoopSeam
) -> Iterator[Sample]:
    """Reuse the buffered head under the tail so the join advances one frame."""
    if count < 0 or fps <= 0:
        raise ValueError("Frame count must be nonnegative and FPS positive")
    overlap = min(round(seam.overlap(count / fps) * fps), max(0, (count - 1) // 2))
    head: list[Sample] = []
    seen = 0
    for index, frame in enumerate(frames):
        seen += 1
        if index >= count:
            raise ValueError("Supplied frames exceed the declared clip length")
        if index < overlap:
            head.append(frame)
        elif overlap and index >= count - overlap:
            offset = index - (count - overlap)
            yield BlendSample(frame, head[offset], seam.weight((offset + 1) / overlap))
        else:
            yield frame
    if seen != count:
        raise ValueError("Supplied frames ended before the declared clip length")
