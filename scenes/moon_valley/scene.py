"""A locked view of a moonlit valley with an exact natural loop."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import tau
from typing import override

import numpy as np
from pydantic import BaseModel, ConfigDict

from ascii_animation import (
    Context,
    Frame,
    GlyphSize,
    GridResized,
    Key,
    Layer,
    Layout,
    Message,
    RandomSource,
    Scene,
    Tick,
    Transition,
)

from .landscape import draw_landscape
from .motion import SECONDS, Weather, draw_motion, weather_from
from .painting import DESIGN_COLS, DESIGN_ROWS, Canvas

# Lifting the midtones helps strokes retain their weight without colored paper.
INK_WITHOUT_PAPER = np.asarray(
    [round(255 * (level / 255) ** 0.66) for level in range(256)], dtype=np.uint8
)
INK_WITHOUT_PAPER.setflags(write=False)
BOLD_INK = GlyphSize(bold=True)


class ValleyOptions(BaseModel):
    """Set the initial rendering mode for both viewer and CLI output."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    foreground_only: bool = False


@dataclass(frozen=True)
class Model:
    """Share the fixed landscape and seeded detail across replay checkpoints."""

    landscape: Frame
    weather: Weather
    random: RandomSource
    foreground_only: bool
    phase: float = 0


def build_landscape(layout: Layout, random: RandomSource) -> Frame:
    """Draw the fixed valley once per grid and freeze its planes for reuse."""
    frame = Frame(layout.cols, layout.rows)
    draw_landscape(Canvas(frame, layout, random), random)
    for plane in (frame.glyph, frame.fg, frame.bg, frame.fa, frame.ba):
        plane.setflags(write=False)
    return frame


class MoonValley(Scene[Model]):
    """Look across a moonlit clearing beside a waterfall."""

    options = ValleyOptions()
    capture_keys = frozenset({"f"})

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Choose a wide canvas that keeps fine glyph work legible."""
        return {
            "cols": DESIGN_COLS,
            "rows": DESIGN_ROWS,
            "width": 1620,
            "height": 816,
            "duration": SECONDS,
            "loop_ease": "cut",
            "glyph_min_px": 0,
        }

    @override
    def configure(self, options: Mapping[str, str]) -> None:
        """Read the preferred starting style from scene options."""
        self.options = ValleyOptions.model_validate(options)

    @override
    def init(self, ctx: Context) -> Model:
        """Prepare seeded scenery and wind at the opening phase."""
        return Model(
            build_landscape(ctx.layout(DESIGN_COLS, DESIGN_ROWS), ctx.random),
            weather_from(ctx.random),
            ctx.random,
            self.options.foreground_only,
        )

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance the loop, switch styles, or rebuild for a new grid."""
        match msg:
            case Tick(number=number, rate=rate):
                period = rate * SECONDS
                return Transition(
                    replace(model, phase=tau * (number % period) / period)
                )
            case Key(name="f", kind="down"):
                return Transition(
                    replace(model, foreground_only=not model.foreground_only)
                )
            case GridResized(cols=cols, rows=rows):
                layout = Layout(cols, rows, DESIGN_COLS, DESIGN_ROWS)
                return Transition(
                    replace(model, landscape=build_landscape(layout, model.random))
                )
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Draw the current motion and optionally keep just foreground ink."""
        frame = model.landscape.copy()
        layout = ctx.layout(DESIGN_COLS, DESIGN_ROWS)
        draw_motion(Canvas(frame, layout, model.random), model.phase, model.weather)
        if model.foreground_only:
            bright = (frame.fg.max(axis=1) >= 155) & (frame.fa > 0)
            frame.glyph_sizes.update(
                (int(cell), BOLD_INK) for cell in np.flatnonzero(bright)
            )
            frame.fg[:] = INK_WITHOUT_PAPER[frame.fg]
            frame.bg.fill(0)
            frame.ba.fill(0)
        return (Layer(frame),)

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Report the current style and the natural loop period."""
        style = "glyph colors only" if model.foreground_only else "colored cells"
        return (
            f"F switches rendering style. Current style is {style}.",
            f"The valley repeats every {SECONDS} seconds.",
        )


def create_scene() -> MoonValley:
    """Expose a fresh scene instance to discovery."""
    return MoonValley()
