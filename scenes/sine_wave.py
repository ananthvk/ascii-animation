"""An oscilloscope with a draw-on intro and a clickable phase marker."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from math import sin, tau
from typing import override

from pydantic import BaseModel, ConfigDict, Field

from ascii_animation import (
    Color,
    Context,
    GlyphSize,
    GridResized,
    Ink,
    InputEnabled,
    Layer,
    Loaded,
    Message,
    Pointer,
    PointerButton,
    Scene,
    TextStyle,
    Tick,
    Transition,
    styled_text,
)
from ascii_animation.graphics import curve, label, line, rectangle, smooth_graph

REVEAL_SECONDS = 1.35
PERIOD_SECONDS = 4
CYCLES = 2
CREAM = (229, 244, 227)
CYAN = (98, 239, 207)
VIOLET = (177, 151, 245)
GRID = (46, 75, 83)
PANEL = Color.from_hex("#0b151f")
EDGE = (58, 107, 113)


class WaveOptions(BaseModel):
    """Scene-specific timing and formatting accepted by the CLI."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    period: float = Field(default=PERIOD_SECONDS, gt=0, allow_inf_nan=False)
    cycles: float = Field(default=CYCLES, gt=0, allow_inf_nan=False)
    title_size: float = Field(default=1, gt=0, allow_inf_nan=False)


def quintic(progress: float) -> float:
    """Ease with zero velocity and acceleration at both ends."""
    return progress**3 * (10 + progress * (-15 + 6 * progress))


@dataclass(frozen=True)
class Model:
    """Store the scope timestamp and optional phase marker."""

    time: float = 0
    marker: int | None = None


class SineWave(Scene[Model]):
    """An oscilloscope whose timing and title size can be configured."""

    options = WaveOptions()

    @override
    def configure(self, options: Mapping[str, str]) -> None:
        """Validate custom CLI options before any playback or recording starts."""
        self.options = WaveOptions.model_validate(options)

    @override
    def easing_functions(self) -> Mapping[str, Callable[[float], float]]:
        """Add the quintic curve to this scene's loop options."""
        return {"quintic": quintic}

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """List the phase marker controls and intro behavior."""
        return (
            "Left click: set or remove the phase marker.",
            "Right click: clear the marker.",
            "The trace draws in before it accepts input.",
        )

    @override
    def init(self, ctx: Context) -> Model:
        """Start the scope before its trace is revealed."""
        return Model()

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance the intro and preserve phase markers across grid changes."""
        match msg:
            case Loaded():
                return Transition(model, (InputEnabled(False),))
            case Tick():
                commands = (
                    (InputEnabled(True),)
                    if model.time < REVEAL_SECONDS <= msg.seconds
                    else ()
                )
                return Transition(replace(model, time=msg.seconds), commands)
            case Pointer(kind="click", button=PointerButton.LEFT, x=x):
                return Transition(
                    replace(model, marker=None if x == model.marker else x)
                )
            case Pointer(kind="click", button=PointerButton.RIGHT):
                return Transition(replace(model, marker=None))
            case GridResized(previous=(old_cols, _), cols=cols) if (
                model.marker is not None
            ):
                marker = min(cols - 1, round(model.marker * cols / old_cols))
                return Transition(replace(model, marker=marker))
            case _:
                return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Draw the viewport-scaled scope, traces, and optional marker."""
        background, base, trace = ctx.frame(), ctx.frame(), ctx.frame()
        background.fill_background(PANEL)
        if ctx.cols < 12 or ctx.rows < 9:
            label(trace, 0, ctx.rows // 2, "~" * ctx.cols, Ink(fg=CYAN))
            return Layer(background), Layer(base), Layer(trace)

        layout = ctx.layout()
        left, top = layout.cell(2, 3)
        right, bottom = layout.cell(77, 27)
        middle = (top + bottom) / 2
        amplitude = (bottom - top) / 3
        rectangle(base, (left, top), (right, bottom), Ink("+", EDGE))
        for quarter in range(1, 4):
            x = round(left + (right - left) * quarter / 4)
            line(base, (x, top + 1), (x, bottom - 1), Ink(":", GRID))
        line(base, (left + 1, middle), (right - 1, middle), Ink(".", GRID))
        titles = ctx.frame()
        size = GlyphSize(*layout.text_size())
        styled_text(
            titles,
            *layout.cell(2, 1),
            "SINE / OSCILLOSCOPE",
            TextStyle(
                glyph=GlyphSize(*layout.text_size(self.options.title_size)),
                ink=Ink(fg=CREAM),
            ),
        )
        hint = (
            "CLICK TO MARK PHASE"
            if model.time >= REVEAL_SECONDS
            else "ACQUIRING SIGNAL"
        )
        styled_text(
            titles, *layout.cell(2, 28), hint, TextStyle(glyph=size, ink=Ink(fg=EDGE))
        )
        reveal = min(model.time / REVEAL_SECONDS, 1)
        phase = tau * model.time / self.options.period

        def path(t: float, offset: float = 0, scale: float = 1) -> tuple[float, float]:
            """Evaluate one scope trace at a normalized horizontal position."""
            return (
                left + 1 + t * (right - left - 2),
                middle
                + scale
                * amplitude
                * sin(tau * self.options.cycles * t - phase + offset),
            )

        tip_x, tip_y = path(reveal)
        if ctx.aa_samples:
            ghost = ctx.frame()
            start = left + 1
            span = right - left - 2
            smooth_graph(
                ghost,
                lambda x: path((x - start) / span, tau / 8, 0.75)[1],
                start - 0.5,
                tip_x,
                Ink(".", VIOLET, fg_alpha=0.6),
                samples=ctx.aa_samples,
            )
            smooth_graph(
                trace,
                lambda x: path((x - start) / span)[1],
                start - 0.5,
                tip_x,
                Ink("+", CYAN),
                samples=ctx.aa_samples,
            )
        else:
            ghost = ctx.frame()
            curve(
                ghost,
                lambda t: path(t, tau / 8, 0.75),
                Ink(ctx.shade(0.33), VIOLET, fg_alpha=0.62),
                end=reveal,
                samples=ctx.cols * 2,
            )
            curve(
                trace,
                path,
                Ink("*", CYAN),
                end=reveal,
                samples=ctx.cols * 2,
                directional=True,
            )
            trace.put(round(tip_x), round(tip_y), Ink("@", CREAM))
        if model.marker is not None and left < model.marker < right:
            x = model.marker
            line(trace, (x, top + 1), (x, bottom - 1), Ink("|", CREAM, fg_alpha=0.3))
            _, y = path((x - left - 1) / (right - left - 2))
            trace.put(x, round(y), Ink("o", CREAM))
        return Layer(background), Layer(base), Layer(ghost), Layer(trace), Layer(titles)


def create_scene() -> SineWave:
    """Construct a fresh oscilloscope scene for discovery."""
    return SineWave()
