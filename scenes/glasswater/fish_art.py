"""Draw fish from local silhouettes, with striped fins and patterned scales."""

from dataclasses import dataclass
from math import cos, sin

import numpy as np

from ascii_animation import Frame, Ink, Layout
from ascii_animation.layout import Point

from .ink import Field, Mask, Patch, mix
from .swimming import FISH, Fish, Pose, Pursuit, idle_pose

SCALES = np.asarray(tuple(".,:;+=*#"), dtype="U1")
RAYS = np.asarray(tuple(".:-/|"), dtype="U1")
BONE = (255, 238, 178)
EYE = Ink("@", (255, 236, 179), (22, 13, 31), bg_alpha=1)


@dataclass(frozen=True)
class Body:
    """Local coordinates and a forward transform for a single fish pose."""

    patch: Patch
    u: Field
    v: Field
    pose: Pose
    size: float

    @classmethod
    def at(cls, layout: Layout, fish: Fish, pose: Pose) -> Body:
        """Foreshorten the fish as it turns and tip its nose into a climb."""
        radius = {"koi": 20, "angel": 17, "tetra": 9, "cory": 12}[fish.species]
        patch = Patch.around(layout, (pose.x, pose.y), (radius * fish.size,) * 2)
        width = fish.size * pose.width
        angle = pose.pitch
        x, y = (patch.x - pose.x) * pose.facing, patch.y - pose.y
        u = (x * cos(angle) + y * sin(angle)) / width
        v = (y * cos(angle) - x * sin(angle)) / fish.size
        return cls(patch, u, v, pose, fish.size)

    def point(self, u: float, v: float) -> Point:
        """Project an anatomical detail back into design space."""
        return self.pose.point(u, v, self.size)


def spot(u: Field, v: Field, x: float, y: float, width: float, height: float) -> Field:
    """Return a slightly irregular pigment island with a soft rim."""
    distance = ((u - x) / width) ** 2 + ((v - y) / height) ** 2
    return np.clip((1.17 - distance + 0.13 * np.sin(u * 1.6 + v * 2.8)) * 5, 0, 1)


def fins(
    frame: Frame,
    body: Body,
    mask: Mask,
    rays: Field,
    shadow: tuple[int, int, int],
    glow: tuple[int, int, int],
) -> None:
    """Use thin rays and a dark membrane to differentiate fins from scales."""
    glint = (0.5 + 0.5 * np.sin(rays)) ** 4
    glyph = RAYS[np.rint(glint * (len(RAYS) - 1)).astype(np.intp)]
    foreground = mix(shadow, glow, 0.40 + 0.60 * glint)
    background = mix(shadow, glow, 0.13 + 0.34 * glint)
    body.patch.paint(frame, mask, glyph, foreground, background)


def scales(frame: Frame, body: Body, mask: Mask, pigment: Field, light: Field) -> None:
    """Paint alternating rows of scales, shaded along the back and belly."""
    u, v = body.u, body.v
    enamel = np.sin(u * 2.4 + np.cos(v * 2.8) * 1.20)
    texture = np.clip(0.34 + 0.26 * enamel + 0.39 * light, 0, 1)
    glyph = SCALES[np.rint(texture * (len(SCALES) - 1)).astype(np.intp)]
    foreground = pigment * (0.72 + light * 0.42 + texture * 0.26)[..., None]
    background = pigment * (0.33 + light * 0.44)[..., None]
    body.patch.paint(frame, mask, glyph, foreground, background)


