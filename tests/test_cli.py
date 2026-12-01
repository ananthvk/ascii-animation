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
