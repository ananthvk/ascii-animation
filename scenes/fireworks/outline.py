"""Wireframe bursts built from the same launches as the spark show."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import cos, pi, sin, tau

import numpy as np

from ascii_animation import Color, Frame, Ink, Layout, Point
from ascii_animation.graphics import polyline

from .bursts import BOLD, HORIZONTAL_SCALE, HOT, Shell, SparkCanvas, flare_from
from .harbor import SHORE

CONTOUR_SAMPLES = 72
CRACKLE_LIFE = 0.56
TWILIGHT = Color.from_hex("#adc5e4")


@dataclass(frozen=True)
class Contours:
    """Project and draw colored paths from design space into the scene grid."""

    frame: Frame
    layout: Layout

    def stroke(
        self,
        points: Iterable[Point],
        color: Color,
        strength: float,
        *,
        closed: bool = False,
    ) -> None:
        """Rasterize a thin path with direction-aware ASCII glyphs."""
        path = [self.layout.point(x, y) for x, y in points]
        if closed:
            path.append(path[0])
        polyline(self.frame, path, Ink("-", color, fg_alpha=strength), directional=True)

    def draw(self, shell: Shell, age: float) -> None:
        """Follow a shell from its launch into its widening outline."""
        t = age - shell.flight
        if t < 0:
            SparkCanvas(self.frame, self.layout).draw_shell(shell, age)
            return
        remaining = shell.duration - age
        opacity = min(1, (t + 0.06) * 12, remaining / 0.44)
        main, accent = shell.palette
        x, y = shell.target
        radius = shell.scale * t / (1 + 0.48 * t) * 26

        match shell.shape:
            case "bloom":
                angles = (i * tau / CONTOUR_SAMPLES for i in range(CONTOUR_SAMPLES))
                self.stroke(
                    (
                        (
                            x
                            + HORIZONTAL_SCALE
                            * radius
                            * cos(a)
                            * (1 + 0.13 * cos(9 * a)),
                            y + 3.4 * t * t + radius * sin(a) * (1 + 0.13 * cos(9 * a)),
                        )
                        for a in angles
                    ),
                    main.mix(HOT, 0.18),
                    opacity,
                    closed=True,
                )
            case "ring":
                center = x, y + 1.9 * t * t
                self.stroke(
                    ellipse(center, radius, 0.54, shell.tilt),
                    main,
                    opacity,
                    closed=True,
                )
                self.stroke(
                    ellipse(center, 0.72 * radius, 0.54, shell.tilt),
                    accent,
                    0.80 * opacity,
                    closed=True,
                )
            case "willow" | "palm":
                self.draw_canopy(shell, t, radius, opacity)
            case "crackle":
                self.draw_crackle(shell, t, radius, opacity)

    def draw_canopy(
        self, shell: Shell, age: float, radius: float, opacity: float
    ) -> None:
        """Draw drooping arches or a scalloped fan above the falling shell."""
        x, y = shell.target
        main, accent = shell.palette
        willow = shell.shape == "willow"
        gravity = 6.25 if willow else 8.75
        y += gravity * age * age
        width = radius * (1.03 if willow else 1.48)
        height = radius * (0.86 if willow else 1.23)
        angles = (pi * i / CONTOUR_SAMPLES for i in range(CONTOUR_SAMPLES + 1))
        self.stroke(
            (
                (
                    x + width * cos(a),
                    y
                    - height * sin(a)
                    + height * (0.16 if willow else 0.27) * sin(7 * a) ** 2,
                )
                for a in angles
            ),
            main.mix(HOT, 0.22),
            opacity,
        )
        if willow:
            for offset in (-0.92, -0.64, -0.32, 0.32, 0.64, 0.92):
                self.stroke(
                    (
                        (
                            x + width * offset * (0.96 + 0.19 * t),
                            y + height * (-0.66 * (1 - abs(offset)) + 0.62 * t * t),
                        )
                        for t in (0.0, 0.22, 0.44, 0.66, 0.88, 1.0)
                    ),
                    accent,
                    opacity * 0.67,
                )
        else:
            self.stroke(
                ((x - width, y), (x, y + 0.4 * height), (x + width, y)),
                accent,
                opacity * 0.7,
            )

    def draw_crackle(
        self, shell: Shell, age: float, radius: float, opacity: float
    ) -> None:
        """Outline the parent flash and then the independent satellite bursts."""
        x, y = shell.target
        main, accent = shell.palette
        if age < 0.57:
            self.stroke(
                star((x, y + 3.4 * age * age), radius, 9),
                main,
                opacity * min(1, (0.57 - age) / 0.22),
                closed=True,
            )
        for (ox, oy), start in shell.splits:
            local = age - start
            if 0 < local < CRACKLE_LIFE:
                size = 9 * local / (1 + local)
                center = x + ox, y + oy + 3.5 * local * local
                self.stroke(
                    star(center, size, 4),
                    accent.mix(TWILIGHT, 0.32),
                    min(opacity, (CRACKLE_LIFE - local) / 0.24),
                    closed=True,
                )


def ellipse(
    center: Point, radius: float, flatten: float, tilt: float
) -> Iterable[Point]:
    """Trace a ring projected onto a tilted ellipse."""
    x, y = center
    for i in range(CONTOUR_SAMPLES):
        a = i * tau / CONTOUR_SAMPLES
        dx, dy = radius * cos(a), flatten * radius * sin(a)
        yield (
            x + HORIZONTAL_SCALE * (dx * cos(tilt) - dy * sin(tilt)),
            y + dx * sin(tilt) + dy * cos(tilt),
        )


def star(center: Point, radius: float, points: int) -> Iterable[Point]:
    """Trace the edges of a pointed crackle flash."""
    x, y = center
    for i in range(2 * points):
        angle = i * pi / points - pi / 2
        r = radius if i % 2 == 0 else radius * 0.54
        yield x + HORIZONTAL_SCALE * r * cos(angle), y + r * sin(angle)


def draw_outlines(
    frame: Frame,
    layout: Layout,
    active: tuple[tuple[Shell, float], ...],
) -> None:
    """Render all active shell contours above the harbor."""
    contours = Contours(frame, layout)
    for shell, age in active:
        contours.draw(shell, age)
    shore = layout.cell(0, SHORE)[1] * frame.cols
    frame.glyph[shore:] = " "
    frame.fa[shore:] = 0
    for shell, age in active:
        if age >= shell.flight:
            reflect(contours, shell, age)
    frame.glyph_sizes.update(
        (int(cell), BOLD) for cell in np.flatnonzero(frame.fa > 0.24)
    )


def reflect(contours: Contours, shell: Shell, age: float) -> None:
    """Repeat the burst color across broken waterline strokes."""
    x, _, color, strength = flare_from(shell, age)
    t = age - shell.flight
    color = color.mix(TWILIGHT, 0.24)
    for i, offset in enumerate((4, 8, 13)):
        y = SHORE + offset
        center = x + (2 + i * 2) * sin(7 * t + i * 1.4)
        width = (2.5 + i * 1.9) * (0.6 + min(t, 1))
        contours.stroke(
            ((center - width, y), (center - 1, y)),
            color,
            min(0.63, strength * 1.05),
        )
        contours.stroke(
            ((center + 1, y), (center + width, y)),
            color,
            min(0.49, strength * 0.85),
        )
