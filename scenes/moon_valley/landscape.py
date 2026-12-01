"""Procedural silhouettes and still surfaces in the mountain valley."""

from dataclasses import dataclass

import numpy as np

from ascii_animation import RandomSource

from .painting import Canvas, Mask, Point, profile, tint, unit

MOON: Point = (112, 12.8)
FALL_FOOT: Point = (139, 48.8)
NEAR_BANK = (
    (86, 51),
    (90, 54),
    (96, 57),
    (106, 60),
    (117, 62),
    (135, 63.5),
    (150, 62.8),
    (163, 60.8),
    (173, 57.8),
    (178, 54.5),
    (180, 52),
)
FAR_BANK = (
    (86, 51),
    (100, 49.5),
    (117, 48.6),
    (133, 48.2),
    (146, 48),
    (162, 48.1),
    (174, 49.5),
    (180, 52),
)
FAR_RIDGE = (
    (0, 26),
    (9, 22),
    (17, 24),
    (25, 20),
    (37, 17),
    (42, 19),
    (47, 19),
    (54, 23),
    (60, 22),
    (65, 18),
    (72, 15),
    (77, 17),
    (80, 21),
    (88, 27),
    (96, 27),
    (105, 28.5),
    (116, 27),
    (123, 24),
    (130, 25),
    (141, 19),
    (146, 20),
    (152, 16),
    (155, 17),
    (162, 21),
    (168, 20),
    (180, 26),
)
MID_RIDGE = (
    (0, 34),
    (15, 29),
    (24, 31),
    (34, 27),
    (43, 28),
    (55, 21),
    (59, 20),
    (62, 22),
    (67, 22),
    (78, 29),
    (85, 32.2),
    (93, 33.4),
    (103, 33.4),
    (111, 30.2),
    (121, 26),
    (130, 22.5),
    (136, 24),
    (145, 27),
    (157, 24),
    (162, 25),
    (170, 22),
    (180, 23.5),
)
NEAR_RIDGE = (
    (0, 36),
    (12, 32),
    (19, 34),
    (28, 32),
    (35, 35),
    (44, 31),
    (50, 34),
    (60, 35.8),
    (68, 37),
    (77, 36),
    (85, 38.6),
    (93, 38),
    (104, 40),
    (112, 37),
    (120, 35),
    (124, 32),
    (128, 32.5),
    (131, 29.5),
    (135, 30.4),
    (139, 29.8),
    (142, 30.5),
    (148, 28),
    (154, 28.2),
    (163, 24.5),
    (169, 25.5),
    (175, 23),
    (180, 22.5),
)
TERRACE = (
    (107, 47),
    (117, 44),
    (121, 39.4),
    (125, 38.7),
    (129, 34),
    (132, 33.3),
    (134, 30.6),
    (139, 30.5),
    (142, 31.4),
    (147, 30.4),
    (152, 31.3),
    (156, 30.5),
    (161, 33.8),
    (168, 34.7),
    (177, 38),
    (180, 37),
    (180, 51),
    (164, 49),
    (145, 49),
    (126, 49.6),
    (110, 50),
)
OUTCROP = (
    (136.6, 38.2),
    (138.7, 36.7),
    (140.5, 38.4),
    (140, 39.8),
    (138.8, 41.3),
    (137.5, 40.1),
)
TRUNK = (
    (19, 58),
    (24, 54),
    (26.7, 49),
    (27.6, 41),
    (26.1, 34),
    (22, 30),
    (17.4, 28.5),
    (13, 24),
    (17.8, 25),
    (25, 28),
    (29.4, 34.4),
    (32.8, 30),
    (38, 27.8),
    (43, 25.4),
    (53, 24),
    (62, 20.5),
    (59, 24.2),
    (53.5, 26.1),
    (44, 27.6),
    (39.6, 31),
    (35, 34),
    (34, 41),
    (33.3, 49.7),
    (36, 53.8),
    (44.5, 56.2),
    (51, 58),
    (43, 57.5),
    (35.5, 56.7),
    (31, 57.4),
    (28, 60),
    (27, 57),
    (22, 58.6),
)
BRANCHES = (
    (
        (6, 24),
        (13, 24.2),
        (21, 24),
        (27, 26),
        (30, 28),
        (27, 30),
        (23, 27.3),
        (15, 26.7),
    ),
    ((27, 34), (24, 20), (23, 16), (20, 14), (25, 16), (27, 22), (31, 31)),
    ((37, 31), (37, 24), (41, 20), (41, 16), (43, 19), (40, 26), (40, 30)),
    ((43, 26), (48, 21), (58, 18), (63, 15), (61, 18), (53, 21), (48, 26)),
    (
        (50, 25),
        (56, 27),
        (64, 27),
        (73, 25.4),
        (78, 24),
        (72, 27),
        (66, 28.3),
        (58, 29),
        (52, 27),
    ),
    ((30, 40), (29, 29), (30, 24), (34, 21), (32, 25), (32, 37)),
)
LEAF_BEDS = (
    (4, 22, 9, 4, 0.32),
    (13, 17.7, 10, 4.2, 0.45),
    (19, 13.6, 9, 3.7, 0.53),
    (28, 15.2, 11, 4.8, 0.57),
    (36, 12.4, 10, 3.7, 0.69),
    (45, 15.7, 10, 4.6, 0.74),
    (54, 15, 8, 4.2, 0.85),
    (62, 17.4, 9, 3.4, 0.88),
    (53, 20.8, 10.5, 3.5, 0.74),
    (66, 21.5, 8, 3.1, 0.67),
    (71.5, 24.9, 6, 2.1, 0.62),
    (57, 26.4, 7, 2.8, 0.42),
    (38, 22, 9, 4.9, 0.47),
    (29, 23.1, 7, 3.6, 0.29),
    (18, 23.8, 9, 4.8, 0.26),
    (8, 27, 7, 3.5, 0.20),
    (22, 29, 9, 3.6, 0.23),
    (43, 28.1, 8, 2.6, 0.45),
)
PINES = (
    (49, 45, 9),
    (54, 44.5, 6),
    (59.5, 45, 7.5),
    (65, 44.2, 4.5),
    (71, 45, 5.5),
    (76, 45.6, 4.8),
    (81.5, 46, 7.1),
    (86, 46.9, 4.2),
    (100, 46.8, 5),
    (104.5, 46.4, 3.9),
    (109, 47.2, 7),
    (115, 47.9, 9),
    (120.5, 48, 6.6),
    (157, 47.5, 6),
    (162, 47.5, 10),
    (168, 49, 12.5),
    (176, 49, 9),
)


