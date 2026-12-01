"""An interactive, naturally looping fireworks show over a harbor."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import override

import numpy as np
from pydantic import BaseModel, ConfigDict

from ascii_animation import (
    Context,
    Frame,
    GridResized,
    Key,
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
from ascii_animation.effects import Glow

from .bursts import (
    Shell,
    SparkCanvas,
    active_show,
    clicked_shell,
    flare_from,
    light_sky,
    show_from,
)
from .harbor import (
    DESIGN_COLS,
    DESIGN_ROWS,
    PERIOD,
    Canvas,
    Ripple,
    build_harbor,
    draw_water,
    ripples_from,
)

MAX_CLICK_SHELLS = 16
HALO = Glow(strength=0.11)


class FireworksOptions(BaseModel):
    """Select the initial display style."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    foreground_only: bool = False


@dataclass(frozen=True)
class Model:
    """Keep the show, cached harbor, and interactive shots replayable."""

    layout: Layout
    harbor: Frame
    random: RandomSource
    show: tuple[Shell, ...]
    ripples: tuple[Ripple, ...]
    foreground_only: bool
    time: float = 0
    phase: float = 0
    launched: tuple[Shell, ...] = ()
    clicks: int = 0


def brighten_glyphs(frame: Frame) -> None:
    """Lift the scenery's midtones and keep the cool tint visible on black."""
    rgb = frame.fg.astype(np.float32)
    peak = rgb.max(axis=1, keepdims=True)
    frame.fg[:] = np.rint(rgb * (1.72 - 0.72 * peak / 255)).clip(0, 255)
    frame.bg.fill(0)
    frame.ba.fill(0)


class Fireworks(Scene[Model]):
    """Watch and launch colored rockets over a nighttime waterfront."""

    options = FireworksOptions()
    capture_keys = frozenset({"f"})

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Use a wide grid and preserve the exact authored loop."""
        return {
            "cols": DESIGN_COLS,
            "rows": DESIGN_ROWS,
            "width": 1536,
            "height": 840,
            "duration": PERIOD,
            "loop_ease": "cut",
            "glyph_min_px": 0,
        }

    @override
    def configure(self, options: Mapping[str, str]) -> None:
        """Read the starting foreground-only flag."""
        self.options = FireworksOptions.model_validate(options)

    @override
    def init(self, ctx: Context) -> Model:
        """Prepare the fixed harbor and independently seeded show."""
        layout = ctx.layout(DESIGN_COLS, DESIGN_ROWS)
        random = ctx.random
        return Model(
            layout,
            build_harbor(layout, random),
            random,
            show_from(random),
            ripples_from(random),
            self.options.foreground_only,
        )

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance time, retarget input after resize, or fire a new shell."""
        match msg:
            case Tick(number=number, rate=rate):
                time = msg.seconds
                live = tuple(
                    shell
                    for shell in model.launched
                    if time - shell.launched < shell.duration
                )
                return Transition(
                    replace(
                        model,
                        time=time,
                        phase=(number % (rate * PERIOD)) / rate,
                        launched=live,
                    )
                )
            case Key(name="f", kind="down"):
                return Transition(
                    replace(model, foreground_only=not model.foreground_only)
                )
            case GridResized(cols=cols, rows=rows):
                layout = Layout(cols, rows, DESIGN_COLS, DESIGN_ROWS)
                return Transition(
                    replace(
                        model,
                        layout=layout,
                        harbor=build_harbor(layout, model.random),
                    )
                )
            case Pointer(
                kind="click",
                button=PointerButton.LEFT,
                inside=True,
                cancelled=False,
                x=x,
                y=y,
            ):
                aim = model.layout.inverse(x, y)
                shell = clicked_shell(model.random, model.clicks, model.time, aim)
                return Transition(
                    replace(
                        model,
                        launched=(*model.launched[-(MAX_CLICK_SHELLS - 1) :], shell),
                        clicks=model.clicks + 1,
                    )
                )
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Light the harbor and draw comets and sparks above the skyline."""
        active = active_show(model.show, model.launched, model.phase, model.time)
        flares = tuple(flare_from(shell, age) for shell, age in active)
        harbor = model.harbor.copy()
        if model.foreground_only:
            brighten_glyphs(harbor)
        else:
            light_sky(harbor, model.layout, flares)
        draw_water(
            Canvas(harbor, model.layout),
            model.ripples,
            model.phase,
            tuple((x, color, power) for x, _, color, power in flares),
            model.foreground_only,
        )
        sparks = SparkCanvas(ctx.frame(), model.layout)
        for shell, age in active:
            sparks.draw_shell(shell, age)
        return Layer(harbor), Layer(
            sparks.frame, effects=() if model.foreground_only else (HALO,)
        )

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Describe the live controls and the automatic show."""
        style = "colored glyphs" if model.foreground_only else "colored cells"
        return (
            "Left click sends a firework toward the pointer.",
            f"F switches display style. Current style is {style}.",
            f"The harbor show repeats every {PERIOD} seconds.",
        )


def create_scene() -> Fireworks:
    """Expose a fresh scene to discovery."""
    return Fireworks()
