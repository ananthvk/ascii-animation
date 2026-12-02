"""Snow settles around a lamplit cabin inside a glass globe."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import cos, sin, tau
from typing import override

import numpy as np

from ascii_animation import (
    Context,
    DisplayMode,
    Ink,
    Layer,
    Message,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.frame import Frame
from ascii_animation.graphics import curve, ellipse, line, polygon, rectangle
from ascii_animation.layout import Layout, Point

LOOP_SECONDS = 8
GLOBE_CENTER = (40.0, 12.2)
GLOBE_RADII = (17.1, 11.0)
SNOW_COUNT = 70
SNOW_SWAY = 1.2
PINES = ((30, 17.6, 6.1), (34, 18.1, 3.8), (49, 18.2, 4.4), (53, 17.3, 6.4))
SNOW_COLOR = (183, 224, 248)
GLASS_COLOR = (123, 199, 221)
WARM_LIGHT = (255, 198, 105)


@dataclass(frozen=True)
class Flake:
    """A stream of snow with a seeded starting position and sway."""

    x: float
    offset: float
    sway: float
    glyph: str


@dataclass(frozen=True)
class Model:
    """Keep the snow pattern fixed while the simulation clock advances."""

    flakes: tuple[Flake, ...]
    seconds: float = 0.0


def globe_point(angle: float, radius: float) -> Point:
    """Return a point on a normalized elliptical arc in design space."""
    x, y = GLOBE_CENTER
    rx, ry = GLOBE_RADII
    return x + radius * rx * cos(angle), y + radius * ry * sin(angle)


def paint_glass(frame: Frame, layout: Layout, mode: DisplayMode) -> None:
    """Shade the glass and its snowpack."""
    x, y = layout.mesh()
    cx, cy = GLOBE_CENTER
    rx, ry = GLOBE_RADII
    radius = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
    inside = radius <= 1
    bank_y = 18.4 + 0.8 * np.sin((x - cx) / 4.7) - 0.003 * (x - cx) ** 2
    bank = inside & (y >= bank_y)
    if mode is DisplayMode.CELLS:
        frame.fill_background((12, 13, 27))
        haze = np.exp(-(((x - 39) / 11) ** 2) - ((y - 16) / 8) ** 2)
        rim = radius**4
        rgb = np.stack(
            (
                13 + 25 * haze + 17 * rim,
                25 + 40 * haze + 29 * rim,
                47 + 44 * haze + 38 * rim,
            ),
            axis=-1,
        )
        frame.bg[inside.ravel()] = rgb[inside]
        frame.bg[bank.ravel()] = (72, 107, 137)
        drift = bank & (y >= bank_y + 1.3 + 0.5 * np.cos(x / 3.8))
        frame.bg[drift.ravel()] = (46, 76, 108)
    if mode is not DisplayMode.OUTLINE:
        flecks = (np.sin(x * 6.3 + y * 17) * np.cos(x * 19 - y * 2)) > 0.58
        snow_texture = (bank & flecks).ravel()
        frame.glyph[snow_texture] = "."
        frame.fg[snow_texture] = SNOW_COLOR
        frame.fa[snow_texture] = 0.68
    bank_edge = inside & (abs(y - bank_y) < layout.design_rows / layout.rows / 2)
    frame.glyph[bank_edge.ravel()] = "_"
    frame.fg[bank_edge.ravel()] = SNOW_COLOR
    frame.fa[bank_edge.ravel()] = 0.82


def draw_reflections(frame: Frame, layout: Layout) -> None:
    """Trace the inner reflections and outer edge without covering the glass."""
    ellipse(
        frame,
        layout.point(*GLOBE_CENTER),
        layout.point(*GLOBE_RADII),
        Ink(":", fg=(112, 179, 210)),
    )

    def inner_arc(angle: float) -> Point:
        """Map points of the reflected arc to the current grid."""
        return layout.point(*globe_point(angle, 0.92))

    for start, end in ((3.33, 4.32), (5.93, 6.34)):
        curve(
            frame,
            inner_arc,
            Ink(".", fg=GLASS_COLOR),
            start=start,
            end=end,
            directional=True,
        )


def draw_landscape(frame: Frame, layout: Layout, mode: DisplayMode) -> None:
    """Draw layered evergreens, cabin siding, and a golden window."""
    filled = mode is not DisplayMode.OUTLINE
    cells = mode is DisplayMode.CELLS
    for x, y, height in PINES:
        for tier in (2, 1, 0):
            top = y - height + height * tier * 0.21
            foot = top + height * 0.58
            half_width = height * (0.25 + 0.07 * tier)
            polygon(
                frame,
                [
                    layout.point(x, top),
                    layout.point(x + half_width, foot),
                    layout.point(x - half_width, foot),
                ],
                Ink("*", fg=(114, 210, 196), bg=(25, 66, 76), bg_alpha=float(cells)),
                fill=filled,
                directional=not filled,
            )

    wall = Ink("=", fg=(202, 152, 133), bg=(100, 63, 72), bg_alpha=float(cells))
    roof = Ink("^", fg=SNOW_COLOR, bg=(107, 155, 175), bg_alpha=float(cells))
    rectangle(
        frame, layout.point(43.6, 12.3), layout.point(44.7, 14.9), wall, fill=filled
    )
    rectangle(
        frame, layout.point(37.3, 15.6), layout.point(45.4, 18.9), wall, fill=filled
    )
    polygon(
        frame,
        [layout.point(36, 15.8), layout.point(41, 12.7), layout.point(46.7, 15.8)],
        roof,
        fill=filled,
        directional=not filled,
    )
    rectangle(
        frame,
        layout.point(38.4, 16.6),
        layout.point(40.1, 17.7),
        Ink("+", fg=WARM_LIGHT, bg=(146, 89, 34), bg_alpha=float(cells)),
        fill=filled,
    )
    rectangle(
        frame,
        layout.point(42.1, 16.8),
        layout.point(43.6, 18.9),
        Ink("|", fg=(238, 174, 132), bg=(67, 46, 57), bg_alpha=float(cells)),
        fill=filled,
    )


def draw_stand(frame: Frame, layout: Layout, mode: DisplayMode) -> None:
    """Seat the globe on a stepped walnut base with brass trim."""
    cells = mode is DisplayMode.CELLS
    base = [(28, 22.1), (52, 22.1), (54.5, 26.2), (25.5, 26.2)]
    wood = Ink(":", fg=(190, 143, 134), bg=(60, 35, 50), bg_alpha=float(cells))
    brass = Ink("=", fg=(226, 168, 111), bg=(89, 49, 49), bg_alpha=float(cells))
    polygon(
        frame,
        [layout.point(*p) for p in base],
        wood,
        fill=mode is not DisplayMode.OUTLINE,
    )
    for x, y in ((27.7, 22.5), (26.7, 24.1), (25.5, 26.2)):
        line(frame, layout.point(x, y), layout.point(80 - x, y), brass)


def draw_flakes(frame: Frame, layout: Layout, model: Model) -> None:
    """Wrap flakes through the globe and fade them gently at the glass."""
    cx, cy = GLOBE_CENTER
    rx, ry = GLOBE_RADII
    phase = model.seconds / LOOP_SECONDS
    for flake in model.flakes:
        along = (phase + flake.offset) % 1
        x = flake.x + SNOW_SWAY * sin(tau * phase + flake.sway)
        y = cy + ry * (2 * along - 1)
        radius = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
        alpha = min(1.0, 4 * (0.89 - radius))
        if alpha > 0 and y < 18.2:
            alpha *= min(1.0, (18.2 - y) / 1.6)
            frame.put(*layout.cell(x, y), Ink(flake.glyph, SNOW_COLOR, fg_alpha=alpha))


class Snowglobe(Scene[Model]):
    """Watch an eight-second snowfall loop in a desktop snow globe."""

    supports_outline = True

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Give the glass a round silhouette and keep small glyphs legible."""
        return {
            "cols": 120,
            "rows": 45,
            "width": 960,
            "height": 540,
            "duration": LOOP_SECONDS,
            "loop_ease": "cut",
            "glyph_min_px": 0,
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Seed a reproducible distribution of snowflakes."""
        rng = ctx.random.stream("snow")
        cx, _ = GLOBE_CENTER
        return Model(
            tuple(
                Flake(
                    cx + rng.uniform(-16, 16),
                    rng.random(),
                    rng.uniform(0, tau),
                    rng.choice(("·", ".", ".", "+")),
                )
                for _ in range(SNOW_COUNT)
            )
        )

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance the snowfall on fixed simulation ticks."""
        return Transition(
            replace(model, seconds=msg.seconds) if isinstance(msg, Tick) else model
        )

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Layer the landscape and drifting foreground snow inside the globe."""
        layout = ctx.layout()
        mode = ctx.display_mode or DisplayMode.CELLS
        globe = ctx.frame()
        paint_glass(globe, layout, mode)
        scenery = ctx.frame()
        draw_reflections(scenery, layout)
        draw_landscape(scenery, layout, mode)
        draw_stand(scenery, layout, mode)
        snow = ctx.frame()
        draw_flakes(snow, layout, model)
        return Layer(globe), Layer(scenery), Layer(snow)


def create_scene() -> Snowglobe:
    """Expose the snow globe to scene discovery."""
    return Snowglobe()
