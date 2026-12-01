"""Procedural waterfront, bridge, and water for Harbor Fireworks."""

from dataclasses import dataclass
from math import cos, exp, sin, tau

import numpy as np

from ascii_animation import Color, Frame, GlyphSize, Ink, Layout, Point, RandomSource
from ascii_animation.graphics import line, polyline, rectangle

DESIGN_COLS = 192
DESIGN_ROWS = 84
SHORE = 67
PERIOD = 12

SKY_TINT = (5, 8, 22)
HORIZON_TINT = (25, 19, 43)
WATER_NEAR = (4, 10, 24)
WATER_FAR = (11, 26, 45)
BUILDING = Color.from_hex("#11192d")
BUILDING_LIT = Color.from_hex("#1c2944")
STONE = Color.from_hex("#465975")
ROOF = Color.from_hex("#8a7399")
RAILING = Color.from_hex("#a283a3")
CABLE = Color.from_hex("#ceb0ca")
OUTLINE_SHORE = Color.from_hex("#527d9c")
OUTLINE_SKYLINE = Color.from_hex("#93aacc")
GOLD = Color.from_hex("#ffbf72")
ROSE = Color.from_hex("#f98282")
ICE = Color.from_hex("#8ddae3")
WATERLINE = Color.from_hex("#627d9a")
BOLD = GlyphSize(bold=True)

# Stepped profiles suggest a mix of warehouses, towers, and office buildings.
BUILDINGS = (
    (100, 108, 60),
    (108, 115, 56),
    (115, 121, 59),
    (120, 131, 51),
    (130, 138, 54),
    (138, 145, 47),
    (145, 149, 56),
    (149, 158, 50),
    (157, 164, 42),
    (164, 169, 53),
    (169, 177, 48),
    (177, 182, 55),
    (182, 190, 46),
    (190, 192, 57),
)
BEACONS = (
    (15, ROSE),
    (32, GOLD),
    (75, GOLD),
    (94, ICE),
    (105, GOLD),
    (122, ROSE),
    (141, GOLD),
    (155, ICE),
    (166, GOLD),
    (179, ROSE),
    (189, GOLD),
)


@dataclass(frozen=True)
class Canvas:
    """Paint design positions onto the harbor's logical cell grid."""

    frame: Frame
    layout: Layout

    def mark(
        self, x: float, y: float, glyph: str, color: Color, *, bold: bool = False
    ) -> None:
        """Add a glyph while preserving the tile behind it."""
        col, row = self.layout.cell(x, y)
        if 0 <= col < self.frame.cols and 0 <= row < self.frame.rows:
            cell = row * self.frame.cols + col
            self.frame.glyph[cell] = glyph
            self.frame.fg[cell] = color.rgb
            self.frame.fa[cell] = color.alpha
            if bold:
                self.frame.glyph_sizes[cell] = BOLD
            elif self.frame.glyph_sizes:
                self.frame.glyph_sizes.pop(cell, None)

    def stroke(
        self,
        start: Point,
        end: Point,
        glyph: str,
        color: Color,
        *,
        tile: Color | None = None,
    ) -> None:
        """Rasterize a design-space line with an optional structural tile."""
        line(
            self.frame,
            self.layout.point(*start),
            self.layout.point(*end),
            Ink(glyph, color, bg=tile if tile is not None else (0, 0, 0)),
        )

    def block(self, start: Point, end: Point, tile: Color) -> None:
        """Fill an architectural shape with opaque tiles."""
        rectangle(
            self.frame,
            self.layout.point(*start),
            self.layout.point(*end),
            Ink(" ", bg=tile),
            fill=True,
        )


@dataclass(frozen=True)
class Ripple:
    """A small, seeded water mark with its own wave phase."""

    x: float
    y: float
    phase: float
    strength: float


def ripples_from(random: RandomSource) -> tuple[Ripple, ...]:
    """Lay out still-water flecks with a slight bias toward the far shore."""
    rng = random.stream("water")
    return tuple(
        Ripple(
            rng.uniform(0, DESIGN_COLS),
            SHORE + rng.random() ** 1.28 * 16,
            rng.uniform(0, tau),
            rng.uniform(0.56, 1),
        )
        for _ in range(620)
    )


