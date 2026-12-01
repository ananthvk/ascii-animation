"""Animate rainfall, pond disturbances, drifting mist, and small wildlife."""

from dataclasses import dataclass
from math import ceil, cos, sin, tau

import numpy as np

from ascii_animation import Frame, GlyphSize, Ink, Layout, Point, RandomSource

from .plants import RUNOFF_FALL_FRACTION, RUNOFF_ROLL_FRACTION, Field, Leaf, Patch

DESIGN_WIDTH = 160
DESIGN_HEIGHT = 68
SHORELINE = 30.7
PERIOD_SECONDS = 24
RAIN_COUNT = 1400
IMPACT_COUNT = 55
RAIN_COLOR = (192, 225, 216)
RIPPLE_COLOR = (143, 189, 173)
MIST_COLOR = (159, 187, 174)
FALL_START = -5.5
RAIN_FINE_LENGTH = 0.85
RAIN_STREAK_LENGTH = 3.0
RAIN_STREAK_STYLE = GlyphSize(bold=True)
RAIN_NEAR_COLOR = (206, 228, 215)
LANTERN_CENTER = (129.7, 25.35)
LANTERN_GLOW = (245, 181, 103)
OPEN_WATER_IMPACTS = ((38, 53), (61, 60), (70, 64), (117, 57.5), (121, 65))


@dataclass(frozen=True)
class Impact:
    """A repeating raindrop that lands in the visible water."""

    point: Point
    offset: float
    passes: int
    radius: float
    splash: bool


@dataclass(frozen=True)
class Weather:
    """Hold seeded rainfall paths and their corresponding water impacts."""

    paths: Field
    impacts: tuple[Impact, ...]


def make_weather(random: RandomSource) -> Weather:
    """Seed the continuous rainfall once, with a few visible impacts."""
    rng = random.numpy("monsoon")
    x = rng.uniform(0, DESIGN_WIDTH, RAIN_COUNT)
    y = rng.uniform(SHORELINE + 0.5, DESIGN_HEIGHT + 1, RAIN_COUNT)
    offset = rng.random(RAIN_COUNT)
    passes = rng.integers(13, 36, RAIN_COUNT)
    brightness = rng.uniform(0.07, 0.30, RAIN_COUNT)
    streak = rng.integers(0, 7, RAIN_COUNT) == 0
    broad = len(OPEN_WATER_IMPACTS)
    x[:broad], y[:broad] = np.asarray(OPEN_WATER_IMPACTS).T
    passes[:broad] = rng.integers(9, 14, broad)
    brightness[:broad] = rng.uniform(0.31, 0.42, broad)
    streak[:broad] = True
    paths = np.vstack((x, y, offset, passes, brightness, streak))
    impacts = tuple(
        Impact(
            (float(x[i]), float(y[i])),
            float(offset[i]),
            int(passes[i]),
            float(rng.uniform(7.2, 8.8) if i < broad else rng.uniform(2.4, 4.8)),
            i < broad or i % 7 == 0,
        )
        for i in range(IMPACT_COUNT)
    )
    return Weather(
        np.frombuffer(paths.tobytes(), dtype=np.float64).reshape(paths.shape), impacts
    )


def draw_rain(frame: Frame, layout: Layout, weather: Weather, cycle: float) -> None:
    """Sample vertical strokes with lengths that hold up on dense grids."""
    x, end, offset, passes, brightness, streak = weather.paths
    age = (cycle * passes + offset) % 1
    y = FALL_START + age * (end - FALL_START)
    col = np.clip((x * layout.cols / DESIGN_WIDTH).astype(int), 0, layout.cols - 1)
    rows_per_unit = layout.rows / layout.design_rows
    tip = y * rows_per_unit + 0.5
    row = np.floor(tip).astype(int)
    length = np.where(streak > 0, RAIN_STREAK_LENGTH, RAIN_FINE_LENGTH) * rows_per_unit
    tail = tip - length
    fade = np.minimum(1, (end - y) / 3.5)
    light = np.where(streak > 0, 0.15 + 1.76 * brightness, brightness) * fade
    glyph = np.where(streak > 0, "|", "'")
    for distance in range(ceil(RAIN_STREAK_LENGTH * rows_per_unit) + 1):
        yy = row - distance
        weight = np.minimum(tip, yy + 1) - np.maximum(tail, yy)
        taper = np.clip((yy + 0.5 - tail) / length, 0, 1)
        coverage = weight * light * (0.45 + 0.55 * taper)
        visible = (yy >= 0) & (yy < frame.rows) & (coverage > 0.021)
        cells = yy[visible] * frame.cols + col[visible]
        opacity = coverage[visible].astype(frame.fa.dtype)
        np.maximum.at(frame.fa, cells, opacity)
        strongest = opacity == frame.fa[cells]
        frame.glyph[cells[strongest]] = glyph[visible][strongest]
    frame.fg[frame.fa > 0] = RAIN_COLOR
    frame.glyph_sizes.update(
        (int(cell), RAIN_STREAK_STYLE)
        for cell in np.flatnonzero((frame.glyph == "|") & (frame.fa > 0.16))
    )


