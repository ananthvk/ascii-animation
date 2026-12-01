"""Periodic water, mist, and wind drawn in valley design units."""

from dataclasses import dataclass
from math import sin, tau

import numpy as np

from ascii_animation import RandomSource

from .landscape import FALL_FOOT, MOON, NEAR_BANK, OUTCROP, pool_mask
from .painting import Canvas, Point, profile, tint, unit

SECONDS = 24

CANOPY_TIPS = (
    (10, 14.8),
    (21, 10.8),
    (28, 12.1),
    (36, 8.9),
    (42.2, 10.1),
    (55.4, 11.2),
    (61, 14.3),
    (67.1, 17.6),
    (72.6, 20.4),
    (75.6, 24.6),
    (58.1, 28.9),
    (45.4, 30.3),
    (20, 31.3),
    (3.8, 29),
)
TUFT_BEDS = (
    (0, 56, 8, 62),
    (4, 64, 16, 68),
    (20, 65, 33, 68),
    (32, 59, 41, 66),
    (54, 58, 65, 68),
    (67, 62, 85, 68),
    (87, 54.8, 96, 60),
    (90, 63, 107, 68),
    (113, 65, 135, 68),
    (138, 65, 151, 68),
    (164, 62, 180, 68),
    (172, 57, 180, 61),
)
REEDS = ((91, 55), (98, 58.5), (115, 62.3), (143, 63.7), (170, 60), (176, 56.6))


@dataclass(frozen=True)
class Blade:
    """A blade in a shared gust, with its own bend and brightness."""

    root: Point
    height: float
    lean: float
    offset: float
    light: int


@dataclass(frozen=True)
class Drop:
    """A looping droplet leaving the waterfall in a shallow arc."""

    delay: float
    drift: float
    lift: float
    glint: float


@dataclass(frozen=True)
class Weather:
    """Seeded detail that stays fixed across renders and resizes."""

    blades: tuple[Blade, ...]
    drops: tuple[Drop, ...]


def weather_from(random: RandomSource) -> Weather:
    """Select blades in discrete beds and droplets near the plunge point."""
    grass = random.stream("grass")
    splash = random.stream("splash")
    blades = []
    for left, top, right, bottom in TUFT_BEDS:
        for _ in range(grass.randrange(5, 13)):
            root = grass.uniform(left, right), grass.uniform(top, bottom)
            blades.append(
                Blade(
                    root,
                    grass.uniform(0.5, 1.7),
                    grass.uniform(-0.55, 0.52),
                    grass.random(),
                    grass.randrange(52, 106),
                )
            )
    for x, y in REEDS:
        for offset in (-1.6, -0.4, 0.7, 1.5):
            blades.append(
                Blade(
                    (x + offset, y),
                    grass.uniform(1.5, 3.15),
                    grass.uniform(-0.5, 0.96),
                    grass.random(),
                    grass.randrange(68, 114),
                )
            )
    drops = tuple(
        Drop(
            splash.random(),
            splash.uniform(-13, 12),
            splash.uniform(1.1, 3.8),
            splash.uniform(0.45, 1),
        )
        for _ in range(29)
    )
    return Weather(tuple(blades), drops)


def draw_mist(art: Canvas, phase: float) -> None:
    """Slide faint, tapered wisps across the mountain saddle and the far bank."""
    x, y = art.x, art.y
    for cx, cy, width, height, speed, offset in (
        (107, 32.1, 13, 1.48, 2, 0.4),
        (114, 33.1, 16, 1.2, -1, 2.1),
        (112, 47.4, 18, 0.92, 2, 1.4),
        (151, 48.3, 23, 1.17, 2, 2.6),
    ):
        drift = phase * speed + offset
        u = x - cx
        wave = cy + 0.57 * np.sin(u * 0.12 - drift)
        envelope = unit(1 - (u / width) ** 2 - ((y - wave) / height) ** 2)
        threads = 0.5 + 0.5 * np.cos(0.65 * u + 4.1 * y - drift)
        vapor = envelope * (0.23 + 0.77 * threads**1.8)
        glyph = np.where(vapor > 0.68, "-", ".")
        art.paint(
            vapor > 0.35 + 0.18 * art.grain,
            glyph,
            tint((63, 86, 114), (140, 168, 182), 0.82 * vapor),
        )


