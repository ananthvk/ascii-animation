"""An alpine observatory beneath a slowly folding aurora."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import cos, sin, tau
from typing import override

import numpy as np
from numpy.typing import NDArray

from ascii_animation import (
    Color,
    Context,
    DisplayMode,
    Frame,
    Gradient,
    Ink,
    Layer,
    Layout,
    Message,
    Point,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.graphics import bezier, line, polygon, polyline

DESIGN_WIDTH = 112
DESIGN_HEIGHT = 44
CYCLE_SECONDS = 8.0
STAR_COUNT = 95
SKY = Gradient.from_colors(
    Color.from_hex("#09091f"), Color.from_hex("#272443"), Color.from_hex("#595373")
)
AURORA = Gradient.from_colors(
    Color.from_hex("#a884f7"), Color.from_hex("#63ccdf"), Color.from_hex("#8cffe1")
)
AURORA_OUTLINE = Color.from_hex("#80ddbf")
STARLIGHT = Color.from_hex("#d4dbff")
DISTANT_RIDGE: tuple[Point, ...] = (
    (0, 29),
    (6, 24),
    (9, 25),
    (17, 19),
    (21, 22),
    (23, 22),
    (30, 16),
    (34, 21),
    (37, 22),
    (40, 25),
    (44, 24),
    (53, 30),
    (62, 27),
    (70, 22),
    (74, 24),
    (83, 18),
    (89, 24),
    (93, 25),
    (100, 29),
    (107, 25),
    (112, 26),
)
NEAR_RIDGE: tuple[Point, ...] = (
    (0, 34),
    (8, 31),
    (12, 32),
    (17, 29),
    (23, 32),
    (30, 31),
    (38, 33),
    (45, 34),
    (54, 33),
    (63, 34),
    (73, 31),
    (82, 32),
    (92, 28),
    (100, 30),
    (104, 30),
    (112, 27),
)
SLOPE: tuple[Point, ...] = (
    (0, 39),
    (11, 40),
    (23, 39),
    (40, 40),
    (52, 38),
    (62, 36),
    (74, 35),
    (85, 35),
    (97, 36),
    (112, 34),
)
FOOTPATH: tuple[Point, ...] = ((96, 44), (105, 42), (63, 40), (80, 35))
SNOW = Gradient.from_colors(
    Color.from_hex("#34466d"), Color.from_hex("#8fadd4"), Color.from_hex("#c3daec")
)
SNOW_COLOR = Color.from_hex("#99b7de")
NEAR_COLOR = Color.from_hex("#344e71")
SLOPE_COLOR = Color.from_hex("#263e55")
DOME_COLOR = Color.from_hex("#6b9dbf")
WALL_COLOR = Color.from_hex("#4b6887")
STEEL_COLOR = Color.from_hex("#1b2a45")
WINDOW_COLOR = Color.from_hex("#ffd793")
DOME: tuple[Point, ...] = (
    (74, 31),
    (75, 29),
    (77, 27.5),
    (81, 26.5),
    (85, 26.5),
    (89, 27.5),
    (91, 29),
    (92, 31),
)
BASE: tuple[Point, ...] = ((74, 31), (92, 31), (91, 36), (75, 36))

type Field = NDArray[np.float64]


@dataclass(frozen=True)
class Star:
    """Keep one star's location and pulse fixed across all frames."""

    x: float
    y: float
    brightness: float
    phase: float


@dataclass(frozen=True)
class Model:
    """Hold the clock and immutable star positions."""

    seconds: float
    stars: tuple[Star, ...]


def ridge_height(x: Field, ridge: tuple[Point, ...]) -> Field:
    """Sample a mountain silhouette at the current column coordinates."""
    columns, elevations = zip(*ridge, strict=True)
    return np.asarray(np.interp(x, columns, elevations), dtype=np.float64)


def curtain_edge(x: Field, phase: float) -> Field:
    """Bend the curtain through the sky and shift its folds over time."""
    return (
        12 - 0.055 * x + 3.5 * np.sin(0.088 * x - 0.8 + 0.35 * sin(phase)) + sin(phase)
    )


