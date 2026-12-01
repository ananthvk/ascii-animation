from collections.abc import Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    NonNegativeInt,
    PositiveInt,
    field_validator,
)

from .frame import DEFAULT_RAMP
from .looping import DEFAULT_FADE_SECONDS
from .raster import DEFAULT_GLYPH_MIN_PX, Rasterizer
from .runtime import TICKS_PER_SECOND, Context, DisplayMode, Scene
from .video import DEFAULT_CRF, DEFAULT_PRESET

DEFAULT_WIDTH = 960
DEFAULT_HEIGHT = 540
DEFAULT_COLS = 80
DEFAULT_ROWS = 30
DEFAULT_FPS = 30
DEFAULT_PREVIEW_FPS = 60
DEFAULT_AA_SAMPLES = 4
DEFAULT_GRID_STEP = 1.15
DEFAULT_DURATION = 4.0
DEFAULT_SPEED = 1.0
DEFAULT_SPEED_STEP = 0.25
DEFAULT_LOOP_FADE_STEP = 0.1


def default_scene_directory() -> Path:
    """Find the checkout scenes folder or use the working directory."""
    checkout = Path(__file__).resolve().parents[2]
    if (checkout / "pyproject.toml").is_file() and (checkout / "scenes").is_dir():
        return checkout / "scenes"
    return Path("scenes")


class Settings(BaseModel):
    """Validate engine, viewer, export, and scene-default values."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    directory: Path = default_scene_directory()
    width: PositiveInt = DEFAULT_WIDTH
    height: PositiveInt = DEFAULT_HEIGHT
    cols: PositiveInt = DEFAULT_COLS
    rows: PositiveInt = DEFAULT_ROWS
    fps: PositiveInt = DEFAULT_FPS
    preview_fps: PositiveInt = DEFAULT_PREVIEW_FPS
    tick_rate: PositiveInt = TICKS_PER_SECOND
    aa_samples: NonNegativeInt = DEFAULT_AA_SAMPLES
    glyph_min_px: NonNegativeInt = DEFAULT_GLYPH_MIN_PX
    crf: int = Field(default=DEFAULT_CRF, ge=0, le=51)
    preset: str = DEFAULT_PRESET
    grid_step: float = Field(default=DEFAULT_GRID_STEP, gt=1, allow_inf_nan=False)
    seed: int = 0
    ramp: str = DEFAULT_RAMP
    font: str = "monospace"
    color: bool = True
    display_mode: DisplayMode | None = None
    dither: bool = False
    log_format: Literal["json", "text"] = "json"

    speed: float = Field(default=DEFAULT_SPEED, gt=0, allow_inf_nan=False)
    speed_step: float = Field(default=DEFAULT_SPEED_STEP, gt=0, allow_inf_nan=False)
    hud: bool = True
    fullscreen: bool = False
    non_interactive: bool = False
    duration: float = Field(default=DEFAULT_DURATION, gt=0, allow_inf_nan=False)
    export_dir: Path = Path(".")
    export_width: PositiveInt | None = None
    export_height: PositiveInt | None = None
    ffmpeg: str = "ffmpeg"
    loop: bool = False
    loop_export: bool | None = None
    loop_fade: float = Field(default=DEFAULT_FADE_SECONDS, ge=0, allow_inf_nan=False)
    loop_fade_step: float = Field(
        default=DEFAULT_LOOP_FADE_STEP, gt=0, allow_inf_nan=False
    )
    loop_ease: str = "sine"

    def for_scene[M](self, scene: Scene[M], explicit: Collection[str]) -> Settings:
        """Apply scene defaults below explicit environment and CLI values."""
        defaults = dict(scene.settings_defaults())
        if scene.ramp is not None:
            defaults.setdefault("ramp", scene.ramp)
        values = self.model_dump()
        if invalid := defaults.keys() - values.keys():
            raise ValueError(
                f"Unknown scene setting defaults: {', '.join(sorted(invalid))}"
            )
        for key, value in defaults.items():
            if key not in explicit:
                values[key] = value
        return Settings.model_validate(values)

    @field_validator("ramp")
    @classmethod
    def validate_ramp(cls, value: str) -> str:
        """Require a nonempty palette of printable glyphs."""
        if not value or not value.isprintable():
            raise ValueError("Glyph ramp must contain printable characters")
        return value

    def context(self) -> Context:
        """Build the backend-neutral scene drawing context."""
        return Context(
            self.cols,
            self.rows,
            self.seed,
            self.ramp,
            self.dither,
            self.aa_samples,
            self.tick_rate,
            self.display_mode,
        )

    def rasterizer(
        self, width: int | None = None, height: int | None = None
    ) -> Rasterizer:
        """Build a pygame rasterizer using these grid and font settings."""
        return Rasterizer(
            self.width if width is None else width,
            self.height if height is None else height,
            self.cols,
            self.rows,
            font=self.font,
            color=self.color,
            glyph_min_px=self.glyph_min_px,
        )


@dataclass(frozen=True)
class CliSettings:
    """Store global option values and which ones came from the caller."""

    settings: Settings
    explicit: frozenset[str]
    scene_options: Mapping[str, str]
