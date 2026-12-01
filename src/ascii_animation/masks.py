"""Alpha masks for layer clipping and animated reveals."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from .frame import Frame
from .layout import Point


@dataclass(frozen=True, init=False)
class Mask:
    """Store immutable per-cell coverage, applicable as a layer effect."""

    cols: int
    rows: int
    _coverage: bytes

    def __init__(self, coverage: ArrayLike) -> None:
        """Copy a nonempty (rows, cols) field with coverage in [0, 1]."""
        field = np.asarray(coverage, dtype=np.float32)
        if field.ndim != 2 or not field.size:
            raise ValueError("A mask needs a nonempty 2D coverage field")
        if not ((field >= 0) & (field <= 1)).all():
            raise ValueError("Mask coverage must be between zero and one")
        rows, cols = field.shape
        object.__setattr__(self, "rows", rows)
        object.__setattr__(self, "cols", cols)
        object.__setattr__(self, "_coverage", field.tobytes())

    @classmethod
    def circle(
        cls,
        cols: int,
        rows: int,
        center: Point,
        radius: float,
        *,
        feather: float = 0,
    ) -> Mask:
        """Create a circle mask with an optional soft edge in cell units."""
        if not all(map(math.isfinite, (*center, radius))) or radius < 0:
            raise ValueError("Mask circle needs a finite center and nonnegative radius")
        x, y = _mesh(cols, rows)
        distance = np.hypot(x - center[0], y - center[1]) - radius
        return cls(_coverage(distance, feather))

    @classmethod
    def rectangle(
        cls,
        cols: int,
        rows: int,
        start: Point,
        end: Point,
        *,
        feather: float = 0,
    ) -> Mask:
        """Create a mask for a rectangle described by opposite corners."""
        if not all(map(math.isfinite, (*start, *end))):
            raise ValueError("Rectangle mask corners must be finite")
        left, right = sorted((start[0], end[0]))
        top, bottom = sorted((start[1], end[1]))
        x, y = _mesh(cols, rows)
        dx = np.maximum(left - x, x - right)
        dy = np.maximum(top - y, y - bottom)
        distance = np.maximum(dx, dy)
        return cls(_coverage(distance, feather))

    def coverage(self) -> NDArray[np.float32]:
        """Expose a read-only (rows, cols) view of the coverage field."""
        return np.frombuffer(self._coverage, dtype=np.float32).reshape(
            self.rows, self.cols
        )

    def inverted(self) -> Mask:
        """Keep the portion of the frame hidden by this mask."""
        return Mask(1 - self.coverage())

    def __call__(self, frame: Frame, /) -> Frame:
        """Apply coverage at each cell and at the anchor of each sized glyph."""
        if (self.cols, self.rows) != (frame.cols, frame.rows):
            raise ValueError("Mask and frame grids differ")
        result = frame.copy()
        coverage = self.coverage().ravel()
        result.fa *= coverage
        result.ba *= coverage
        result.glyph[result.fa == 0] = " "
        for index in tuple(result.glyph_sizes):
            if not result.fa[index]:
                del result.glyph_sizes[index]
        return result


def _mesh(cols: int, rows: int) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    """Generate broadcastable coordinates with integer cell centers."""
    if min(cols, rows) < 1:
        raise ValueError("Mask dimensions must be positive")
    return np.arange(cols, dtype=np.float64)[None, :], np.arange(
        rows, dtype=np.float64
    )[:, None]


def _coverage(distance: NDArray[np.float64], feather: float) -> NDArray[np.float32]:
    """Map signed distances to coverage with a centered feather band."""
    if not math.isfinite(feather) or feather < 0:
        raise ValueError("Mask feather must be finite and nonnegative")
    if feather == 0:
        return (distance <= 0).astype(np.float32)
    return np.clip(0.5 - distance / feather, 0, 1).astype(np.float32)
