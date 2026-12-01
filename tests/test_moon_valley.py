"""Verify Moon Valley's natural loop and replayable presentation toggle."""

from pathlib import Path

import numpy as np

from ascii_animation import Context, Key
from ascii_animation.discovery import load_scene
from ascii_animation.runtime import Runtime

MOON_VALLEY = Path(__file__).resolve().parents[1] / "scenes" / "moon_valley"


def test_motion_returns_to_the_opening_frame() -> None:
    """Water and wind change glyphs during playback and rejoin at the seam."""
    runtime = Runtime(load_scene(MOON_VALLEY), Context(180, 68))
    opening = runtime.frame()
    runtime.advance(7.4)
    assert runtime.frame().text() != opening.text()

    runtime.advance(24)
    seam = runtime.frame()
    assert seam.text() == opening.text()
    assert np.array_equal(seam.fg, opening.fg)
    assert np.array_equal(seam.bg, opening.bg)


def test_style_switch_preserves_phase_and_works_through_resize() -> None:
    """The typed F key clears cell backgrounds and keeps glyphs and time."""
    context = Context(180, 68)
    runtime = Runtime(load_scene(MOON_VALLEY), context)
    runtime.advance(7.4)
    colored = runtime.frame()
    assert colored.ba.all()

    runtime.send(Key("f"))
    runtime.send(Key("f", "up"))
    glyph_only = runtime.frame()
    assert glyph_only.text() == colored.text()
    assert glyph_only.fa.any()
    assert not glyph_only.ba.any()
    assert not glyph_only.bg.any()
    visible = glyph_only.fa > 0
    colored_chroma = np.ptp(colored.fg[visible], axis=1).mean()
    glyph_chroma = np.ptp(glyph_only.fg[visible], axis=1).mean()
    assert glyph_chroma > colored_chroma * 1.5

    runtime.resize(144, 54)
    configured = load_scene(MOON_VALLEY)
    configured.configure({"foreground_only": "true"})
    direct = Runtime(configured, Context(144, 54))
    direct.advance(7.4)
    assert runtime.tick == direct.tick
    resized = runtime.frame()
    expected = direct.frame()
    assert resized.text() == expected.text()
    assert np.array_equal(resized.fg, expected.fg)

    runtime.send(Key("f"))
    assert runtime.frame().ba.all()
