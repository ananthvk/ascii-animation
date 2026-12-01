import pytest

from ascii_animation import Frame, Ink
from ascii_animation.effects import Glow
from ascii_animation.particles import Particle


def test_glow_does_not_wrap_around_grid_edges() -> None:
    source = Frame(4, 3)
    source.put(0, 1, Ink("*", (240, 160, 50)))
    glow = Glow(0.4)(source)
    assert glow.ba[4] == pytest.approx(0.4)
    assert glow.ba[5] == pytest.approx(0.28)
    assert glow.ba[3] == 0
    assert source.ba[5] == 0


def test_particle_uses_age_for_motion_and_expiration() -> None:
    spark = Particle((5, 5), (2, -2), 1, 2, Ink(), (0, 4))
    assert spark.position(2) == (7, 5)
    assert spark.alive(2)
    assert not spark.alive(3)
