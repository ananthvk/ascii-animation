"""Two traveling radial waves sampled directly onto a 2D color field."""

from collections.abc import Mapping
from math import tau
from typing import override

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from ascii_animation import (
    Color,
    Context,
    Gradient,
    Layer,
    Message,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.colors import CYAN, IVORY, TEAL

DESIGN_WIDTH = 48
DESIGN_HEIGHT = 27
DEFAULT_PHASE_OFFSET = 0.125
WATER = Color.from_hex("#081224")
PALETTE = Gradient(
    (
        (0.00, WATER.with_alpha(0)),
        (0.38, Color.from_hex("#295982").with_alpha(0.65)),
        (0.63, TEAL.lighten(0.21).with_alpha(0.85)),
        (1.00, CYAN.mix(IVORY, 0.78)),
    )
)


class WaveOptions(BaseModel):
    """Validate the wavelength, frequency, and half-distance between sources."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    wavelength: float = Field(default=7.8, gt=0, allow_inf_nan=False)
    frequency: float = Field(default=0.5, gt=0, allow_inf_nan=False)
    separation: float = Field(default=11, ge=0, allow_inf_nan=False)
    phase_offset: float = Field(default=DEFAULT_PHASE_OFFSET, allow_inf_nan=False)


class Interference(Scene[float]):
    """Color a density field by superposing waves from two fixed sources."""

    options = WaveOptions()

    @override
    def configure(self, options: Mapping[str, str]) -> None:
        """Resolve scene-specific wave parameters before playback."""
        self.options = WaveOptions.model_validate(options)

    @override
    def settings_defaults(self) -> Mapping[str, object]:
        """Use enough cells to resolve the wavefronts by default."""
        return {"cols": 112, "rows": 44}

    @override
    def init(self, ctx: Context) -> float:
        """Begin at the first phase of the wave cycle."""
        return 0

    @override
    def update(self, model: float, msg: Message) -> Transition[float]:
        """Use simulation time as the sole moving input to the field."""
        return Transition(msg.seconds if isinstance(msg, Tick) else model)

    @override
    def view(self, model: float, ctx: Context) -> tuple[Layer, ...]:
        """Quantize the brightness formula directly, with no drawn primitives."""
        field = ctx.frame()
        layout = ctx.layout(DESIGN_WIDTH, DESIGN_HEIGHT)
        x, y = layout.mesh()
        x -= layout.design_cols / 2
        y -= layout.design_rows / 2
        left = np.hypot(x + self.options.separation, y)
        right = np.hypot(x - self.options.separation, y)
        phase = tau * model * self.options.frequency
        scale = tau / self.options.wavelength
        intensity = 0.5 + 0.25 * (
            np.cos(left * scale - phase)
            + np.cos(right * scale - phase + tau * self.options.phase_offset)
        )
        ctx.paint(field, intensity)
        rgb, alpha = PALETTE.planes(intensity)
        field.fg[:] = rgb.reshape(-1, 3)
        field.fa *= alpha.ravel()
        field.fill_background(WATER)
        return (Layer(field),)


def create_scene() -> Interference:
    """Construct the mathematical interference scene for discovery."""
    return Interference()