def sky_frame(ctx: Context, layout: Layout, model: Model, phase: float) -> Frame:
    """Draw the sky, the moving curtain, and seeded stars."""
    frame = ctx.frame()
    x, y = layout.mesh()
    mountain_top = ridge_height(x, DISTANT_RIDGE)
    edge = curtain_edge(x, phase)
    altitude = edge - y
    folds = 0.55 + 0.25 * np.sin(x * 0.39 + phase) + 0.2 * np.sin(x * 1.16 - phase)
    envelope = np.exp(-(((x - 56) / 58) ** 4))
    rays = np.exp(-np.maximum(altitude, 0) / 4.3) * (0.28 + 0.72 * folds)
    rays *= np.exp(-(np.minimum(altitude, 0) ** 2) / 1.8)
    ribbon = np.exp(-(((altitude - 3.8 - 1.2 * np.sin(x / 9 + phase)) / 1.7) ** 2))
    intensity = np.clip(envelope * (0.84 * rays + 0.35 * ribbon), 0, 1)
    colors, _ = AURORA.planes(np.clip(0.85 - 0.13 * altitude + 0.12 * folds, 0, 1))

    if ctx.display_mode is DisplayMode.OUTLINE:
        draw_curtain_lines(frame, layout, edge, phase)
    else:
        exposure = 1.3 if ctx.display_mode is DisplayMode.GLYPHS else 1.0
        ctx.paint(frame, np.where(y < mountain_top, intensity * exposure, 0))
        frame.fg[:] = colors.reshape(-1, 3)
        frame.fa *= np.minimum(1, 3.2 * intensity).ravel()
        if ctx.display_mode is DisplayMode.CELLS:
            haze = np.broadcast_to(np.clip(y / 34, 0, 1) ** 1.8, intensity.shape)
            sky, _ = SKY.planes(haze)
            glow = (0.68 * intensity)[:, :, None]
            frame.bg[:] = (sky * (1 - glow) + colors * glow).reshape(-1, 3)
            frame.ba[:] = 1

    for star in model.stars:
        col, row = layout.cell(star.x, star.y)
        if not 0 <= col < frame.cols or not 0 <= row < frame.rows:
            continue
        index = row * frame.cols + col
        if (
            row >= layout.point(0, float(mountain_top[0, col]))[1]
            or frame.fa[index] > 0.4
        ):
            continue
        pulse = star.brightness * (0.78 + 0.22 * cos(star.phase + phase))
        if ctx.display_mode is DisplayMode.OUTLINE and star.brightness < 0.76:
            continue
        frame.glyph[index] = "+" if star.brightness > 0.87 else "."
        frame.fg[index] = STARLIGHT.rgb
        frame.fa[index] = pulse
    return frame


def draw_curtain_lines(frame: Frame, layout: Layout, edge: Field, phase: float) -> None:
    """Trace the bright hem and the upper curtain fold with open strokes."""
    bottom: list[Point] = []
    top: list[Point] = []
    for col in range(frame.cols):
        x, _ = layout.inverse(col, 0)
        if 5 <= x <= DESIGN_WIDTH - 5:
            bottom.append(layout.point(x, float(edge[0, col])))
        if 17 <= x <= DESIGN_WIDTH - 13:
            upper = edge[0, col] - 3.8 - 1.2 * sin(x / 9 + phase)
            top.append(layout.point(x, upper))
    polyline(frame, bottom, Ink("-", AURORA_OUTLINE), directional=True)
    polyline(frame, top, Ink("-", AURORA_OUTLINE.darken(0.26)), directional=True)


