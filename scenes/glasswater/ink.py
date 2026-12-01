"""Write local color and glyph fields to the aquarium's character layers."""

from dataclasses import dataclass
from math import ceil, floor

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ascii_animation import Frame, GlyphSize, Layout
from ascii_animation.layout import Point

type Field = NDArray[np.float64]
type Mask = NDArray[np.bool_]


def mix(start: ArrayLike, end: ArrayLike, amount: Field) -> Field:
    """Interpolate RGB colors across a scalar field."""
    a = np.asarray(start, dtype=np.float64)
    b = np.asarray(end, dtype=np.float64)
    return a + (b - a) * amount[..., None]


@dataclass(frozen=True)
class Patch:
    """A grid slice and its sparse mesh in design coordinates."""

    rows: slice
    cols: slice
    x: Field
    y: Field

    @classmethod
    def around(cls, layout: Layout, center: Point, radius: Point) -> Patch:
        """Sample the cells in a clipped, design-space bounding box."""
        x, y = center
        rx, ry = radius
        left, top = layout.point(x - rx, y - ry)
        right, bottom = layout.point(x + rx, y + ry)
        cols = slice(max(0, floor(left)), min(layout.cols, ceil(right) + 1))
        rows = slice(max(0, floor(top)), min(layout.rows, ceil(bottom) + 1))
        gx, gy = layout.mesh()
        return cls(rows, cols, gx[:, cols], gy[rows, :])

    def paint(
        self,
        frame: Frame,
        mask: Mask,
        glyph: ArrayLike,
        foreground: ArrayLike,
        background: ArrayLike,
    ) -> None:
        """Write opaque ink and paper to the selected cells of this patch."""
        shape = frame.rows, frame.cols
        box = self.rows, self.cols
        frame.glyph.reshape(shape)[box][mask] = np.broadcast_to(glyph, mask.shape)[mask]
        for plane, color in ((frame.fg, foreground), (frame.bg, background)):
            rgb = np.broadcast_to(color, (*mask.shape, 3))[mask]
            plane.reshape(*shape, 3)[box][mask] = np.rint(rgb).clip(0, 255)
        frame.fa.reshape(shape)[box][mask] = 1
        frame.ba.reshape(shape)[box][mask] = 1


def use_glyph_palette(frame: Frame, *, vivid: bool = False) -> None:
    """Give the fish a brighter, bolder palette on black."""
    rgb = frame.fg.astype(np.float64)
    peak = rgb.max(axis=1, keepdims=True)
    exponent = 0.52 if vivid else 0.70
    saturation = 1.51 if vivid else 1.17
    boosted = 255 * (peak / 255) ** exponent * (1.18 if vivid else 1.0)
    # Scale hue differences with brightness so dark reds stay red as they lift.
    gap = (peak - rgb) / np.maximum(1, peak)
    frame.fg[:] = np.rint(boosted.clip(0, 255) * (1 - saturation * gap)).clip(0, 255)
    if vivid:
        strong = (frame.fa >= 0.85) & (peak[:, 0] >= 102) & (frame.glyph != " ")
        bold = GlyphSize(bold=True)
        frame.glyph_sizes.update((int(index), bold) for index in np.flatnonzero(strong))
