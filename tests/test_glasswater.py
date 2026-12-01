"""Verify Glasswater's loop, display palette, and fixed-step feeding."""

from pathlib import Path

import numpy as np

from ascii_animation import Context, DisplayMode, Key, Pointer, PointerButton
from ascii_animation.discovery import load_scene
from ascii_animation.runtime import Runtime

SCENE = Path(__file__).resolve().parents[1] / "scenes" / "glasswater"
WIDTH, HEIGHT = 180, 66
LOOP_SECONDS = 24


def test_aquarium_loops_in_both_modes() -> None:
    """Fish, plants, and bubbles return to the exact opening frame."""
    for mode in (DisplayMode.CELLS, DisplayMode.GLYPHS):
        runtime = Runtime(load_scene(SCENE), Context(WIDTH, HEIGHT, display_mode=mode))
        opening = runtime.frame()
        runtime.advance(6.5)
        assert runtime.frame().text() != opening.text()
        runtime.advance(LOOP_SECONDS)
        closing = runtime.frame()
        for plane in ("glyph", "fg", "bg", "fa", "ba"):
            assert np.array_equal(getattr(opening, plane), getattr(closing, plane))
        assert opening.glyph_sizes == closing.glyph_sizes


def test_f_lifts_fish_colors_without_resetting_the_tank() -> None:
    """Use the shared mode key to exchange cell paper for bold, brighter ink."""
    runtime = Runtime(load_scene(SCENE), Context(WIDTH, HEIGHT))
    runtime.advance(1.2)
    state = runtime.model
    colored = runtime.frame()
    assert colored.ba.all()
    runtime.send(Key("f"))
    runtime.send(Key("f", "up"))
    glyphs = runtime.frame()
    bold = list(glyphs.glyph_sizes)
    assert len(bold) > 100
    assert (
        np.ptp(glyphs.fg[bold], axis=1).mean() > np.ptp(colored.fg[bold], axis=1).mean()
    )
    assert glyphs.fg[bold].max(axis=1).mean() > colored.fg[bold].max(axis=1).mean()
    assert not glyphs.ba.any()
    assert glyphs.text() == colored.text()
    assert runtime.model is state
    runtime.send(Key("f"))
    assert runtime.display_mode is DisplayMode.CELLS


def test_fish_feed_in_stages_and_keep_swimming_through_resize() -> None:
    """Nearby fish react in stages, take bites, and resume their routes."""
    tank = Runtime(load_scene(SCENE), Context(WIDTH, HEIGHT, seed=0))
    tank.advance(0.8)
    tank.send(Pointer("click", 93, 23, PointerButton.LEFT))
    idle = Runtime(load_scene(SCENE), tank.ctx)
    # The bottom of the frame is well outside the crumb scatter and click ripple.
    deep_water = np.s_[34:54, :]
    tank.advance(1.1)
    idle.advance(1.1)
    first = tank.frame()
    assert first.text() != idle.frame().text()
    tank.advance(1.55)
    idle.advance(1.55)
    early = tank.frame().glyph.reshape(HEIGHT, WIDTH)
    baseline = idle.frame().glyph.reshape(HEIGHT, WIDTH)
    assert np.array_equal(early[deep_water], baseline[deep_water])

    replay = tank.fork()
    tank.resize(WIDTH // 2, HEIGHT // 2)
    for instance in (tank, replay, idle):
        instance.advance(4.6)
    late = replay.frame().glyph.reshape(HEIGHT, WIDTH)
    baseline = idle.frame().glyph.reshape(HEIGHT, WIDTH)
    assert not np.array_equal(late[deep_water], baseline[deep_water])
    replay.resize(WIDTH // 2, HEIGHT // 2)
    assert np.array_equal(tank.frame().fg, replay.frame().fg)
    tank.advance(LOOP_SECONDS)
    fresh = Runtime(load_scene(SCENE), tank.ctx)
    assert np.array_equal(tank.frame().fg, fresh.frame().fg)
