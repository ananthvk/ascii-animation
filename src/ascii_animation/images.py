"""The shared Pillow-to-ASCII pipeline for scenes and the CLI."""

from collections.abc import Callable
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
from numpy.typing import ArrayLike, NDArray
from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, PositiveInt, field_validator

from .colors import WHITE, Color
from .frame import DEFAULT_RAMP, Frame
from .textures import Texture
from .tone import paint_intensity

type Fit = Literal["contain", "cover", "stretch"]
type Sampling = Literal["nearest", "box", "bilinear", "hamming", "bicubic", "lanczos"]
type Mapping = Literal[
    "luminance", "average", "value", "lightness", "red", "green", "blue", "alpha"
]
type ColorMode = Literal["foreground", "background", "both", "mono"]
type Dithering = Literal["none", "ordered", "floyd-steinberg"]
type PixelMapper = Callable[[NDArray[np.uint8]], ArrayLike]

DEFAULT_IMAGE_COLS = 80
DEFAULT_CELL_ASPECT = 0.55
DEFAULT_CELL_HEIGHT = 16
DEFAULT_BACKGROUND_BRIGHTNESS = 0.3
LUMA = (0.2126, 0.7152, 0.0722)
FILTERS: dict[Sampling, Image.Resampling] = {
    "nearest": Image.Resampling.NEAREST,
    "box": Image.Resampling.BOX,
    "bilinear": Image.Resampling.BILINEAR,
    "hamming": Image.Resampling.HAMMING,
    "bicubic": Image.Resampling.BICUBIC,
    "lanczos": Image.Resampling.LANCZOS,
}
_DIFFUSION = ((1, 0, 7 / 16), (-1, 1, 3 / 16), (0, 1, 5 / 16), (1, 1, 1 / 16))
_CACHE_SIZE = 32


class ImageOptions(BaseModel):
    """Validated choices shared by in-memory conversion, file loading, and CLI."""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)

    cols: PositiveInt | None = None
    rows: PositiveInt | None = None
    cell_aspect: float = Field(default=DEFAULT_CELL_ASPECT, gt=0)
    fit: Fit = "contain"
    resampling: Sampling = "lanczos"
    align_x: float = Field(default=0.5, ge=0, le=1)
    align_y: float = Field(default=0.5, ge=0, le=1)
    glyphs: str = DEFAULT_RAMP
    mapping: Mapping = "luminance"
    invert: bool = False
    normalize: bool = False
    brightness: float = Field(default=0, ge=-1, le=1)
    contrast: float = Field(default=1, ge=0)
    gamma: float = Field(default=1, gt=0)
    dithering: Dithering = "none"
    color_mode: ColorMode = "foreground"
    foreground: Color = WHITE
    background: Color | None = None
    palette: tuple[Color, ...] = ()
    foreground_opacity: float = Field(default=1, ge=0, le=1)
    background_opacity: float = Field(default=1, ge=0, le=1)
    background_brightness: float = Field(
        default=DEFAULT_BACKGROUND_BRIGHTNESS, ge=0, le=1
    )
    alpha_threshold: float = Field(default=0, ge=0, le=1)

    @field_validator("glyphs")
    @classmethod
    def validate_glyphs(cls, value: str) -> str:
        """Require one or more printable glyphs ordered from low to high density."""
        if not value or not value.isprintable():
            raise ValueError("Glyph ramp must contain printable characters")
        return value

    def grid_for(self, width: int, height: int) -> tuple[int, int]:
        """Derive unknown grid dimensions using the intended cell aspect ratio."""
        if min(width, height) < 1:
            raise ValueError("Image dimensions must be positive")
        if self.cols is None and self.rows is not None:
            return max(
                1, round(self.rows * width / height / self.cell_aspect)
            ), self.rows
        cols = self.cols or DEFAULT_IMAGE_COLS
        rows = self.rows or max(1, round(cols * self.cell_aspect * height / width))
        return cols, rows


DEFAULT_IMAGE_OPTIONS = ImageOptions()


def _fit(image: Image.Image, options: ImageOptions) -> Image.Image:
    """Resize to the final cell grid with padding or an aspect-aware crop."""
    cols, rows = options.grid_for(*image.size)
    sampling = FILTERS[options.resampling]
    if options.fit == "stretch":
        return image.resize((cols, rows), sampling)
    width, height = image.size
    source_aspect = width / height
    target_aspect = cols * options.cell_aspect / rows

    if options.fit == "contain":
        h = min(rows, max(1, round(cols * options.cell_aspect / source_aspect)))
        w = min(cols, max(1, round(rows * source_aspect / options.cell_aspect)))
        pad = Image.new("RGBA", (cols, rows))
        pad.paste(
            image.resize((w, h), sampling),
            (round((cols - w) * options.align_x), round((rows - h) * options.align_y)),
        )
        return pad

    crop_w = min(width, height * target_aspect)
    crop_h = min(height, width / target_aspect)
    x = (width - crop_w) * options.align_x
    y = (height - crop_h) * options.align_y
    return image.resize(
        (cols, rows),
        sampling,
        box=(x, y, min(width, x + crop_w), min(height, y + crop_h)),
    )


