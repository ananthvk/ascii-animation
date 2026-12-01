"""Stable geometric behavior for drawable texture trees."""

import pytest

from ascii_animation import (
    Frame,
    Ink,
    Layout,
    Object2D,
    Sprite,
    Texture,
    Transform2D,
    draw_object,
)


def test_children_inherit_transform_and_opacity() -> None:
    """Map source cell centers through parent rotation with inherited alpha."""
    source = Frame(2, 1)
    source.put(0, 0, Ink("A"))
    source.put(1, 0, Ink("B"))
    child = Object2D(Texture(source), Transform2D(position=(1, 0)), opacity=0.5)
    group = Object2D(
        transform=Transform2D(position=(3, 1), rotation=90),
        children=(child,),
        opacity=0.5,
    )
    target = Frame(5, 5)
    draw_object(target, group)
    assert target.text().splitlines() == ["     ", "     ", "  A  ", "  B  ", "     "]
    assert target.fa[[12, 17]].tolist() == pytest.approx([0.25, 0.25])


def test_pivot_and_layout_are_independent() -> None:
    """The pivot stays fixed locally, with design scaling applied last."""
    pose = Transform2D(position=(2, 3), scale=(3, 4), rotation=90, pivot=(1, 1))
    assert pose.apply((1, 1)) == pytest.approx((3, 4))
    assert pose.apply((2, 1)) == pytest.approx((3, 7))
    assert Transform2D().mix(Transform2D(rotation=360), 0.5).rotation == 180
    source = Frame(1, 1)
    source.put(0, 0, Ink("X"))
    target = Frame(6, 4)
    draw_object(
        target,
        Object2D(Texture(source), Transform2D(position=(1, 0))),
        layout=Layout(6, 4, 3, 2),
    )
    assert target.text().splitlines()[:2] == ["  XX  ", "  XX  "]


def test_sprite_texture_preserves_transparency_and_palette() -> None:
    """Baking a sprite keeps its transparent cells and resolved glyph styles."""
    sprite = Sprite.from_text("A B", palette={"B": Ink("!", fg_alpha=0.25)})
    frame = sprite.as_texture().frame()
    assert frame.text() == "A !"
    assert frame.fa.tolist() == pytest.approx([1, 0, 0.25])