@dataclass(frozen=True)
class Boulder:
    """An asymmetric, half-buried piece of bank stone."""

    center: Point
    radii: Point
    moss: bool = False


BOULDERS = (
    Boulder((22, 62.4), (10.9, 4.1), True),
    Boulder((47, 63.5), (7.2, 2.7)),
    Boulder((157.5, 64.9), (8.2, 2.4)),
)
SHORE_STONES = (
    Boulder((94, 56.5), (2.8, 0.95)),
    Boulder((108, 60.5), (2.5, 0.95)),
    Boulder((121, 62.8), (2.1, 0.8)),
    Boulder((146, 63.1), (1.9, 0.8)),
    Boulder((167.5, 60.3), (2.8, 1.2)),
    Boulder((174, 57.7), (2.4, 0.95)),
)
FERNS = ((5, 64, 1.05), (35, 67, 0.92), (62, 65, 0.75), (173, 65, 0.8))


def pool_mask(art: Canvas) -> Mask:
    """Return the pool enclosed by the facing banks."""
    return (
        (art.x >= FAR_BANK[0][0])
        & (art.y >= profile(art.x, FAR_BANK))
        & (art.y <= profile(art.x, NEAR_BANK))
    )


def draw_sky(art: Canvas, random: RandomSource) -> None:
    """Draw a sparse sky, lunar halo, and a few soft crater fields."""
    y = art.y
    disk = art.ellipse(MOON, (10.4, 7.7))
    halo = np.exp(-disk * 1.55)
    sky = tint((6, 10, 23), (32, 44, 72), unit(y / 50) ** 1.45 + 1.18 * halo)
    art.paint(art.grain >= 0, " ", (0, 0, 0), sky)
    dust = random.stream("stars")
    for _ in range(96):
        sx, sy = dust.uniform(1, 178), dust.uniform(1.3, 36)
        if (sx - MOON[0]) ** 2 / 180 + (sy - MOON[1]) ** 2 / 102 > 1:
            hue = dust.randrange(58, 127)
            art.dot((sx, sy), "+" if hue > 120 else ".", (hue, hue + 7, hue + 25))

    shade = (
        0.19 * np.exp(-(art.ellipse((108, 10.4), (3.7, 2.7)) ** 2))
        + 0.22 * np.exp(-(art.ellipse((115, 15.3), (2.6, 2.1)) ** 2))
        + 0.11 * np.exp(-(art.ellipse((117, 9.4), (1.4, 1.5)) ** 2))
    )
    light = 0.92 - shade - 0.25 * unit((disk - 0.88) / 0.14)
    moon_glyphs = art.marks("..:*%#@", light * 7 + 0.85 * art.grain)
    lunar_paper = tint((72, 102, 143), (210, 224, 233), light)
    edge_glow = unit((1.055 - disk) / 0.14)[..., None]
    art.paint(
        disk <= 1,
        moon_glyphs,
        tint((153, 178, 211), (245, 248, 239), light),
        sky + (lunar_paper - sky) * edge_glow,
    )


