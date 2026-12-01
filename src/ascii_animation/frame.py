"""Character grids in row-major order. RGB uses bytes, alpha uses [0, 1]."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Literal, Protocol

import numpy as np
from numpy.typing import NDArray

type RGB = tuple[int, int, int]
type Blend = Literal["over", "add"]
type Floats = NDArray[np.float32]
WHITE: RGB = (255, 255, 255)
BLACK: RGB = (0, 0, 0)
DEFAULT_RAMP = " .:-=+*#@"


@dataclass(frozen=True)
class Ink:
    """Describe a glyph with independent foreground and background opacity."""

    glyph: str = "*"
    fg: RGB = WHITE
    bg: RGB = BLACK
    fg_alpha: float = 1
    bg_alpha: float = 0

    def __post_init__(self) -> None:
        """Validate that the glyph and channels fit the cell representation."""
        if len(self.glyph) != 1 or not self.glyph.isprintable():
            raise ValueError("Expected one printable glyph")
        if not (0 <= self.fg_alpha <= 1 and 0 <= self.bg_alpha <= 1):
            raise ValueError("Alpha must be between zero and one")
        if any(not 0 <= channel <= 255 for channel in (*self.fg, *self.bg)):
            raise ValueError("RGB channels must fit in a byte")


@dataclass(frozen=True)
class GlyphSize:
    """A glyph's raster box in logical cells, anchored at its top left."""

    cols: int = 1
    rows: int = 1
    bold: bool = False

    def __post_init__(self) -> None:
        """Reject zero and negative glyph dimensions."""
        if min(self.cols, self.rows) < 1:
            raise ValueError("Glyph dimensions must be positive")


DEFAULT_GLYPH_SIZE = GlyphSize()


class Frame:
    """Hold mutable row-major character and color planes for one grid."""

    def __init__(self, cols: int, rows: int) -> None:
        """Allocate transparent cells without per-cell Python objects."""
        if min(cols, rows) < 1:
            raise ValueError("Grid dimensions must be positive")
        self.cols, self.rows = cols, rows
        cells = cols * rows
        self.glyph = np.full(cells, " ", dtype="U1")
        self.fg = np.zeros((cells, 3), np.uint8)
        self.bg = np.zeros_like(self.fg)
        self.fa = np.zeros(cells, np.float32)
        self.ba = np.zeros_like(self.fa)
        self.glyph_sizes: dict[int, GlyphSize] = {}

    def put(
        self,
        x: int,
        y: int,
        ink: Ink,
        glyph: str | None = None,
        *,
        glyph_size: GlyphSize = DEFAULT_GLYPH_SIZE,
    ) -> None:
        """Paint one cell and record a larger raster box only when requested."""
        if 0 <= x < self.cols and 0 <= y < self.rows:
            i = y * self.cols + x
            self.glyph[i] = glyph if glyph is not None else ink.glyph
            self.fg[i], self.bg[i] = ink.fg, ink.bg
            self.fa[i], self.ba[i] = ink.fg_alpha, ink.bg_alpha
            if glyph_size != DEFAULT_GLYPH_SIZE:
                self.glyph_sizes[i] = glyph_size
            elif self.glyph_sizes:
                self.glyph_sizes.pop(i, None)

    def copy(self) -> Frame:
        """Clone the planes and sparse glyph metadata for safe editing."""
        result = Frame(self.cols, self.rows)
        result.glyph[:] = self.glyph
        result.fg[:] = self.fg
        result.bg[:] = self.bg
        result.fa[:] = self.fa
        result.ba[:] = self.ba
        result.glyph_sizes.update(self.glyph_sizes)
        return result

    @property
    def nbytes(self) -> int:
        """Report the backing NumPy array storage in bytes."""
        return sum(a.nbytes for a in (self.glyph, self.fg, self.bg, self.fa, self.ba))

    def text(self) -> str:
        """Return a plain text grid with sized glyphs represented at their origins."""
        return "\n".join(
            "".join(row) for row in self.glyph.reshape(self.rows, self.cols)
        )


class FrameEffect(Protocol):
    """Same-grid transform. Treat the input as borrowed and read-only."""

    def __call__(self, frame: Frame, /) -> Frame:
        """Transform a borrowed frame and keep its grid dimensions."""
        ...


@dataclass
class Layer:
    """Combine a frame, its blend rule, and ordered opt-in effects."""

    frame: Frame
    blend: Blend = "over"
    effects: tuple[FrameEffect, ...] = ()


def _over(
    dst: NDArray[np.uint8], da: Floats, src: NDArray[np.uint8], sa: Floats, blend: Blend
) -> None:
    """Blend straight RGB and coverage into a destination plane in place."""
    remaining = da * (1 - sa)
    total = sa + remaining
    color = src * sa[:, None] + dst * remaining[:, None]
    if blend == "add":
        overlap = np.minimum(src.astype(np.float32) + dst, 255) - src
        color += overlap * (sa * da)[:, None]
    dst[:] = np.rint(color / np.where(total > 0, total, 1)[:, None]).clip(0, 255)
    da[:] = total


def compose(cols: int, rows: int, layers: Iterable[Layer]) -> Frame:
    """Composite ordered layers and resolve one foreground glyph per cell origin."""
    out = Frame(cols, rows)
    for layer in layers:
        src = layer.frame
        for effect in layer.effects:
            src = effect(src)
        if (src.cols, src.rows) != (cols, rows):
            raise ValueError("Layer dimensions differ from the scene")
        _over(out.bg, out.ba, src.bg, src.ba, layer.blend)
        # A painted background blocks ink from lower layers. At overlaps
        # the upper glyph supplies the shape for the cell's blended foreground.
        out.fa *= 1 - src.ba
        _over(out.fg, out.fa, src.fg, src.fa, layer.blend)
        visible = src.fa > 0
        out.glyph[visible] = src.glyph[visible]
        out.glyph[out.fa == 0] = " "
        # Spans are sparse to keep ordinary high-density frames compact.
        for index in list(out.glyph_sizes):
            if visible[index] or out.fa[index] == 0:
                del out.glyph_sizes[index]
        out.glyph_sizes.update(
            (index, size) for index, size in src.glyph_sizes.items() if visible[index]
        )
    return out
