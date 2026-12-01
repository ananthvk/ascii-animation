import numpy as np

from ascii_animation import Frame, GlyphCycle, paint_intensity


def test_dither_distributes_intermediate_tone_and_preserves_endpoints() -> None:
    """Dither distributes intermediate tone and preserves endpoints."""
    frame = Frame(4, 4)
    paint_intensity(frame, np.full((4, 4), 0.5), ramp=" #", dither=True)
    assert np.count_nonzero(frame.glyph == "#") == 8
    assert np.array_equal(frame.fa > 0, frame.glyph == "#")
    paint_intensity(frame, np.repeat([0, 1], 8), ramp=" #", dither=True)
    assert frame.text().splitlines() == ["    ", "    ", "####", "####"]


def test_glyph_cycle_is_time_based_and_can_stop_at_final_glyph() -> None:
    """Glyph cycle is time based and can stop at final glyph."""
    loop = GlyphCycle("+.*", 0.1)
    assert [loop.at(t) for t in (-0.1, 0.1, 0.2, 0.3)] == ["+", ".", "*", "+"]
    assert GlyphCycle("+.*", 0.1, loop=False).at(10) == "*"
