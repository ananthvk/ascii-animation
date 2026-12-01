"""A minimal folder scene with deterministic time and design coordinates."""

from math import sin
from typing import override

from ascii_animation import Context, Ink, Layer, Message, Scene, Tick, Transition
from ascii_animation.colors import CYAN, NAVY

CENTER = (40, 15)
TRAVEL = 20
BACKGROUND = NAVY.darken(0.18)


class Starter(Scene[float]):
    """Place one moving glyph at a design-space position."""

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
        frame.fill_background(BACKGROUND)
        x, y = CENTER
        point = ctx.layout().cell(x + TRAVEL * sin(model), y)
        frame.put(*point, Ink("@", CYAN, BACKGROUND))
        return (Layer(frame),)


def create_scene() -> Starter:
    """Expose a fresh scene instance to discovery."""
    return Starter()