def ripple(
    frame: Frame,
    layout: Layout,
    point: Point,
    age: float,
    radius: float,
    strength: float,
) -> None:
    """Draw a thin expanding ring foreshortened by water depth."""
    reach = 0.22 + radius * age
    perspective = 0.18 + 0.11 * (point[1] - SHORELINE) / (DESIGN_HEIGHT - SHORELINE)
    patch = Patch.around(layout, point, (reach + 1, reach * perspective + 1))
    length = np.hypot(patch.x, patch.y / perspective)
    fade = min(1, 0.44 + age * 13) * (1 - age) ** 1.05
    band = np.exp(-(((length - reach) / 0.78) ** 2))
    broken = 0.66 + 0.34 * np.cos(2.61 * patch.x + point[0]) ** 2
    opacity = band * strength * fade * broken
    visible = (opacity > 0.053) & (opacity > frame.fa[patch.indices])
    cells = patch.indices[visible]
    frame.fa[cells] = opacity[visible]
    frame.fg[cells] = RIPPLE_COLOR
    end_glyph = np.where(patch.x < 0, "(", ")") if reach > 3 else "~"
    glyphs = np.where(np.abs(patch.x) > 0.83 * reach, end_glyph, "-")
    frame.glyph[cells] = np.broadcast_to(glyphs, visible.shape)[visible]


def disturb_water(
    frame: Frame,
    layout: Layout,
    weather: Weather,
    cycle: float,
    leaves: tuple[Leaf, ...],
) -> None:
    """Sync rings and small splashes with falling rain and leaf runoff."""
    for impact in weather.impacts:
        progress = (cycle * impact.passes + impact.offset) % 1
        ripple(frame, layout, impact.point, progress, impact.radius, 0.61)
        if impact.splash:
            if progress > 0.19:
                ripple(
                    frame,
                    layout,
                    impact.point,
                    (progress - 0.19) / 0.81,
                    impact.radius * 0.86,
                    0.43,
                )
            elif progress < 0.15:
                x, y = impact.point
                lift = 1.55 * sin(progress * 19)
                frame.put(
                    *layout.cell(x, y - lift),
                    Ink("*", RAIN_NEAR_COLOR, fg_alpha=0.68 * (1 - progress / 0.15)),
                )

    for leaf in leaves:
        (x, y), target, progress = leaf.runoff(cycle)
        if progress < RUNOFF_ROLL_FRACTION:
            continue
        if progress < RUNOFF_FALL_FRACTION:
            fall = (progress - RUNOFF_ROLL_FRACTION) / (
                RUNOFF_FALL_FRACTION - RUNOFF_ROLL_FRACTION
            )
            frame.put(
                *layout.cell(x + (target[0] - x) * fall, y + (target[1] - y) * fall**2),
                Ink(":", RAIN_NEAR_COLOR, fg_alpha=0.69),
            )
        else:
            age = (progress - RUNOFF_FALL_FRACTION) / (1 - RUNOFF_FALL_FRACTION)
            ripple(frame, layout, target, age, 3.2, 0.49)


