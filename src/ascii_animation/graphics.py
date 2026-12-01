"""Rasterize 2D geometry in cell coordinates with the origin at top left."""

import math
from collections.abc import Callable, Sequence
from dataclasses import replace

from .frame import Frame, Ink
from .layout import Point as Point


def _stroke(dx: float, dy: float) -> str:
    """Choose an ASCII stroke from a screen-space direction."""
    if abs(dx) >= 2 * abs(dy):
        return "-"
    if abs(dy) >= 2 * abs(dx):
        return "|"
    return "\\" if dx * dy > 0 else "/"


def line(
    frame: Frame, start: Point, end: Point, ink: Ink, *, directional: bool = False
) -> None:
    """Draw a connected segment, interpolating along its dominant axis."""
    x, y = map(round, start)
    end_x, end_y = map(round, end)
    dx, dy = end_x - x, end_y - y
    steps = max(abs(dx), abs(dy))
    slope_x, slope_y = end[0] - start[0], end[1] - start[1]
    glyph = _stroke(slope_x, slope_y) if directional and steps else ink.glyph
    if abs(dx) >= abs(dy):
        origin, direction, extent = x, dx, frame.cols
    else:
        origin, direction, extent = y, dy, frame.rows
    if direction >= 0:
        first, last = -origin, extent - 1 - origin
    else:
        first, last = origin - extent + 1, origin
    for step in range(max(0, first), min(steps, last) + 1):
        t = step / steps if steps else 0.0
        frame.put(round(x + t * dx), round(y + t * dy), ink, glyph)


def polyline(
    frame: Frame, points: Sequence[Point], ink: Ink, *, directional: bool = False
) -> None:
    """Rasterize a connected sequence of cell-space points."""
    for start, end in zip(points, points[1:], strict=False):
        if tuple(map(round, start)) != tuple(map(round, end)):
            line(frame, start, end, ink, directional=directional)
    if points and all(
        tuple(map(round, p)) == tuple(map(round, points[0])) for p in points
    ):
        x, y = points[0]
        frame.put(round(x), round(y), ink)


def curve(
    frame: Frame,
    path: Callable[[float], Point],
    ink: Ink,
    *,
    samples: int = 64,
    start: float = 0,
    end: float = 1,
    directional: bool = False,
) -> None:
    """Sample a parametric path over the requested interval and draw it."""
    if samples < 2:
        raise ValueError("A curve needs at least two samples")
    points = [path(start + (end - start) * i / (samples - 1)) for i in range(samples)]
    polyline(frame, points, ink, directional=directional)


def bezier(
    frame: Frame,
    points: Sequence[Point],
    ink: Ink,
    *,
    samples: int = 64,
    end: float = 1,
    directional: bool = False,
) -> None:
    """Draw a quadratic or cubic Bezier via de Casteljau interpolation."""
    if len(points) not in (3, 4):
        raise ValueError("A Bezier needs three or four control points")

    def evaluate(t: float) -> Point:
        """Evaluate the control polygon by successive interpolation."""
        working = list(points)
        while len(working) > 1:
            working = [
                (x + (nx - x) * t, y + (ny - y) * t)
                for (x, y), (nx, ny) in zip(working, working[1:], strict=False)
            ]
        return working[0]

    curve(frame, evaluate, ink, samples=samples, end=end, directional=directional)


def polygon(
    frame: Frame,
    points: Sequence[Point],
    ink: Ink,
    *,
    fill: bool = False,
    directional: bool = False,
) -> None:
    """Rasterize a closed polygon, with optional scanline fill."""
    if len(points) < 3:
        raise ValueError("A polygon needs at least three points")
    closed = [*points, points[0]]
    if fill:
        edges = list(zip(closed, closed[1:], strict=False))
        min_y = max(0, math.ceil(min(y for _, y in points)))
        max_y = min(frame.rows, math.ceil(max(y for _, y in points)))
        for y in range(min_y, max_y):
            crossings = sorted(
                x + (y - a) * (nx - x) / (b - a)
                for (x, a), (nx, b) in edges
                if min(a, b) <= y < max(a, b)
            )
            for left, right in zip(crossings[::2], crossings[1::2], strict=False):
                for x in range(
                    max(0, math.ceil(left)), min(frame.cols, math.ceil(right))
                ):
                    frame.put(x, y, ink)
    polyline(frame, closed, ink, directional=directional)


def rectangle(
    frame: Frame, start: Point, end: Point, ink: Ink, *, fill: bool = False
) -> None:
    """Draw an axis-aligned outline or fill between opposing corners."""
    x, y = start
    nx, ny = end
    polygon(frame, [start, (nx, y), end, (x, ny)], ink, fill=fill)


def ellipse(
    frame: Frame, center: Point, radii: Point, ink: Ink, *, fill: bool = False
) -> None:
    """Draw a sampled ellipse using independent horizontal and vertical radii."""
    x, y = center
    rx, ry = radii
    if min(rx, ry) < 0:
        raise ValueError("Ellipse radii must be nonnegative")
    samples = max(8, math.ceil(math.tau * max(rx, ry)))
    angles = (math.tau * i / samples for i in range(samples))
    points = [(x + rx * math.cos(a), y + ry * math.sin(a)) for a in angles]
    polygon(frame, points, ink, fill=fill)


def circle(
    frame: Frame, center: Point, radius: float, ink: Ink, *, fill: bool = False
) -> None:
    """Draw an ellipse with equal cell-space radii."""
    ellipse(frame, center, (radius, radius), ink, fill=fill)


def label(frame: Frame, x: int, y: int, text: str, ink: Ink) -> None:
    """Place one unscaled glyph per cell and leave spaces untouched."""
    for offset, glyph in enumerate(text):
        if glyph != " ":
            frame.put(x + offset, y, ink, glyph)


def smooth_graph(
    frame: Frame,
    y_at: Callable[[float], float],
    start: float,
    end: float,
    ink: Ink,
    *,
    samples: int = 4,
) -> None:
    """Plot y(x) using fractional coverage and one unchanged glyph per cell."""
    if samples < 1:
        raise ValueError("Smooth graph needs at least one sample per cell")
    if end < start:
        raise ValueError("Graph end precedes its start")
    first = max(0, math.floor(start + 0.5))
    last = min(frame.cols - 1, math.floor(end + 0.5))
    for x in range(first, last + 1):
        left, right = max(start, x - 0.5), min(end, x + 0.5)
        width = right - left
        if width <= 0:
            continue
        weights: dict[int, float] = {}
        for sample in range(samples):
            y = y_at(left + (sample + 0.5) * width / samples)
            row = math.floor(y)
            fraction = y - row
            weights[row] = weights.get(row, 0) + 1 - fraction
            weights[row + 1] = weights.get(row + 1, 0) + fraction
        for row, weight in weights.items():
            if weight > 0 and 0 <= row < frame.rows:
                frame.put(
                    x,
                    row,
                    replace(ink, fg_alpha=ink.fg_alpha * weight * width / samples),
                )
