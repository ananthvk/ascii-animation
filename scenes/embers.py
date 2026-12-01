"""A lantern with rising sparks. Click anywhere to release more."""

from dataclasses import dataclass, replace
from math import sin
from typing import override

import numpy as np

from ascii_animation import (
    Color,
    Context,
    GlyphCycle,
    GlyphSize,
    GridResized,
    Ink,
    Key,
    Layer,
    Layout,
    Message,
    Pointer,
    PointerButton,
    RandomSource,
    Scene,
    TextStyle,
    Tick,
    Transition,
    colors,
    styled_text,
)
from ascii_animation.effects import Glitter, Glow
from ascii_animation.graphics import ellipse, line, polygon
from ascii_animation.particles import Particle, draw_particles
from ascii_animation.timeline import periodic_between

NIGHT = Color.from_hex("#0a0d16")
FLOOR = Color.from_hex("#222334")
COPPER = colors.COPPER.lighten(0.12)
GOLD = colors.GOLD.lighten(0.24)
EMBER = colors.ORANGE.mix(colors.CORAL, 0.55)
COOL = Color.from_hex("#7c85ab")
PALE = colors.IVORY.mix(colors.WHEAT, 0.3)
EMISSION_SECONDS = 0.15
SPARKS_PER_BURST = 12
LIFT = (0.0, -2.0)
FLAME = GlyphCycle("#@*+*@", 0.11)
REFLECTION_PEAK = 0.34
GLINTS_PER_SECOND = 6
LANTERN_ORIGIN = (40.0, 20.4)
OUTLINE = ((-6, -2), (-4, -5), (4, -5), (6, -2), (4, 3), (-4, 3))


@dataclass(frozen=True)
class Model:
    """Hold the particle state, viewport grid, and input state for Embers."""

    grid: tuple[int, int]
    random: RandomSource
    burst_index: int = 0
    time: float = 0
    sparks: tuple[Particle, ...] = ()
    hover: tuple[float, float] | None = None
    holding: bool = False
    dither: bool = False


def burst(
    model: Model,
    origin: tuple[float, float],
    count: int,
    *,
    born: float | None = None,
) -> Model:
    """Create a seed-stable group of sparks at a design position."""
    rng = model.random.stream("burst", model.burst_index)
    sparks = tuple(
        Particle(
            origin,
            (rng.uniform(-9, 9), rng.uniform(-10, -3)),
            model.time if born is None else born,
            rng.uniform(0.6, 1.8),
            Ink(rng.choice(".+*"), rng.choice((GOLD, EMBER))),
            LIFT,
        )
        for _ in range(count)
    )
    return replace(
        model, burst_index=model.burst_index + 1, sparks=model.sparks + sparks
    )


