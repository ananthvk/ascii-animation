"""Regression checks for the RGBA authoring contract."""

from dataclasses import replace

import numpy as np
import pytest

from ascii_animation import Color, Frame, Gradient, Ink
from ascii_animation.colors import BLACK, GOLD, RED, TRANSPARENT, named


def test_hsl_and_hsv_wrap_hue_and_keep_alpha() -> None:
    """Known hue values and channel round trips should agree."""
    color = Color.from_hsl(-120, 1, 0.5, 0.4)
    assert color.rgba == (0, 0, 255, 0.4)
    assert Color.from_hsv(*color.to_hsv(), alpha=color.alpha) == color
    assert Color.from_hsl(*color.to_hsl(), alpha=color.alpha) == color
    assert RED.shift_hue(120).rgb == (0, 255, 0)
    assert color.darken(0.2).alpha == 0.4
    assert color.brightness(0).rgb == BLACK.rgb


def test_ink_accepts_rgba_and_plain_rgb_without_double_applying_alpha() -> None:
    """Preserve legacy transparent RGB backgrounds and multiply RGBA opacity once."""
    ink = Ink("*", GOLD.with_alpha(0.5), (20, 40, 60, 0.4), fg_alpha=0.5)
    assert ink.foreground == GOLD.with_alpha(0.25)
    assert ink.background.rgba == (20, 40, 60, 0.4)
    assert replace(ink, fg_alpha=0.2).fg_alpha == 0.2
    assert Ink(bg=(4, 5, 6)).bg_alpha == 0
    frame = Frame(2, 1)
    frame.fill_background(GOLD.with_alpha(0.2))
    assert np.all(frame.bg == GOLD.rgb)
    assert np.allclose(frame.ba, 0.2)


def test_gradient_scalar_and_field_match() -> None:
    """Produce the same palette colors for a sample or a vectorized field."""
    gradient = Gradient.from_colors(TRANSPARENT, RED)
    rgb, alpha = gradient.planes([[0, 0.5, 1]])
    assert rgb.tolist() == [[list(gradient.sample(t).rgb) for t in (0, 0.5, 1)]]
    assert alpha[0, 1] == pytest.approx(0.5)
    assert named("sky-blue") == named("Sky Blue")
    assert Color.from_hex("#abc7").to_hex(alpha=True) == "#aabbcc77"
