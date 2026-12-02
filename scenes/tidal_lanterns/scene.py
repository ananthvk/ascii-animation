"""Set paper lanterns adrift on a quiet, moonlit tide."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import cos, sin, tau
from typing import override

import numpy as np

from ascii_animation import (
    Context,
    DisplayMode,
    Frame,
    Gradient,
    Ink,
    Layer,
    Layout,
    Message,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.colors import Color
from ascii_animation.graphics import ellipse, line, polygon, polyline, smooth_graph
from ascii_animation.layout import Point

DESIGN_COLS = 96
DESIGN_ROWS = 36
SECONDS = 8
HORIZON = 16
MOON = (64.0, 7.5)
MOON_RADII = (6.1, 4.0)
STAR_COUNT = 44
MOONLIGHT = Color.from_hex("#def3ef")
STARLIGHT = Color.from_hex("#9ed9ed")
ROSE = Color.from_hex("#ffb478")
AMBER = Color.from_hex("#ffeaa1")
FLAME = Color.from_hex("#fff5bf")
SHORE = Color.from_hex("#4580aa")
CLOUD = Color.from_hex("#9a8bc8")
MOON_SURFACE = Color.from_hex("#a7bcc6")
CRATER = Color.from_hex("#6b8fa6")
RIPPLE_LIGHT = Color.from_hex("#dab283")
RIPPLE_SHADOW = Color.from_hex("#57394a")
ISLAND_SHADOW = Color.from_hex("#152239")
SKY = Gradient.from_colors(
    Color.from_hex("#100e27"), Color.from_hex("#242346"), Color.from_hex("#4d4d70")
)
SEA = Gradient.from_colors(
    Color.from_hex("#0c192c"), Color.from_hex("#254462"), Color.from_hex("#709bab")
)
CLOUD_BANKS = ((9, 38, 4.1, 0.0), (21, 49, 8.0, 2.3), (73, 96, 9.2, 3.4))
LEFT_HEADLAND: tuple[Point, ...] = (
    (0, 11.1),
    (4, 10.8),
    (8, 11.9),
    (12, 12),
    (16, 13.4),
    (22, 13.6),
    (27, 15.1),
    (34, 15.9),
)
RIGHT_HEADLAND: tuple[Point, ...] = (
    (74, 15.9),
    (80, 15.2),
    (86, 13.6),
    (91, 14),
    (96, 12.9),
)


@dataclass(frozen=True)
class Lantern:
    """Describe a drifting lantern's mooring point and relative scale."""

    x: float
    y: float
    size: float
    phase: float
    color: Color

    def center(self, phase: float) -> Point:
        """Rock and drift in a closed path scaled by distance from shore."""
        sway = phase + self.phase
        return (
            self.x + self.size * (1.9 * sin(sway) + 0.25 * sin(2 * sway)),
            self.y + self.size * 0.53 * cos(sway),
        )


LANTERNS = (
    Lantern(43, 18.4, 0.22, 0.0, AMBER),
    Lantern(73, 20.3, 0.31, 1.1, ROSE),
    Lantern(15, 21.5, 0.42, 0.5, ROSE),
    Lantern(52, 22.8, 0.48, 2.4, AMBER),
    Lantern(87, 25.0, 0.66, 4.1, AMBER),
    Lantern(37, 27.0, 0.72, 1.8, ROSE),
    Lantern(75, 28.5, 1.32, 3.0, ROSE),
    Lantern(26, 29.9, 1.74, 4.6, AMBER),
)


@dataclass(frozen=True)
class Star:
    """Keep the sky's seeded positions and slow twinkle phases."""

    x: float
    y: float
    phase: float


@dataclass(frozen=True)
class Model:
    """Store deterministic sky detail and the current animation angle."""

    stars: tuple[Star, ...]
    phase: float = 0.0