def draw_pool(art: Canvas, phase: float) -> None:
    """Cross low wave arcs with segmented horizontal moonlight."""
    x, y = art.x, art.y
    pool = pool_mask(art) & (y < profile(x, NEAR_BANK) - 0.86)
    dx, dy = x - FALL_FOOT[0], y - FALL_FOOT[1]
    plunge_rings = np.cos(0.70 * np.hypot(dx * 0.44, dy * 2.1) - phase * 13)
    shore_rings = np.cos(0.52 * np.hypot((x - 105) * 0.35, (y - 53) * 2.7) - phase * 5)
    interference = unit(0.51 + 0.4 * plunge_rings + 0.16 * shore_rings)
    fragments = np.cos(x * 0.42 + y * 1.46 + 0.43 * np.sin(phase * 3 - y))
    surface = pool & (interference > 0.86) & (fragments > -0.16)
    light = 0.42 * interference + 0.3 * np.exp(-abs(dx) / 22 - abs(dy) / 10)
    art.paint(
        surface,
        np.where(fragments > 0.42, "-", "~"),
        tint((46, 72, 104), (103, 149, 179), light),
    )

    depth = unit((y - 48.8) / 12.5)
    trail = np.sin(y * 2.31 + 0.48 * sin(phase * 4)) * (0.85 + 2.5 * depth)
    width = 5.8 + 13.5 * depth
    reflection = unit(1 - abs(x - MOON[0] - trail) / width)
    crests = np.cos(y * 3.12 + 0.47 * plunge_rings - phase * 5)
    fragments = 0.5 + 0.5 * np.cos(x * 0.73 - y * 0.88 + phase * 2)
    gleam = (
        reflection
        * (0.47 + crests * 0.30 + interference * 0.26)
        * (0.47 + 0.53 * fragments)
    )
    glints = pool & (gleam > 0.22 + 0.13 * art.grain)
    art.paint(
        glints,
        np.where(gleam > 0.52, "=", np.where(fragments > 0.34, "-", "~")),
        tint((70, 109, 148), (224, 241, 234), unit(gleam * 1.59)),
        tint((15, 34, 56), (81, 123, 151), gleam * 0.48),
    )

    wake = pool & (abs(dx) < 17) & (dy < 4.6)
    shiver = interference * unit(1 - abs(dx) / 17 - dy / 6.5)
    art.paint(
        wake & (shiver > 0.3 + 0.2 * art.grain),
        np.where(shiver > 0.52, "=", "~"),
        tint((96, 142, 163), (211, 236, 233), shiver),
    )


