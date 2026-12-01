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
from .raster import DEFAULT_GLYPH_MIN_PX, Rasterizer
from .runtime import TICKS_PER_SECOND, Context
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


def default_scene_directory() -> Path:
    checkout = Path(__file__).resolve().parents[2]
    if (checkout / "pyproject.toml").is_file() and (checkout / "scenes").is_dir():
        return checkout / "scenes"
    return Path("scenes")


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)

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
    dither: bool = False
    log_format: Literal["json", "text"] = "json"

    @field_validator("ramp")
    @classmethod
    def validate_ramp(cls, value: str) -> str:
        if not value or not value.isprintable():
            raise ValueError("Glyph ramp must contain printable characters")
        return value

    def context(self) -> Context:
        return Context(
            self.cols,
            self.rows,
            self.seed,
            self.ramp,
            self.dither,
            self.aa_samples,
            self.tick_rate,
        )

    def rasterizer(
        self, width: int | None = None, height: int | None = None
    ) -> Rasterizer:
        return Rasterizer(
            self.width if width is None else width,
            self.height if height is None else height,
            self.cols,
            self.rows,
            font=self.font,
            color=self.color,
            glyph_min_px=self.glyph_min_px,
        )
