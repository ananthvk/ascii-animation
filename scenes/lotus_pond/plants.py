"""Draw lotus flowers, buds, veined leaves, and their water reflections."""

from dataclasses import dataclass
from math import cos, hypot, pi, sin, tau

import numpy as np
from numpy.typing import NDArray

from ascii_animation import Frame, Ink, Layout, Point
from ascii_animation.graphics import bezier

type Field = NDArray[np.float64]
type Palette = tuple[tuple[int, int, int], tuple[int, int, int]]

WET_LEAF: Palette = ((29, 66, 46), (150, 172, 105))
COOL_LEAF: Palette = ((23, 63, 49), (116, 164, 128))
LEAF_RIM: Palette = ((21, 49, 40), (83, 133, 90))
BACK_PETAL: Palette = ((119, 49, 79), (246, 164, 189))
INNER_PETAL: Palette = ((155, 66, 101), (255, 212, 210))
FRONT_PETAL: Palette = ((132, 49, 83), (249, 179, 198))
SEED_POD: Palette = ((133, 86, 52), (250, 216, 123))
STEM = Ink("|", (150, 179, 112), (53, 83, 54), 0.97, 0.54)
BEAD_COLOR = (212, 237, 200)
REFLECTION_HEIGHT = 0.53
ART_RAMP = np.array(list(".,:;+*#%@"))
RUNOFF_PASSES = 5
RUNOFF_ROLL_FRACTION = 0.12
RUNOFF_FALL_FRACTION = 0.24
RUNOFF_REACH = 0.74
RUNOFF_DROP = 1.55


@dataclass(frozen=True)
class Leaf:
    """An anchored, tilted lotus leaf and its droplet landing points."""

    center: Point
    radius: Point
    tilt: float
    phase: float
    palette: Palette = WET_LEAF

    def pose(self, phase: float) -> tuple[float, float, float]:
        """Rock the leaf slowly about its stem."""
        x, y = self.center
        return (
            x + 0.37 * sin(2 * phase + self.phase),
            y + 0.27 * cos(3 * phase + self.phase),
            self.tilt + 0.045 * sin(2 * phase + self.phase),
        )

    def runoff(self, cycle: float) -> tuple[Point, Point, float]:
        """Place the leaf's edge and the landing point of its next droplet."""
        cx, cy, tilt = self.pose(cycle * tau)
        rx, ry = self.radius
        dx = RUNOFF_REACH * rx
        edge = (cx + dx, cy + 0.68 * ry + tilt * dx)
        landing = (edge[0] + 0.55, edge[1] + RUNOFF_DROP)
        return edge, landing, (cycle * RUNOFF_PASSES + self.phase / tau) % 1


@dataclass(frozen=True)
class Lotus:
    """A blossom or bud rising from a fixed point at the water surface."""

    anchor: Point
    height: float
    size: float
    lean: float
    phase: float
    bud: bool = False

    def head(self, phase: float) -> Point:
        """Let the top sway while the base stays in place."""
        x, y = self.anchor
        sway = 0.65 * sin(2 * phase + self.phase) + 0.3 * sin(3 * phase + self.phase)
        return x + self.lean + self.size * sway, y - self.height


