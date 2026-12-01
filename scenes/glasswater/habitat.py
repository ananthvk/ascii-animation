"""Paint the refracted water, slate ledges, garden plants, and air columns."""

from dataclasses import dataclass
from math import sin, tau

import numpy as np

from ascii_animation import Frame, Ink, Layout, RandomSource
from ascii_animation.graphics import ellipse, polyline
from ascii_animation.layout import Point

from .ink import Field, Patch, mix
from .swimming import BED, HEIGHT, SURFACE, WIDTH

WATER_RAMP = np.asarray(tuple(" .,:;+"), dtype="U1")
STONE_RAMP = np.asarray(tuple(".,:;-+=*#"), dtype="U1")
SAND_RAMP = np.asarray(tuple(" .,:;~"), dtype="U1")
FILAMENT_INK = Ink("/", (116, 187, 147), fg_alpha=0.85)


@dataclass(frozen=True)
class Rock:
    """A lit, rough stone set into the aquarium bed."""

    center: Point
    radius: Point
    phase: float
    hue: float = 0


LEDGES = (
    Rock((2, 47), (23, 12), 0.3),
    Rock((19, 53), (19, 7), 2.2, 0.35),
    Rock((176, 44), (20, 14), 0.8),
    Rock((159, 52), (25, 8), 3.8, 0.5),
    Rock((75, 55), (14, 5), 1.3, 0.7),
    Rock((91, 56), (10, 3.6), 3.1, 0.5),
    Rock((116, 56), (9, 3.0), 4.1, 0.25),
)


@dataclass(frozen=True)
class Plant:
    """A rooted cluster with leaves distributed along a swaying stalk."""

    x: float
    y: float
    height: float
    lean: float
    spread: float
    phase: float
    palette: int


REAR_PLANTS = (
    Plant(12, 57, 33, -6, 10, 1.0, 1),
    Plant(24, 55, 39, 3, 10, 4.0, 0),
    Plant(34, 57, 23, 5, 9, 2.5, 2),
    Plant(149, 57, 25, -6, 9, 0.8, 2),
    Plant(163, 57, 40, -3, 10, 2.1, 1),
    Plant(175, 59, 34, -3, 12, 5.8, 0),
)
FRONT_PLANTS = (
    Plant(6, 63, 28, 3, 10, 0.3, 0),
    Plant(18, 62, 20, -2, 10, 1.1, 2),
    Plant(43, 63, 13, 3, 7, 4.6, 1),
    Plant(132, 65, 15, -4, 9, 4.3, 2),
    Plant(148, 62, 18, -4, 10, 5.1, 1),
    Plant(172, 64, 25, 5, 11, 0.2, 0),
)
LEAF_COLORS = (
    ((19, 77, 61), (62, 184, 109), (141, 222, 123)),
    ((10, 72, 77), (39, 169, 153), (117, 225, 192)),
    ((65, 47, 81), (160, 88, 154), (234, 153, 178)),
)
CORAL_INKS = (
    Ink("|", (75, 65, 108)),
    Ink("|", (125, 91, 163)),
    Ink("|", (207, 145, 203)),
)
CORAL_FORKS = (
    ((0.0, 0.0), (-0.12, 0.32), (0.03, 0.64), (-0.12, 1.00)),
    ((-0.08, 0.27), (-0.37, 0.51), (-0.47, 0.75), (-0.80, 0.92)),
    ((-0.43, 0.67), (-0.72, 0.70), (-0.90, 0.80)),
    ((-0.47, 0.75), (-0.44, 0.87), (-0.53, 0.97)),
    ((0.01, 0.57), (0.37, 0.71), (0.51, 0.93)),
    ((0.33, 0.69), (0.62, 0.70), (0.80, 0.84)),
    ((0.45, 0.84), (0.34, 0.96), (0.39, 1.08)),
    ((0.0, 0.40), (0.29, 0.48), (0.77, 0.54)),
    ((0.46, 0.50), (0.54, 0.62), (0.64, 0.66)),
    ((-0.09, 0.36), (-0.53, 0.37), (-0.85, 0.47)),
)


@dataclass(frozen=True)
class Bubble:
    """One seed-stable bubble with a staggered rise and cross-current."""

    x: float
    y: float
    offset: float
    size: float
    climbs: int


@dataclass(frozen=True)
class Habitat:
    """Retain static stipple, gravel, and bubble paths for all views."""

    stipple: Field
    gravel: tuple[Rock, ...]
    bubbles: tuple[Bubble, ...]


