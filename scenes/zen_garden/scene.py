"""A raked sand garden in late afternoon with drifting maple leaves."""

from collections.abc import Mapping
from dataclasses import dataclass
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
    Scene,
    Tick,
    Transition,
)
from ascii_animation.graphics import line, polygon

type Field = NDArray[np.float64]

DESIGN_COLS, DESIGN_ROWS = 100, 38
LOOP_SECONDS = 8
RAKE_SPACING = 3.05
CONTOUR_WIDTH = 0.17

SAND = Gradient.from_colors(
    (40, 28, 31), (103, 67, 45), (173, 130, 82), (233, 189, 121)
)
SAND_INK = Gradient.from_colors((149, 86, 54), (223, 139, 74), (255, 206, 121))
STONE = Gradient.from_colors((21, 31, 32), (40, 62, 58), (72, 98, 73), (157, 164, 110))
STONE_INK = Gradient.from_colors((72, 148, 133), (128, 200, 146), (227, 225, 158))
AMBER = Color.from_hex("#ffb350")
MAPLE = Color.from_hex("#f57647")


@dataclass(frozen=True)
class Stone:
    """An irregular rock and its ground footprint in design units."""

    x: float
    y: float
    width: float
    height: float
    phase: float


STONES = (
    Stone(30, 14, 12, 4.8, 0.6),
    Stone(15, 18, 4.5, 2.6, 1.2),
    Stone(42, 20, 6.1, 2.6, 4.4),
    Stone(66, 22, 7.3, 3.1, 2.6),
    Stone(84, 25, 9.0, 4.4, 1.8),
    Stone(66, 27, 4.2, 1.9, 3.6),
)
RAKE_ISLANDS = ((30, 17, 0.4), (75, 25, 2.4))


@dataclass(frozen=True)
class Leaf:
    """A windborne leaf with an elliptical route and a starting phase."""

    x: float
    y: float
    drift: float
    sway: float
    phase: float
    scale: float
    color: Color


LEAVES = (
    Leaf(12, 7, 7, 2.1, 0.3, 0.75, MAPLE),
    Leaf(55, 10, 14, 2.8, 2.6, 1, AMBER),
    Leaf(80, 12, 8, 4.7, 1.7, 0.85, MAPLE),
    Leaf(53, 29, 15, 3.6, 1.2, 1.15, MAPLE),
    Leaf(31, 33, 8, 1.8, 5.1, 0.8, AMBER),
)
MAPLE_SHAPE = (
    (-1.9, 0),
    (-2.2, -0.5),
    (-1, -0.4),
    (-1.55, -1.35),
    (-0.2, -0.8),
    (0.8, -1.9),
    (1.0, -0.65),
    (2.0, 0),
    (1.15, 0.25),
    (1.0, 1.25),
    (-0.35, 0.6),
    (-1.5, 0.95),
    (-1, 0.18),
)


def _rake_field(x: Field, y: Field) -> Field:
    """Blend broad horizontal furrows into curved lines around rock groups."""
    lane = y + 0.6 * np.sin(x / 15 + y / 11)
    furrows = np.cos(tau * lane / RAKE_SPACING)
    for cx, cy, phase in RAKE_ISLANDS:
        horizontal = (x - cx) / 2.75
        vertical = y - cy
        radius = np.hypot(horizontal, vertical)
        bends = np.cos(tau * (radius + phase) / RAKE_SPACING)
        influence = 1 - np.clip((radius - 7.5) / 4.0, 0, 1)
        influence = influence**2 * (3 - 2 * influence)
        furrows += (bends - furrows) * influence
    return (furrows + 1) / 2


def _draw_sand(ctx: Context, x: Field, y: Field, rake: Field) -> Frame:
    """Color the rake lines and shade the sand beneath the stones."""
    frame = ctx.frame()
    ridge = rake**6
    grain = (np.sin(8.17 * x + 13.09 * y) + np.sin(17.91 * x - 7.22 * y)) / 2
    light = np.exp(-(((x - 40) / 48) ** 2 + ((y - 15) / 27) ** 2))
    shadow = np.zeros_like(x)
    for stone in STONES:
        offset_x = (x - stone.x - 0.36 * stone.width) / (0.84 * stone.width)
        offset_y = (y - stone.y - 0.72 * stone.height) / (0.68 * stone.height)
        shadow = np.maximum(shadow, np.exp(-(offset_x**2 + offset_y**2)))
    tone = np.clip(
        0.26 + 0.37 * light + 0.19 * ridge + 0.035 * grain - 0.33 * shadow, 0, 1
    )

    if ctx.display_mode in (DisplayMode.CELLS, None):
        sand_marks = np.where(ridge > 0.23, 0.62 * ridge, 0.15 + 0.10 * grain)
        ctx.paint(frame, sand_marks, Ink(fg=(246, 206, 150), fg_alpha=0.46))
        palette, _ = SAND.planes(tone)
        frame.bg[:] = palette.reshape(-1, 3)
        frame.ba.fill(1)
    else:
        sand_marks = np.where(rake > 0.75, 0.57 * ridge, 0)
        if ctx.display_mode is DisplayMode.GLYPHS:
            sand_marks += 0.13 * (grain > 0.55) * (1 - ridge)
        ctx.paint(frame, sand_marks, Ink())
        palette, _ = SAND_INK.planes(tone)
        frame.fg[:] = palette.reshape(-1, 3)
        frame.fa *= (0.62 + 0.34 * light - 0.27 * shadow).ravel()
    return frame