LEAVES = (
    Leaf((19, 36.5), (6.1, 1.2), 0.07, 0.8, COOL_LEAF),
    Leaf((47, 37), (6.6, 1.5), -0.06, 2.4, COOL_LEAF),
    Leaf((126, 38), (6.2, 1.4), 0.09, 1.2),
    Leaf((143, 39), (7.4, 1.5), -0.08, 4.0),
    Leaf((66, 42), (9.1, 1.9), -0.04, 3.2, COOL_LEAF),
    Leaf((108, 44), (10.3, 2.3), 0.08, 0.1),
    Leaf((26, 47), (10.0, 2.7), -0.09, 5.7),
    Leaf((50, 49.5), (11.3, 2.8), 0.01, 4.9, COOL_LEAF),
    Leaf((132, 51.5), (11.6, 2.7), -0.08, 1.6, COOL_LEAF),
    Leaf((72, 54), (13.2, 3.3), -0.08, 2.1),
    Leaf((97, 56.0), (14.3, 3.8), 0.06, 3.3, COOL_LEAF),
    Leaf((3, 59), (14.8, 3.7), 0.11, 0.9, COOL_LEAF),
    Leaf((25, 61.5), (15.0, 4.4), -0.11, 5.1),
    Leaf((145, 63), (16.0, 4.8), -0.09, 0.2, COOL_LEAF),
)
LOTUSES = (
    Lotus((64, 39.5), 7.5, 0.61, -2.1, 4.1),
    Lotus((115, 44.5), 11.0, 0.69, 2.4, 3.1),
    Lotus((28, 49), 11.0, 0.72, -2.8, 0.1, bud=True),
    Lotus((46, 51.5), 9.0, 0.93, 2.1, 1.2),
    Lotus((133, 53.5), 13.9, 0.77, 3.2, 4.4, bud=True),
    Lotus((82, 54), 12.2, 0.71, -2.0, 4.8, bud=True),
    Lotus((101, 54.5), 15.5, 1.23, -2.3, 2.5),
)

# The blossom is viewed at a shallow angle. The rear row rises behind the
# seed pod, while the low, cupped front petals partly cover its base.
BACK_CROWN = (
    ((-8.9, -3.5), 1.7),
    ((8.6, -3.1), 1.9),
    ((-6.7, -6.4), 2.1),
    ((6.2, -6.6), 2.1),
    ((-3.4, -8.1), 2.3),
    ((3.4, -8.6), 2.1),
    ((0.1, -9.1), 2.2),
)
INNER_CROWN = (
    ((-7.5, -4.7), 2.0),
    ((7.1, -4.6), 2.1),
    ((-3.5, -6.2), 1.75),
    ((3.5, -6.4), 1.8),
)
FRONT_CROWN = (
    ((-8.9, -1.5), 1.85),
    ((8.7, -1.5), 1.85),
    ((-6.45, 0.6), 1.65),
    ((6.5, 0.25), 1.65),
    ((-3.3, 1.6), 1.45),
    ((3.75, 1.5), 1.55),
    ((0.4, 2.0), 1.1),
)


@dataclass(frozen=True)
class Patch:
    """A small broadcastable design mesh and its corresponding frame cells."""

    x: Field
    y: Field
    indices: NDArray[np.intp]

    @classmethod
    def around(cls, layout: Layout, center: Point, extent: Point) -> Patch:
        """Sample only the grid cells within an object's bounds."""
        x, y = center
        width, height = extent
        left, top = layout.cell(x - width, y - height)
        right, bottom = layout.cell(x + width, y + height)
        rows, cols = np.ogrid[
            max(0, top) : min(layout.rows, bottom + 1),
            max(0, left) : min(layout.cols, right + 1),
        ]
        return cls(
            cols * layout.design_cols / layout.cols - x,
            rows * layout.design_rows / layout.rows - y,
            (rows * layout.cols + cols).astype(np.intp),
        )

    def paint(
        self,
        frame: Frame,
        coverage: Field,
        tone: Field,
        palette: Palette,
        *,
        background: float = 0.59,
    ) -> None:
        """Apply a shaded surface with antialiased silhouette edges."""
        existing = frame.ba[self.indices]
        visible = (coverage > 0.05) & ((existing < 0.25) | (coverage >= 0.34))
        cells = self.indices[visible]
        value = np.clip(tone[visible], 0, 1)
        dark, light = np.asarray(palette, dtype=np.float64)
        color = dark + value[:, None] * (light - dark)
        alpha = coverage[visible]
        beneath = frame.ba[cells] * (1 - alpha)
        frame.fg[cells] = (
            color * alpha[:, None] + frame.fg[cells] * beneath[:, None]
        ) / (alpha + beneath)[:, None]
        frame.bg[cells] = (
            color * (alpha * background)[:, None] + frame.bg[cells] * beneath[:, None]
        ) / (alpha + beneath)[:, None]
        frame.fa[cells] = np.maximum(frame.fa[cells], alpha)
        frame.ba[cells] = np.maximum(frame.ba[cells], alpha * 0.92)
        frame.glyph[cells] = ART_RAMP[np.rint(value * (len(ART_RAMP) - 1)).astype(int)]


