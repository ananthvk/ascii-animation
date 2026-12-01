"""Looping swim paths and fixed-step feeding behavior for Glasswater."""

from dataclasses import dataclass
from math import atan2, cos, hypot, pi, sin, tau
from typing import Literal

from ascii_animation import RandomSource
from ascii_animation.layout import Point

WIDTH, HEIGHT = 180, 66
LOOP_SECONDS = 24
SURFACE = 4
BED = 56
FOOD_LIFETIME = 8.0
FOOD_PER_CLICK = 8
MAX_PELLETS = 3 * FOOD_PER_CLICK
SINK_SPEED = 3.5
RETURN_SECONDS = 2.6
BITE_SECONDS = 0.55
DROP_RIPPLE_SECONDS = 1.0
BITE_RADIUS = 2.35
MAX_FORAGERS = 4

type Species = Literal["koi", "angel", "tetra", "cory"]


@dataclass(frozen=True)
class Fish:
    """Describe the silhouette, coloring, and separate idle and pursuit motion."""

    species: Species
    size: float
    variant: int
    center: Point
    span: Point
    phase: float
    laps: int
    speed: float
    agility: float


FISH = (
    Fish("koi", 1.25, 0, (88, 27), (49, 8), -0.45, 1, 34, 2.6),
    Fish("koi", 0.99, 1, (100, 43), (48, 5), 2.94, 1, 31, 2.9),
    Fish("angel", 1.04, 0, (46, 34), (19, 5.5), -0.34, 1, 22, 3.6),
    Fish("angel", 0.77, 1, (130, 30), (21, 7), 0.95, 1, 23, 4.0),
    Fish("cory", 0.85, 0, (64, 50), (33, 3), -0.39, 2, 31, 4.5),
    Fish("cory", 0.73, 1, (113, 52), (32, 2), 2.32, 2, 32, 5.0),
    *(
        Fish(
            "tetra",
            size,
            i,
            (98 + x, 15 + y),
            (39, 4.5),
            2.5 + x * 0.009,
            2,
            38,
            6.5,
        )
        for i, (x, y, size) in enumerate(
            (
                (-19, 0, 0.64),
                (-11, 3, 0.73),
                (-9, -3, 0.64),
                (0, 0, 0.79),
                (7, 4, 0.65),
                (12, -2, 0.71),
                (21, 2, 0.70),
            )
        )
    ),
)


@dataclass(frozen=True)
class Foraging:
    """Set reaction time, sight, feeding depth, and approach by species."""

    reaction: float
    sight: float
    depth: tuple[float, float]
    arc_seconds: float
    turn_offset: float
    rest: float
    limit: int = 1


FORAGING: dict[Species, Foraging] = {
    "tetra": Foraging(0.32, 34, (SURFACE, 48), 0.32, 2.4, 1.5, limit=2),
    "angel": Foraging(1.40, 35, (SURFACE, 52), 0.92, 5.3, 2.4),
    "koi": Foraging(1.86, 49, (SURFACE, BED + 1), 1.30, 10, 2.1),
    "cory": Foraging(0.90, 43, (BED - 7, BED + 1), 0.48, 3, 1.8),
}


@dataclass(frozen=True)
class Pose:
    """A fish's center and velocity in design units and units per second."""

    x: float
    y: float
    vx: float
    vy: float

    @property
    def pitch(self) -> float:
        """Turn the nose toward a climb or dive within a natural tilt range."""
        return 0.62 * atan2(1.48 * self.vy, abs(self.vx) + 5)

    @property
    def width(self) -> float:
        """Foreshorten a fish as it swings round to face the viewer."""
        return 0.33 + 0.67 * abs(self.vx) / hypot(self.vx, 2.9)

    @property
    def facing(self) -> float:
        """Mirror the body when moving to the left."""
        return 1.0 if self.vx >= 0 else -1.0

    def point(self, u: float, v: float, size: float) -> Point:
        """Project a feature of a fish from its local coordinates."""
        x, y = u * self.width * size, v * size
        angle = self.pitch
        return (
            self.x + self.facing * (x * cos(angle) - y * sin(angle)),
            self.y + x * sin(angle) + y * cos(angle),
        )


@dataclass(frozen=True)
class Pursuit:
    """Keep the current pose and either a food claim or a timed return path."""

    pose: Pose
    target: int | None = None
    since: float = 0
    rest_until: float = 0
    return_at: float = 0
    departure: Pose | None = None


@dataclass(frozen=True)
class Pellet:
    """A crumb with a seeded initial offset, spread, and sink speed."""

    index: int
    x: float
    y: float
    born: float
    drift: float
    fall: float

    def at(self, now: float) -> Point:
        """Let the pellet fan out, sway, and sink toward the gravel."""
        age = now - self.born
        x = self.x + self.drift * age / (1 + age)
        x += 0.6 * sin(age * 3 + self.index) * min(age, 1)
        return min(WIDTH - 2, max(2, x)), min(BED + 0.5, self.y + self.fall * age)


