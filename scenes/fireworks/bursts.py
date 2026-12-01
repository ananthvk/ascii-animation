"""Seeded shell shapes and the paths of their individual sparks."""

from dataclasses import dataclass
from math import cos, exp, sin, tau
from random import Random
from typing import Literal

import numpy as np

from ascii_animation import Color, Frame, GlyphSize, Layout, Point, RandomSource

from .harbor import DESIGN_COLS, PERIOD, SHORE

type Shape = Literal["bloom", "ring", "willow", "palm", "crackle"]
type Palette = tuple[Color, Color]
type Flare = tuple[float, float, Color, float]

PALETTES: tuple[Palette, ...] = tuple(
    (Color.from_hex(main), Color.from_hex(accent))
    for main, accent in (
        ("#ff527e", "#ffb060"),
        ("#31f5dd", "#7b8dff"),
        ("#ffbf53", "#fff3a5"),
        ("#ca72ff", "#ff7cc6"),
        ("#b3f862", "#4df6c3"),
        ("#66bbff", "#e3f2ff"),
    )
)
SHAPES: tuple[Shape, ...] = ("bloom", "ring", "willow", "palm", "crackle")
HOT = Color.from_hex("#fff4dc")
LAUNCH_GOLD = Color.from_hex("#ffb661")
HEART = Color.from_hex("#ffffff")
# A design cell is narrower than it is tall at the default output size.
HORIZONTAL_SCALE = 1.25
LAUNCH_Y = SHORE - 3
MIN_TARGET_Y = 11
MAX_TARGET_Y = 43
TRAIL_STEP = 0.05
FLASH_SECONDS = 0.75
LAUNCH_TRAIL_STEP = 0.022
LAUNCH_TRAIL_SAMPLES = 13
BOLD = GlyphSize(bold=True)

# (burst time, center x, center y, shape, palette). The closing volley
# continues into the opening so the water and sky stay active at the seam.
SCORE: tuple[tuple[float, float, float, Shape, int], ...] = (
    (0.44, 146, 32, "palm", 2),
    (1.80, 53, 28, "bloom", 0),
    (2.24, 133, 19, "ring", 1),
    (3.00, 98, 36, "crackle", 3),
    (4.57, 65, 23, "willow", 2),
    (4.95, 152, 30, "bloom", 4),
    (5.19, 106, 35, "crackle", 5),
    (6.42, 39, 35, "ring", 5),
    (6.82, 119, 21, "bloom", 3),
    (7.64, 157, 28, "palm", 0),
    (8.99, 60, 31, "crackle", 1),
    (9.55, 137, 25, "willow", 2),
    (10.70, 35, 29, "bloom", 3),
    (11.05, 86, 19, "ring", 1),
    (11.74, 112, 35, "crackle", 0),
)


@dataclass(frozen=True)
class Spark:
    """One projected streak, including its own lifetime and ember color."""

    offset: Point
    velocity: Point
    gravity: float
    drag: float
    start: float
    life: float
    color: Color
    highlight: Color
    flicker: float
    tail: int

    def position(self, age: float) -> Point:
        """Sample travel with drag and a later downward curve."""
        travel = age / (1 + self.drag * age)
        x, y = self.offset
        vx, vy = self.velocity
        return x + vx * travel, y + vy * travel + self.gravity * age * age / 2


@dataclass(frozen=True)
class Shell:
    """A launch and its complete precomputed burst."""

    launched: float
    flight: float
    origin: float
    target: Point
    shape: Shape
    palette: Palette
    scale: float
    tilt: float
    sparks: tuple[Spark, ...]
    splits: tuple[tuple[Point, float], ...]
    duration: float

    def position(self, age: float) -> Point:
        """Ease the rising comet into its apex."""
        t = max(0.0, min(1.0, age / self.flight))
        x, y = self.target
        return self.origin + (x - self.origin) * t, y + (LAUNCH_Y - y) * (1 - t) ** 1.45


def profile(shape: Shape, angle: float, rng: Random) -> tuple[Point, float, float, int]:
    """Give each burst silhouette its own velocity, gravity, and falloff."""
    match shape:
        case "ring":
            speed = rng.uniform(23, 28)
            return (speed * cos(angle), speed * sin(angle) * 0.54), 3.8, 0.46, 4
        case "willow":
            speed = rng.uniform(14, 28) * (0.77 - 0.26 * sin(angle))
            return (speed * cos(angle), speed * sin(angle)), 12.5, 0.32, 13
        case "palm":
            speed = rng.uniform(26, 39)
            return (speed * cos(angle), speed * sin(angle)), 17.5, 0.36, 10
        case "bloom" | "crackle":
            speed = rng.uniform(9, 33) * (0.9 + 0.10 * cos(9 * angle))
            return (speed * cos(angle), speed * sin(angle)), 6.8, 0.52, 6


