"""Keep the Lotus Pond style toggle and dense rain visible through the runtime."""

from pathlib import Path

import numpy as np

from ascii_animation import Context, Key
from ascii_animation.discovery import load_scene
from ascii_animation.runtime import Runtime

LOTUS_POND = Path(__file__).resolve().parents[1] / "scenes" / "lotus_pond"


def test_foreground_only_toggle_keeps_time_and_clears_background() -> None:
    """The key and startup option select the same glyph-only frame."""
    scene = load_scene(LOTUS_POND)
    context = Context(192, 54)
    runtime = Runtime(scene, context)
    runtime.advance(8)
    colored = runtime.frame()
    assert colored.ba.any()

    runtime.send(Key("f"))
    runtime.send(Key("f", "up"))
    foreground = runtime.frame()
    assert runtime.tick == 8 * context.tick_rate
    assert not foreground.ba.any()
    assert not foreground.bg.any()
    assert foreground.fa.any()

    configured = load_scene(LOTUS_POND)
    configured.configure({"foreground_only": "true"})
    direct = Runtime(configured, context)
    direct.advance(8)
    direct_frame = direct.frame()
    assert np.array_equal(foreground.glyph, direct_frame.glyph)
    assert np.array_equal(foreground.fg, direct_frame.fg)

    runtime.send(Key("f"))
    assert np.array_equal(runtime.frame().ba, colored.ba)


def test_dense_grid_keeps_multicell_rain_streaks() -> None:
    """Distant strokes and long drops retain distinct shapes at 105 rows."""
    cols, rows = 282, 105
    frame = Runtime(load_scene(LOTUS_POND), Context(cols, rows)).frame()
    strokes = (frame.glyph == "|").reshape(rows, cols)
    assert np.count_nonzero(strokes[:-2] & strokes[1:-1] & strokes[2:]) >= 20