def paint_atmosphere(
    frame: Frame,
    ctx: Context,
    layout: Layout,
    phase: float,
) -> None:
    """Shade sky and tide, tracing moving bands of reflected light in glyphs."""
    x, y = layout.mesh()
    depth = np.maximum(y - HORIZON, 0)
    ripples = 0.5 + 0.5 * np.cos(2.7 * depth - phase + np.sin(x * 0.20 + phase))
    swells = 0.5 + 0.5 * np.sin(0.28 * x + 1.4 * depth + phase)
    water = y >= HORIZON
    mirror_x = MOON[0] + 2.5 * np.sin(0.55 * depth - phase)
    moon_path = np.exp(-(((x - mirror_x) / (2.8 + depth * 0.43)) ** 2))
    moon_glints = moon_path * ripples**3 * (0.28 + 0.72 * swells)
    lantern_glints = np.zeros_like(moon_glints)
    for lantern in LANTERNS:
        cx, cy = lantern.center(phase)
        below = y - cy
        reflected = np.exp(
            -(((x - cx) / (2.7 * lantern.size + 0.3)) ** 2)
            - (((below - lantern.size) / (2.5 * lantern.size + 0.7)) ** 2)
        )
        lantern_glints = np.maximum(
            lantern_glints, reflected * (below > lantern.size) * ripples * 0.9
        )
    light = np.maximum(moon_glints, lantern_glints)
    warm = lantern_glints > np.maximum(moon_glints, 0.10)

    if ctx.display_mode is DisplayMode.OUTLINE:
        ctx.paint(
            frame, np.where(water, np.maximum(light - 0.30, 0), 0), Ink(fg=STARLIGHT)
        )
        frame.fg[warm.ravel()] = RIPPLE_LIGHT.rgb
        return

    crests = np.maximum((ripples * swells - 0.63) * 0.55, 0)
    ctx.paint(
        frame,
        np.where(water, np.minimum(light + crests, 1), 0),
        Ink(fg=STARLIGHT if ctx.display_mode is DisplayMode.GLYPHS else SHORE),
    )
    frame.fg[warm.ravel()] = RIPPLE_LIGHT.rgb
    if ctx.display_mode is DisplayMode.GLYPHS:
        return

    halo = np.exp(-(((x - MOON[0]) / 16) ** 2) - (((y - MOON[1]) / 9) ** 2))
    sky_rgb, _ = SKY.planes(np.clip(0.52 * y / HORIZON + 0.4 * halo, 0, 1))
    water_rgb, _ = SEA.planes(
        np.clip(0.18 + 0.25 * np.exp(-depth / 7) + 0.53 * moon_glints + crests, 0, 1)
    )
    heat = lantern_glints[..., None]
    water_rgb = np.rint(water_rgb * (1 - heat) + np.asarray(RIPPLE_SHADOW.rgb) * heat)
    frame.bg[:] = np.where(water[..., None], water_rgb, sky_rgb).reshape(-1, 3)
    frame.ba.fill(1)


def draw_clouds(frame: Frame, layout: Layout, phase: float, samples: int) -> None:
    """Trace faint cloud bands with a little horizontal drift."""
    for bank in CLOUD_BANKS:
        draw_cloud(frame, layout, bank, phase, samples)


def draw_cloud(
    frame: Frame,
    layout: Layout,
    bank: tuple[int, int, float, float],
    phase: float,
    samples: int,
) -> None:
    """Draw a single cloud arc with controlled subcell coverage."""
    left, right, height, offset = bank
    drift = 2.1 * sin(phase + offset)
    start, _ = layout.point(left + drift, 0)
    end, _ = layout.point(right + drift, 0)

    def height_at(col: float) -> float:
        """Give the cloud a few gentle peaks along the wind direction."""
        progress = (col - start) / (end - start)
        y = height - sin(progress * tau / 2) * (
            0.4 + 0.42 * cos(progress * 11 + offset)
        )
        return layout.point(0, y)[1]

    if samples:
        smooth_graph(
            frame,
            height_at,
            start,
            end,
            Ink("-", CLOUD, fg_alpha=0.34),
            samples=samples,
        )
    else:
        points = tuple(
            (col, height_at(col)) for col in range(round(start), round(end) + 1)
        )
        polyline(frame, points, Ink("-", CLOUD, fg_alpha=0.34))


