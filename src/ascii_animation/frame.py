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
    glyph: str = "*"
    fg: RGB = WHITE
    bg: RGB = BLACK
    fg_alpha: float = 1
    bg_alpha: float = 0

    def __post_init__(self) -> None:
        if len(self.glyph) != 1 or not self.glyph.isprintable():
            raise ValueError("Expected one printable glyph")
        if not (0 <= self.fg_alpha <= 1 and 0 <= self.bg_alpha <= 1):
            raise ValueError("Alpha must be between zero and one")
        if any(not 0 <= channel <= 255 for channel in (*self.fg, *self.bg)):
            raise ValueError("RGB channels must fit in a byte")


class Frame:
    def __init__(self, cols: int, rows: int) -> None:
        if min(cols, rows) < 1:
            raise ValueError("Grid dimensions must be positive")
        self.cols, self.rows = cols, rows
        cells = cols * rows
        self.glyph = np.full(cells, " ", dtype="U1")
        self.fg = np.zeros((cells, 3), np.uint8)
        self.bg = np.zeros_like(self.fg)
        self.fa = np.zeros(cells, np.float32)
        self.ba = np.zeros_like(self.fa)

    def put(self, x: int, y: int, ink: Ink, glyph: str | None = None) -> None:
        if 0 <= x < self.cols and 0 <= y < self.rows:
            i = y * self.cols + x
            self.glyph[i] = glyph if glyph is not None else ink.glyph
            self.fg[i], self.bg[i] = ink.fg, ink.bg
            self.fa[i], self.ba[i] = ink.fg_alpha, ink.bg_alpha

    def copy(self) -> Frame:
        result = Frame(self.cols, self.rows)
        result.glyph[:] = self.glyph
        result.fg[:] = self.fg
        result.bg[:] = self.bg
        result.fa[:] = self.fa
        result.ba[:] = self.ba
        return result

    @property
    def nbytes(self) -> int:
        return sum(a.nbytes for a in (self.glyph, self.fg, self.bg, self.fa, self.ba))

    def text(self) -> str:
        return "\n".join(
            "".join(row) for row in self.glyph.reshape(self.rows, self.cols)
        )


class FrameEffect(Protocol):
    """Same-grid transform. Treat the input as borrowed and read-only."""

    def __call__(self, frame: Frame, /) -> Frame: ...


@dataclass
class Layer:
    frame: Frame
    blend: Blend = "over"
    effects: tuple[FrameEffect, ...] = ()


def _over(
    dst: NDArray[np.uint8], da: Floats, src: NDArray[np.uint8], sa: Floats, blend: Blend
) -> None:
    remaining = da * (1 - sa)
    total = sa + remaining
    color = src * sa[:, None] + dst * remaining[:, None]
    if blend == "add":
        overlap = np.minimum(src.astype(np.float32) + dst, 255) - src
        color += overlap * (sa * da)[:, None]
    dst[:] = np.rint(color / np.where(total > 0, total, 1)[:, None]).clip(0, 255)
    da[:] = total


def compose(cols: int, rows: int, layers: Iterable[Layer]) -> Frame:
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
    return out
