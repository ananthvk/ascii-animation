"""Immutable RGBA colors, named swatches, and palette interpolation."""

import colorsys
import math
from dataclasses import dataclass, replace
from numbers import Integral
from string import hexdigits
from types import MappingProxyType

import numpy as np
from numpy.typing import ArrayLike, NDArray

type RGB = tuple[int, int, int]
type RGBA = tuple[int, int, int, float]
type HSL = tuple[float, float, float]
type HSV = tuple[float, float, float]
BYTE_MAX = 255
FULL_TURN = 360


def _unit(value: float) -> float:
    """Validate a normalized color channel."""
    if not 0 <= value <= 1:
        raise ValueError("Normalized color channels must be between zero and one")
    return value


def _finite(value: float) -> float:
    """Reject nonfinite transform parameters before applying clipping."""
    if not math.isfinite(value):
        raise ValueError("Color transform parameters must be finite")
    return value


def _clamp(value: float) -> float:
    """Limit computed color channels to the normalized range."""
    return min(1, max(0, value))


def validate_rgb(rgb: RGB) -> None:
    """Check that the three RGB channels can be stored as bytes."""
    if len(rgb) != 3 or any(
        not isinstance(channel, Integral) or not 0 <= channel <= BYTE_MAX
        for channel in rgb
    ):
        raise ValueError("RGB needs three integer channels between 0 and 255")


@dataclass(frozen=True)
class Color:
    """An sRGB color with byte RGB and normalized, independent opacity."""

    red: int
    green: int
    blue: int
    alpha: float = 1

    def __post_init__(self) -> None:
        """Reject values that cannot be represented by the engine."""
        validate_rgb(self.rgb)
        _unit(self.alpha)

    @property
    def rgb(self) -> RGB:
        """Return the channels for assignment into a NumPy RGB plane."""
        return self.red, self.green, self.blue

    @property
    def rgba(self) -> RGBA:
        """Return byte RGB followed by opacity from zero to one."""
        return *self.rgb, self.alpha

    @classmethod
    def from_hex(cls, value: str) -> Color:
        """Parse RGB or RGBA hex in short or full form."""
        value = value.removeprefix("#")
        if len(value) in (3, 4):
            value = "".join(ch * 2 for ch in value)
        if len(value) not in (6, 8):
            raise ValueError("Use RGB, RGBA, RRGGBB, or RRGGBBAA hex")
        if any(ch not in hexdigits for ch in value):
            raise ValueError(f"Invalid hex color {value!r}")
        red, green, blue = (int(value[i : i + 2], 16) for i in (0, 2, 4))
        alpha = int(value[6:], 16) / BYTE_MAX if len(value) == 8 else 1
        return cls(red, green, blue, alpha)

    def to_hex(self, *, alpha: bool = False) -> str:
        """Format a CSS-style hex color, optionally with its alpha byte."""
        suffix = f"{round(self.alpha * BYTE_MAX):02x}" if alpha else ""
        return f"#{self.red:02x}{self.green:02x}{self.blue:02x}{suffix}"

    @classmethod
    def from_hsl(
        cls, hue: float, saturation: float, lightness: float, alpha: float = 1
    ) -> Color:
        """Convert HSL, with hue in degrees and the other channels normalized."""
        r, g, b = colorsys.hls_to_rgb(
            _finite(hue) % FULL_TURN / FULL_TURN, _unit(lightness), _unit(saturation)
        )
        return cls(round(r * BYTE_MAX), round(g * BYTE_MAX), round(b * BYTE_MAX), alpha)

    @classmethod
    def from_hsv(
        cls, hue: float, saturation: float, value: float, alpha: float = 1
    ) -> Color:
        """Convert HSV, with hue in degrees and the other channels normalized."""
        r, g, b = colorsys.hsv_to_rgb(
            _finite(hue) % FULL_TURN / FULL_TURN, _unit(saturation), _unit(value)
        )
        return cls(round(r * BYTE_MAX), round(g * BYTE_MAX), round(b * BYTE_MAX), alpha)

    def to_hsl(self) -> HSL:
        """Return hue in degrees, followed by saturation and lightness."""
        h, light, sat = colorsys.rgb_to_hls(
            *(channel / BYTE_MAX for channel in self.rgb)
        )
        return h * FULL_TURN, sat, light

    def to_hsv(self) -> HSV:
        """Return hue in degrees, followed by saturation and HSV value."""
        h, sat, value = colorsys.rgb_to_hsv(
            *(channel / BYTE_MAX for channel in self.rgb)
        )
        return h * FULL_TURN, sat, value

    def with_alpha(self, alpha: float) -> Color:
        """Return the same RGB with new opacity."""
        return replace(self, alpha=alpha)

    def shift_hue(self, degrees: float) -> Color:
        """Rotate the hue while retaining HSL saturation, lightness, and opacity."""
        hue, sat, light = self.to_hsl()
        return Color.from_hsl(hue + degrees, sat, light, self.alpha)

    def saturate(self, amount: float) -> Color:
        """Add to HSL saturation, accepting negative amounts for desaturation."""
        hue, sat, light = self.to_hsl()
        return Color.from_hsl(hue, _clamp(sat + _finite(amount)), light, self.alpha)

    def lighten(self, amount: float) -> Color:
        """Add to HSL lightness, preserving opacity."""
        hue, sat, light = self.to_hsl()
        return Color.from_hsl(hue, sat, _clamp(light + _finite(amount)), self.alpha)

    def darken(self, amount: float) -> Color:
        """Subtract from HSL lightness, preserving opacity."""
        return self.lighten(-amount)

    def brightness(self, factor: float) -> Color:
        """Scale HSV value and clamp bright highlights."""
        factor = _finite(factor)
        if factor < 0:
            raise ValueError("Brightness factor must be nonnegative")
        hue, sat, value = self.to_hsv()
        return Color.from_hsv(hue, sat, _clamp(value * factor), self.alpha)

    def mix(self, other: ColorInput, amount: float) -> Color:
        """Interpolate the straight sRGB channels and opacity toward another color."""
        red, green, blue, alpha = as_color(other).rgba
        t = _unit(amount)
        return Color(
            round(self.red + (red - self.red) * t),
            round(self.green + (green - self.green) * t),
            round(self.blue + (blue - self.blue) * t),
            self.alpha + (alpha - self.alpha) * t,
        )


