from ascii_animation import Frame, Ink
from ascii_animation.raster import Rasterizer


def test_grid_can_outgrow_preview_without_losing_logical_cells() -> None:
    """Grid can outgrow preview without losing logical cells."""
    frame = Frame(240, 140)
    frame.put(238, 138, Ink("X"))
    raster = Rasterizer(120, 70, frame.cols, frame.rows)
    assert raster(frame).get_size() == (120, 70)
    assert raster.cell_at(119, 69) == (238, 138, True)
    assert raster.cell_at(120, 70) == (240, 140, False)


def test_dense_rgba_downscale_preserves_straight_color() -> None:
    """Downsample opaque red beside transparency without darkening the hue."""
    frame = Frame(2, 1)
    frame.put(0, 0, Ink(" ", bg=(255, 0, 0), bg_alpha=1))
    raster = Rasterizer(1, 1, 2, 1)
    pixel = raster.render(frame, transparent=True).get_at((0, 0))
    assert pixel.r >= 254
    assert 120 <= pixel.a <= 130
