"""Glasswater, a side-view planted aquarium that responds to feeding clicks."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import cos, sin, tau
from typing import override

from ascii_animation import (
    Context,
    DisplayMode,
    Frame,
    GridResized,
    Ink,
    Layer,
    Layout,
    Message,
    Pointer,
    PointerButton,
    RandomSource,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.graphics import ellipse

from .fish_art import draw_school
from .habitat import Habitat, draw_bubbles, draw_habitat, make_habitat, water_field
from .ink import use_glyph_palette
from .swimming import (
    FOOD_LIFETIME,
    HEIGHT,
    LOOP_SECONDS,
    WIDTH,
    Feeding,
    advance_feeding,
    scatter_food,
)


@dataclass(frozen=True)
class Model:
    """Retain seeded habitat, absolute feeding time, and exact ambient phase."""

    layout: Layout
    habitat: Habitat
    random: RandomSource
    feeding: Feeding = Feeding()
    time: float = 0
    phase: float = 0


def draw_feeding(frame: Frame, layout: Layout, feeding: Feeding, now: float) -> None:
    """Show descending crumbs, ripples at clicks, and sparks at bites."""
    for pellet in feeding.pellets:
        x, y = pellet.at(now)
        age = now - pellet.born
        alpha = min(1, 1.6 * (FOOD_LIFETIME - age))
        glyph = "*" if pellet.index % 3 == 0 else "o"
        ink = Ink(
            glyph, (255, 206, 103), (133, 66, 36), fg_alpha=alpha, bg_alpha=alpha * 0.61
        )
        frame.put(*layout.cell(x, y), ink)
    for splash in feeding.splashes:
        progress = (now - splash.born) / splash.lifetime
        if splash.bitten:
            radius = 1.2 + 4.1 * progress
            for i in range(5):
                angle = i * tau / 5 + splash.born
                x = splash.x + radius * cos(angle)
                y = splash.y + radius * sin(angle) * 0.55
                ink = Ink(
                    "*" if i % 2 == 0 else ".", (251, 235, 155), fg_alpha=1 - progress
                )
                frame.put(*layout.cell(x, y), ink)
        else:
            radius = 1.25 + 9.6 * progress
            ink = Ink("o", (144, 242, 222), fg_alpha=(1 - progress) * 0.82)
            ellipse(
                frame,
                layout.point(splash.x, splash.y),
                layout.point(radius, radius * 0.44),
                ink,
            )


class Glasswater(Scene[Model]):
    """Watch a planted tank and scatter food for the resident fish."""

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Keep the wide aquarium framing and a readable ASCII cell size."""
        return {
            "cols": WIDTH,
            "rows": HEIGHT,
            "width": 1620,
            "height": 792,
            "duration": LOOP_SECONDS,
            "loop_ease": "cut",
            "glyph_min_px": 0,
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Seed the habitat and start at the opening idle pose."""
        layout = ctx.layout(WIDTH, HEIGHT)
        return Model(layout, make_habitat(layout, ctx.random), ctx.random)

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Handle fixed ticks, aquarium feeding, and display controls."""
        match msg:
            case Tick(number=number, rate=rate):
                period = rate * LOOP_SECONDS
                phase = tau * (number % period) / period
                state = advance_feeding(model.feeding, msg.seconds, phase, 1 / rate)
                return Transition(
                    replace(model, phase=phase, time=msg.seconds, feeding=state)
                )
            case GridResized(cols=cols, rows=rows):
                layout = Layout(cols, rows, WIDTH, HEIGHT)
                habitat = make_habitat(layout, model.random)
                return Transition(replace(model, layout=layout, habitat=habitat))
            case Pointer(
                kind="click",
                button=PointerButton.LEFT,
                inside=True,
                cancelled=False,
                x=x,
                y=y,
            ):
                px, py = model.layout.inverse(x, y)
                state = scatter_food(model.feeding, px, py, model.time, model.random)
                return Transition(replace(model, feeding=state))
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Draw the current tank from its back wall to its foreground fringe."""
        layout, habitat, phase = model.layout, model.habitat, model.phase
        water, scenery, life, foreground = (ctx.frame() for _ in range(4))
        water_field(water, layout, phase, habitat.stipple)
        draw_habitat(scenery, layout, habitat, phase, foreground=False)
        draw_bubbles(life, layout, habitat, phase)
        draw_school(life, layout, phase, model.feeding.swimmers)
        draw_feeding(life, layout, model.feeding, model.time)
        draw_habitat(foreground, layout, habitat, phase, foreground=True)
        if ctx.display_mode is DisplayMode.GLYPHS:
            for frame in (water, scenery, foreground):
                use_glyph_palette(frame)
            use_glyph_palette(life, vivid=True)
        return Layer(water), Layer(scenery), Layer(life), Layer(foreground)

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Show the feeding gesture, keyboard toggle, and idle loop duration."""
        return (
            "Left-click in the aquarium to scatter fish food.",
            "F switches between colored cells and bright colored glyphs.",
            f"The aquarium repeats every {LOOP_SECONDS} seconds between feedings.",
        )


def create_scene() -> Glasswater:
    """Expose the aquarium for viewer and CLI discovery."""
    return Glasswater()