@dataclass(frozen=True)
class Splash:
    """A brief ring at a feeding click or at a fish's bite."""

    x: float
    y: float
    born: float
    bitten: bool = False

    @property
    def lifetime(self) -> float:
        """Give the click ring more time to expand than the bite sparks."""
        return BITE_SECONDS if self.bitten else DROP_RIPPLE_SECONDS


@dataclass(frozen=True)
class Feeding:
    """Keep food, transient marks, and active motion in replayable state."""

    pellets: tuple[Pellet, ...] = ()
    swimmers: tuple[Pursuit | None, ...] = (None,) * len(FISH)
    splashes: tuple[Splash, ...] = ()
    drops: int = 0


def idle_pose(fish: Fish, phase: float) -> Pose:
    """Sample an orbit and its tangent, with species-specific depth motion."""
    angle = phase * fish.laps + fish.phase
    rate = tau * fish.laps / LOOP_SECONDS
    x, y = fish.center
    rx, ry = fish.span
    harmonic, offset = {
        "koi": (1, 0.80),
        "angel": (2, 0.45),
        "tetra": (1, -0.70),
        "cory": (3, 0.40),
    }[fish.species]
    depth = harmonic * angle + offset
    return Pose(
        x + rx * sin(angle),
        y + ry * sin(depth),
        rx * rate * cos(angle),
        ry * harmonic * rate * cos(depth),
    )


def scatter_food(
    state: Feeding, x: float, y: float, now: float, random: RandomSource
) -> Feeding:
    """Drop a bounded handful of crumbs at the click's design coordinates."""
    x = min(WIDTH - 3, max(3, x))
    y = min(BED - 2, max(SURFACE + 2, y))
    rng = random.stream("food", state.drops)
    crumbs = tuple(
        Pellet(
            state.drops * FOOD_PER_CLICK + i,
            x + rng.uniform(-1.8, 1.8),
            y + rng.uniform(-0.7, 0.7),
            now,
            (i - (FOOD_PER_CLICK - 1) / 2) * 2.6 + rng.uniform(-0.6, 0.6),
            SINK_SPEED * rng.uniform(0.60, 1.45),
        )
        for i in range(FOOD_PER_CLICK)
    )
    return Feeding(
        (state.pellets + crumbs)[-MAX_PELLETS:],
        state.swimmers,
        (*state.splashes[-MAX_PELLETS:], Splash(x, y, now)),
        state.drops + 1,
    )


def mouth(fish: Fish, pose: Pose) -> Point:
    """Estimate the mouth position for both pursuit and bite contact."""
    reach = {"koi": 10.4, "angel": 6.0, "tetra": 4.7, "cory": 6.4}[fish.species]
    return pose.point(reach, 0.45, fish.size)


def pursuit_pose(
    fish: Fish, pose: Pose, target: Point, approach: float, clearance: float, dt: float
) -> Pose:
    """Drift around the food, then close the gap with species-specific steering."""
    mx, my = mouth(fish, pose)
    x, y = target
    dx, dy = x - mx, y - my
    reach = FORAGING[fish.species].turn_offset * approach
    # Approach from a different depth and carry momentum through the turn.
    if fish.species == "cory":
        dy -= reach * 0.4
    else:
        dy += (1 if y < 38 else -1) * reach * 0.7
    dx += pose.facing * reach * 0.5
    if dx * pose.vx < 0 and (x - pose.x) * pose.vx > 0 and abs(dy) < BITE_RADIUS:
        dx = (x - pose.x) * 0.4
    distance = hypot(dx, dy * 1.7)
    speed = min(fish.speed * (1 - 0.40 * approach), 4 + 1.5 * distance)
    scale = speed / max(distance, 0.1)
    turn = min(1, dt * fish.agility)
    vx = pose.vx + (dx * scale - pose.vx) * turn
    vy = pose.vy + (dy * scale + clearance - pose.vy) * turn
    return Pose(
        min(WIDTH - 5, max(5, pose.x + vx * dt)),
        min(BED + 0.5, max(SURFACE + 2, pose.y + vy * dt)),
        vx,
        vy,
    )


def coast_home(previous: Pursuit, idle: Pose, now: float) -> Pursuit | None:
    """Blend from a decelerating departure to the moving idle route."""
    origin = previous.departure or previous.pose
    began = previous.return_at if previous.departure is not None else now
    age = now - began
    if age >= RETURN_SECONDS and now >= previous.rest_until:
        return None
    progress = min(1, age / RETURN_SECONDS)
    weight = (1 - cos(pi * progress)) / 2
    rate = pi * sin(pi * progress) / (2 * RETURN_SECONDS)
    glide = age / (1 + 2.5 * age)
    glide_rate = 1 / (1 + 2.5 * age) ** 2
    x, y = origin.x + origin.vx * glide, origin.y + origin.vy * glide
    dx, dy = idle.x - x, idle.y - y
    pose = Pose(
        x + dx * weight,
        y + dy * weight,
        origin.vx * glide_rate * (1 - weight) + idle.vx * weight + dx * rate,
        origin.vy * glide_rate * (1 - weight) + idle.vy * weight + dy * rate,
    )
    return Pursuit(
        pose, rest_until=previous.rest_until, return_at=began, departure=origin
    )


