import pytest

from ascii_animation.frame import Frame, Ink, Layer, compose


def test_translucent_background_covers_lower_glyph() -> None:
    """Translucent background covers lower glyph."""
    lower, upper = Frame(2, 2), Frame(2, 2)
    lower.put(0, 1, Ink("x", bg_alpha=1))
    upper.put(0, 1, Ink(" ", bg=(200, 0, 0), fg_alpha=0, bg_alpha=0.5))
    frame = compose(2, 2, [Layer(lower), Layer(upper)])
    assert frame.text() == "  \nx "
    assert frame.fa[2] == pytest.approx(0.5)
    assert tuple(frame.bg[2]) == (100, 0, 0)
