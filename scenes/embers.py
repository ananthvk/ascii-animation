"""A lantern with rising sparks. Click anywhere to release more."""

from dataclasses import dataclass, replace
from math import sin
from random import Random
from typing import override

import numpy as np

from ascii_animation import (
    Context,
    GlyphCycle,
    GridResized,
    Ink,
    Key,
    Layer,
    Message,
    Pointer,
    PointerButton,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.effects import Glitter, Glow
from ascii_animation.graphics import ellipse, label, line, polygon
from ascii_animation.particles import Particle, draw_particles

NIGHT = (10, 13, 22)
FLOOR = (34, 35, 52)
COPPER = (220, 125, 78)
GOLD = (255, 213, 125)
EMBER = (250, 148, 80)
COOL = (124, 133, 171)
PALE = (232, 226, 205)
EMISSION_SECONDS = 0.15
SPARKS_PER_BURST = 12
LIFT = (0.0, -2.0)
FLAME = GlyphCycle("#@*+*@", 0.11)
REFLECTION_PEAK = 0.34
GLINTS_PER_SECOND = 6


@dataclass(frozen=True)
class Model:
    source: tuple[float, float]
    seed: int
    time: float = 0
    sparks: tuple[Particle, ...] = ()
    hover: tuple[int, int] | None = None
    holding: bool = False
    dither: bool = False


def burst(model: Model, origin: tuple[float, float], count: int) -> Model:
    rng = Random(model.seed)
    sparks = tuple(
        Particle(
            origin,
            (rng.uniform(-9, 9), rng.uniform(-10, -3)),
            model.time,
            rng.uniform(0.6, 1.8),
            Ink(rng.choice(".+*"), rng.choice((GOLD, EMBER))),
            LIFT,
        )
        for _ in range(count)
    )
    return replace(model, seed=rng.getrandbits(64), sparks=model.sparks + sparks)


class Embers(Scene[Model]):
    @override
    def help(self, model: Model) -> tuple[str, ...]:
        dither_status = "on" if model.dither else "off"
        return (
            "Left click: scatter sparks.",
            "Hold left or drag: feed the fire at the pointer.",
            "Right click or C: clear sparks.",
            f"D: toggle ground dithering ({dither_status}).",
        )

    @override
    def init(self, ctx: Context) -> Model:
        return Model((ctx.cols // 2, ctx.rows * 0.68), ctx.seed, dither=ctx.dither)

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        match msg:
            case Tick():
                sparks = tuple(p for p in model.sparks if p.alive(msg.seconds))
                model = replace(model, time=msg.seconds, sparks=sparks)
                if int(msg.seconds / EMISSION_SECONDS + 1e-9) > int(
                    (msg.number - 1) / msg.rate / EMISSION_SECONDS + 1e-9
                ):
                    model = burst(model, model.source, count=2)
                    if model.holding and model.hover is not None:
                        model = burst(model, model.hover, count=3)
            case Pointer(kind="click", button=PointerButton.LEFT, x=x, y=y):
                model = burst(model, (x, y), count=SPARKS_PER_BURST)
            case Pointer(kind="hold", button=PointerButton.LEFT, x=x, y=y, inside=True):
                model = replace(
                    burst(model, (x, y), count=4), holding=True, hover=(x, y)
                )
            case Pointer(kind="release", button=PointerButton.LEFT):
                model = replace(model, holding=False)
            case Pointer(kind="click", button=PointerButton.RIGHT) | Key("c", "down"):
                model = replace(model, sparks=())
            case Key("d", "down"):
                model = replace(model, dither=not model.dither)
            case Pointer(kind="hover", x=x, y=y):
                model = replace(model, hover=(x, y))
            case Pointer(kind="leave"):
                model = replace(model, hover=None)
            case GridResized(previous=(old_cols, old_rows), cols=cols, rows=rows):

                def scaled(point: tuple[float, float]) -> tuple[float, float]:
                    return point[0] * cols / old_cols, point[1] * rows / old_rows

                # Rescale the existing sparks so a density change preserves the
                # fire the viewer has already built up.
                sparks = tuple(
                    replace(
                        p,
                        origin=scaled(p.origin),
                        velocity=scaled(p.velocity),
                        acceleration=scaled(p.acceleration),
                    )
                    for p in model.sparks
                )
                model = replace(
                    model,
                    source=(cols // 2, rows * 0.68),
                    sparks=sparks,
                    hover=None,
                    holding=False,
                )
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        night, lamp, light = ctx.frame(), ctx.frame(), ctx.frame()
        night.bg[:] = NIGHT
        night.ba[:] = 1
        x, y = model.source
        floor = min(ctx.rows - 2, y + 4)
        ground = ctx.frame()
        row, col = np.ogrid[: ctx.rows, : ctx.cols]
        # Use cell-relative widths so the reflection survives a density change.
        distance = ((col - x) / (ctx.cols * 0.27)) ** 2 + (
            (row - floor) / (ctx.rows * 0.12)
        ) ** 2
        reflection = np.where(row >= floor, REFLECTION_PEAK * np.exp(-distance), 0)
        ctx.paint(
            ground, reflection, Ink(fg=COPPER, fg_alpha=0.34), dither=model.dither
        )
        line(lamp, (0, floor), (ctx.cols - 1, floor), Ink(".", FLOOR))
        ellipse(lamp, (x, floor), (ctx.cols * 0.28, 1), Ink(".", FLOOR))
        outline = [
            (x - 6, y - 2),
            (x - 4, y - 5),
            (x + 4, y - 5),
            (x + 6, y - 2),
            (x + 4, y + 3),
            (x - 4, y + 3),
        ]
        polygon(lamp, outline, Ink(":", COPPER), directional=True)
        ellipse(lamp, (x, y - 6), (2, 1), Ink(".", COPPER))
        ellipse(
            light,
            (x, y + 0.4 * sin(model.time * 9)),
            (2, 1.4),
            Ink(ctx.shade(0.72), EMBER),
            fill=True,
        )
        light.put(round(x), round(y), Ink(FLAME.at(model.time), GOLD))
        if model.hover is not None:
            light.put(*model.hover, Ink("+", COPPER, fg_alpha=0.34))
        draw_particles(light, model.sparks, model.time)
        label(lamp, 2, 1, "EMBER / LANTERN", Ink(fg=PALE))
        label(lamp, 2, ctx.rows - 2, "CLICK TO SCATTER SPARKS", Ink(fg=COOL))
        glints = Glitter(phase=int(model.time * GLINTS_PER_SECOND), seed=ctx.seed)
        return (
            Layer(night),
            Layer(ground),
            Layer(lamp),
            Layer(light, effects=(glints, Glow())),
        )


def create_scene() -> Embers:
    return Embers()
