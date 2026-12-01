"""Move a cached moon texture over a seeded star field."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import cos, tau
from typing import override

from ascii_animation import (
    Color,
    Context,
    ImageOptions,
    Ink,
    Layer,
    Message,
    Scene,
    Texture,
    Tick,
    Transition,
    load_texture,
)
from ascii_animation.colors import IVORY, SKY_BLUE
from ascii_animation.effects import Glow
from ascii_animation.layout import Point
from ascii_animation.text import TextStyle, styled_text

from .motion import MOON_HEIGHT, MOON_WIDTH, PERIOD_SECONDS, moon_center

NIGHT = Color.from_hex("#090e1e")
STAR_COUNT = 96
MOON_OPTIONS = ImageOptions(
    cols=48,
    cell_aspect=2 / 3,
    color_mode="both",
    glyphs=" .,:;+=*#%@",
    dithering="ordered",
    alpha_threshold=0.035,
)


@dataclass(frozen=True)
class Star:
    """A star's fixed design position and shimmer phase."""

    point: Point
    phase: float


@dataclass(frozen=True)
class Model:
    """Keep the immutable texture and stars across all rendered frames."""

    moon: Texture
    stars: tuple[Star, ...]
    time: float = 0


class MoonDrift(Scene[Model]):
    """Demonstrate an asset, a helper module, layers, and periodic motion."""

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Set the source clip length to one complete orbit."""
        return {"duration": PERIOD_SECONDS, "cols": 112, "rows": 44}

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Describe the motion and how to export one natural loop."""
        return (
            "A bundled image texture drifts over seeded stars.",
            "Export six seconds with the cut easing for one complete loop.",
        )

    @override
    def init(self, ctx: Context) -> Model:
        """Load and asciify the image once before rendering starts."""
        moon = load_texture(self.asset_path("moon.png"), MOON_OPTIONS)
        rng = ctx.random.stream("sky")
        stars = tuple(
            Star((rng.uniform(0, 80), rng.uniform(0, 30)), rng.uniform(0, tau))
            for _ in range(STAR_COUNT)
        )
        return Model(moon, stars)

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Drive the orbit from fixed simulation time."""
        return Transition(
            replace(model, time=msg.seconds) if isinstance(msg, Tick) else model
        )

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Draw background, moving texture, and a separate overlay."""
        sky, moon, overlay = ctx.frame(), ctx.frame(), ctx.frame()
        sky.fill_background(NIGHT)
        layout = ctx.layout()
        phase = tau * model.time / PERIOD_SECONDS
        for star in model.stars:
            opacity = 0.36 + 0.24 * cos(phase + star.phase)
            sky.put(*layout.cell(*star.point), Ink(".", SKY_BLUE, NIGHT, opacity))
        x, y = moon_center(model.time)
        col, row = layout.cell(x - MOON_WIDTH / 2, y - MOON_HEIGHT / 2)
        cols, rows = layout.cell(MOON_WIDTH, MOON_HEIGHT)
        model.moon.stamp(moon, col, row, cols=max(1, cols), rows=max(1, rows))
        styled_text(
            overlay,
            *layout.cell(2, 1),
            "MOON DRIFT",
            TextStyle(ink=Ink(fg=IVORY.with_alpha(0.85))),
        )
        return (
            Layer(sky),
            Layer(moon, effects=(Glow(0.09, channels="foreground"),)),
            Layer(overlay),
        )


def create_scene() -> MoonDrift:
    """Return a fresh scene for package discovery."""
    return MoonDrift()
