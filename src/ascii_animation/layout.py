"""Map design coordinates to the current logical cell resolution."""

import math
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

type Point = tuple[float, float]


@dataclass(frozen=True)
class Layout:
    """A stable design extent expressed on a render grid of any density."""

    cols: int
    rows: int
    design_cols: float = 80
    design_rows: float = 30

    def __post_init__(self) -> None:
        """Reject dimensions that cannot define a coordinate transform."""
        size = self.cols, self.rows, self.design_cols, self.design_rows
        if any(not math.isfinite(value) or value <= 0 for value in size):
            raise ValueError("Layout dimensions must be finite and positive")

    def point(self, x: float, y: float) -> Point:
        """Map a point or displacement from design units to cells."""
        return x * self.cols / self.design_cols, y * self.rows / self.design_rows

    def inverse(self, x: float, y: float) -> Point:
        """Map a cell coordinate back to the resolution independent design."""
        return x * self.design_cols / self.cols, y * self.design_rows / self.rows

    def cell(self, x: float, y: float) -> tuple[int, int]:
        """Map to the nearest integer cell for drawing an individual glyph."""
        col, row = self.point(x, y)
        return round(col), round(row)

    def mesh(self) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Return sparse X and Y arrays that broadcast to a design-space field."""
        x = np.arange(self.cols, dtype=np.float64) * (self.design_cols / self.cols)
        y = np.arange(self.rows, dtype=np.float64) * (self.design_rows / self.rows)
        return x[None, :], y[:, None]

    def text_size(self, scale: float = 1) -> tuple[int, int]:
        """Measure a glyph box in cells for text sized in design units."""
        cols, rows = self.point(scale, scale)
        return max(1, round(cols)), max(1, round(rows))