def make_habitat(layout: Layout, random: RandomSource) -> Habitat:
    """Generate seeded detail from distinct streams for gravel and bubbles."""
    rng = random.stream("gravel")
    gravel = tuple(
        sorted(
            (
                Rock(
                    (rng.uniform(0, WIDTH), y),
                    (size * rng.uniform(1.2, 2.0), size * 0.48),
                    rng.uniform(0, tau),
                    rng.random(),
                )
                for _ in range(67)
                for y in (rng.uniform(BED - 1, HEIGHT + 1),)
                for size in (rng.uniform(0.7, 3.0) * (0.65 + (y - BED) / 18),)
            ),
            key=lambda rock: rock.center[1],
        )
    )
    rng = random.stream("bubbles")
    bubbles = tuple(
        Bubble(
            x + rng.uniform(-spread, spread),
            y + rng.uniform(-2, 2),
            rng.random(),
            rng.uniform(0.25, 1.56),
            rng.choice((2, 3, 4)),
        )
        for x, y, spread, count in ((14, 54, 5, 11), (73, 57, 5, 9), (157, 54, 6, 12))
        for _ in range(count)
    )
    noise = random.numpy("stipple").random((layout.rows, layout.cols))
    noise.setflags(write=False)
    return Habitat(noise, gravel, bubbles)


def water_field(frame: Frame, layout: Layout, phase: float, stipple: Field) -> None:
    """Shade the back wall with slow caustics and the meniscus above it."""
    x, y = layout.mesh()
    depth = np.clip((y - SURFACE) / (BED - SURFACE), 0, 1)
    open_water = np.clip(1 - ((x - WIDTH * 0.51) / 97) ** 2, 0, 1)
    # Travel at different angles through the water as the meniscus moves.
    ray_x = x + y * 0.86 - 2.4 * np.sin(y / 13 + phase)
    rays = (0.5 + 0.5 * np.cos(ray_x / 9.5 + 0.28 * sin(phase * 2))) ** 8
    rays *= (0.5 + 0.5 * np.sin(ray_x / 25 + 0.7)) * (1 - depth) ** 1.8
    light = np.clip((1 - depth) ** 1.8 * (0.42 + 0.36 * open_water) + 0.36 * rays, 0, 1)
    ripples = x + 3.2 * np.sin(y / 3.8 + x / 14 + phase * 2)
    crest_a = np.abs(np.sin(ripples / 8.8 + y / 6.2 + phase))
    crest_b = np.abs(np.sin(ripples / 15 - y / 5.8 - phase))
    shimmer = np.clip(1 - np.minimum(crest_a, crest_b) * 4.5, 0, 1)
    shimmer *= (0.025 + 0.42 * (1 - depth) ** 4) * (0.45 + 0.55 * open_water)
    wall = mix((5, 13, 33), (18, 93, 114), light)
    wall += shimmer[..., None] * (8, 43, 40) + rays[..., None] * (3, 12, 18)
    edge = SURFACE - 0.46 * np.sin(x / 11 - phase * 2) - 0.29 * np.sin(x / 3.8 + phase)
    glints = np.exp(-(((y - edge) / 0.59) ** 2)) * (
        0.62 + 0.38 * (0.5 + 0.5 * np.sin(x / 4.3 + phase * 2))
    )
    above = y < edge
    wall[above] = (5, 13, 28)
    wall += glints[..., None] * (24, 94, 104)
    glyph_level = (stipple > 0.86 - 0.12 * rays).astype(np.intp)
    glyph_level += np.rint(shimmer * (1 + 2.5 * stipple)).astype(np.intp)
    glyph_level += np.rint(glints * (2 + stipple)).astype(np.intp)
    glyphs = WATER_RAMP[glyph_level.clip(0, len(WATER_RAMP) - 1)]
    inks = wall + (8 + shimmer * 23 + 22 * glints)[..., None] * (0.7, 1, 1)
    all_cells = np.ones_like(stipple, dtype=np.bool_)
    Patch(slice(None), slice(None), x, y).paint(frame, all_cells, glyphs, inks, wall)
    frame.fa[:] = (glyphs != " ").ravel()


def sand_field(frame: Frame, layout: Layout, phase: float, stipple: Field) -> None:
    """Draw the sandy shelf with dappled light across the rippled substrate."""
    x, y = layout.mesh()
    edge = BED - 1.2 * np.sin(x / 21) - 0.65 * np.sin(x / 7.3 + 1.4)
    distance = y - edge
    grain = 0.5 + 0.5 * np.sin(y * 1.52 + x / 5 + np.sin(x / 8) * 2.3)
    wave = np.sin(x / 6 - y / 2.8 + phase * 2) + np.sin(x / 13 + y - phase)
    caustic = np.clip((wave - 0.65) / 1.35, 0, 1) ** 2
    depth = np.clip(distance / 8, 0, 1)
    light = (0.26 + grain * 0.16 + caustic * 0.26 + stipple * 0.23) * (
        0.52 + 0.48 * depth
    )
    light *= 0.61 + 0.39 * np.exp(-(((x - WIDTH * 0.48) / 64) ** 2))
    glyph = SAND_RAMP[np.rint(light * 6).astype(np.intp).clip(0, len(SAND_RAMP) - 1)]
    ground = mix((17, 24, 44), (111, 112, 91), light)
    ink = mix((28, 37, 60), (190, 177, 129), light)
    Patch(slice(None), slice(None), x, y).paint(
        frame, distance >= 0, glyph, ink, ground
    )