def draw_leaf(frame: Frame, layout: Layout, leaf: Leaf, phase: float) -> None:
    """Shade a scalloped leaf with radial veins and rain beading on its surface."""
    cx, cy, tilt = leaf.pose(phase)
    rx, ry = leaf.radius
    patch = Patch.around(layout, (cx, cy), (rx + 2, ry + abs(tilt) * rx + 2))
    u = patch.x / rx
    v = (patch.y - tilt * patch.x) / ry
    angle = np.arctan2(v, u)
    r = np.hypot(u, v)
    waviness = 0.035 * np.sin(9 * angle + leaf.phase) + 0.038 * np.cos(3 * angle)
    # The overlapping hem leaves a small slit toward the front edge.
    cleft = 0.47 * np.exp(-(((angle - 1.18) / 0.116) ** 2))
    edge = 1 + waviness - cleft
    wet_rim = np.hypot(u, v - 0.17)
    patch.paint(
        frame,
        np.clip(0.5 + 6 * (edge - wet_rim), 0, 1),
        0.38 + 0.30 * np.cos(angle - 0.65),
        LEAF_RIM,
    )
    vein = np.maximum(0, np.cos(11 * angle + 3.1 * r + leaf.phase)) ** 9
    vein *= np.clip(r * 3, 0, 1)
    grain = 0.07 * np.cos(46 * u + 29 * v) * np.sin(56 * u - 20 * v)
    edge_light = 0.24 * np.exp(-(((edge - r - 0.03) / 0.08) ** 2))
    tone = 0.43 - 0.21 * v - 0.11 * u + 0.30 * vein + edge_light + grain
    patch.paint(frame, np.clip(0.5 + 7 * (edge - r), 0, 1), tone, leaf.palette)
    veins = (vein > 0.60) & (r < edge - 0.04)
    direction = patch.x * (patch.y - tilt * patch.x)
    frame.glyph[patch.indices[veins]] = np.where(direction[veins] < 0, "/", "\\")
    for index in range(max(2, round(rx / 2.45))):
        a = index * 2.39996 + leaf.phase
        d = 0.24 + (index % 4) * 0.15
        x = cx + rx * d * cos(a)
        y = cy + ry * d * sin(a) + tilt * (x - cx)
        light = 0.60 + 0.29 * sin(3 * phase + a)
        col, row = layout.cell(x, y)
        if 0 <= col < frame.cols and 0 <= row < frame.rows:
            cell = row * frame.cols + col
            frame.glyph[cell] = "o" if index == 1 else "." if index % 2 else "*"
            frame.fg[cell] = BEAD_COLOR
            frame.fa[cell] = light
    runoff_edge, _, progress = leaf.runoff(phase / tau)
    if progress < RUNOFF_ROLL_FRACTION:
        roll = (progress / RUNOFF_ROLL_FRACTION) ** 2
        x = cx + (runoff_edge[0] - cx) * roll
        y = cy + (runoff_edge[1] - cy) * roll
        col, row = layout.cell(x, y)
        if 0 <= col < frame.cols and 0 <= row < frame.rows:
            cell = row * frame.cols + col
            frame.glyph[cell] = "o"
            frame.fg[cell] = BEAD_COLOR
            frame.fa[cell] = 0.94


def petal(
    frame: Frame,
    patch: Patch,
    tip: Point,
    width: float,
    palette: Palette,
    root: Point = (0.0, 0.0),
) -> None:
    """Shade a tapered, veined petal from its root toward its curled tip."""
    dx, dy = tip[0] - root[0], tip[1] - root[1]
    length = hypot(dx, dy)
    x, y = patch.x - root[0], patch.y - root[1]
    along = (x * dx + y * dy) / length**2
    t = np.clip(along, 0, 1)
    across = (-x * dy + y * dx) / length
    profile = width * np.sin(pi * t) ** 0.83 * (0.66 + 0.63 * t)
    across -= 0.22 * width * np.sin(pi * t)
    margin = np.minimum(profile - np.abs(across), length * np.minimum(along, 1 - along))
    flank = across / np.maximum(profile, 0.18)
    veins = 0.055 * np.cos(16 * flank + 4 * t)
    tone = 0.21 + 0.62 * t - 0.13 * flank + veins
    tone += 0.24 * np.exp(-(((flank + 0.76) / 0.24) ** 2))
    patch.paint(
        frame, np.clip(0.36 + 1.24 * margin, 0, 1), tone, palette, background=0.62
    )


