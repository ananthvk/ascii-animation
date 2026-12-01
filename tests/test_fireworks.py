"""Verify the loop, foreground color, and deterministic interactive bursts."""

from pathlib import Path

import numpy as np

from ascii_animation import Context, DisplayMode, Key, Pointer, PointerButton
from ascii_animation.discovery import load_scene
from ascii_animation.runtime import Runtime

FIREWORKS = Path(__file__).resolve().parents[1] / "scenes" / "fireworks"
PERIOD = 12


def test_show_and_glyph_colors_loop() -> None:
    """All animated styles have an exact seam and legible glyphs."""
    scene = load_scene(FIREWORKS)
    for mode in DisplayMode:
        runtime = Runtime(scene, Context(192, 84, display_mode=mode))
        opening = runtime.frame()
        runtime.advance(5.5)
        middle = runtime.frame()
        assert middle.text() != opening.text()
        assert bool(middle.ba.any()) == (mode is DisplayMode.CELLS)
        if mode is not DisplayMode.CELLS:
            assert not middle.bg.any()
            vivid = (np.ptp(middle.fg, axis=1) > 100) & (middle.fa > 0.6)
            assert np.count_nonzero(vivid[: middle.cols * 45]) > 40

        runtime.advance(PERIOD)
        closing = runtime.frame()
        assert np.array_equal(closing.glyph, opening.glyph)
        assert np.array_equal(closing.fg, opening.fg)
        assert np.array_equal(closing.fa, opening.fa)
        assert np.array_equal(closing.bg, opening.bg)
        assert np.array_equal(closing.ba, opening.ba)


def test_outline_has_an_authored_silhouette_and_keeps_clicks() -> None:
    """F cycles all modes on the same click and leaves outline interiors empty."""
    runtime = Runtime(load_scene(FIREWORKS), Context(192, 84))
    baseline = runtime.fork()
    runtime.send(Pointer("click", 158, 22, PointerButton.LEFT))
    for instance in (runtime, baseline):
        instance.advance(1.29)
        instance.send(Key("f"))
    glyphs = runtime.frame()
    runtime.send(Key("f"))
    baseline.send(Key("f"))
    outline = runtime.frame()
    outline_mode = runtime.display_mode
    assert outline_mode is DisplayMode.OUTLINE
    assert np.count_nonzero(outline.fa) < np.count_nonzero(glyphs.fa)
    assert outline.text() != baseline.frame().text()
    assert not outline.ba.any()
    runtime.send(Key("f"))
    assert runtime.display_mode is DisplayMode.CELLS
    assert runtime.tick == baseline.tick


def test_click_aim_replays_across_loop_and_style_switch() -> None:
    """A click aims a seeded shell that survives resizing and the loop seam."""
    live = Runtime(load_scene(FIREWORKS), Context(192, 84, seed=7))
    replay = Runtime(load_scene(FIREWORKS), Context(96, 42, seed=7))
    autoplay = Runtime(load_scene(FIREWORKS), Context(96, 42, seed=7))
    click_time = 11.8
    burst_time = PERIOD + 1.2
    for runtime in (live, replay, autoplay):
        runtime.advance(click_time)
    live.send(Pointer("click", 156, 24, PointerButton.LEFT))
    replay.send(Pointer("click", 78, 12, PointerButton.LEFT))

    live.resize(96, 42)
    for runtime in (live, replay, autoplay):
        runtime.send(Key("f"))
        runtime.send(Key("f", "up"))
        runtime.advance(burst_time)

    displayed = live.frame()
    assert not displayed.ba.any()
    assert np.array_equal(displayed.glyph, replay.frame().glyph)
    assert np.array_equal(displayed.fg, replay.frame().fg)
    aim = np.s_[5:20, 68:88]
    clicked = displayed.glyph.reshape(42, 96)[aim]
    baseline = autoplay.frame().glyph.reshape(42, 96)[aim]
    assert np.count_nonzero(clicked != baseline) > 12

    live.advance(click_time + PERIOD)
    live.send(Pointer("click", 78, 12, PointerButton.LEFT))
    live.advance(burst_time + PERIOD)
    second = live.frame().glyph.reshape(42, 96)[aim]
    assert not np.array_equal(second, clicked)
    assert not np.array_equal(second, baseline)

    live.advance(PERIOD * 2 + 5)
    autoplay.advance(PERIOD * 2 + 5)
    assert np.array_equal(live.frame().glyph, autoplay.frame().glyph)
