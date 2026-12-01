"""Seeded glints on painted glyphs."""

from dataclasses import dataclass

import numpy as np

from ..frame import Frame, Ink
from .channels import EffectChannels


@dataclass(frozen=True)
class Glitter:
    """Replace some painted cells with deterministic glints."""

    phase: int
    density: float = 0.05
    seed: int = 0
    ink: Ink = Ink("*", (255, 248, 204), bg=(95, 78, 35), bg_alpha=0.3)
    channels: EffectChannels = "foreground"

    def __post_init__(self) -> None:
        """Validate the fraction of painted cells eligible for glints."""
        if not 0 <= self.density <= 1:
            raise ValueError("Glitter density must be between zero and one")

    def __call__(self, frame: Frame) -> Frame:
        """Apply the seeded glitter mask to the selected cell planes."""
        result = frame.copy()
        # Derive a fresh generator from scene time, so re-rendering the same
        # state produces the same glints even when renders were dropped.
        rng = np.random.default_rng((self.seed % 2**32, self.phase % 2**32))
        active = (frame.glyph != " ") & (frame.fa > 0)
        selected = active & (rng.random(frame.fa.size) < self.density)
        result.glyph[selected] = self.ink.glyph
        result.fg[selected] = self.ink.fg
        result.fa[selected] *= self.ink.fg_alpha
        return result