def draw_waterfall(art: Canvas, phase: float, weather: Weather) -> None:
    """Send narrow strands around a dark rock into a low fan of spray."""
    x, y = art.x, art.y
    descent = y - 30.8
    center = 138.05 + 0.78 * np.sin(descent * 0.28 - 0.5)
    spread = np.exp(-(((y - 38.8) / 2.75) ** 2))
    width = 1.72 + 0.58 * np.exp(-(((y - 47.5) / 2.7) ** 2))
    left = abs(x - center + 1.85 * spread) / (width - 0.53 * spread)
    right = abs(x - center - 2.28 * spread) / width
    inner = np.minimum(left, right)
    outcrop = art.polygon(OUTCROP)
    flow = (descent >= -0.15) & (y < FALL_FOOT[1]) & (inner < 1) & ~outcrop
    stream = np.cos(y * 1.47 - phase * 31 + x * 0.62)
    thread = np.cos(y * 2.25 - phase * 43 - x * 1.51)
    glow = unit(0.92 - 0.28 * inner + 0.16 * stream + 0.13 * thread)
    marks = np.where(glow > 0.90, "#", np.where(glow > 0.58, "|", ":"))
    art.paint(
        flow,
        marks,
        tint((88, 137, 183), (245, 252, 244), glow),
        tint((24, 50, 73), (167, 207, 222), glow * 0.8),
    )
    rock_light = unit((40.8 - y + 0.42 * (x - 139)) / 3.8)
    art.paint(
        outcrop,
        art.marks(" .:;/#", art.grain * 1.9 + rock_light * 4),
        tint((43, 61, 78), (147, 166, 179), rock_light),
        tint((12, 24, 35), (75, 92, 105), rock_light),
    )
    art.stroke(((135.1, 38.7), (137.5, 38.1), (139.4, 37.3)), (133, 155, 171))
    art.stroke(((132.2, 31.4), (135.6, 30.8), (138.8, 30.5)), (163, 196, 211))

    px, py = FALL_FOOT
    lift = art.ellipse((px, py - 0.1), (13.0, 2.5))
    billow = np.cos(x * 1.06 + y * 1.41 + phase * 11) * 0.25
    plume = unit(1.12 - lift + billow)
    foam = (plume > 0.45 + 0.36 * art.grain) & (y >= 46)
    art.paint(
        foam,
        np.where(plume > 0.86, "~", np.where(plume > 0.72, ":", ".")),
        tint((79, 118, 151), (219, 242, 242), plume * 0.98),
    )
    foam_light = unit(plume * 0.82) * np.exp(-(((y - py) / 1.28) ** 2))
    art.wash(foam_light > 0.18, tint((14, 34, 54), (104, 147, 170), foam_light))
    for drop in weather.drops:
        travel = (phase / tau * 9 + drop.delay) % 1
        arc = 4 * travel * (1 - travel)
        strength = arc**1.25 * drop.glint
        if strength > 0.13:
            dx = drop.drift * travel
            dy = -drop.lift * arc + travel * 0.65
            light = round(69 + 140 * strength)
            art.dot(
                (px + dx, py + dy),
                "+" if strength > 0.84 else ".",
                (light, light + 17, light + 24),
            )


def draw_breeze(art: Canvas, phase: float, weather: Weather) -> None:
    """Move small edge clusters and let gusts travel through grass beds."""
    for index, (x, y) in enumerate(CANOPY_TIPS):
        drift = sin(phase * (2 + index % 3) - x * 0.47)
        for offset, glyph in ((-1.0, ","), (0, "'"), (1.5, ".")):
            light = round(72 + 14 * drift - 9 * abs(offset))
            art.dot(
                (x + offset + drift * 0.7, y + sin(drift + offset) * 0.55),
                glyph,
                (light - 7, light + 15, light + 4),
            )
    for blade in weather.blades:
        x, y = blade.root
        gust = (0.5 + 0.5 * sin(phase * 4 - x * 0.18 + blade.offset)) ** 3
        tremor = 0.11 * sin(phase * 7 + blade.offset * tau)
        lean = blade.lean + 0.8 * gust + tremor
        for step in (0.55, 1.0) if blade.height > 1.8 else (1.0,):
            glyph = "/" if lean > 0.38 else "\\" if lean < -0.25 else "'"
            light = round(blade.light * (0.8 + 0.2 * gust) * (0.65 + 0.35 * step))
            art.dot(
                (x + lean * step, y - blade.height * step),
                glyph,
                (light - 17, light + 17, light + 2),
            )


def draw_motion(art: Canvas, phase: float, weather: Weather) -> None:
    """Draw time-dependent accents over their respective fixed surfaces."""
    draw_pool(art, phase)
    draw_mist(art, phase)
    draw_waterfall(art, phase, weather)
    draw_breeze(art, phase, weather)