def terrain_frame(ctx: Context, layout: Layout) -> Frame:
    """Separate snowy switchback ridges from the dark observatory ledge."""
    terrain = ctx.frame()
    x, y = layout.mesh()
    if ctx.display_mode is DisplayMode.OUTLINE:
        for ridge, color in (
            (DISTANT_RIDGE, SNOW_COLOR),
            (NEAR_RIDGE, NEAR_COLOR),
            (SLOPE, SLOPE_COLOR),
        ):
            polyline(
                terrain,
                [layout.point(*p) for p in ridge],
                Ink("-", color.lighten(0.35)),
                directional=True,
            )
        return terrain

    peak = ridge_height(x, DISTANT_RIDGE)
    near = ridge_height(x, NEAR_RIDGE)
    slope = ridge_height(x, SLOPE)
    mountains = (y >= peak) & (y < near)
    texture = 0.55 + 0.27 * np.sin(x * 1.33 + y * 1.58) + 0.18 * np.sin(x + y * 2.2)
    snowline = 25 + 2.7 * np.sin(x * 0.51) + 1.1 * np.sin(x * 1.18)
    snow = np.clip((snowline - y) / 6 + 0.34 * texture, 0, 1)
    ink_intensity = 0.13 + 0.52 * snow + 0.12 * texture
    cells = ctx.display_mode is DisplayMode.CELLS
    ctx.paint(terrain, np.where(mountains, ink_intensity, 0))
    colors, _ = SNOW.planes(0.2 + 0.8 * snow)
    terrain.fg[:] = colors.reshape(-1, 3)
    if cells:
        terrain.bg[:] = (colors * 0.56).reshape(-1, 3)
        terrain.ba[:] = mountains.ravel()
    near_region = ((y >= near) & (y < slope)).ravel()
    foreground = (y >= slope).ravel()
    terrain.glyph[near_region] = np.where(texture.ravel()[near_region] > 0.45, ":", ".")
    terrain.glyph[foreground] = np.where(texture.ravel()[foreground] > 0.53, ".", " ")
    terrain.fg[near_region] = NEAR_COLOR.lighten(0.17).rgb
    terrain.fg[foreground] = SLOPE_COLOR.lighten(0.22).rgb
    terrain.fa[near_region | foreground] = (
        terrain.glyph[near_region | foreground] != " "
    )
    if cells:
        terrain.bg[near_region] = NEAR_COLOR.brightness(0.42).rgb
        terrain.bg[foreground] = SLOPE_COLOR.brightness(0.35).rgb
        terrain.ba[near_region | foreground] = 1
    return terrain


def site_frame(ctx: Context, layout: Layout) -> Frame:
    """Draw the switchback path, dome ribs, and amber slit windows."""
    frame = ctx.frame()
    fill = ctx.display_mode is not DisplayMode.OUTLINE
    cells = ctx.display_mode is DisplayMode.CELLS
    bezier(
        frame,
        [layout.point(*p) for p in FOOTPATH],
        Ink(".", SNOW_COLOR.with_alpha(0.55)),
    )
    outline = Ink("-", DOME_COLOR.lighten(0.35))
    for shape, color in ((BASE, WALL_COLOR), (DOME, DOME_COLOR)):
        points = [layout.point(*p) for p in shape]
        if fill:
            polygon(
                frame,
                points,
                Ink(
                    ":" if shape == DOME else ".",
                    color,
                    color.brightness(0.47),
                    bg_alpha=int(cells),
                ),
                fill=True,
            )
        else:
            # Empty foreground cells occlude ridge strokes behind the building.
            polygon(frame, points, Ink(" "), fill=True)
        polygon(frame, points, outline, directional=True)
    polyline(
        frame,
        [layout.point(85, 26.5), layout.point(87.5, 28), layout.point(89, 31)],
        Ink("/", STEEL_COLOR.lighten(0.32)),
        directional=True,
    )
    if fill:
        line(frame, layout.point(76, 33), layout.point(90, 33), Ink("-", STEEL_COLOR))
    for x in (77, 80, 85, 88):
        line(
            frame,
            layout.point(x, 33),
            layout.point(x + 1, 33),
            Ink("=", WINDOW_COLOR, WINDOW_COLOR.darken(0.45), bg_alpha=int(cells)),
        )
    return frame


class AlpineObservatory(Scene[Model]):
    """Watch the same quiet alpine night in all three display modes."""

    supports_outline = True

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Give the ridges and aurora room to show their fine detail."""
        return {
            "cols": DESIGN_WIDTH,
            "rows": DESIGN_HEIGHT,
            "duration": CYCLE_SECONDS,
            "loop_ease": "cut",
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Place stars once from a named stream derived from the scene seed."""
        rng = ctx.random.stream("alpine-stars")
        stars = tuple(
            Star(
                rng.uniform(0, DESIGN_WIDTH),
                rng.uniform(0, 29),
                rng.uniform(0.24, 1),
                rng.uniform(0, tau),
            )
            for _ in range(STAR_COUNT)
        )
        return Model(0, stars)

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Drive both the aurora and starlight from the fixed-step clock."""
        if isinstance(msg, Tick):
            return Transition(replace(model, seconds=msg.seconds % CYCLE_SECONDS))
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Render the moving sky behind the mountains and observatory."""
        layout = ctx.layout(DESIGN_WIDTH, DESIGN_HEIGHT)
        phase = tau * model.seconds / CYCLE_SECONDS
        return (
            Layer(sky_frame(ctx, layout, model, phase)),
            Layer(terrain_frame(ctx, layout)),
            Layer(site_frame(ctx, layout)),
        )


def create_scene() -> AlpineObservatory:
    """Expose a fresh alpine observatory scene."""
    return AlpineObservatory()