type ColorInput = Color | RGB | RGBA


def as_color(value: ColorInput) -> Color:
    """Normalize a Color, RGB tuple, or RGBA tuple to an immutable Color."""
    if isinstance(value, Color):
        return value
    if len(value) == 3:
        return Color(*value)
    return Color(*value)


@dataclass(frozen=True)
class Gradient:
    """A piecewise linear palette with increasing stops between zero and one."""

    stops: tuple[tuple[float, Color], ...]

    def __post_init__(self) -> None:
        """Validate that neighboring palette stops define nonzero intervals."""
        positions = tuple(_unit(at) for at, _ in self.stops)
        if len(positions) < 2 or any(
            a >= b for a, b in zip(positions, positions[1:], strict=False)
        ):
            raise ValueError("A gradient needs at least two strictly increasing stops")

    @classmethod
    def from_colors(cls, *colors: ColorInput) -> Gradient:
        """Space two or more supplied colors evenly from zero to one."""
        if len(colors) < 2:
            raise ValueError("A gradient needs at least two colors")
        return cls(
            tuple(
                (i / (len(colors) - 1), as_color(color))
                for i, color in enumerate(colors)
            )
        )

    def sample(self, value: float) -> Color:
        """Return a scalar color, holding the outermost stops beyond the range."""
        value = _finite(value)
        for (start, lower), (end, upper) in zip(
            self.stops, self.stops[1:], strict=False
        ):
            if value <= end:
                return lower.mix(upper, _clamp((value - start) / (end - start)))
        return self.stops[-1][1]

    def planes(
        self, values: ArrayLike
    ) -> tuple[NDArray[np.uint8], NDArray[np.float32]]:
        """Map a NumPy field to an RGB plane and a separate opacity plane."""
        field = np.asarray(values, dtype=np.float64)
        if not np.isfinite(field).all():
            raise ValueError("Gradient inputs must be finite")
        positions, colors = zip(*self.stops, strict=True)
        red, green, blue, alpha = zip(*(color.rgba for color in colors), strict=True)
        rgb = np.stack(
            [np.interp(field, positions, plane) for plane in (red, green, blue)],
            axis=-1,
        )
        return np.rint(rgb).astype(np.uint8), np.interp(field, positions, alpha).astype(
            np.float32
        )


TRANSPARENT = Color(0, 0, 0, 0)
BLACK = Color(0, 0, 0)
WHITE = Color(255, 255, 255)
GRAY = Color(128, 128, 128)
SILVER = Color(192, 192, 192)
RED = Color(255, 0, 0)
CRIMSON = Color(220, 20, 60)
ORANGE = Color(255, 165, 0)
GOLD = Color(255, 215, 0)
YELLOW = Color(255, 255, 0)
GREEN = Color(0, 128, 0)
LIME = Color(0, 255, 0)
FOREST_GREEN = Color(34, 139, 34)
TEAL = Color(0, 128, 128)
TURQUOISE = Color(64, 224, 208)
CYAN = Color(0, 255, 255)
SKY_BLUE = Color(135, 206, 235)
BLUE = Color(0, 0, 255)
NAVY = Color(0, 0, 128)
INDIGO = Color(75, 0, 130)
VIOLET = Color(238, 130, 238)
MAGENTA = Color(255, 0, 255)
PINK = Color(255, 192, 203)
CORAL = Color(255, 127, 80)
BROWN = Color(165, 42, 42)
COPPER = Color(184, 115, 51)
WHEAT = Color(245, 222, 179)
IVORY = Color(255, 255, 240)
NAMED_COLORS = MappingProxyType(
    {
        "transparent": TRANSPARENT,
        "black": BLACK,
        "white": WHITE,
        "gray": GRAY,
        "silver": SILVER,
        "red": RED,
        "crimson": CRIMSON,
        "orange": ORANGE,
        "gold": GOLD,
        "yellow": YELLOW,
        "green": GREEN,
        "lime": LIME,
        "forest_green": FOREST_GREEN,
        "teal": TEAL,
        "turquoise": TURQUOISE,
        "cyan": CYAN,
        "sky_blue": SKY_BLUE,
        "blue": BLUE,
        "navy": NAVY,
        "indigo": INDIGO,
        "violet": VIOLET,
        "magenta": MAGENTA,
        "pink": PINK,
        "coral": CORAL,
        "brown": BROWN,
        "copper": COPPER,
        "wheat": WHEAT,
        "ivory": IVORY,
    }
)


def named(name: str) -> Color:
    """Look up a palette color, allowing spaces or hyphens in compound names."""
    key = name.strip().casefold().replace("-", "_").replace(" ", "_")
    if key == "grey":
        key = "gray"
    if key not in NAMED_COLORS:
        raise ValueError(f"Unknown color {name!r}")
    return NAMED_COLORS[key]
