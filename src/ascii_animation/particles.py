"""Time-based particles for deterministic scenes and effects."""

from collections.abc import Iterable
from dataclasses import dataclass, replace

from .frame import DEFAULT_GLYPH_SIZE, Frame, GlyphSize, Ink
from .layout import Layout, Point


@dataclass(frozen=True)
class Particle:
    """Describe a styled particle and its time-based trajectory."""

    origin: Point
    velocity: Point
    born: float
    lifespan: float
    ink: Ink
    acceleration: Point = (0, 0)

    def __post_init__(self) -> None:
        """Reject particles with no positive lifetime."""
        if self.lifespan <= 0:
            raise ValueError("Particle lifespan must be positive")

    def alive(self, seconds: float) -> bool:
        """Check whether this time falls in the particle lifetime."""
        return self.born <= seconds < self.born + self.lifespan

    def position(self, seconds: float) -> Point:
        """Evaluate position under constant acceleration at the supplied time."""
        age = seconds - self.born
        x, y = self.origin
        vx, vy = self.velocity
        ax, ay = self.acceleration
        return x + age * vx + 0.5 * ax * age**2, y + age * vy + 0.5 * ay * age**2


def draw_particles(
    frame: Frame,
    particles: Iterable[Particle],
    seconds: float,
    *,
    layout: Layout | None = None,
) -> None:
    """Paint live particles, optionally converting positions from design units."""
    size = DEFAULT_GLYPH_SIZE if layout is None else GlyphSize(*layout.text_size())
    for particle in particles:
        if particle.alive(seconds):
            x, y = particle.position(seconds)
            if layout is not None:
                x, y = layout.point(x, y)
            fade = 1 - (seconds - particle.born) / particle.lifespan
            ink = particle.ink
            frame.put(
                round(x),
                round(y),
                replace(
                    ink,
                    fg_alpha=ink.fg_alpha * fade,
                    bg_alpha=ink.bg_alpha * fade,
                ),
                glyph_size=size,
            )