def make_shell(
    rng: Random,
    launched: float,
    flight: float,
    target: Point,
    shape: Shape,
    palette: Palette,
) -> Shell:
    """Build a unique, reproducible firework from the supplied stream."""
    count, base_life = {
        "bloom": (116, 1.48),
        "ring": (100, 1.44),
        "willow": (100, 2.05),
        "palm": (64, 1.65),
        "crackle": (65, 1.08),
    }[shape]
    x, _ = target
    origin = min(DESIGN_COLS - 4, max(4, x + rng.uniform(-24, 24)))
    scale = rng.uniform(0.90, 1.1)
    tilt = rng.uniform(-0.40, 0.40)
    turn = rng.uniform(0, tau)
    sparks: list[Spark] = []
    splits: list[tuple[Point, float]] = []
    for i in range(count):
        angle = tau * (i + rng.uniform(-0.37, 0.37)) / count + turn
        if shape == "palm":
            angle = (
                -2.89 + 2.64 * (i // 8) / (count // 8 - 1) + rng.uniform(-0.08, 0.08)
            )
        (vx, vy), gravity, drag, tail = profile(shape, angle, rng)
        color = palette[0].mix(palette[1], rng.choice((0, 0, 0.18, 0.4, 0.85)))
        if shape == "ring":
            vx, vy = vx * cos(tilt) - vy * sin(tilt), vx * sin(tilt) + vy * cos(tilt)
            if i % 3 == 0:
                vx, vy = vx * 0.7, vy * 0.7
                color = palette[1]
        spark = Spark(
            (0, 0),
            (vx * HORIZONTAL_SCALE * scale, vy * scale),
            gravity,
            drag,
            0,
            base_life * rng.uniform(0.8, 1.15),
            color,
            color.mix(HOT, 0.5),
            rng.uniform(0, tau),
            tail,
        )
        sparks.append(spark)
        if shape == "crackle" and i % 4 == 0:
            split = rng.uniform(0.34, 0.75)
            center = spark.position(split)
            splits.append((center, split))
            for j in range(7):
                ray = j * tau / 7 + rng.uniform(-0.2, 0.2)
                speed = rng.uniform(4, 13)
                sparks.append(
                    Spark(
                        center,
                        (cos(ray) * speed, sin(ray) * speed),
                        7.0,
                        0.5,
                        split,
                        rng.uniform(0.28, 0.66),
                        palette[1].mix(HOT, 0.23),
                        HOT,
                        rng.uniform(0, tau),
                        3,
                    )
                )
    duration = flight + max(s.start + s.life for s in sparks)
    return Shell(
        launched,
        flight,
        origin,
        target,
        shape,
        palette,
        scale,
        tilt,
        tuple(sparks),
        tuple(splits),
        duration,
    )


def show_from(random: RandomSource) -> tuple[Shell, ...]:
    """Arrange the repeating aerial show from separately seeded shells."""
    shells = []
    for i, (beat, x, y, shape, color) in enumerate(SCORE):
        rng = random.stream("show", i)
        flight = rng.uniform(0.78, 1.16)
        target = x + rng.uniform(-4, 4), y + rng.uniform(-2, 2)
        shells.append(
            make_shell(rng, beat - flight, flight, target, shape, PALETTES[color])
        )
    return tuple(shells)


def clicked_shell(random: RandomSource, count: int, time: float, aim: Point) -> Shell:
    """Aim a randomized shell at the clicked sky position."""
    rng = random.stream("click", count)
    x = min(DESIGN_COLS - 11, max(10, aim[0]))
    y = min(MAX_TARGET_Y, max(MIN_TARGET_Y, aim[1]))
    return make_shell(
        rng,
        time,
        rng.uniform(0.78, 1.15),
        (x, y),
        rng.choice(SHAPES),
        rng.choice(PALETTES),
    )


def active_show(
    show: tuple[Shell, ...], launched: tuple[Shell, ...], phase: float, time: float
) -> tuple[tuple[Shell, float], ...]:
    """Sample the repeating score and absolute-time interactive launches."""
    candidates = (
        *((shell, (phase - shell.launched) % PERIOD) for shell in show),
        *((shell, time - shell.launched) for shell in launched),
    )
    return tuple((shell, age) for shell, age in candidates if 0 <= age < shell.duration)


def flare_from(shell: Shell, age: float) -> Flare:
    """Return the color and position of light cast on the harbor."""
    burst_age = age - shell.flight
    if burst_age < 0:
        x, y = shell.position(age)
        return x, y, LAUNCH_GOLD, 0.12
    x, y = shell.target
    power = 0.79 * exp(-burst_age * 3.25) + 0.18 * max(0, 1 - age / shell.duration)
    return x, y + burst_age * burst_age * 2, shell.palette[0], min(1, power)


def light_sky(frame: Frame, layout: Layout, flares: tuple[Flare, ...]) -> None:
    """Add soft colored light to the sky and the water below each burst."""
    x, y = layout.mesh()
    light = np.zeros((frame.rows, frame.cols, 3))
    for sx, sy, color, power in flares:
        sky = np.exp(-(((x - sx) / 22) ** 2 + ((y - sy) / 15) ** 2))
        water = np.exp(-(((x - sx) / (10 + np.maximum(0, y - SHORE) * 0.65)) ** 2))
        intensity = np.where(y < SHORE, sky * 0.19, water * 0.06)
        light += (power * intensity)[..., None] * color.rgb
    frame.bg[:] = np.rint(frame.bg + light.reshape(-1, 3)).clip(0, 255)


@dataclass(frozen=True)
class SparkCanvas:
    """Draw the brightest mark where streak samples meet."""

    frame: Frame
    layout: Layout

    def mark(
        self, x: float, y: float, glyph: str, color: Color, opacity: float
    ) -> None:
        """Add one spark sample, keeping its original hue in either mode."""
        if y >= SHORE:
            return
        col, row = self.layout.cell(x, y)
        if 0 <= col < self.frame.cols and 0 <= row < self.frame.rows:
            cell = row * self.frame.cols + col
            if opacity > self.frame.fa[cell]:
                self.frame.glyph[cell] = glyph
                self.frame.fg[cell] = color.rgb
                self.frame.fa[cell] = opacity
                if opacity > 0.40:
                    self.frame.glyph_sizes[cell] = BOLD

    def draw_shell(self, shell: Shell, age: float) -> None:
        """Draw a rising comet or its expanding spark paths."""
        burst_age = age - shell.flight
        if burst_age < 0:
            for i in range(LAUNCH_TRAIL_SAMPLES, -1, -1):
                sample = age - i * LAUNCH_TRAIL_STEP
                if sample >= 0:
                    x, y = shell.position(sample)
                    self.mark(
                        x,
                        y,
                        "*" if i == 0 else "|" if i < 5 else ".",
                        HOT if i == 0 else LAUNCH_GOLD,
                        (1 - i / (LAUNCH_TRAIL_SAMPLES + 1)) ** 0.72,
                    )
            return

        x, y = shell.target
        for spark in shell.sparks:
            draw_spark(self, spark, x, y, burst_age - spark.start)
        if burst_age < FLASH_SECONDS:
            power = max(0, 1 - burst_age / FLASH_SECONDS) ** 3
            self.mark(x, y, "@", HEART, power)
            for dx, dy, glyph in ((-1, 0, "-"), (1, 0, "-"), (0, -1, "|"), (0, 1, "|")):
                self.mark(x + dx, y + dy, glyph, HOT, power * 0.88)


def draw_spark(
    canvas: SparkCanvas, spark: Spark, x: float, y: float, age: float
) -> None:
    """Render a bright moving tip and a taper along its recent positions."""
    if not 0 <= age <= spark.life:
        return
    flicker = 0.69 + 0.31 * sin(31 * age + spark.flicker)
    life = 1 - age / spark.life
    brightness = (0.65 + 0.35 * life) * min(1, life / 0.14) * (0.82 + 0.18 * flicker)
    tip = ("*" if flicker > 0.8 else "+") if brightness > 0.50 else ":"
    vx, vy = spark.velocity
    dy = vy + spark.gravity * age * (1 + spark.drag * age) ** 2
    if abs(vx) > 2 * abs(dy):
        trace = "-"
    elif abs(dy) > 2 * abs(vx):
        trace = "|"
    else:
        trace = "\\" if vx * dy > 0 else "/"
    for i in range(spark.tail, -1, -1):
        sample = age - i * TRAIL_STEP
        if sample < 0:
            continue
        sx, sy = spark.position(sample)
        taper = 1 - i / (spark.tail + 1)
        glyph = tip if i == 0 else trace if brightness * taper > 0.34 else "."
        color = spark.highlight if i == 0 and tip == "*" else spark.color
        canvas.mark(x + sx, y + sy, glyph, color, brightness * taper**0.65)