def food_interest(
    fish: Fish, pose: Pose, pellet: Pellet, position: Point, now: float
) -> float | None:
    """Rank a visible crumb once a fish has had time to notice it."""
    style = FORAGING[fish.species]
    x, y = position
    age = now - pellet.born
    hesitation = ((fish.variant * 13 + pellet.index // FOOD_PER_CLICK * 7) % 11) / 11
    if (
        age < style.reaction + hesitation * 1.10
        or not style.depth[0] <= y <= style.depth[1]
    ):
        return None
    mx, my = mouth(fish, pose)
    distance = hypot(x - mx, (y - my) * 1.7)
    if distance > style.sight + age * 10:
        return None
    behind = max(0, (mx - x) * pose.facing)
    return (distance + 0.6 * behind) / fish.speed + hesitation * 0.25


def give_space(index: int, poses: list[Pose], target: Point) -> float:
    """Ease vertically around neighboring fish while approaching a crumb."""
    pose = poses[index]
    room = 0.0
    for i, other in enumerate(poses):
        if i == index:
            continue
        size = FISH[index].size + FISH[i].size
        dx, dy = pose.x - other.x, pose.y - other.y
        horizontal = max(0, 1 - abs(dx) / (9 * size))
        vertical = max(0, 1 - abs(dy) / (4.5 * size))
        direction = 1 if (dy, index) > (0, i) else -1
        room += direction * 5 * horizontal * vertical
    target_distance = hypot(target[0] - pose.x, 1.7 * (target[1] - pose.y))
    return max(-6, min(6, room)) * min(1, target_distance / 14)


def advance_feeding(state: Feeding, now: float, phase: float, dt: float) -> Feeding:
    """Keep existing claims, offer new crumbs by distance, and resolve bites."""
    if not state.pellets and not state.splashes and not any(state.swimmers):
        return state
    pellets = {
        pellet.index: pellet
        for pellet in state.pellets
        if now - pellet.born < FOOD_LIFETIME
    }
    positions = {index: pellet.at(now) for index, pellet in pellets.items()}
    splashes = [s for s in state.splashes if now - s.born < s.lifetime]
    idle = [idle_pose(fish, phase) for fish in FISH]
    poses = [
        swimmer.pose if swimmer is not None else home
        for swimmer, home in zip(state.swimmers, idle, strict=True)
    ]
    targets = {
        i: swimmer.target
        for i, swimmer in enumerate(state.swimmers)
        if swimmer is not None
        and swimmer.target is not None
        and swimmer.target in pellets
    }
    claimed = set(targets.values())
    active = {species: 0 for species in FORAGING}
    for i in targets:
        active[FISH[i].species] += 1
    offers = sorted(
        (score, i, index)
        for i, (fish, pose) in enumerate(zip(FISH, poses, strict=True))
        if i not in targets
        if (swimmer := state.swimmers[i]) is None or now >= swimmer.rest_until
        for index, point in positions.items()
        if index not in claimed
        if (score := food_interest(fish, pose, pellets[index], point, now)) is not None
    )
    for _, i, offered in offers:
        if len(targets) >= MAX_FORAGERS:
            break
        species = FISH[i].species
        if (
            i not in targets
            and offered not in claimed
            and active[species] < FORAGING[species].limit
        ):
            targets[i] = offered
            claimed.add(offered)
            active[species] += 1

    swimmers: list[Pursuit | None] = []
    for i, fish in enumerate(FISH):
        previous = state.swimmers[i]
        index = targets.get(i)
        if index is None:
            swimmers.append(coast_home(previous, idle[i], now) if previous else None)
            continue
        x, y = positions[index]
        since = previous.since if previous and previous.target == index else now
        style = FORAGING[fish.species]
        approach = max(0, 1 - (now - since) / style.arc_seconds)
        clearance = give_space(i, poses, (x, y))
        pose = pursuit_pose(fish, poses[i], (x, y), approach, clearance, dt)
        mx, my = mouth(fish, pose)
        if hypot(x - mx, (y - my) * 1.7) <= BITE_RADIUS:
            del pellets[index]
            splashes.append(Splash(x, y, now, bitten=True))
            swimmers.append(Pursuit(pose, rest_until=now + style.rest))
        else:
            swimmers.append(Pursuit(pose, index, since))
    return Feeding(
        tuple(pellets.values()), tuple(swimmers), tuple(splashes), state.drops
    )
