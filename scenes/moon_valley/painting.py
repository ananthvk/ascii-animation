"""Design-space masks and ASCII ink for Moon Valley."""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from ascii_animation import RGB, Frame, Ink, Layout, RandomSource, graphics

type Field = NDArray[np.float64]
type Mask = NDArray[np.bool_]
type Glyphs = NDArray[np.str_]
type Point = tuple[float, float]
type Path = Sequence[Point]

DESIGN_COLS = 180
DESIGN_ROWS = 68


def unit(field: Field) -> Field:
    """Confine a field to the unit interval."""
    return np.asarray(np.clip(field, 0, 1), dtype=np.float64)


def profile(x: Field, points: Path) -> Field:
    """Interpolate the elevation of a skyline or shore."""
    columns, heights = zip(*points, strict=True)
    return np.asarray(np.interp(x, columns, heights), dtype=np.float64)


def tint(shadow: RGB, light: RGB, amount: Field) -> Field:
    """Interpolate palette entries over a field of light or depth."""
    return np.asarray(
        np.asarray(shadow)
        + unit(amount)[..., None] * (np.asarray(light) - np.asarray(shadow)),
        dtype=np.float64,
    )


class Canvas:
    """Paint design-space silhouettes and fields into a logical frame."""

    def __init__(self, frame: Frame, layout: Layout, random: RandomSource) -> None:
        """Prepare shared coordinates and stable grain for this grid."""
        self.frame, self.layout = frame, layout
        self.x, self.y = layout.mesh()
        self.lines = Frame(frame.cols, frame.rows)
        self.grain = random.numpy("paper", frame.cols, frame.rows).random(
            (frame.rows, frame.cols)
        )

    def ellipse(self, center: Point, radii: Point) -> Field:
        """Return normalized distance from the center of an ellipse."""
        x, y = center
        rx, ry = radii
        return np.hypot((self.x - x) / rx, (self.y - y) / ry)

    def polygon(self, points: Path) -> Mask:
        """Fill a polygon by counting crossings to the right of each cell."""
        inside = np.zeros(self.grain.shape, dtype=np.bool_)
        for (x1, y1), (x2, y2) in zip(points, (*points[1:], points[0]), strict=True):
            if y1 != y2:
                crossing = x1 + (self.y - y1) * (x2 - x1) / (y2 - y1)
                inside ^= ((self.y >= min(y1, y2)) & (self.y < max(y1, y2))) & (
                    self.x < crossing
                )
        return inside

    def marks(self, ramp: str, index: Field) -> Glyphs:
        """Pick characters from a surface-specific ramp."""
        slots = np.clip(index.astype(np.intp), 0, len(ramp) - 1)
        return np.asarray(tuple(ramp))[slots]

    def paint(
        self,
        mask: Mask,
        glyph: str | Glyphs,
        ink: RGB | Field,
        paper: RGB | Field | None = None,
    ) -> None:
        """Set glyphs on a mask and optionally paint opaque cell backgrounds."""
        cells = mask.ravel()
        if isinstance(glyph, str):
            self.frame.glyph[cells] = glyph
            self.frame.fa[cells] = float(glyph != " ")
        else:
            chosen = np.broadcast_to(glyph, mask.shape)[mask]
            self.frame.glyph[cells] = chosen
            self.frame.fa[cells] = chosen != " "
        self.frame.fg[cells] = self._colors(ink, mask)
        if paper is not None:
            self.wash(mask, paper)

    def wash(self, mask: Mask, paper: RGB | Field) -> None:
        """Paint an opaque cell background while leaving the glyph ink intact."""
        cells = mask.ravel()
        self.frame.bg[cells] = self._colors(paper, mask)
        self.frame.ba[cells] = 1

    def _colors(self, colors: RGB | Field, mask: Mask) -> RGB | Field:
        """Select the palette values needed for the painted cells."""
        if isinstance(colors, tuple):
            return colors
        return np.broadcast_to(colors, (*self.grain.shape, 3))[mask]

    def stroke(self, points: Path, color: RGB, glyph: str | None = None) -> None:
        """Draw a path in directional ASCII or with a fixed glyph."""
        graphics.polyline(
            self.lines,
            [self.layout.point(*point) for point in points],
            Ink(glyph or ".", color),
            directional=glyph is None,
        )
        marked = self.lines.fa > 0
        self.frame.glyph[marked] = self.lines.glyph[marked]
        self.frame.fg[marked] = color
        self.frame.fa[marked] = 1
        self.lines.fa[marked] = 0

    def dot(self, point: Point, glyph: str, color: RGB) -> None:
        """Place a single accent while preserving the surface color beneath it."""
        x, y = self.layout.cell(*point)
        if 0 <= x < self.frame.cols and 0 <= y < self.frame.rows:
            i = y * self.frame.cols + x
            self.frame.glyph[i], self.frame.fg[i], self.frame.fa[i] = glyph, color, 1
