"""Stable cell coverage and typography layout behavior."""

import numpy as np
import pytest

from ascii_animation import (
    Frame,
    GlyphSize,
    Gradient,
    Ink,
    Mask,
    TextStyle,
    styled_text,
)


def test_mask_scales_both_channels_without_editing_source() -> None:
    """Zero coverage clears hidden glyph metadata while fractional alpha survives."""
    source = Frame(2, 1)
    ink = Ink("X", fg_alpha=0.5, bg_alpha=0.8)
    source.put(0, 0, ink)
    source.put(1, 0, ink, glyph_size=GlyphSize(2, 1))
    field = np.array([[0.5, 0]])
    mask = Mask(field)
    field.fill(1)
    clipped = mask(source)
    assert clipped.text() == "X "
    assert clipped.fa.tolist() == pytest.approx([0.25, 0])
    assert clipped.ba.tolist() == pytest.approx([0.4, 0])
    assert not clipped.glyph_sizes
    assert source.text() == "XX"
    assert not mask.coverage().flags.writeable
    assert mask.inverted().coverage().tolist() == [[0.5, 1]]
    with pytest.raises(ValueError, match="grids differ"):
        mask(Frame(1, 2))


def test_geometric_masks_include_boundary_and_feather() -> None:
    """Rectangle and circle definitions use integer cell coordinates."""
    box = Mask.rectangle(4, 2, (2, 1), (1, 0))
    assert box.coverage().tolist() == [[0, 1, 1, 0], [0, 1, 1, 0]]
    disc = Mask.circle(3, 3, (1, 1), 1, feather=1)
    assert disc.coverage()[1].tolist() == [0.5, 1, 0.5]
    assert disc.coverage()[0, 0] < 0.1


def test_reveal_uses_wrapped_layout_and_alpha_gradient() -> None:
    """Progressive text keeps the last line centered and preserves explicit alpha."""
    frame = Frame(7, 2)
    style = TextStyle(
        align="center",
        ink=Ink(fg_alpha=0.5),
        gradient=Gradient.from_colors((10, 30, 50, 0.4), (70, 90, 110, 1.0)),
    )
    styled_text(frame, 0, 0, "HELLO WORLD", style, width=7, wrap=True, reveal=7)
    assert frame.text().splitlines() == [" HELLO ", " WO    "]
    assert frame.fg[1].tolist() == [20, 40, 60]
    assert frame.fa[1] == pytest.approx(0.25)
