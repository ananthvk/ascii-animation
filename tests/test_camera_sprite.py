"""Core geometry checks for reusable cameras and sprite stamping."""

import pytest

from ascii_animation import (
    Camera2D,
    DepthBuffer,
    Frame,
    Ink,
    Layout,
    PerspectiveCamera,
    Sprite,
)
from ascii_animation.colors import GOLD


def test_camera_round_trip_and_perspective_clipping() -> None:
    """Camera motion must be reversible and distance must shrink projected offsets."""
    layout = Layout(100, 60)
    camera = Camera2D((13, 8), zoom=1.5, rotation_degrees=35)
    point = 18, 24
    assert camera.unproject(camera.project(point, layout), layout) == pytest.approx(
        point
    )
    projector = PerspectiveCamera(near=0.5, far=60)
    close = projector.project((0.5, 0, 2))
    far = projector.project((0.5, 0, 5))
    assert close is not None and far is not None and 0.5 < far.u < close.u
    assert projector.project((0, 0, 0.4)) is None
    assert projector.project((100, 0, 2)) is None


def test_depth_buffer_keeps_near_sample_and_sprite_flips_strokes() -> None:
    """A far sample cannot overwrite a nearer glyph, and reflection preserves shape."""
    frame = Frame(4, 1)
    depth = DepthBuffer(frame.cols, frame.rows)
    assert depth.put(frame, 0, 0, 2, Ink("N"))
    assert not depth.put(frame, 0, 0, 5, Ink("F"))
    tile = Sprite.from_text("/ o", palette={"o": Ink("O", GOLD)})
    tile.stamp(frame, 1, 0, flip_x=True)
    assert frame.text() == "NO \\"
    assert tuple(frame.fg[1]) == GOLD.rgb
    depth.clear()
    assert depth.put(frame, 0, 0, 5, Ink("F"))