def draw_sky(
    frame: Frame, layout: Layout, model: Model, mode: DisplayMode, samples: int
) -> None:
    """Draw stars, a patterned moon, and quiet silhouettes on the horizon."""
    cells = mode is DisplayMode.CELLS
    outline = mode is DisplayMode.OUTLINE
    draw_clouds(frame, layout, model.phase, samples)
    for star in model.stars:
        moon_x = (star.x - MOON[0]) / MOON_RADII[0]
        moon_y = (star.y - MOON[1]) / MOON_RADII[1]
        if moon_x**2 + moon_y**2 <= 1:
            continue
        bright = (1 + cos(model.phase + star.phase)) / 2
        frame.put(
            *layout.cell(star.x, star.y),
            Ink("+" if bright > 0.82 else ".", STARLIGHT, fg_alpha=0.65 + 0.3 * bright),
        )

    moon = layout.point(*MOON)
    radii = layout.point(*MOON_RADII)
    ellipse(
        frame,
        moon,
        radii,
        Ink("o", MOONLIGHT, MOON_SURFACE if cells else (0, 0, 0)),
        fill=not outline,
    )
    if not outline:
        for dx, dy, rx, ry in ((-1.7, 0.8, 2, 1.15), (2.3, -1.3, 1.3, 0.6)):
            ellipse(
                frame,
                layout.point(MOON[0] + dx, MOON[1] + dy),
                layout.point(rx, ry),
                Ink(":", STARLIGHT, CRATER if cells else (0, 0, 0)),
                fill=True,
            )

    for coast in (LEFT_HEADLAND, RIGHT_HEADLAND):
        points = tuple(layout.point(*point) for point in coast)
        base = layout.point(0, HORIZON)[1]
        if cells:
            land = (*points, (points[-1][0], base), (points[0][0], base))
            polygon(
                frame,
                land,
                Ink(".", SHORE, ISLAND_SHADOW, fg_alpha=0.25),
                fill=True,
            )
        polyline(frame, points, Ink("-", SHORE), directional=True)


def draw_lantern(
    frame: Frame, layout: Layout, lantern: Lantern, phase: float, mode: DisplayMode
) -> None:
    """Place a paper shade, flame, floating base, and short reflection."""
    x, y = lantern.center(phase)
    size = lantern.size
    color = lantern.color
    glow = 0.79 + 0.18 * cos(2 * phase + lantern.phase)
    if size < 0.5:
        frame.put(*layout.cell(x, y), Ink("+", color, fg_alpha=glow))
        frame.put(*layout.cell(x, y + 1), Ink(".", color, fg_alpha=glow * 0.6))
        return

    shade = tuple(
        layout.point(x + dx * size, y + dy * size)
        for dx, dy in (
            (-1.3, -1.0),
            (1.3, -1.0),
            (1.55, 0.4),
            (1.03, 0.85),
            (-1.03, 0.85),
            (-1.55, 0.4),
        )
    )
    if mode is not DisplayMode.OUTLINE:
        bg = color.darken(0.55) if mode is DisplayMode.CELLS else (0, 0, 0)
        polygon(frame, shade, Ink(":", color, bg, fg_alpha=glow), fill=True)
        frame.put(
            *layout.cell(x, y),
            Ink(
                "*",
                FLAME,
                color.darken(0.22) if mode is DisplayMode.CELLS else (0, 0, 0),
            ),
        )
    polyline(
        frame, (*shade, shade[0]), Ink("+", color, fg_alpha=glow), directional=True
    )
    line(
        frame,
        layout.point(x - 1.75 * size, y + 1.2 * size),
        layout.point(x + 1.75 * size, y + 1.2 * size),
        Ink("=", color, fg_alpha=0.8),
    )
    frame.put(*layout.cell(x, y + 1.95 * size), Ink("~", color, fg_alpha=0.55 * glow))


class TidalLanterns(Scene[Model]):
    """Look across dark water as lanterns drift beneath a full moon."""

    supports_outline = True

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Use an eight-second preview that returns to its starting pose."""
        return {
            "cols": DESIGN_COLS,
            "rows": DESIGN_ROWS,
            "duration": SECONDS,
            "loop_ease": "cut",
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Generate the sky once so it stays fixed across seeks and resizes."""
        random = ctx.random.numpy("stars")
        stars = tuple(
            Star(float(x), float(y), float(phase))
            for x, y, phase in zip(
                random.uniform(1, DESIGN_COLS - 1, STAR_COUNT),
                random.uniform(0, HORIZON - 3, STAR_COUNT),
                random.uniform(0, tau, STAR_COUNT),
                strict=True,
            )
        )
        return Model(stars)

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Derive the current phase directly from simulation time."""
        if isinstance(msg, Tick):
            return Transition(
                replace(model, phase=tau * (msg.seconds % SECONDS) / SECONDS)
            )
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Compose luminous subjects over a slowly moving tide."""
        layout = ctx.layout(DESIGN_COLS, DESIGN_ROWS)
        atmosphere, objects = ctx.frame(), ctx.frame()
        paint_atmosphere(atmosphere, ctx, layout, model.phase)
        mode = ctx.display_mode or DisplayMode.CELLS
        draw_sky(objects, layout, model, mode, ctx.aa_samples)
        for lantern in LANTERNS:
            draw_lantern(objects, layout, lantern, model.phase, mode)
        return Layer(atmosphere), Layer(objects)


def create_scene() -> TidalLanterns:
    """Return a scene for discovery."""
    return TidalLanterns()