def koi(frame: Frame, body: Body, variant: int, beat: float) -> None:
    """Paint long-finned koi with either gold scales or red-and-ivory markings."""
    u, v = body.u, body.v
    tail = np.clip((-u - 8) / 10, 0, 1)
    sway = v - sin(beat) * tail * 2.5
    tail_mask = (
        (u < -7.5)
        & (u > -18.5 + 4.0 * np.exp(-(((sway + 0.3) / 1.6) ** 2)))
        & (abs(sway + tail * 0.24) < 0.85 + 3.8 * tail)
    )
    dorsal = (v < 0) & (((u + 2.5 + v * 0.34) / 6.8) ** 2 + (v / 5.8) ** 2 < 1)
    ventral = ((u - 1.5 - v * 0.49) / 3.8) ** 2 + ((v - 3.4) / 2.45) ** 2 < 1
    fins(
        frame,
        body,
        tail_mask | dorsal | ventral,
        3.3 * sway / (0.57 + tail) + u * 0.64,
        (97, 30, 63) if variant == 0 else (67, 59, 94),
        (255, 162, 68) if variant == 0 else (254, 173, 153),
    )
    backbone = 0.25 * np.sin(u * 0.29) + sin(beat) * np.clip((-u - 2) / 10, 0, 1) * 0.72
    width = np.clip(1 - ((u - 0.4) / 10.65) ** 2, 0.02, 1) ** 0.63
    width *= np.clip(0.91 + u / 50, 0.68, 1.09)
    y = (v - backbone) / (4.0 * width)
    mask = (abs(y) < 1) & (u < 10.98) & (u > -10.6)
    light = np.clip(0.73 - y * 0.28 - y**2 * 0.43 + u * 0.009, 0, 1)
    if variant == 0:
        cover = np.maximum(
            spot(u, v, -3.5, -0.55, 5.0, 3.4), spot(u, v, 6.8, 0.1, 4.2, 2.2)
        )
        pigment = mix((251, 112, 32), (255, 185, 66), cover)
        pigment = mix(pigment, (255, 220, 148), np.clip((y - 0.15) * 0.83, 0, 1))
    else:
        red = np.maximum.reduce(
            (
                spot(u, v, 5.5, -1.5, 4.0, 2.5),
                spot(u, v, -0.6, 0.5, 2.9, 4.0),
                spot(u, v, -6.8, -1.0, 2.7, 2.2),
            )
        )
        pigment = mix((243, 228, 188), (238, 66, 44), red)
        pigment = mix(pigment, (43, 60, 101), spot(u, v, -4.1, 1.8, 2.3, 1.7))
    scales(frame, body, mask, pigment, light)
    root = v - 1.35 - sin(beat + 1.1) * 0.56
    pectoral = (root > 0) & (((u + root * 1.1 - 4) / 2.8) ** 2 + (root / 3) ** 2 < 1)
    fins(frame, body, pectoral, root * 2 + u * 0.73, (134, 47, 44), (255, 193, 105))


def angel(frame: Frame, body: Body, variant: int, beat: float) -> None:
    """Paint a striped disc with tall fins and trailing pelvic filaments."""
    u, v = body.u, body.v
    twitch = sin(beat) * np.clip((-u - 3) / 7, 0, 1)
    tail = (u < -4) & (u > -9.8) & (abs(v - twitch) < 0.57 + (-u - 4) * 0.36)
    fin_x = u + abs(v) * 0.54
    sails = (fin_x < 1.6) & (fin_x > -4.2) & (abs(v + 0.6) < 4.8 + (1.6 - fin_x) * 1.38)
    whisker = np.abs(u - (1.4 - (v - 4) * 0.28 + np.sin(beat + v / 3) * 0.5))
    whisker = (whisker < 0.56) & (v > 4.2) & (v < 13.3)
    shadow = (22, 79, 112) if variant == 0 else (68, 39, 107)
    light_fin = (95, 233, 234) if variant == 0 else (216, 146, 246)
    fins(frame, body, tail | sails | whisker, fin_x * 3.2 - v * 0.78, shadow, light_fin)
    mask = ((u + v * 0.14) / 6.1) ** 2 + (v / 5.2) ** 2 < 1
    bars = (0.5 + 0.5 * np.sin(u * 1.20 + 0.24 * v + 0.03 * v**2)) ** 2.5
    color = (110, 220, 221) if variant == 0 else (221, 165, 242)
    pigment = mix(color, shadow, bars * 0.88)
    light = np.clip(0.92 - abs(v) * 0.10 + u * 0.03, 0, 1)
    scales(frame, body, mask, pigment, light)