def draw_rock(frame: Frame, layout: Layout, rock: Rock, phase: float) -> None:
    """Shade a fractured rock with a lit top and a deep blue underside."""
    x, y = rock.center
    rx, ry = rock.radius
    patch = Patch.around(layout, rock.center, (rx * 1.2, ry * 1.2))
    u, v = (patch.x - x) / rx, (patch.y - y) / ry
    noise = 0.10 * np.sin(5 * u + v * 4 + rock.phase) + 0.06 * np.cos(
        u * 9 - v * 7 + rock.phase
    )
    distance = np.abs(u + 0.10 * v) ** 1.8 + np.abs(v) ** 1.6
    solid = distance < 1 + noise
    strata = (0.5 + 0.5 * np.sin(v * 13 + 3 * u + rock.phase)) ** 6
    facet = 0.5 + 0.5 * np.sin(3 * u - 8 * v + rock.phase)
    caustic = np.clip(np.sin(patch.x / 7 - patch.y / 4 + phase * 2) - 0.2, 0, 1)
    light = np.clip(0.48 - 0.42 * v - 0.21 * u + 0.17 * facet + noise, 0, 1)
    light *= 0.75 + 0.25 * caustic
    highlight = np.clip(0.75 * light + strata * 0.20, 0, 1)
    warm = rock.hue
    ink = mix((19, 30, 55), (66 + 42 * warm, 129, 140 - 40 * warm), highlight)
    paper = mix((10, 19, 37), (50 + 38 * warm, 86, 106 - 30 * warm), light)
    glyph = STONE_RAMP[np.rint(highlight * (len(STONE_RAMP) - 1)).astype(np.intp)]
    patch.paint(frame, solid, glyph, ink, paper)


def leaf_blade(
    frame: Frame, layout: Layout, root: Point, tip: Point, width: float, palette: int
) -> None:
    """Draw a lanceolate leaf with a curved vein and two illuminated faces."""
    x, y = root
    dx, dy = tip[0] - x, tip[1] - y
    length = (dx**2 + dy**2) ** 0.5
    center = x + 0.5 * dx, y + 0.5 * dy
    patch = Patch.around(layout, center, (abs(dx) / 2 + width, abs(dy) / 2 + width))
    u, v = patch.x - x, patch.y - y
    along = (u * dx + v * dy) / length**2
    bend = np.sin(np.pi * along.clip(0, 1))
    cross = (u * -dy + v * dx) / length - 0.23 * width * bend
    span = width * bend**0.82 * (1.23 - 0.45 * along)
    inside = (along > 0) & (along < 1) & (abs(cross) < span)
    side = np.clip(cross / np.maximum(0.05, span), -1, 1)
    dark, green, tip_ink = LEAF_COLORS[palette]
    light = np.clip(0.42 + side * 0.32 + along * 0.26, 0, 1)
    body = mix(dark, green, light)
    vein = abs(cross) < 0.36
    ink = mix(body, tip_ink, np.where(vein, 0.67, 0.13 + light * 0.22))
    paper = body * np.asarray((0.46, 0.55, 0.59))
    slant = "/" if dx * dy < 0 else "\\"
    glyph = np.where(
        vein, slant, np.where(side > 0.65, ":", np.where(light > 0.66, "+", ";"))
    )
    patch.paint(frame, inside, glyph, ink, paper)


def draw_plant(
    frame: Frame, layout: Layout, plant: Plant, phase: float, *, foreground: bool
) -> None:
    """Fan leaves from articulated stems moving in the same slow current."""
    sway = plant.phase
    stalk = tuple(
        (
            plant.x
            + plant.lean * fraction
            + 3.45 * fraction**1.65 * sin(phase * 2 - fraction * 2.8 + sway),
            plant.y - plant.height * fraction,
        )
        for fraction in (0, 0.20, 0.34, 0.48, 0.62, 0.76, 0.90, 1.0)
    )
    for i, root in enumerate(stalk[1:-1]):
        fraction = i / 6
        side = -1 if i % 2 else 1
        width = (0.85 if foreground else 0.75) + (1 - fraction) * 1.2
        reach = plant.spread * (1 - fraction * 0.55)
        wave = sin(phase * 2 + sway - i * 0.58)
        tip = root[0] + side * reach + 1.6 * wave, root[1] - (4.6 + width + fraction)
        leaf_blade(frame, layout, root, tip, width, plant.palette)
        if i % 2 == 0:
            tip = root[0] - side * reach * 0.76 + wave, root[1] - (6.5 + width)
            leaf_blade(frame, layout, root, tip, width * 0.82, plant.palette)
    leaf_blade(frame, layout, stalk[-2], stalk[-1], 1.39, plant.palette)
    green = LEAF_COLORS[plant.palette][1]
    ink = Ink("|", green, fg_alpha=0.85)
    polyline(frame, [layout.point(*point) for point in stalk], ink, directional=True)


