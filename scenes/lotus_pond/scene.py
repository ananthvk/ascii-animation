"""A quiet lotus pond with a fixed view and repeating monsoon weather."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from math import tau
from typing import override

import numpy as np
from numpy.typing import NDArray
from pydantic import BaseModel, ConfigDict

from ascii_animation import (
    Context,
    Frame,
    GlyphSize,
    ImageOptions,
    Key,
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
GLYPH_SHORE_OPTIONS = SHORE_OPTIONS.model_copy(
    update={
        "cols": 2 * GRID_COLS,
        "rows": 2 * GRID_ROWS,
        "color_mode": "foreground",
        "dithering": "none",
    }
)
GLYPH_INK_GAMMA = 0.55
GLYPH_INK_COLORS = np.frombuffer(
    bytes(round(255 * (n / 255) ** GLYPH_INK_GAMMA) for n in range(256)), dtype=np.uint8
)
BOLD_PLANT_GLYPH = GlyphSize(bold=True)


def shore_tone(pixels: NDArray[np.uint8]) -> Field:
    """Give the forest a full glyph range and reserve light glyphs for water."""
    rows = pixels.shape[0]
    y = np.arange(rows)[:, None] * DESIGN_HEIGHT / rows
    depth = np.clip((y - SHORELINE) / 5.0, 0, 1)
    light = (pixels[..., :3] @ (0.2126, 0.7152, 0.0722)) / 255
    land: Field = np.clip((light - 0.04) / 0.75, 0, 1)
    land **= 0.78
    land *= 1 - depth
    land += np.clip((light - 0.15) * 1.29, 0, 1) * depth
    return land


def glyph_shore_tone(pixels: NDArray[np.uint8]) -> Field:
    """Preserve shadow detail in the pavilion when only glyphs carry tone."""
    rows = pixels.shape[0]
    y = np.arange(rows)[:, None] * DESIGN_HEIGHT / rows
    depth = np.clip((y - SHORELINE) / 4, 0, 1)
    tone = shore_tone(pixels)
    tone **= 0.53 + 0.52 * depth
    return tone


def use_foreground_ink(frame: Frame) -> None:
    """Lift glyph colors so the scene reads with transparent cell paper."""
    frame.fg[:] = GLYPH_INK_COLORS[frame.fg]
    frame.ba.fill(0)
    frame.bg.fill(0)


class PondOptions(BaseModel):
    """Choose the initial presentation in the viewer or a headless render."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    foreground_only: bool = False


@dataclass(frozen=True)
class Model:
    """Retain the shore texture, seeded paths, and fixed-step loop phase."""

    shore: Texture
    glyph_shore: Texture
    weather: Weather
    foreground_only: bool
    cycle: float = 0


class LotusPond(Scene[Model]):
    """Look across a lotus pond toward a pavilion during morning rain."""

    options = PondOptions()

    @override
    def configure(self, options: Mapping[str, str]) -> None:
        """Read the initial rendering mode from the scene options."""
        self.options = PondOptions.model_validate(options)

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
            "glyph_min_px": 0,
        }

    @override
    def init(self, ctx: Context) -> Model:
        """Asciify the illustrated shoreline and seed the raindrops once."""
        shore = load_texture(
            self.asset_path("shore.webp"), SHORE_OPTIONS, mapper=shore_tone
        )
        glyph_shore = load_texture(
            self.asset_path("shore.webp"), GLYPH_SHORE_OPTIONS, mapper=glyph_shore_tone
        )
        return Model(
            shore, glyph_shore, make_weather(ctx.random), self.options.foreground_only
        )

    @override
    def update(self, model: Model, msg: Message) -> Transition[Model]:
        """Advance the weather clock and allow a live style toggle."""
        if isinstance(msg, Key) and msg.name == "f" and msg.kind == "down":
            return Transition(replace(model, foreground_only=not model.foreground_only))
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
        texture = model.glyph_shore if model.foreground_only else model.shore
        texture.stamp(shore, 0, 0, cols=ctx.cols, rows=ctx.rows)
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
        frames = (shore, reflection, rain, water, plants)
        if model.foreground_only:
            for frame in frames:
                use_foreground_ink(frame)
            plants.glyph_sizes.update(
                (int(cell), BOLD_PLANT_GLYPH)
                for cell in np.flatnonzero(plants.fa > 0.5)
            )
        return tuple(Layer(frame) for frame in frames)

    @override
    def help(self, model: Model) -> tuple[str, ...]:
        """Describe the ambient scene and its built-in loop."""
        mode = "Foreground only" if model.foreground_only else "Colored cells"
        return (
            "Lotus Pond · A monsoon morning",
            f"F toggles foreground-only rendering. Current mode is {mode}.",
            "Rain, mist, and flowers repeat naturally every 24 seconds.",
        )


def create_scene() -> LotusPond:
    """Expose a fresh scene instance for package discovery."""
    return LotusPond()