def tetra(frame: Frame, body: Body, variant: int, beat: float) -> None:
    """Give schooling tetras a ruby face, a neon stripe, and a clear tail."""
    u, v = body.u, body.v
    twitch = sin(beat + variant) * 0.62
    tail = (u > -7.6) & (u < -3.5) & (abs(v - twitch) < -u * 0.40 - 0.8)
    dorsal = (u < 1.6) & (u > -2.5) & (v > -2.9) & (v < abs(u) * 0.67 - 1.6)
    fins(frame, body, tail | dorsal, 4.2 * v + 1.1 * u, (42, 79, 99), (135, 228, 216))
    mask = (u / 5.1) ** 2 + ((v + u * 0.026) / 1.83) ** 2 < 1
    stripe = np.exp(-(((v + 0.36) / 0.68) ** 2))
    pigment = mix((107, 148, 173), (81, 253, 224), stripe)
    pigment = mix(pigment, (253, 89, 96), np.clip(u - 2.05, 0, 1))
    scales(frame, body, mask, pigment, np.clip(0.9 - abs(v) * 0.19, 0, 1))


def cory(frame: Frame, body: Body, variant: int, beat: float) -> None:
    """Draw an armored bottom dweller with whiskers and a sail-like dorsal."""
    u, v = body.u, body.v
    tail = (u < -5.0) & (u > -10.4) & (abs(v - 0.64 * sin(beat)) < -u * 0.33 - 0.72)
    dorsal = (v < 0) & (v > -5.0) & (abs(u - v * 0.36) < 5.0 + 0.75 * v)
    whiskers = (u > 4) & (u < 10) & (abs(v - 1.2 - (u - 4) * 0.21) < 0.50)
    shadow = (53, 55, 96) if variant == 0 else (53, 79, 95)
    light_fin = (156, 159, 219) if variant == 0 else (140, 205, 197)
    fins(frame, body, tail | dorsal | whiskers, v * 2.7 - 0.4 * u, shadow, light_fin)
    width = np.clip(1 - ((u - 0.65) / 7.4) ** 2, 0, 1)
    mask = (v < 1.83 * width) & (v > -3.2 * width)
    flecks = (0.5 + 0.5 * np.sin(u * 2.5) * np.cos(v * 3.2 + u * 0.4)) ** 3
    pigment = mix(light_fin, shadow, flecks)
    scales(frame, body, mask, pigment, np.clip(0.62 - v * 0.18, 0, 1))


def draw_school(
    frame: Frame, layout: Layout, phase: float, swimmers: tuple[Pursuit | None, ...]
) -> None:
    """Draw small fish first and detailed foreground koi last."""
    for i in reversed(range(len(FISH))):
        fish = FISH[i]
        pursuit = swimmers[i]
        pose = pursuit.pose if pursuit else idle_pose(fish, phase)
        body = Body.at(layout, fish, pose)
        strokes = {"koi": 15, "angel": 20, "tetra": 31, "cory": 25}[fish.species]
        beat = phase * strokes + i * 0.6
        draw = {"koi": koi, "angel": angel, "tetra": tetra, "cory": cory}[fish.species]
        draw(frame, body, fish.variant, beat)
        eye_x, eye_y = {
            "koi": (7.2, -0.82),
            "angel": (3.6, -0.45),
            "tetra": (3.4, -0.35),
            "cory": (4.5, -0.85),
        }[fish.species]
        eye = (
            EYE
            if fish.species in ("koi", "angel")
            else Ink("o", BONE, EYE.bg, bg_alpha=1)
        )
        frame.put(*layout.cell(*body.point(eye_x, eye_y)), eye)
        if fish.species == "koi":
            gloss = Ink("'", (255, 231, 154), (176, 70, 41), bg_alpha=1)
            frame.put(*layout.cell(*body.point(10.2, 0.32)), gloss)
