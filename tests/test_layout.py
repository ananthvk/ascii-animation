from ascii_animation import Frame, GlyphSize, Ink, Layer, Layout, TextStyle, styled_text
from ascii_animation.frame import compose


def test_layout_keeps_relative_positions_across_grid_sizes() -> None:
    """Check both axes and the pointer mapping across uneven density changes."""
    low = Layout(80, 30)
    high = Layout(240, 75)
    assert low.point(20, 12) == (20, 12)
    assert high.point(20, 12) == (60, 30)
    assert high.inverse(*high.point(20, 12)) == (20, 12)


def test_text_centering_and_size_survive_composition() -> None:
    """Keep sized glyph anchors through composition and clear replaced anchors."""
    source = Frame(12, 4)
    size = GlyphSize(2, 2, bold=True)
    styled_text(source, 0, 0, "AB", TextStyle(glyph=size, align="center"), width=12)
    assert source.text().splitlines()[0] == "    A B     "
    upper = Frame(12, 4)
    upper.put(4, 0, Ink("X"))
    composed = compose(12, 4, (Layer(source), Layer(upper)))
    assert composed.glyph_sizes == {6: size}