def _draw_stones(ctx: Context, x: Field, y: Field, sand: Frame) -> Frame:
    """Light layered sandstone faces from the upper left and trace their edges."""
    frame = ctx.frame()
    for stone in STONES:
        u = (x - stone.x) / stone.width
        v = (y - stone.y) / stone.height
        angle = np.arctan2(v, u)
        rim = 1 + 0.14 * np.sin(3 * angle + stone.phase) + 0.08 * np.cos(5 * angle)
        radius = np.hypot(u, v) / rim
        face = np.sqrt(np.clip(1 - radius**2, 0, 1))
        strata = np.sin(15 * v + 4 * u + 1.2 * np.sin(u * 9 + v * 6))
        moss = np.sin(x * 1.9 + y * 3.1) * np.cos(x * 1.3 - y * 3.3)
        tone = np.clip(
            0.29 + 0.41 * face - 0.25 * v - 0.10 * u + 0.07 * strata + 0.06 * moss, 0, 1
        )
        inside = (radius <= 1).ravel()
        contour = inside & (radius >= 1 - CONTOUR_WIDTH).ravel()
        if ctx.display_mode is DisplayMode.OUTLINE:
            sand.glyph[inside] = " "
            sand.fa[inside] = 0
            frame.glyph[contour] = "+"
            frame.fg[contour] = STONE_INK.sample(0.57).rgb
            frame.fa[contour] = 1
            continue

        palette, _ = STONE_INK.planes(tone)
        frame.fg[inside] = palette.reshape(-1, 3)[inside]
        stone_marks = np.where(strata > 0.25, np.where(tone > 0.68, "#", "+"), ":")
        frame.glyph[inside] = stone_marks.ravel()[inside]
        frame.glyph[contour] = "="
        frame.fa[inside] = 1
        if ctx.display_mode in (DisplayMode.CELLS, None):
            palette, _ = STONE.planes(tone)
            frame.bg[inside] = palette.reshape(-1, 3)[inside]
            frame.ba[inside] = 1
            frame.fa[inside] = 0.48
    return frame


def _draw_leaf(
    frame: Frame, layout: Layout, leaf: Leaf, phase: float, mode: DisplayMode
) -> None:
    """Rotate a lobed leaf as it floats above the sand."""
    angle = phase + leaf.phase
    x = leaf.x + leaf.drift * cos(angle)
    y = leaf.y + leaf.sway * sin(angle) + 0.48 * sin(2 * angle)
    tilt = 0.42 * sin(2 * angle)
    stretch = leaf.scale * (0.82 + 0.18 * cos(angle))
    points = [
        layout.point(
            x + stretch * (u * cos(tilt) - v * sin(tilt)),
            y + stretch * (u * sin(tilt) + v * cos(tilt)),
        )
        for u, v in MAPLE_SHAPE
    ]
    filled = mode is not DisplayMode.OUTLINE
    ink = Ink("*", leaf.color)
    vein = Ink("+", leaf.color.lighten(0.36))
    if mode is DisplayMode.CELLS:
        leaf_fill = leaf.color.darken(0.17)
        ink = Ink("*", leaf.color.lighten(0.48), leaf_fill, bg_alpha=1)
        vein = Ink("+", leaf.color.lighten(0.73), leaf_fill, bg_alpha=1)
    polygon(frame, points, ink, fill=filled, directional=not filled)
    if filled:
        line(
            frame,
            layout.point(x - stretch, y),
            layout.point(x + stretch, y),
            vein,
        )


class ZenGarden(Scene[float]):
    """Play a looping study of raked sand, rock contours, and falling leaves."""

    supports_outline = True

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Frame the garden at a wide aspect ratio with visible glyphs."""
        return {
            "cols": 120,
            "rows": 45,
            "width": 960,
            "height": 540,
            "duration": LOOP_SECONDS,
            "loop_ease": "cut",
        }

    @override
    def init(self, ctx: Context) -> float:
        """Start the wind at the beginning of the repeating cycle."""
        return 0.0

    @override
    def update(self, model: float, msg: Message) -> Transition[float]:
        """Derive the wind phase from fixed simulation ticks."""
        return Transition(
            msg.seconds % LOOP_SECONDS if isinstance(msg, Tick) else model
        )

    @override
    def view(self, model: float, ctx: Context) -> tuple[Layer, ...]:
        """Compose the raked ground, the rocks, and the leaves back to front."""
        layout = ctx.layout(DESIGN_COLS, DESIGN_ROWS)
        x, y = layout.mesh()
        leaves = ctx.frame()
        phase = tau * model / LOOP_SECONDS
        for leaf in LEAVES:
            _draw_leaf(
                leaves, layout, leaf, phase, ctx.display_mode or DisplayMode.CELLS
            )
        sand = _draw_sand(ctx, x, y, _rake_field(x, y))
        stones = _draw_stones(ctx, x, y, sand)
        return (Layer(sand), Layer(stones), Layer(leaves))


def create_scene() -> ZenGarden:
    """Return a fresh garden scene for discovery."""
    return ZenGarden()