def draw_ridges(art: Canvas) -> None:
    """Stack three angular ridges and carve broken faces into the nearest ones."""
    x, y = art.x, art.y
    for points, top, bottom, highlight, strength in (
        (FAR_RIDGE, (42, 53, 78), (36, 48, 71), (78, 96, 128), 0.32),
        (MID_RIDGE, (39, 53, 76), (26, 37, 55), (88, 111, 142), 0.52),
        (NEAR_RIDGE, (30, 46, 63), (13, 25, 37), (104, 130, 151), 0.73),
    ):
        skyline = profile(x, points)
        depth = y - skyline
        slope = profile(x + 0.6, points) - profile(x - 0.6, points)
        edge = depth < 0.79
        pitch = np.sin(x * 0.6 - y * 1.73) + np.sin(x * 0.33 + y * 1.28)
        face = unit(0.25 + 0.20 * pitch + (1.2 - art.grain) * 0.22)
        stroke = np.where(slope < -0.3, "/", np.where(slope > 0.3, "\\", "_"))
        texture = art.marks("  ..:/\\", face * (2.5 + 3.7 * strength))
        glyph = np.where(edge, stroke, texture)
        plane = np.sin((x - y) * 0.21 + np.sin(x * 0.33))
        paper = tint(top, bottom, unit(depth / 16) + strength * 0.18 * plane)
        ink = tint((44, 59, 80), highlight, np.where(edge, 0.75, face * strength))
        art.paint(depth >= 0, glyph, ink, paper)


def draw_terrace(art: Canvas) -> None:
    """Lay down the chipped slate face and its dark mid-fall outcrop."""
    x, y = art.x, art.y
    stone = np.sin(y * 1.71 + x * 0.16) + np.sin(x * 0.58 - y * 0.89) * 0.6
    fissure = np.sin(x * 0.43 + 0.8 * np.sin(y * 0.56))
    light = unit(0.37 + 0.15 * stone + 0.17 * fissure + 0.09 * art.grain)
    glyph = art.marks(" .:;_/\\#", light * 9 + art.grain * 0.7)
    art.paint(
        art.polygon(TERRACE),
        glyph,
        tint((34, 49, 68), (95, 119, 143), light),
        tint((11, 21, 31), (65, 78, 96), light),
    )
    for ledge in (
        ((125, 38.7), (130, 34), (134, 33.1), (138, 31), (142, 31.4), (147, 30.4)),
        ((143, 35), (149, 34.1), (154, 35), (161, 34.1), (166, 35.2)),
        ((122, 41), (127, 40.4), (134, 40.5)),
        ((143, 43.4), (147, 42.5), (154, 42.6), (158, 41.4)),
    ):
        art.stroke(ledge, (93, 112, 135))