class Embers(Scene[Model]):
    """Render a lantern and respond to pointer input with sparks."""

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """List the lantern controls and current dithering state."""
        dither_status = "on" if model.dither else "off"
        return (
            "Left click: scatter sparks.",
            "Hold left or drag: feed the fire at the pointer.",
            "Right click or C: clear sparks.",
            f"D: toggle ground dithering ({dither_status}).",
        )

    @override
    def init(self, ctx: Context) -> Model:
        """Initialize the seed and grid used to interpret pointer events."""
        return Model(
            (ctx.cols, ctx.rows), ctx.random.branch("embers"), dither=ctx.dither
        )

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance particles and apply measured pointer gestures."""
        layout = Layout(*model.grid)
        match msg:
            case Tick():
                cues = periodic_between(model.time, msg.seconds, EMISSION_SECONDS)
                for cue in cues:
                    model = burst(model, LANTERN_ORIGIN, count=2, born=cue)
                    if model.holding and model.hover is not None:
                        model = burst(model, model.hover, count=3, born=cue)
                sparks = tuple(p for p in model.sparks if p.alive(msg.seconds))
                model = replace(model, time=msg.seconds, sparks=sparks)
            case Pointer(kind="click", button=PointerButton.LEFT, x=x, y=y):
                model = burst(model, layout.inverse(x, y), count=SPARKS_PER_BURST)
            case Pointer(kind="hold", button=PointerButton.LEFT, x=x, y=y, inside=True):
                point = layout.inverse(x, y)
                model = replace(burst(model, point, count=4), holding=True, hover=point)
            case Pointer(kind="release", button=PointerButton.LEFT):
                model = replace(model, holding=False)
            case Pointer(kind="click", button=PointerButton.RIGHT) | Key("c", "down"):
                model = replace(model, sparks=())
            case Key("d", "down"):
                model = replace(model, dither=not model.dither)
            case Pointer(kind="hover", x=x, y=y):
                model = replace(model, hover=layout.inverse(x, y))
            case Pointer(kind="leave"):
                model = replace(model, hover=None)
            case GridResized(cols=cols, rows=rows):
                model = replace(model, grid=(cols, rows))
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Draw the lantern in design coordinates and composite its foreground glow."""
        night, lamp, light = ctx.frame(), ctx.frame(), ctx.frame()
        night.fill_background(NIGHT)
        layout = ctx.layout()
        x, y = LANTERN_ORIGIN
        x_cell, _ = layout.point(x, y)
        floor_y = y + 4
        _, floor = layout.point(x, floor_y)
        ground = ctx.frame()
        grid_x, grid_y = layout.mesh()
        # Work in design units so the reflection has the same physical width
        # when new cells are added to the grid.
        distance = ((grid_x - x) / (layout.design_cols * 0.27)) ** 2 + (
            (grid_y - floor_y) / (layout.design_rows * 0.12)
        ) ** 2
        reflection = np.where(grid_y >= floor_y, REFLECTION_PEAK * np.exp(-distance), 0)
        ctx.paint(
            ground, reflection, Ink(fg=COPPER, fg_alpha=0.34), dither=model.dither
        )
        line(lamp, (0, floor), (ctx.cols - 1, floor), Ink(".", FLOOR))
        ellipse(lamp, (x_cell, floor), layout.point(22.4, 1), Ink(".", FLOOR))
        outline = [layout.point(x + dx, y + dy) for dx, dy in OUTLINE]
        polygon(lamp, outline, Ink(":", COPPER), directional=True)
        ellipse(lamp, layout.point(x, y - 6), layout.point(2, 1), Ink(".", COPPER))
        size = GlyphSize(*layout.text_size())
        if size != GlyphSize():
            # Use the same apparent ink weight while sampling more outline cells.
            wire = (lamp.fg == COPPER.rgb).all(axis=1) & (lamp.fa > 0)
            lamp.glyph_sizes.update(
                (int(index), size) for index in np.flatnonzero(wire)
            )
        ellipse(
            light,
            layout.point(x, y + 0.4 * sin(model.time * 9)),
            layout.point(2, 1.4),
            Ink(ctx.shade(0.72), EMBER),
            fill=True,
        )
        light.put(*layout.cell(x, y), Ink(FLAME.at(model.time), GOLD), glyph_size=size)
        if model.hover is not None:
            light.put(*layout.cell(*model.hover), Ink("+", COPPER, fg_alpha=0.34))
        draw_particles(light, model.sparks, model.time, layout=layout)
        titles = ctx.frame()
        heading = GlyphSize(*layout.text_size(2), bold=True)
        styled_text(
            titles,
            *layout.cell(2, 1),
            "EMBER / LANTERN",
            TextStyle(glyph=heading, ink=Ink(fg=PALE)),
        )
        styled_text(
            titles,
            *layout.cell(2, 28),
            "CLICK TO SCATTER SPARKS",
            TextStyle(glyph=size, ink=Ink(fg=COOL)),
        )
        glints = Glitter(
            phase=int(model.time * GLINTS_PER_SECOND),
            seed=ctx.seed,
            channels="foreground",
        )
        return (
            Layer(night),
            Layer(ground),
            Layer(lamp),
            Layer(light, effects=(glints, Glow(channels="foreground"))),
            Layer(titles),
        )


def create_scene() -> Embers:
    """Construct a fresh lantern scene for discovery."""
    return Embers()
