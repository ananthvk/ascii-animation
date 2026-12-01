"""Timing shared by continuous playback and finite clips with an overlap."""

import math
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Literal

from .frame import Frame

DEFAULT_FADE_SECONDS = 0.5
type Easing = Literal["sine", "linear", "smoothstep", "cut"]
EASINGS: tuple[Easing, ...] = ("sine", "linear", "smoothstep", "cut")


@dataclass(frozen=True)
class LoopSeam:
    """Crossfade the end of a clip into its beginning over a time interval."""

    seconds: float = DEFAULT_FADE_SECONDS
    easing: Easing = "sine"

    def __post_init__(self) -> None:
        if not math.isfinite(self.seconds) or self.seconds < 0:
            raise ValueError("Loop fade must be finite and nonnegative")
        if self.easing not in EASINGS:
            raise ValueError("Unknown loop easing")

    def overlap(self, duration: float) -> float:
        return 0 if self.easing == "cut" else min(self.seconds, duration / 2)

    def weight(self, progress: float) -> float:
        t = min(1, max(0, progress))
        if self.easing == "sine":
            return (1 - math.cos(math.pi * t)) / 2
        if self.easing == "smoothstep":
            return t * t * (3 - 2 * t)
        return t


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