def blossom(frame: Frame, patch: Patch) -> None:
    """Build a many-petaled blossom around a golden seed pod."""
    for tip, width in BACK_CROWN:
        petal(frame, patch, tip, width, BACK_PETAL)
    for tip, width in INNER_CROWN:
        petal(frame, patch, tip, width, INNER_PETAL)
    pod = np.hypot(patch.x / 3.6, (patch.y + 3.5) / 1.23)
    pollen = 0.13 * np.sin(5 * patch.x + 2 * patch.y) * np.cos(4 * patch.x - patch.y)
    patch.paint(
        frame,
        np.clip(0.5 + 2.0 * (1 - pod), 0, 1),
        0.92 - 0.37 * pod + pollen,
        SEED_POD,
        background=0.64,
    )
    for tip, width in FRONT_CROWN:
        petal(frame, patch, tip, width, FRONT_PETAL, root=(0.0, -2.3))


def closed_bud(frame: Frame, patch: Patch) -> None:
    """Fold three dusky petals over green sepals."""
    petal(frame, patch, (-1.5, -6.9), 2.1, BACK_PETAL)
    petal(frame, patch, (0.4, -8.1), 2.0, INNER_PETAL)
    petal(frame, patch, (2.1, -6.7), 1.65, FRONT_PETAL)
    petal(frame, patch, (-2.8, -3.2), 0.73, LEAF_RIM)
    petal(frame, patch, (2.4, -3.0), 0.8, WET_LEAF)


def draw_lotus(
    frame: Frame, layout: Layout, lotus: Lotus, phase: float, *, reflected: bool = False
) -> None:
    """Draw the stem and petals, optionally inverted and broken up by water."""
    x, y = lotus.head(phase)
    ax, ay = lotus.anchor
    scale = -REFLECTION_HEIGHT if reflected else 1.0
    y = ay + (y - ay) * scale
    if reflected:
        x += 0.78 * sin(7 * phase + ay)
    bend = 0.18 * lotus.lean
    bezier(
        frame,
        tuple(
            layout.point(*point)
            for point in (
                (ax, ay),
                (ax + bend, ay + 0.38 * (y - ay)),
                (x - bend, y - 0.29 * (y - ay)),
                (x, y),
            )
        ),
        STEM,
        samples=16,
        directional=True,
    )
    base = Patch.around(
        layout, (x, y), (11.0 * lotus.size, 10.0 * abs(scale) * lotus.size)
    )
    shift = 0.63 * np.sin(2.5 * base.y + 7 * phase) if reflected else 0
    patch = Patch(
        (base.x + shift) / lotus.size,
        base.y / (lotus.size * scale),
        base.indices,
    )
    if lotus.bud:
        closed_bud(frame, patch)
    else:
        blossom(frame, patch)


def soften_reflections(frame: Frame, layout: Layout, phase: float) -> None:
    """Tint reflections jade and interrupt them with horizontal shimmer."""
    x, y = layout.mesh()
    shimmer = 0.53 + 0.47 * np.cos(y * 1.76 + x * 0.18 + 6 * phase) ** 2
    coverage = np.broadcast_to(shimmer, (frame.rows, frame.cols)).ravel()
    water = np.asarray((45, 89, 77))
    frame.fg[:] = 0.65 * frame.fg + 0.35 * water
    frame.bg[:] = 0.50 * frame.bg + 0.32 * water
    frame.fa *= coverage * 0.64
    frame.ba *= coverage * 0.55
    interrupted = coverage < 0.60
    frame.fa[interrupted] = 0
    frame.glyph[~interrupted & (coverage < 0.76) & (frame.fa > 0)] = "~"
