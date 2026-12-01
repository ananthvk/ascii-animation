"""Use brightness fields and timed glyph changes as direct cell drawing tools."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike

from .frame import DEFAULT_RAMP, Frame, Ink

DEFAULT_INK = Ink()
_BAYER = np.array(
    ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5)),
    dtype=np.float32,
)
_THRESHOLDS = (_BAYER + 0.5) / _BAYER.size


def paint_intensity(
    frame: Frame,
    values: ArrayLike,
    ink: Ink = DEFAULT_INK,
    *,
    ramp: str = DEFAULT_RAMP,
    dither: bool = False,
) -> None:
    """Fill a frame from flat or (rows, cols) brightness values in [0, 1].

    Blank ramp entries have zero foreground alpha so they leave lower layers
    visible. A cell-anchored ordered pattern avoids random flicker between
    frames when a slowly changing field is quantized.
    """
    if not ramp or not ramp.isprintable():
        raise ValueError("A glyph ramp needs printable characters")
    field = np.asarray(values, dtype=np.float32)
    shape = frame.rows, frame.cols
    if field.shape not in (shape, (frame.cols * frame.rows,)):
        raise ValueError("Brightness field must match the grid")
    if not np.isfinite(field).all():
        raise ValueError("Brightness values must be finite")
    palette = np.asarray(list(ramp), dtype="U1")
    levels = np.clip(field.reshape(shape), 0, 1) * (len(ramp) - 1)
    if dither:
        tile = _THRESHOLDS.shape[0]
        row, col = np.ogrid[: frame.rows, : frame.cols]
        levels += 1 - _THRESHOLDS[row % tile, col % tile]
    else:
        levels += 0.5
    # Casting positive levels truncates, including the ordered thresholds.
    frame.glyph_sizes.clear()
    frame.glyph[:] = palette[levels.astype(np.intp)].ravel()
    frame.fa[:] = (frame.glyph != " ") * ink.fg_alpha
    frame.fg[:] = ink.fg
    frame.bg[:] = ink.bg
    frame.ba[:] = ink.bg_alpha


@dataclass(frozen=True)
class GlyphCycle:
    """Choose a glyph from animation time or the age of a single cell."""

    glyphs: str
    seconds_per_glyph: float
    loop: bool = True

    def __post_init__(self) -> None:
        """Validate the sequence and positive time per glyph."""
        if not self.glyphs or not self.glyphs.isprintable():
            raise ValueError("A glyph cycle needs printable characters")
        if not math.isfinite(self.seconds_per_glyph) or self.seconds_per_glyph <= 0:
            raise ValueError("Seconds per glyph must be finite and positive")

    def at(self, age: float) -> str:
        """Select the character for a cell age or scene time."""
        if not math.isfinite(age):
            raise ValueError("Glyph age must be finite")
        step = math.floor(
            math.nextafter(max(0, age) / self.seconds_per_glyph, math.inf)
        )
        index = (
            step % len(self.glyphs) if self.loop else min(step, len(self.glyphs) - 1)
        )
        return self.glyphs[index]
