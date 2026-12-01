"""A quiet lotus pond with a fixed view and repeating monsoon weather."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import tau
from typing import override

import numpy as np
from numpy.typing import NDArray

from ascii_animation import (
    Context,
    ImageOptions,
    Layer,
    Message,
    Scene,
    Texture,
    Tick,
    Transition,
    load_texture,
)

from .plants import (
    LEAVES,
    LOTUSES,
    Field,
    Leaf,
    Lotus,
    draw_leaf,
    draw_lotus,
    soften_reflections,
)
from .weather import (
    DESIGN_HEIGHT,
    DESIGN_WIDTH,
    PERIOD_SECONDS,
    SHORELINE,
    Weather,
    disturb_water,
    draw_dragonflies,
    draw_rain,
    drift_on_water,
    make_weather,
    shade_shore,
)

GRID_COLS, GRID_ROWS = 192, 54
PLANTS: tuple[Leaf | Lotus, ...] = (*LEAVES, *LOTUSES)
PLANTS_BACK_TO_FRONT = tuple(
    sorted(
        PLANTS,
        key=lambda plant: (
            plant.center[1] if isinstance(plant, Leaf) else plant.anchor[1]
        ),
    )
)
SHORE_OPTIONS = ImageOptions(
    cols=GRID_COLS,
    rows=GRID_ROWS,
    fit="stretch",
    glyphs=" .,:;+=*#%@",
    dithering="ordered",
    color_mode="both",
    background_brightness=0.66,
)


def shore_tone(pixels: NDArray[np.uint8]) -> Field:
    """Give the forest a full glyph range and reserve light glyphs for water."""
    y = np.arange(GRID_ROWS)[:, None] * DESIGN_HEIGHT / GRID_ROWS
    depth = np.clip((y - SHORELINE) / 5.0, 0, 1)
    light = (pixels[..., :3] @ (0.2126, 0.7152, 0.0722)) / 255
    land = np.clip((light - 0.04) / 0.75, 0, 1) ** 0.78
    water = np.clip((light - 0.15) * 1.29, 0, 1)
    return land * (1 - depth) + water * depth


@dataclass(frozen=True)
class Model:
    """Retain the shore texture, seeded paths, and fixed-step loop phase."""

    shore: Texture
    weather: Weather
    cycle: float = 0


class LotusPond(Scene[Model]):
    """Look across a lotus pond toward a pavilion during morning rain."""

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Choose a wide frame and enough cells for the petal silhouettes."""
        return {
            "cols": GRID_COLS,
            "rows": GRID_ROWS,
            "width": 1536,
            "height": 654,
            "duration": PERIOD_SECONDS,
            "loop_ease": "cut",
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Asciify the illustrated shoreline and seed the raindrops once."""
        shore = load_texture(
            self.asset_path("shore.webp"), SHORE_OPTIONS, mapper=shore_tone
        )
        return Model(shore, make_weather(ctx.random))

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Sample every motion from a single periodic simulation clock."""
        if isinstance(msg, Tick):
            cycle = (
                msg.number % (msg.rate * PERIOD_SECONDS) / (msg.rate * PERIOD_SECONDS)
            )
            return Transition(replace(model, cycle=cycle))
        return Transition(model)

    @override
    def view(self, model: Model, ctx: Context) -> tuple[Layer, ...]:
        """Compose the shore, reflection, falling rain, pond surface, and plants."""
        layout = ctx.layout(DESIGN_WIDTH, DESIGN_HEIGHT)
        phase = model.cycle * tau
        shore, reflection, rain, water, plants = (ctx.frame() for _ in range(5))
        model.shore.stamp(shore, 0, 0, cols=ctx.cols, rows=ctx.rows)
        shade_shore(shore, layout, phase)

        for lotus in LOTUSES:
            draw_lotus(reflection, layout, lotus, phase, reflected=True)
        soften_reflections(reflection, layout, phase)
        draw_rain(rain, layout, model.weather, model.cycle)

        disturb_water(water, layout, model.weather, model.cycle, LEAVES)
        drift_on_water(water, layout, phase)
        draw_dragonflies(water, layout, phase)

        # Mix both plant types by their waterline so nearer leaves can occlude
        # the bases of stems and farther leaves as the garden recedes.
        for plant in PLANTS_BACK_TO_FRONT:
            if isinstance(plant, Leaf):
                draw_leaf(plants, layout, plant, phase)
            else:
                draw_lotus(plants, layout, plant, phase)
        return tuple(Layer(frame) for frame in (shore, reflection, rain, water, plants))

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Describe the ambient scene and its built-in loop."""
        return (
            "Lotus Pond · A monsoon morning",
            "Rain, mist, and flowers repeat naturally every 24 seconds.",
        )


def create_scene() -> LotusPond:
    """Expose a fresh scene instance for package discovery."""
    return LotusPond()