def drift_on_water(frame: Frame, layout: Layout, phase: float) -> None:
    """Carry individual petals and a few faint insect rings over open water."""
    petals = (
        (16, 52, 0.2),
        (39, 59, 2.7),
        (58, 64, 3.9),
        (60, 47, 0.8),
        (115, 52.5, 4.1),
        (116, 62.5, 2.6),
        (128, 59, 1.7),
        (148, 48, 3.3),
    )
    for x, y, offset in petals:
        drift = phase + offset
        a = x + 2.35 * sin(drift) + 0.45 * cos(2 * drift)
        b = y + 0.77 * cos(drift)
        bright = 0.63 + 0.14 * sin(2 * drift)
        frame.put(
            *layout.cell(a, b), Ink(",", (195, 133, 146), (68, 53, 58), bright, 0.65)
        )
        frame.put(
            *layout.cell(a + 0.9, b), Ink("'", (236, 180, 178), fg_alpha=bright * 0.75)
        )

    for x, y, offset in ((56, 39, 0.24), (82, 47, 0.74), (117, 55, 0.41)):
        point = (x + 1.45 * cos(2 * phase + offset), y + 0.58 * sin(2 * phase))
        age = (3 * phase / tau + offset) % 1
        ripple(frame, layout, point, age, 2.84, 0.32)
        frame.put(*layout.cell(*point), Ink(".", (132, 159, 136), fg_alpha=0.48))


def draw_dragonflies(frame: Frame, layout: Layout, phase: float) -> None:
    """Let slender dragonflies hover briefly and vanish into the leaves."""
    for x, y, offset in ((68.0, 36.0, 1.2), (114.0, 44.0, 3.9)):
        wingbeat = phase + offset
        visibility = max(0.0, sin(wingbeat)) ** 1.7
        if visibility < 0.06:
            continue
        cx = x + 4.0 * cos(wingbeat) + 0.65 * sin(7 * wingbeat)
        cy = y + 1.1 * sin(3 * wingbeat)
        angle = 0.82 * cos(109 * wingbeat)
        body = Ink("=", (204, 186, 132), fg_alpha=visibility * 0.83)
        wing = Ink(
            "/" if angle > 0 else "\\", (179, 212, 192), fg_alpha=visibility * 0.71
        )
        frame.put(*layout.cell(cx - 0.82, cy - angle), wing)
        frame.put(*layout.cell(cx + 0.82, cy + angle), wing)
        frame.put(*layout.cell(cx, cy), body)


def shade_shore(frame: Frame, layout: Layout, phase: float) -> None:
    """Distort reflected architecture and lay a drifting veil over the far pond."""
    x, y = layout.mesh()
    row, col = np.ogrid[: frame.rows, : frame.cols]
    water = np.clip((y - SHORELINE) / 3.0, 0, 1)
    disturbance = water * (
        0.57 * np.sin(2.61 * y + 9 * phase)
        + 0.43 * np.sin(0.13 * x + 1.1 * y - 6 * phase)
    )
    source = np.clip(col + disturbance, 0, frame.cols - 1)
    left = np.floor(source).astype(np.intp)
    right = np.minimum(left + 1, frame.cols - 1)
    fraction = (source - left)[..., None]
    nearest = (row * frame.cols + np.rint(source).astype(np.intp)).ravel()
    frame.fa[:] = frame.fa[nearest]
    frame.glyph[:] = frame.glyph[nearest]
    # Interpolate the color planes for slower, less quantized water movement.
    l_index, r_index = row * frame.cols + left, row * frame.cols + right
    mist_belly = 37.0 + 0.9 * np.sin(x / 19 + phase)
    mist_width = 0.55 + 0.45 * np.sin(x / 18 + 0.8 * np.cos(phase))
    wisps = np.exp(-(((y - mist_belly) / 2.6) ** 2)) * mist_width
    distant = np.exp(-(((y - 26.0) / 4.5) ** 2) - ((x - 108) / 36) ** 2)
    veil = (0.23 * wisps + distant * (0.086 + 0.043 * sin(phase)))[..., None]
    lx, ly = LANTERN_CENTER
    lantern = np.exp(-(((x - lx) / 2.0) ** 2) - ((y - ly) / 1.35) ** 2)[..., None]
    glow = lantern * (0.22 + 0.02 * sin(2 * phase))
    for plane in (frame.fg, frame.bg):
        rippled = plane[l_index] * (1 - fraction) + plane[r_index] * fraction
        misted = rippled * (1 - veil) + np.asarray(MIST_COLOR) * veil
        plane[:] = (misted * (1 - glow) + np.asarray(LANTERN_GLOW) * glow).reshape(
            -1, 3
        )