def draw_pines(art: Canvas) -> None:
    """Grow tapered, layered conifers above the far bank."""
    x, y = art.x, art.y
    for cx, base, height in PINES:
        h = (y - (base - height)) / height
        width = height * (0.1 + 0.17 * (h * 4 % 1)) * (0.4 + h)
        dx = x - cx
        tips = (h >= 0) & (h < 0.96) & (abs(dx) <= width)
        glyph = np.where(abs(dx) < 0.5, "|", np.where(dx < 0, "/", "\\"))
        art.paint(
            tips,
            glyph,
            tint((39, 67, 70), (87, 111, 109), 0.53 - dx * 0.09),
            (12, 26, 33),
        )
        art.stroke(((cx, base - height), (cx, base)), (62, 89, 92), "|")


def draw_bank(art: Canvas) -> None:
    """Fill the meadow and basin using different grain and light."""
    x, y = art.x, art.y
    clearing = ((x - 80) / 44) ** 2 + ((y - 53) / 14) ** 2
    ground = profile(
        x,
        ((0, 51), (28, 50), (58, 46.5), (86, 49.6), (121, 49), (150, 49.5), (180, 51)),
    )
    texture = np.sin(x * 0.34 + y * 0.95) * np.cos(x * 0.19 - y * 1.13)
    light = unit(0.12 + 0.58 * np.exp(-clearing) + 0.12 * texture)
    meadow = art.marks("     .,',/", (art.grain**1.5) * (7.4 + light * 3.0))
    art.paint(
        y >= ground,
        meadow,
        tint((44, 67, 63), (105, 133, 105), light),
        tint((8, 18, 22), (43, 65, 51), light),
    )
    pool = pool_mask(art)
    water_light = np.exp(-(((x - MOON[0]) / 36) ** 2) - ((y - 51) / 10) ** 2)
    water_grain = art.marks("        .--~", art.grain * (8.5 + water_light * 2.3))
    art.paint(
        pool,
        water_grain,
        tint((38, 65, 88), (82, 114, 146), water_light),
        tint((6, 18, 33), (18, 39, 62), water_light),
    )
    edge = pool & (profile(x, NEAR_BANK) - y < 0.88)
    slope = profile(x + 1, NEAR_BANK) - profile(x - 1, NEAR_BANK)
    art.paint(
        edge,
        np.where(slope > 0.5, "\\", np.where(slope < -0.5, "/", "-")),
        tint((46, 78, 92), (103, 133, 142), 0.4 + art.grain * 0.42),
    )