def draw_sky(canvas: Canvas, random: RandomSource) -> None:
    """Paint twilight, two headlands, clouds, and a fixed star field."""
    frame, layout = canvas.frame, canvas.layout
    x, y = layout.mesh()
    horizon = np.clip((y / SHORE) ** 2.7, 0, 1)
    clouds = np.maximum(
        0, np.sin(x / 27 + y / 3.3) * 0.65 + np.cos(x / 13 - y / 5.2) * 0.35 - 0.12
    ) * np.exp(-(((y - 47) / 16) ** 2))
    sky = (
        np.array(SKY_TINT)
        + horizon[..., None] * (np.array(HORIZON_TINT) - SKY_TINT)
        + clouds[..., None] * (6, 5, 13)
    )
    water_depth = np.clip((y - SHORE) / (DESIGN_ROWS - SHORE), 0, 1)
    water = np.array(WATER_FAR) + water_depth[..., None] * (
        np.array(WATER_NEAR) - WATER_FAR
    )
    frame.bg[:] = np.rint(np.where(y[..., None] < SHORE, sky, water)).reshape(-1, 3)
    frame.ba.fill(1)

    rng = random.stream("sky")
    for _ in range(154):
        sx, sy = rng.uniform(1, DESIGN_COLS - 1), rng.uniform(1, 51)
        bright = rng.random() ** 3
        ink = Color(88, 122, 169).mix(ICE, bright)
        canvas.mark(
            sx, sy, "+" if bright > 0.86 else ".", ink.with_alpha(0.45 + 0.55 * bright)
        )
    for _ in range(240):
        sx, sy = rng.uniform(0, DESIGN_COLS), rng.uniform(30, 61)
        cloud = sin(sx / 27 + sy / 3.3) * 0.65 + cos(sx / 13 - sy / 5.2) * 0.35
        if cloud > 0.35:
            canvas.mark(sx, sy, rng.choice("...-"), Color(100, 84, 141, 0.6))

    for foot, tile, edge in (
        (1, (22, 25, 47), Color(80, 72, 117, 0.66)),
        (0, (14, 22, 39), Color(75, 88, 130, 0.75)),
    ):
        ridge = (
            63
            - 5 * np.sin(x / 36 + foot) ** 6
            - 3 * np.cos(x / 13 + foot) ** 4
            + np.sin(x * 0.53 + foot) * 0.6
            - foot * 3
        )
        mask = ((y >= ridge) & (y < SHORE)).ravel()
        frame.bg[mask] = tile
        frame.fa[mask] = 0
        for col, top in enumerate(ridge.ravel()):
            sx, _ = layout.inverse(col, 0)
            if round(sx) % 4 in (0, 1):
                canvas.mark(sx, float(top), "." if round(sx) % 4 else "-", edge)


def draw_city(canvas: Canvas, random: RandomSource) -> None:
    """Draw lit windows, rooftop details, and a continuous quay."""
    rng = random.stream("city")
    for left, right, roof in BUILDINGS:
        canvas.block((left, roof), (right - 0.5, SHORE), BUILDING)
        canvas.block((left, roof), (left + 1, SHORE), BUILDING_LIT)
        canvas.stroke((left, roof), (right - 1, roof), "_", ROOF, tile=BUILDING_LIT)
        canvas.stroke(
            (right - 1, roof + 1), (right - 1, SHORE - 1), "|", STONE, tile=BUILDING
        )
        for py in range(roof + 2, SHORE - 1, 2):
            for px in range(left + 2, right - 1, 2):
                lit = rng.random()
                color = rng.choice((GOLD, ICE, GOLD, ROSE))
                if lit > 0.31:
                    canvas.mark(px, py, rng.choice("::+'"), color, bold=lit > 0.68)
                else:
                    canvas.mark(px, py, ".", STONE)
        if roof < 53:
            mid = (left + right) / 2
            canvas.stroke((mid - 2, roof - 1), (mid + 2, roof - 1), "_", STONE)
            canvas.stroke((mid, roof - 4), (mid, roof - 1), "|", STONE)
            canvas.mark(mid, roof - 4, "+", ROSE, bold=True)

    canvas.block((91, SHORE - 1), (DESIGN_COLS, SHORE), BUILDING_LIT)
    canvas.stroke((90, SHORE), (DESIGN_COLS, SHORE), "=", WATERLINE, tile=BUILDING)
    for x, color in BEACONS:
        if x >= 90:
            canvas.mark(x, SHORE - 1, "+", color, bold=True)


