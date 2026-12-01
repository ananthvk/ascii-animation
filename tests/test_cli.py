"""Regression checks for headless configuration and input."""

from pathlib import Path

from typer.testing import CliRunner

from ascii_animation.cli import app


def test_scene_precedence_and_scripted_input(tmp_path: Path) -> None:
    """Allow scene defaults, then override them with environment and CLI values."""
    (tmp_path / "sample.py").write_text(
        """from ascii_animation import Scene, Ink, Layer, Pointer, Transition
class Example(Scene):
    def settings_defaults(self):
        return {"cols": 12, "rows": 2}
    def init(self, ctx):
        return 0
    def update(self, model, msg):
        return Transition(msg.x if isinstance(msg, Pointer) else model)
    def view(self, model, ctx):
        frame = ctx.frame()
        frame.put(model, 0, Ink("X"))
        return (Layer(frame),)
def create_scene():
    return Example()
""",
        encoding="utf-8",
    )
    path = tmp_path / "events.json"
    path.write_text(
        '[{"type":"pointer","at":0.1,"kind":"click","x":4,"y":0,"button":1}]',
        encoding="utf-8",
    )
    runner = CliRunner()
    prefix = ["--scenes", str(tmp_path)]
    command = ["inspect", "sample", "--at", "0.2", "--events", str(path)]
    authored = runner.invoke(app, prefix + command)
    assert authored.exit_code == 0, authored.output
    assert authored.output.splitlines()[0] == "    X       "
    environment = runner.invoke(app, prefix + command, env={"ASCII_COLS": "15"})
    assert environment.exit_code == 0, environment.output
    assert len(environment.output.splitlines()[0]) == 15
    explicit = runner.invoke(
        app, prefix + ["--cols", "20"] + command, env={"ASCII_COLS": "15"}
    )
    assert explicit.exit_code == 0, explicit.output
    assert len(explicit.output.splitlines()[0]) == 20


def test_noninteractive_guard_precedes_scene_loading() -> None:
    """Block view before it can open a window or import the requested scene."""
    result = CliRunner().invoke(app, ["view", "missing"], env={"NON_INTERACTIVE": "1"})
    assert result.exit_code == 2
    assert "Viewer disabled" in result.output


def test_headless_asciify_writes_png_alpha_text_and_ansi(tmp_path: Path) -> None:
    """Use all three CLI outputs while preserving invisible source cells in PNG."""
    from PIL import Image

    source = tmp_path / "input.png"
    image = Image.new("RGBA", (2, 1), (255, 127, 8, 128))
    image.putpixel((1, 0), (255, 255, 255, 0))
    image.save(source)
    png, text, ansi = (tmp_path / name for name in ("out.png", "out.txt", "out.ansi"))
    args = [
        "asciify",
        str(source),
        "--cols",
        "2",
        "--rows",
        "1",
        "--fit",
        "stretch",
        "--glyphs",
        "X",
        "--color-mode",
        "background",
        "--foreground-opacity",
        "0",
        "--pixel-width",
        "32",
        "--pixel-height",
        "16",
        "--png",
        str(png),
        "--text",
        str(text),
        "--ansi",
        str(ansi),
    ]
    result = CliRunner().invoke(app, args, env={"NON_INTERACTIVE": "1"})
    assert result.exit_code == 0, result.output
    assert text.read_text() == "X \n"
    assert "\x1b[39;48;2;128;64;4m " in ansi.read_text()
    with Image.open(png) as decoded:
        assert decoded.size == (32, 16)
        assert decoded.getpixel((1, 1)) == (255, 127, 8, 128)
        assert decoded.getpixel((31, 1)) == (0, 0, 0, 0)


def test_contact_sheet_preserves_order_and_scripted_input(tmp_path: Path) -> None:
    """A sheet replays events once and matches an independently inspected tile."""
    from PIL import Image, ImageChops

    (tmp_path / "sample.py").write_text(
        """from ascii_animation import Scene, Layer, Pointer, Transition
from ascii_animation.colors import BLACK, WHITE
class Example(Scene):
    def init(self, ctx):
        return False
    def update(self, model, msg):
        return Transition(model or isinstance(msg, Pointer))
    def view(self, model, ctx):
        frame = ctx.frame()
        frame.fill_background(WHITE if model else BLACK)
        return (Layer(frame),)
def create_scene():
    return Example()
""",
        encoding="utf-8",
    )
    events = tmp_path / "events.json"
    events.write_text(
        '[{"type":"pointer","at":0.1,"kind":"click","x":0,"y":0,"button":1}]',
        encoding="utf-8",
    )
    sheet, single = (tmp_path / name for name in ("sheet.png", "single.png"))
    prefix = ["--scenes", str(tmp_path), "--width", "80", "--height", "40"]
    runner = CliRunner()
    env = {"NON_INTERACTIVE": "1", "ASCII_FPS": "10", "ASCII_FRAME": "2 0 2"}
    result = runner.invoke(
        app,
        prefix
        + [
            "contact-sheet",
            "sample",
            "--tile-width",
            "80",
            "--events",
            str(events),
            "-o",
            str(sheet),
        ],
        env=env,
    )
    assert result.exit_code == 0, result.output
    result = runner.invoke(
        app,
        prefix
        + [
            "inspect",
            "sample",
            "--at",
            "0.2",
            "--events",
            str(events),
            "--png",
            str(single),
        ],
        env={"NON_INTERACTIVE": "1"},
    )
    assert result.exit_code == 0, result.output
    with Image.open(sheet) as tiles, Image.open(single) as frame:
        assert tiles.width == 240
        for x in (0, 160):
            tile = tiles.crop((x, 0, x + 80, 40))
            assert ImageChops.difference(tile, frame).getbbox() is None
        assert tiles.getpixel((120, 20)) == (0, 0, 0)
