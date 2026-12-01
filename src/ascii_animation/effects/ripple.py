"""Warp a layer around a traveling circular disturbance."""

import math
from dataclasses import dataclass

import numpy as np

from ..frame import Frame
from ..graphics import Point
from .channels import EffectChannels, select_channels


@dataclass(frozen=True)
class Ripple:
    """Displace cells around a traveling circular wave."""

    center: Point
    age: float
    speed: float = 18
    width: float = 5
    amplitude: float = 2
    channels: EffectChannels = "both"

    def __post_init__(self) -> None:
        """Validate the wave center, age, speed, width, and amplitude."""
        if not all(
            math.isfinite(value)
            for value in (
                *self.center,
                self.age,
                self.speed,
                self.width,
                self.amplitude,
            )
        ):
            raise ValueError("Ripple parameters must be finite")
        if self.speed < 0 or self.width <= 0:
            raise ValueError("Ripple speed must be nonnegative and width positive")

    def __call__(self, frame: Frame) -> Frame:
        """Sample the requested cell planes along the displaced positions."""
        if self.age < 0 or self.amplitude == 0:
            return frame
        rows, cols = np.ogrid[: frame.rows, : frame.cols]
        dx, dy = cols - self.center[0], rows - self.center[1]
        distance = np.hypot(dx, dy)
        phase = (distance - self.speed * self.age) / self.width
        envelope = np.clip(1 - np.abs(phase), 0, 1)
        shift = np.sin(np.pi * phase) * envelope * self.amplitude
        shift /= np.where(distance > 0, distance, 1)
        # Inverse sampling gives each destination one source and avoids holes.
        source_x = np.rint(cols - dx * shift).astype(np.intp).clip(0, frame.cols - 1)
        source_y = np.rint(rows - dy * shift).astype(np.intp).clip(0, frame.rows - 1)
        index = (source_y * frame.cols + source_x).ravel()
        result = Frame(frame.cols, frame.rows)
        result.glyph[:] = frame.glyph[index]
        result.fg[:] = frame.fg[index]
        result.bg[:] = frame.bg[index]
        result.fa[:] = frame.fa[index]
        result.ba[:] = frame.ba[index]
        if frame.glyph_sizes:
            result.glyph_sizes = {
                target: frame.glyph_sizes[int(source)]
                for target, source in enumerate(index)
                if int(source) in frame.glyph_sizes
            }
        return select_channels(frame, result, self.channels)
