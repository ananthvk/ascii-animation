import numpy as np

from ascii_animation import Frame, Ink
from ascii_animation.graphics import bezier, polygon, smooth_graph


def test_bezier_partial_curve_reaches_expected_midpoint() -> None:
    """Bezier partial curve reaches expected midpoint."""
    frame = Frame(11, 11)
    bezier(frame, [(0, 0), (5, 10), (10, 0)], Ink(), end=0.5)
    rows = frame.text().splitlines()
    assert rows[0][0] == "*"
    assert rows[5][5] == "*"
    assert all("*" not in row[6:] for row in rows)


def test_polygon_fill_leaves_outside_empty() -> None:
    """Polygon fill leaves outside empty."""
    frame = Frame(7, 7)
    polygon(frame, [(1, 1), (5, 1), (3, 5)], Ink(), fill=True)
    rows = frame.text().splitlines()
    assert rows[2][3] == "*"
    assert rows[5][1] == " "


def test_smooth_graph_splits_coverage_between_adjacent_rows() -> None:
    """Smooth graph splits coverage between adjacent rows."""
    frame = Frame(3, 3)
    smooth_graph(frame, lambda x: 0.25, -0.5, 2.5, Ink("-"))
    assert np.allclose(frame.fa.reshape(3, 3)[:, 1], [0.75, 0.25, 0])
    assert frame.text().splitlines() == ["---", "---", "   "]