def draw_bridge(canvas: Canvas, *, outline: bool = False) -> None:
    """Draw two towers, suspended cables, and the deck lights."""
    start, west, east, end = 3, 31, 75, 101
    deck, tower = 62, 48
    for x in (west, east):
        if not outline:
            canvas.block((x - 2, deck), (x + 2, SHORE), BUILDING_LIT)
        for post in (x - 1, x + 1):
            canvas.stroke(
                (post, tower), (post, SHORE), "|", OUTLINE_SKYLINE if outline else STONE
            )
        canvas.stroke((x - 2, tower + 2), (x + 2, tower + 2), "=", CABLE)
        if not outline:
            canvas.mark(x, tower - 1, "*", ROSE, bold=True)
    cable = [
        (x, 58 - 10 * ((x - (west + east) / 2) / ((east - west) / 2)) ** 2)
        for x in range(west, east + 1)
    ]
    cables = (
        ((start, deck - 1), (west - 7, tower + 5), (west, tower)),
        tuple(cable),
        ((east, tower), (east + 9, tower + 7), (end, deck - 1)),
    )
    for span in cables:
        polyline(
            canvas.frame,
            [canvas.layout.point(*point) for point in span],
            Ink("-", CABLE),
            directional=True,
        )
    for x, y in cable[4:-3:4]:
        canvas.stroke((x, y + 1), (x, deck - 1), "|", STONE.with_alpha(0.66))
    canvas.stroke((0, deck), (end, deck), "=", RAILING, tile=BUILDING_LIT)
    canvas.stroke((0, deck + 1), (end, deck + 1), "_", STONE, tile=BUILDING)
    if not outline:
        for x in range(3, end, 4):
            canvas.mark(x, deck, "+", GOLD if x % 3 else ICE, bold=True)


def draw_city_outline(canvas: Canvas) -> None:
    """Trace the waterfront silhouette and rooftop masts without facade ink."""
    west, _, roof = BUILDINGS[0]
    top: list[Point] = [(west, SHORE), (west, roof)]
    for left, right, next_roof in BUILDINGS:
        top.extend(((left, roof), (left, next_roof)))
        roof = next_roof
        if roof < 51:
            mid = (left + right) / 2
            canvas.stroke((mid, roof - 4), (mid, roof - 1), "|", OUTLINE_SHORE)
    top.append((DESIGN_COLS - 1, roof))
    polyline(
        canvas.frame,
        [canvas.layout.point(*point) for point in top],
        Ink("-", OUTLINE_SKYLINE),
        directional=True,
    )
    canvas.stroke((0, SHORE), (DESIGN_COLS - 1, SHORE), "_", OUTLINE_SHORE)


def build_harbor(
    layout: Layout, random: RandomSource, *, outline: bool = False
) -> Frame:
    """Prepare one read-only harbor plate for this grid."""
    canvas = Canvas(Frame(layout.cols, layout.rows), layout)
    if outline:
        draw_bridge(canvas, outline=True)
        draw_city_outline(canvas)
        canvas.frame.glyph_sizes.update(
            (int(cell), BOLD) for cell in np.flatnonzero(canvas.frame.fa > 0.78)
        )
        canvas.frame.bg.fill(0)
        canvas.frame.ba.fill(0)
    else:
        draw_sky(canvas, random)
        backdrop = canvas.frame.bg.copy()
        draw_city(canvas, random)
        draw_bridge(canvas)
        outlines = canvas.frame.ba == 0
        canvas.frame.bg[outlines] = backdrop[outlines]
        canvas.frame.ba.fill(1)
    for plane in (
        canvas.frame.glyph,
        canvas.frame.fg,
        canvas.frame.bg,
        canvas.frame.fa,
        canvas.frame.ba,
    ):
        plane.setflags(write=False)
    return canvas.frame


def draw_water(
    canvas: Canvas,
    ripples: tuple[Ripple, ...],
    phase: float,
    flares: tuple[tuple[float, Color, float], ...],
    foreground_only: bool,
) -> None:
    """Catch bridge lights and falling fire in narrow moving bands."""
    time = tau * phase / PERIOD
    blue = Color(94, 146, 206) if foreground_only else Color(66, 112, 168)
    for ripple in ripples:
        x, y, offset = ripple.x, ripple.y, ripple.phase
        depth = (y - SHORE) / (DESIGN_ROWS - SHORE)
        wave = 0.5 + 0.5 * sin(4 * time + offset + 0.7 * y)
        x += (0.8 + 2.2 * depth) * sin(3 * time + y * 0.81 + offset)
        if wave < 0.28:
            continue

        width = 1.15 + depth * 3.5
        closest = min(BEACONS, key=lambda source: abs(source[0] - x))
        strength = exp(-(((x - closest[0]) / width) ** 2)) * 0.78
        light = closest[1]
        for origin, color, brightness in flares:
            reflected = (
                exp(-(((x - origin) / (7 + 10 * depth)) ** 2)) * brightness * 1.35
            )
            if reflected > strength:
                strength, light = reflected, color

        color = blue.mix(light, min(1, strength * 1.48))
        opacity = min(
            1, ripple.strength * (0.45 + 0.55 * wave) * (0.69 + 0.41 * strength)
        )
        glyph = "=" if wave > 0.76 and strength > 0.32 else "-" if wave > 0.53 else "."
        canvas.mark(x, y, glyph, color.with_alpha(opacity), bold=glyph == "=")
        if glyph == "=" and wave > 0.9:
            canvas.mark(x + 1, y, "-", color.with_alpha(opacity * 0.72))