def draw_grass(frame: Frame, layout: Layout, phase: float, foreground: bool) -> None:
    """Sweep a few rippling ribbons between the broad-leaved plants."""
    clumps = (
        ((55, 65, 8), (107, 64, 8), (159, 65, 11))
        if foreground
        else (
            (4, 57, 39),
            (41, 57, 23),
            (139, 58, 18),
            (176, 59, 34),
        )
    )
    for x, y, length in clumps:
        for i in range(7):
            lean = (i - 3) * 2.7
            height = length * (1 - abs(i - 3) * 0.16)
            stem = [
                layout.point(
                    x
                    + (i - 3) * 0.92
                    + lean * v
                    + 2.5 * v * sin(phase * 2 - v * 3 + i),
                    y - height * v,
                )
                for j in range(9)
                for v in (j / 8,)
            ]
            color = (39 + 8 * i, 111 + i * 10, 113 + i * 6)
            polyline(frame, stem, Ink("|", color, fg_alpha=0.77), directional=True)
            tip_x, tip_y = stem[-1]
            frame.put(round(tip_x), round(tip_y), FILAMENT_INK)


def draw_coral(frame: Frame, layout: Layout, x: float, y: float, size: float) -> None:
    """Etch branching lavender polyps in crevices between the green plants."""
    for i, branch in enumerate(CORAL_FORKS):
        points = [layout.point(x + u * size, y - v * size) for u, v in branch]
        polyline(frame, points, CORAL_INKS[i % 3], directional=True)
        tip_x, tip_y = points[-1]
        frame.put(round(tip_x), round(tip_y), CORAL_INKS[2], "o" if i % 3 == 0 else "*")


def draw_habitat(
    frame: Frame, layout: Layout, habitat: Habitat, phase: float, *, foreground: bool
) -> None:
    """Put the rear garden behind the fish and a low fringe in front."""
    if not foreground:
        sand_field(frame, layout, phase, habitat.stipple)
        for rock in LEDGES:
            draw_rock(frame, layout, rock, phase)
        for rock in habitat.gravel:
            draw_rock(frame, layout, rock, phase)
    draw_grass(frame, layout, phase, foreground)
    for plant in FRONT_PLANTS if foreground else REAR_PLANTS:
        draw_plant(frame, layout, plant, phase, foreground=foreground)
    coral: tuple[tuple[float, float, float], ...]
    if foreground:
        coral = (
            (33, 63, 8.8),
            (61, 64, 7.8),
            (95, 63, 5.5),
            (115, 65, 9.5),
            (159, 64, 11.1),
        )
    else:
        coral = ((7, 55, 10), (50, 58, 9.8), (134, 56, 9.3), (178, 56, 13.6))
    for x, y, size in coral:
        draw_coral(frame, layout, x, y, size)


def draw_bubbles(frame: Frame, layout: Layout, habitat: Habitat, phase: float) -> None:
    """Lift pearl-edged bubbles through the tank in three drifting columns."""
    for bubble in habitat.bubbles:
        rise = (phase / tau * bubble.climbs + bubble.offset) % 1
        y = bubble.y - (bubble.y - SURFACE - 1) * rise
        x = bubble.x + (1.6 + rise * 3) * sin(rise * 10 + bubble.offset * tau)
        alpha = min(1, rise * 16, (1 - rise) * 22)
        if bubble.size < 0.95 or min(layout.cols / WIDTH, layout.rows / HEIGHT) < 0.65:
            glyph = "." if bubble.size < 0.54 else "o"
            frame.put(*layout.cell(x, y), Ink(glyph, (141, 224, 219), fg_alpha=alpha))
        else:
            radius = bubble.size * (0.70 + 0.30 * rise)
            ink = Ink("o", (119, 205, 228), fg_alpha=alpha * 0.73)
            ellipse(
                frame,
                layout.point(x, y),
                layout.point(radius, radius * 0.68),
                ink,
            )
            frame.put(
                *layout.cell(x - radius * 0.62, y - radius * 0.53),
                Ink("*", (216, 253, 237), fg_alpha=alpha),
            )
