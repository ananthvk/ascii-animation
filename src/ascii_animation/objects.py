"""Affine transforms and hierarchical stamping for reusable ASCII objects."""

import math
from dataclasses import dataclass

import numpy as np

from .frame import Blend, Frame
from .layout import Layout, Point
from .textures import Texture
from .timeline import lerp


@dataclass(frozen=True)
class Transform2D:
    """Position, scale, and rotation around a pivot in object-local coordinates."""

    position: Point = (0, 0)
    scale: Point = (1, 1)
    rotation: float = 0
    pivot: Point = (0, 0)

    def __post_init__(self) -> None:
        """Reject nonfinite transform components before drawing."""
        if not all(
            map(
                math.isfinite, (*self.position, *self.scale, self.rotation, *self.pivot)
            )
        ):
            raise ValueError("Transform components must be finite")

    def apply(self, point: Point) -> Point:
        """Map a point to its parent coordinates."""
        return self._matrix().apply(point)

    def mix(self, other: Transform2D, fraction: float) -> Transform2D:
        """Interpolate components while preserving turns beyond 360 degrees."""
        return Transform2D(
            _mix_point(self.position, other.position, fraction),
            _mix_point(self.scale, other.scale, fraction),
            lerp(self.rotation, other.rotation, fraction),
            _mix_point(self.pivot, other.pivot, fraction),
        )

    def _matrix(self) -> _Affine:
        """Apply scale then clockwise rotation, fixing the translated pivot."""
        angle = math.radians(self.rotation)
        cos, sin = math.cos(angle), math.sin(angle)
        sx, sy = self.scale
        px, py = self.pivot
        x, y = self.position
        a, b, c, d = cos * sx, -sin * sy, sin * sx, cos * sy
        return _Affine(a, b, c, d, x + px - a * px - b * py, y + py - c * px - d * py)


def _mix_point(start: Point, end: Point, fraction: float) -> Point:
    """Interpolate two coordinates independently."""
    return lerp(start[0], end[0], fraction), lerp(start[1], end[1], fraction)


@dataclass(frozen=True)
class _Affine:
    """Two rows of an affine map and its translation."""

    a: float = 1
    b: float = 0
    c: float = 0
    d: float = 1
    x: float = 0
    y: float = 0

    def apply(self, point: Point) -> Point:
        """Map one point through this matrix."""
        x, y = point
        return self.a * x + self.b * y + self.x, self.c * x + self.d * y + self.y

    def compose(self, child: _Affine) -> _Affine:
        """Compose a child-to-parent transform beneath this parent matrix."""
        x, y = self.apply((child.x, child.y))
        return _Affine(
            self.a * child.a + self.b * child.c,
            self.a * child.b + self.b * child.d,
            self.c * child.a + self.d * child.c,
            self.c * child.b + self.d * child.d,
            x,
            y,
        )

    def inverse(self) -> _Affine | None:
        """Return the reverse mapping, or None for a collapsed transform."""
        determinant = self.a * self.d - self.b * self.c
        if determinant == 0:
            return None
        a, b = self.d / determinant, -self.b / determinant
        c, d = -self.c / determinant, self.a / determinant
        return _Affine(a, b, c, d, -a * self.x - b * self.y, -c * self.x - d * self.y)


@dataclass(frozen=True)
class Object2D:
    """An optional texture and ordered children inheriting a local transform."""

    texture: Texture | None = None
    transform: Transform2D = Transform2D()
    children: tuple[Object2D, ...] = ()
    opacity: float = 1
    blend: Blend = "over"

    def __post_init__(self) -> None:
        """Validate opacity and the texture's compositing mode."""
        if not 0 <= self.opacity <= 1 or self.blend not in ("over", "add"):
            raise ValueError("Object needs opacity in [0, 1] and a valid blend mode")


def draw_object(frame: Frame, node: Object2D, *, layout: Layout | None = None) -> None:
    """Draw an object tree in cell units or through a scene's design layout."""
    matrix = _Affine()
    if layout is not None:
        if (layout.cols, layout.rows) != (frame.cols, frame.rows):
            raise ValueError("Object layout and target frame grids differ")
        x, y = layout.point(1, 1)
        matrix = _Affine(a=x, d=y)
    _draw(frame, node, matrix, 1)


def _draw(frame: Frame, node: Object2D, parent: _Affine, opacity: float) -> None:
    """Compose each node once and draw children over their parent's texture."""
    opacity *= node.opacity
    if opacity == 0:
        return
    matrix = parent.compose(node.transform._matrix())
    if node.texture is not None:
        _stamp(frame, node.texture, matrix, opacity, node.blend)
    for child in node.children:
        _draw(frame, child, matrix, opacity)


def _stamp(
    frame: Frame,
    texture: Texture,
    matrix: _Affine,
    opacity: float,
    blend: Blend,
) -> None:
    """Inverse-sample destination cell centers to avoid holes under rotation."""
    inverse = matrix.inverse()
    if inverse is None:
        return
    corners = (
        (0, 0),
        (texture.cols, 0),
        (0, texture.rows),
        (texture.cols, texture.rows),
    )
    xs, ys = zip(*(matrix.apply(point) for point in corners), strict=True)
    left, right = max(0, math.floor(min(xs))), min(frame.cols, math.ceil(max(xs)))
    top, bottom = max(0, math.floor(min(ys))), min(frame.rows, math.ceil(max(ys)))
    if left >= right or top >= bottom:
        return
    row, col = np.ogrid[top:bottom, left:right]
    x, y = col + 0.5, row + 0.5
    sx = inverse.a * x + inverse.b * y + inverse.x
    sy = inverse.c * x + inverse.d * y + inverse.y
    valid = (0 <= sx) & (sx < texture.cols) & (0 <= sy) & (sy < texture.rows)
    src = sy[valid].astype(np.intp) * texture.cols + sx[valid].astype(np.intp)
    dst = (row * frame.cols + col)[valid]
    texture._stamp_samples(frame, dst, src, opacity, blend)