def draw_tree(art: Canvas) -> None:
    """Build spreading leaf masses, then expose forked branches and roots."""
    x, y = art.x, art.y
    noise = 0.14 * np.sin(x * 1.08 + y * 0.88) + 0.13 * np.sin(x * 0.45 - y * 1.9)
    for cx, cy, rx, ry, moonlight in LEAF_BEDS:
        boundary = art.ellipse((cx, cy), (rx, ry)) + noise
        gaps = (np.sin(x * 0.46 + y * 1.2) + np.cos(x * 0.97 - y * 0.66)) > 1.4
        lit_edge = unit((cy - y) / ry) * moonlight
        light = unit(0.13 + 0.76 * lit_edge + 0.23 * art.grain + noise)
        glyph = art.marks("  ..,:;*o%", light * 10 + 1.45 * art.grain)
        art.paint(
            (boundary <= 1) & (~gaps | (boundary < 0.44)),
            glyph,
            tint((36, 68, 58), (134, 166, 136), light),
            tint((8, 19, 23), (42, 67, 54), light),
        )
    wood = art.polygon(TRUNK)
    for points in BRANCHES:
        wood |= art.polygon(points)
    grooves = np.sin(x * 1.37 + 0.85 * np.sin(y * 0.24)) * np.cos(y * 0.83)
    light = unit(0.24 + 0.23 * np.sin((x - 26) * 0.51) + 0.2 * grooves)
    bark = art.marks(" ..:|'#%", light * 10 + art.grain * 0.85)
    art.paint(
        wood,
        bark,
        tint((47, 60, 57), (153, 156, 129), light),
        tint((12, 21, 25), (65, 62, 49), light),
    )
    for branch, color in (
        (
            ((34, 39), (35, 34), (40, 30), (44, 27.6), (53, 26), (60, 22.4)),
            (151, 165, 143),
        ),
        (((43, 25), (48, 21.7), (58, 18.7), (61, 17)), (106, 138, 127)),
        (((53, 26.4), (58, 28), (65, 27.9), (73, 26), (77, 24.5)), (87, 117, 108)),
        (((31, 37), (29, 42), (30, 45)), (94, 104, 89)),
        (((29, 47), (28.7, 49.4), (26.9, 52)), (87, 99, 81)),
        (((32, 48), (32.8, 52), (36, 54.2), (44, 56.1), (49, 57.6)), (109, 119, 99)),
        (((25, 54), (22, 56), (18, 56.9), (14, 59)), (81, 99, 83)),
    ):
        art.stroke(branch, color)


def draw_boulder(art: Canvas, rock: Boulder) -> None:
    """Shade a rounded rock with an illuminated crown and a buried foot."""
    cx, cy = rock.center
    rx, ry = rock.radii
    x, y = art.x, art.y
    local_x, local_y = (x - cx) / rx, (y - cy) / ry
    boundary = np.hypot(local_x + 0.08 * local_y, local_y)
    cut = boundary + 0.07 * np.sin(local_x * 8 + local_y * 5)
    top = unit(-local_y)
    veins = np.sin(local_x * 14 - local_y * 5)
    light = unit(0.21 + 0.57 * top + 0.15 * veins)
    glyph = art.marks("..:;%#O@", light * 7 + art.grain * 1.7)
    stone = (cut <= 1) & (local_y < 0.71)
    art.paint(
        stone,
        glyph,
        tint((46, 62, 65), (154, 175, 181), light),
        tint((9, 18, 26), (77, 96, 105), light),
    )
    rim = stone & (cut > 0.72) & (local_y < -0.54)
    art.paint(
        rim,
        np.where(local_x < -0.34, "/", np.where(local_x > 0.45, "\\", "_")),
        tint((105, 135, 147), (189, 209, 207), 0.32 + art.grain * 0.55),
    )
    if rock.moss:
        moss = (
            stone
            & (veins < -0.25)
            & (abs(local_x + 0.24) < 0.46)
            & ((local_y > -0.63) & (local_y < 0.16))
        )
        art.paint(moss, art.marks(",;o*", art.grain * 4), (102, 131, 91), (37, 59, 44))


def draw_ferns(art: Canvas) -> None:
    """Fan pairs of leaflets off low curved stems at the foot of the frame."""
    for x, y, size in FERNS:
        for bend in (-5.1, -3.3, -1.6, 1.5, 4.2, 6.2):
            rise = 4.9 - 0.36 * abs(bend)
            for step in (0.36, 0.57, 0.78, 1.0):
                px = x + bend * size * step**1.45
                py = y - rise * size * step
                art.dot((px, py), "/" if bend > 0 else "\\", (75, 111, 90))
                if step < 0.95:
                    art.dot((px - size, py - 0.38), "'", (102, 131, 100))
                    art.dot((px + size, py + 0.34), ",", (61, 92, 80))


def draw_landscape(art: Canvas, random: RandomSource) -> None:
    """Compose the fixed planes from the sky to the foreground."""
    draw_sky(art, random)
    draw_ridges(art)
    draw_terrace(art)
    draw_pines(art)
    draw_bank(art)
    draw_tree(art)
    for rock in (*SHORE_STONES, *BOULDERS):
        draw_boulder(art, rock)
    draw_ferns(art)
