"""A minimal folder scene with deterministic time and design coordinates."""

from math import sin
from typing import override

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
from ascii_animation.colors import CYAN, NAVY
from ascii_animation.graphics import ellipse

CENTER = (40, 15)
TRAVEL = 20
BACKGROUND = NAVY.darken(0.18)
RADII = (6, 4)


class Starter(Scene[float]):
    """Draw the same moving shape in three presentation modes."""

    supports_outline = True

    @override
    def init(self, ctx: Context) -> float:
        """Start time at zero and prepare any scene assets here."""
        return 0

    @override
    def update(self, model: float, msg: Message) -> Transition[float]:
        """Use simulation ticks as the moving input."""
        return Transition(msg.seconds if isinstance(msg, Tick) else model)

    @override
    def view(self, model: float, ctx: Context) -> tuple[Layer, ...]:
        """Draw the current pose using the same framing at any grid size."""
        frame = ctx.frame()
        layout = ctx.layout()
        x, y = CENTER
        center = layout.point(x + TRAVEL * sin(model), y)
        radii = layout.point(*RADII)
        if ctx.display_mode is DisplayMode.CELLS:
            frame.fill_background(BACKGROUND)
            ellipse(frame, center, radii, Ink("@", CYAN, CYAN.darken(0.36)), fill=True)
        elif ctx.display_mode is DisplayMode.GLYPHS:
            ellipse(frame, center, radii, Ink("@", CYAN), fill=True)
        else:
            ellipse(frame, center, radii, Ink("+", CYAN))
        return (Layer(frame),)


def create_scene() -> Starter:
    """Expose a fresh scene instance to discovery."""
    return Starter()
