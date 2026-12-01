import pytest

from ascii_animation import Frame, Ink, Layer
from ascii_animation.effects import Blur, Glow, Haze, Ripple, Trail
from ascii_animation.frame import compose
from ascii_animation.particles import Particle


def test_glow_does_not_wrap_around_grid_edges() -> None:
    """Glow does not wrap around grid edges."""
    source = Frame(4, 3)
    source.put(0, 1, Ink("*", (240, 160, 50)))
    glow = Glow(0.4)(source)
    assert glow.ba[4] == pytest.approx(0.4)
    assert glow.ba[5] == pytest.approx(0.28)
    assert glow.ba[3] == 0
    assert source.ba[5] == 0


def test_particle_uses_age_for_motion_and_expiration() -> None:
    """Particle uses age for motion and expiration."""
    spark = Particle((5, 5), (2, -2), 1, 2, Ink(), (0, 4))
    assert spark.position(2) == (7, 5)
    assert spark.alive(2)
    assert not spark.alive(3)


def test_blur_uses_alpha_weighted_color_without_moving_glyphs() -> None:
    """Blur uses alpha weighted color without moving glyphs."""
    source = Frame(5, 5)
    source.put(2, 2, Ink("@", bg=(140, 50, 0), bg_alpha=1))
    result = Blur()(source)
    assert result.text() == source.text()
    assert result.ba[13] == pytest.approx(1 / 9)
    assert tuple(result.bg[13]) == (140, 50, 0)
    assert result.fa[13] == 0


def test_trail_and_custom_effect_remain_independent_of_render_order() -> None:
    """Trail and custom effect remain independent of render order."""
    old, present = Frame(2, 1), Frame(2, 1)
    old.put(0, 0, Ink("+"))
    present.put(1, 0, Ink("*"))

    def recolor(frame: Frame) -> Frame:
        """Return a red-tinted copy for custom effect composition."""
        result = frame.copy()
        result.fg[:] = (255, 0, 0)
        return result

    layer = Layer(present, effects=(Trail((old,)), recolor))
    for _ in range(2):
        out = compose(2, 1, (layer,))
        assert out.text() == "+*"
        assert tuple(out.fg[0]) == (255, 0, 0)
        assert out.fa[0] == pytest.approx(0.5)
        assert old.fa[0] == 1


def test_haze_applies_veil_without_replacing_the_glyph() -> None:
    """Haze applies veil without replacing the glyph."""
    source = Frame(1, 1)
    source.put(0, 0, Ink("x"))
    result = Haze((10, 20, 30), 0.25)(source)
    assert result.text() == "x"
    assert result.fa[0] == pytest.approx(0.75)
    assert tuple(result.bg[0]) == (10, 20, 30)


def test_ripple_moves_a_ring_of_cells_with_their_style() -> None:
    """Ripple moves a ring of cells with their style."""
    source = Frame(11, 1)
    source.put(2, 0, Ink("x", (120, 50, 10)))
    result = Ripple((0, 0), age=1, speed=2, width=2, amplitude=2)(source)
    assert result.glyph[3] == "x"
    assert tuple(result.fg[3]) == (120, 50, 10)
    assert source.glyph[3] == " "


def test_foreground_glow_does_not_darkly_fill_the_background() -> None:
    """A character halo draws neighbors without changing either background plane."""
    source = Frame(3, 3)
    source.put(1, 1, Ink("*", (240, 120, 60), (14, 8, 2), bg_alpha=1))
    glow = Glow(channels="foreground")(source)
    assert glow.glyph[5] == "."
    assert glow.fa[5] > 0
    assert (glow.bg == source.bg).all()
    assert (glow.ba == source.ba).all()