def _mapping(pixels: NDArray[np.uint8], mode: Mapping) -> NDArray[np.float64]:
    """Turn resized RGBA bytes into a normalized scalar field."""
    rgba = pixels.astype(np.float64) / 255
    rgb = rgba[..., :3]
    match mode:
        case "luminance":
            return rgb @ LUMA
        case "average":
            return rgb.mean(axis=-1)
        case "value":
            return rgb.max(axis=-1)
        case "lightness":
            return (rgb.min(axis=-1) + rgb.max(axis=-1)) / 2
        case "red" | "green" | "blue":
            return rgb[..., ("red", "green", "blue").index(mode)]
        case "alpha":
            return rgba[..., 3]


def _diffuse(
    tone: NDArray[np.float64], visible: NDArray[np.bool_], glyph_count: int
) -> NDArray[np.float64]:
    """Diffuse rounding error through neighboring visible cells."""
    if glyph_count == 1:
        return tone
    maximum = glyph_count - 1
    work = tone * maximum
    rows, cols = work.shape
    for y in range(rows):
        for x in range(cols):
            if not visible[y, x]:
                continue
            here = float(work[y, x])
            nearest = min(maximum, max(0, int(np.floor(here + 0.5))))
            work[y, x] = nearest
            for dx, dy, fraction in _DIFFUSION:
                nx, ny = x + dx, y + dy
                if 0 <= nx < cols and ny < rows and visible[ny, nx]:
                    work[ny, nx] += (here - nearest) * fraction
    return work / maximum


def _palette(
    rgb: NDArray[np.uint8], palette: tuple[Color, ...]
) -> tuple[NDArray[np.uint8], NDArray[np.float32]]:
    """Match the nearest RGB swatch without allocating a cells-by-palette array."""
    if not palette:
        return rgb, np.ones(len(rgb), np.float32)
    pixels = rgb.astype(np.int32)
    best = np.full(len(rgb), np.iinfo(np.int32).max, np.int32)
    matching = np.zeros(len(rgb), np.intp)
    for index, color in enumerate(palette):
        distance = np.square(pixels - color.rgb).sum(axis=-1)
        better = distance < best
        best[better] = distance[better]
        matching[better] = index
    colors = np.asarray([color.rgb for color in palette], dtype=np.uint8)
    alpha = np.asarray([color.alpha for color in palette], dtype=np.float32)
    return colors[matching], alpha[matching]


def convert_image(
    image: Image.Image,
    options: ImageOptions = DEFAULT_IMAGE_OPTIONS,
    *,
    mapper: PixelMapper | None = None,
) -> Texture:
    """Convert a Pillow image into an immutable RGBA cell texture."""
    rgba = ImageOps.exif_transpose(image).convert("RGBA")
    pixels = np.asarray(_fit(rgba, options), dtype=np.uint8)
    rows, cols = pixels.shape[:2]
    alpha = pixels[..., 3].astype(np.float32) / 255
    visible = (alpha > 0) & (alpha >= options.alpha_threshold)
    alpha[~visible] = 0
    intensity = (
        _mapping(pixels, options.mapping)
        if mapper is None
        else np.asarray(mapper(pixels), dtype=np.float64)
    )
    if intensity.shape != (rows, cols) or not np.isfinite(intensity).all():
        raise ValueError(
            "Pixel mapping must return a finite field with one value per cell"
        )
    if options.normalize and visible.any():
        # Transparent padding and cutouts should not set the tonal range.
        tones = intensity[visible]
        low, high = float(tones.min()), float(tones.max())
        if high > low:
            intensity = (intensity - low) / (high - low)
    if options.invert:
        intensity = 1 - intensity
    intensity = np.clip(
        (intensity - 0.5) * options.contrast + 0.5 + options.brightness, 0, 1
    )
    intensity **= 1 / options.gamma
    if options.dithering == "floyd-steinberg":
        intensity = _diffuse(intensity, visible, len(options.glyphs))

    frame = Frame(cols, rows)
    paint_intensity(
        frame, intensity, ramp=options.glyphs, dither=options.dithering == "ordered"
    )
    frame.glyph[~visible.ravel()] = " "
    opacity = alpha.ravel()
    rgb, palette_alpha = _palette(pixels[..., :3].reshape(-1, 3), options.palette)
    if options.color_mode in ("foreground", "both"):
        frame.fg[:] = rgb
        frame.fa *= opacity * palette_alpha * options.foreground_opacity
    else:
        frame.fg[:] = options.foreground.rgb
        frame.fa *= opacity * options.foreground.alpha * options.foreground_opacity

    if options.background is not None:
        frame.bg[:] = options.background.rgb
        frame.ba[:] = opacity * options.background.alpha * options.background_opacity
    elif options.color_mode in ("background", "both"):
        scale = options.background_brightness if options.color_mode == "both" else 1
        frame.bg[:] = np.rint(rgb * scale)
        frame.ba[:] = opacity * palette_alpha * options.background_opacity
    return Texture(frame)


@lru_cache(maxsize=_CACHE_SIZE)
def _load_cached(path: Path, options: ImageOptions) -> Texture:
    """Reuse decoded glyphs for the same source path and conversion settings."""
    with Image.open(path) as image:
        return convert_image(image, options)


def load_texture(
    path: str | Path,
    options: ImageOptions = DEFAULT_IMAGE_OPTIONS,
    *,
    mapper: PixelMapper | None = None,
    cache: bool = True,
) -> Texture:
    """Read and convert the first frame of a local image, caching by default."""
    source = Path(path).resolve()
    if cache and mapper is None:
        return _load_cached(source, options)
    with Image.open(source) as image:
        return convert_image(image, options, mapper=mapper)


def clear_texture_cache() -> None:
    """Forget cached textures so a subsequent load can pick up edited assets."""
    _load_cached.cache_clear()
