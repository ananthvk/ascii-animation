"""Generic 2D camera transforms and camera-space 3D projection."""

import math
from dataclasses import dataclass, field

import numpy as np

from .frame import Frame, Ink
from .layout import Layout, Point

type Point3D = tuple[float, float, float]


@dataclass(frozen=True)
class Camera2D:
    """Map a world center to the center of a resolution-independent viewport."""

    center: Point
    zoom: float = 1
    rotation_degrees: float = 0

    def __post_init__(self) -> None:
        """Validate a finite pose with positive scale."""
        if (
            not all(
                map(math.isfinite, (*self.center, self.zoom, self.rotation_degrees))
            )
            or self.zoom <= 0
        ):
            raise ValueError("Camera pose must be finite and zoom positive")

    def project(self, point: Point, layout: Layout) -> Point:
        """Transform a world point into render-grid coordinates."""
        x = point[0] - self.center[0]
        y = point[1] - self.center[1]
        angle = math.radians(-self.rotation_degrees)
        dx, dy = _rotate(x, y, angle)
        return layout.point(
            layout.design_cols / 2 + dx * self.zoom,
            layout.design_rows / 2 + dy * self.zoom,
        )

    def unproject(self, point: Point, layout: Layout) -> Point:
        """Transform a cell position back to world space, for example for picking."""
        x, y = layout.inverse(*point)
        dx, dy = _rotate(
            (x - layout.design_cols / 2) / self.zoom,
            (y - layout.design_rows / 2) / self.zoom,
            math.radians(self.rotation_degrees),
        )
        return self.center[0] + dx, self.center[1] + dy


def _rotate(x: float, y: float, angle: float) -> Point:
    """Rotate a pair of coordinates in its current coordinate system."""
    cos, sin = math.cos(angle), math.sin(angle)
    return x * cos - y * sin, x * sin + y * cos


@dataclass(frozen=True)
class ProjectedPoint:
    """A visible point in normalized viewport coordinates with camera depth."""

    u: float
    v: float
    depth: float

    def cell(self, layout: Layout) -> tuple[int, int]:
        """Map a normalized visible point to a cell, including the far edge."""
        return min(layout.cols - 1, int(self.u * layout.cols)), min(
            layout.rows - 1, int(self.v * layout.rows)
        )


@dataclass(frozen=True)
class PerspectiveCamera:
    """Pinhole projector for camera-space points with positive Z forward."""

    fov_degrees: float = 60
    aspect: float = 16 / 9
    near: float = 0.1
    far: float = math.inf
    _extent: float = field(init=False, repr=False)

    def __post_init__(self) -> None:
        """Require a useful field of view, output aspect, and clipping range."""
        if not (
            0 < self.fov_degrees < 180
            and math.isfinite(self.aspect)
            and self.aspect > 0
            and 0 < self.near < self.far
        ):
            raise ValueError("Perspective camera needs a valid FOV, aspect, and range")
        object.__setattr__(
            self, "_extent", math.tan(math.radians(self.fov_degrees) / 2)
        )

    def project(self, point: Point3D) -> ProjectedPoint | None:
        """Project a point or reject it outside the view frustum."""
        x, y, z = point
        if not all(map(math.isfinite, point)) or not self.near <= z <= self.far:
            return None
        u = 0.5 + 0.5 * (x / z / self._extent / self.aspect)
        v = 0.5 - 0.5 * (y / z / self._extent)
        if not (0 <= u <= 1 and 0 <= v <= 1):
            return None
        return ProjectedPoint(u, v, z)


class DepthBuffer:
    """Retain the smallest depth per cell while stamping one opaque layer."""

    def __init__(self, cols: int, rows: int) -> None:
        """Allocate a depth plane for the requested render grid."""
        if min(cols, rows) < 1:
            raise ValueError("Depth buffer dimensions must be positive")
        self.cols, self.rows = cols, rows
        self._depth = np.full(cols * rows, math.inf, dtype=np.float64)

    def clear(self) -> None:
        """Reset all cells to infinite depth for the next frame."""
        self._depth.fill(math.inf)

    def put(self, frame: Frame, x: int, y: int, depth: float, ink: Ink) -> bool:
        """Paint a cell if it is in bounds and nearer than the previous sample."""
        if (frame.cols, frame.rows) != (self.cols, self.rows):
            raise ValueError("Depth buffer and frame grids differ")
        if not math.isfinite(depth) or not (0 <= x < self.cols and 0 <= y < self.rows):
            return False
        index = y * self.cols + x
        if depth >= self._depth[index]:
            return False
        frame.put(x, y, ink)
        self._depth[index] = depth
        return True
