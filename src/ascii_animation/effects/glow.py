"""Cell-scale halos for light sources and emissive glyphs."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..frame import Floats, Frame, Ink
from .channels import EffectChannels

KERNEL = (
    (0, 0, 1),
    (-1, 0, 0.7),
    (1, 0, 0.7),
    (0, -1, 0.7),
    (0, 1, 0.7),
    (-1, -1, 0.35),
    (-1, 1, 0.35),
    (1, -1, 0.35),
    (1, 1, 0.35),
)


@dataclass(frozen=True)
class Glow:
    """Spread glyph light into the requested foreground or background planes."""

    strength: float = 0.22
    channels: EffectChannels = "background"
    glyph: str = "."

    def __post_init__(self) -> None:
        """Validate the halo glyph and intensity."""
        Ink(self.glyph)
        if not 0 <= self.strength <= 1:
            raise ValueError("Glow strength must be between zero and one")

    def __call__(self, frame: Frame) -> Frame:
        """Copy the input, adding a halo in the requested cell planes."""
        result = frame.copy()
        size = frame.rows, frame.cols
        ink = (frame.fa * (frame.glyph != " ")).reshape(size)
        source = frame.fg.reshape(*size, 3)
        if self.channels in ("background", "both"):
            self._halo(frame, ink, source, result.ba, result.bg, frame.ba)
        if self.channels in ("foreground", "both"):
            self._halo(frame, ink, source, result.fa, result.fg, frame.fa)
            added = (result.fa > 0) & (frame.fa == 0)
            result.glyph[added] = self.glyph
        return result

    def _halo(
        self,
        frame: Frame,
        ink: Floats,
        source: NDArray[np.uint8],
        alpha_plane: Floats,
        color_plane: NDArray[np.uint8],
        occupied: Floats,
    ) -> None:
        """Spread the strongest neighboring source into vacant cells."""
        size = frame.rows, frame.cols
        existing = occupied.reshape(size)
        alpha, color = alpha_plane.reshape(size), color_plane.reshape(*size, 3)
        for dy, dx, weight in KERNEL:
            src_y = slice(max(0, -dy), frame.rows - max(0, dy))
            dst_y = slice(max(0, dy), frame.rows - max(0, -dy))
            src_x = slice(max(0, -dx), frame.cols - max(0, dx))
            dst_x = slice(max(0, dx), frame.cols - max(0, -dx))
            fade = self.strength * weight
            candidate = ink[src_y, src_x] * fade
            target = alpha[dst_y, dst_x]
            stronger = (candidate > target) & (existing[dst_y, dst_x] == 0)
            target[stronger] = candidate[stronger]
            color[dst_y, dst_x][stronger] = source[src_y, src_x][stronger]
