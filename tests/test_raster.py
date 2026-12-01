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
