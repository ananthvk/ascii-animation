"""Verify package isolation and scene-relative paths."""

from pathlib import Path

import pytest

from ascii_animation.discovery import discover, load_scene
from ascii_animation.runtime import Context, Runtime

ENTRY = """
from ascii_animation import Ink, Layer, Scene, Transition

class Example(Scene):
    def init(self, ctx):
        from .local import symbol
        return symbol + self.asset_path("letter.txt").read_text()
    def update(self, model, msg):
        return Transition(model)
    def view(self, model, ctx):
        frame = ctx.frame()
        for col, glyph in enumerate(model):
            frame.put(col, 0, Ink(glyph))
        return (Layer(frame),)

def create_scene():
    return Example()
"""


def _package(root: Path, symbol: str, asset: str) -> Path:
    """Create a namespace scene with its own helper and bundled data."""
    scene = root / "shared_name"
    assets = scene / "assets"
    assets.mkdir(parents=True)
    (scene / "scene.py").write_text(ENTRY, encoding="utf-8")
    (scene / "local.py").write_text(f"symbol = {symbol!r}\n", encoding="utf-8")
    (assets / "letter.txt").write_text(asset, encoding="utf-8")
    return scene


def test_scene_folders_have_isolated_helpers_and_resolve_assets(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Resolve local dependencies after loading from a different directory."""
    first = _package(tmp_path / "one", "A", "1")
    second = _package(tmp_path / "two", "B", "2")
    monkeypatch.chdir(tmp_path)
    a, b = load_scene(first), load_scene(second / "scene.py")
    assert Runtime(a, Context(2, 1)).frame().text() == "A1"
    assert Runtime(b, Context(2, 1)).frame().text() == "B2"
    again = load_scene(first)
    assert again is not a and type(again) is type(a)
    assert a.scene_path("scene.py") == first / "scene.py"
    with pytest.raises(ValueError, match="relative path inside"):
        a.asset_path("../scene.py")


def test_discover_prefers_packages_and_ignores_incomplete_and_private_folders(
    tmp_path: Path,
) -> None:
    """Use the directory name only for a folder containing the entry point."""
    first = _package(tmp_path, "A", "1")
    (tmp_path / "shared_name.py").write_text("", encoding="utf-8")
    (tmp_path / "legacy.py").write_text("", encoding="utf-8")
    (tmp_path / "assets").mkdir()
    private = tmp_path / "_template"
    private.mkdir()
    (private / "scene.py").write_text("", encoding="utf-8")
    assert discover(tmp_path) == {
        "legacy": tmp_path / "legacy.py",
        "shared_name": first,
    }
    with pytest.raises(ValueError, match="Scene entry point not found"):
        load_scene(tmp_path / "assets")
