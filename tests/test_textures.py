"""Exercise image geometry, color planes, and reusable texture placement."""

from pathlib import Path
from unittest.mock import patch

import numpy as np
import pytest
from PIL import Image

from ascii_animation import (
    Frame,
    ImageOptions,
    Ink,
    clear_texture_cache,
    convert_image,
    load_texture,
)
from ascii_animation.colors import LIME, RED


def test_mapping_palette_alpha_and_clipped_scaling() -> None:
    """Preserve transparent holes while painting a clipped, scaled texture."""
    image = Image.new("RGBA", (3, 1))
    image.putdata([(250, 5, 1, 255), (10, 250, 9, 128), (255, 255, 255, 0)])
    options = ImageOptions(
        cols=3,
        rows=1,
        fit="stretch",
        mapping="value",
        glyphs=" X",
        palette=(RED, LIME),
        alpha_threshold=0.1,
    )
    texture = convert_image(image, options)
    assert texture.text() == "XX "
    cells = texture.frame()
    assert cells.fg[:2].tolist() == [list(RED.rgb), list(LIME.rgb)]
    assert cells.fa.tolist() == pytest.approx([1, 128 / 255, 0])
    assert cells.ba.tolist() == [0, 0, 0]
    canvas = Frame(4, 1)
    canvas.put(2, 0, Ink("Z"))
    texture.stamp(canvas, -2, 0, cols=6, rows=1, opacity=0.5)
    assert canvas.text() == "XXZ "
    assert canvas.fa[:2].tolist() == pytest.approx([64 / 255, 64 / 255])
    cells.glyph[:] = "z"
    assert texture.text() == "XX "


def test_fit_uses_physical_cell_aspect_and_transparent_padding() -> None:
    """Keep aspect correct with omitted dimensions or a padded fixed grid."""
    assert ImageOptions(cols=40, cell_aspect=0.5).grid_for(200, 100) == (40, 10)
    assert ImageOptions(rows=10, cell_aspect=0.5).grid_for(200, 100) == (40, 10)
    image = Image.new("RGB", (2, 1), "white")
    options = ImageOptions(cols=4, rows=4, cell_aspect=1, glyphs="X")
    result = convert_image(image, options)
    assert result.text().splitlines() == ["    ", "XXXX", "XXXX", "    "]


def test_custom_mapping_and_ordered_dithering_leave_alpha_unchanged() -> None:
    """Dither a custom half-tone while the source controls opacity."""
    image = Image.new("RGBA", (4, 4), (255, 255, 255, 128))
    result = convert_image(
        image,
        ImageOptions(cols=4, rows=4, fit="stretch", glyphs=" #", dithering="ordered"),
        mapper=lambda raw: np.full(raw.shape[:2], 0.5),
    )
    assert result.text().count("#") == 8
    alpha = result.frame().fa
    assert alpha[alpha > 0].tolist() == pytest.approx([128 / 255] * 8)


def test_texture_loader_decodes_once_per_path_and_configuration(tmp_path: Path) -> None:
    """Repeated file loads share the asset while an explicit reload decodes it again."""
    path = tmp_path / "tile.png"
    Image.new("RGB", (2, 1), "white").save(path)
    options = ImageOptions(cols=2)
    clear_texture_cache()
    with patch("ascii_animation.images.Image.open", wraps=Image.open) as image_open:
        first = load_texture(path, options)
        assert load_texture(path, ImageOptions(cols=2)) is first
        assert image_open.call_count == 1
        assert load_texture(path, options, cache=False) is not first
        assert image_open.call_count == 2


def test_cover_alignment_and_one_axis_stamp_scale() -> None:
    """Crop from the selected image edge and scale the omitted texture dimension."""
    image = Image.new("RGBA", (4, 1))
    image.putdata([(255, 0, 0, 255)] * 2 + [(0, 255, 0, 255)] * 2)
    options = ImageOptions(
        cols=2,
        rows=1,
        cell_aspect=1,
        fit="cover",
        resampling="nearest",
        mapping="value",
        glyphs="X",
        align_x=1,
    )
    texture = convert_image(image, options)
    assert texture.frame().fg.tolist() == [list(LIME.rgb)] * 2
    canvas = Frame(4, 3)
    texture.stamp(canvas, 0, 0, cols=4)
    assert canvas.text().splitlines() == ["XXXX", "XXXX", "    "]


def test_error_diffusion_preserves_completely_transparent_cells() -> None:
    """Keep diffusion out of transparent cells even for an inverted glyph ramp."""
    image = Image.new("RGBA", (4, 3), (128, 128, 128, 255))
    image.putpixel((1, 1), (255, 255, 255, 0))
    texture = convert_image(
        image,
        ImageOptions(
            cols=4,
            rows=3,
            fit="stretch",
            glyphs=" X",
            invert=True,
            dithering="floyd-steinberg",
        ),
    )
    assert 2 < texture.text().count("X") < 9
    assert texture.frame().glyph[5] == " "
    assert texture.frame().fa[5] == 0
