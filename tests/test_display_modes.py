"""Verify generic display controls, exports, and recording checkpoints."""

from pathlib import Path

import numpy as np
import pygame
from typer.testing import CliRunner

from ascii_animation import (
    Color,
    Context,
    DisplayMode,
    Frame,
    Ink,
    Layer,
    Scene,
    Transition,
)
from ascii_animation.cli import app
from ascii_animation.looping import BlendSample, LoopSeam
from ascii_animation.playback import Player
from ascii_animation.runtime import Message, Runtime
from ascii_animation.settings import Settings
from ascii_animation.viewer import Playback, Viewer


class Tiles(Scene[object]):
    """Use layered tiles with one glyph hidden by a background."""

    def init(self, ctx: Context) -> None:
        """Keep the artwork static."""

    def update(self, model: object, msg: Message) -> Transition[object]:
        """Keep the same state across all events."""
        return Transition(model)

    def view(self, model: object, ctx: Context) -> tuple[Layer, ...]:
        """Occlude one of the two painted glyphs."""
        lower, upper = ctx.frame(), ctx.frame()
        color = Color(255, 20, 120)
        for x in range(2):
            lower.put(x, 0, Ink("X", color, Color(5, 12, 25)))
        upper.put(1, 0, Ink(" ", bg=Color(25, 20, 55)))
        return Layer(lower), Layer(upper)


def test_glyph_fallback_preserves_composited_foreground_during_repeat() -> None:
    """Clear only the final fills and keep the mode on both sides of a seam."""
    runtime = Runtime(Tiles(), Context(2, 1))
    player = Player(runtime, 1, LoopSeam(0.25))
    player.advance(0.9)
    opening = player.sample()
    assert isinstance(opening, BlendSample)
    assert isinstance(opening.outgoing, Frame) and opening.outgoing.ba.all()

    runtime.cycle_display_mode()
    blank = player.sample()
    assert isinstance(blank, BlendSample)
    for frame in (blank.outgoing, blank.incoming):
        assert isinstance(frame, Frame)
        assert not frame.ba.any()
        assert not frame.bg.any()
        assert frame.text() == "X "
        assert np.array_equal(frame.fg, opening.outgoing.fg)
        assert np.array_equal(frame.fa, opening.outgoing.fa)
    assert player.advance(0.1)
    assert player.runtime.display_mode is DisplayMode.GLYPHS
    player.restart()
    assert player.runtime.display_mode is DisplayMode.GLYPHS


def test_toolbar_mouse_and_f_replay_the_selected_mode(tmp_path: Path) -> None:
    """Both viewer controls update presentation and checkpoint the recording."""
    settings = Settings(cols=2, rows=1, fps=2)

    def resolve(name: str) -> tuple[Scene[object], Settings]:
        """Supply the static layered scene for the viewer."""
        return Tiles(), settings

    viewer = Viewer(
        settings,
        {"tiles": tmp_path},
        "tiles",
        Playback(2, tmp_path, 960, 540, "ffmpeg"),
        resolve_scene=resolve,
    )
    screen = pygame.Surface(viewer.window_size)
    button = next(button for button in viewer.buttons() if button.text == "Mode Cells")
    viewer.action("record", screen)
    viewer.recording.elapse(0.5)
    viewer.player.advance(0.5)
    assert viewer.event(
        pygame.event.Event(pygame.MOUSEBUTTONDOWN, button=1, pos=button.rect.center),
        screen,
    )
    glyph_mode = viewer.runtime.display_mode
    assert glyph_mode is DisplayMode.GLYPHS
    assert any(button.text == "Mode Glyphs" for button in viewer.buttons())
    viewer.recording.elapse(0.5)
    viewer.player.advance(0.5)
    assert viewer.event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_f), screen)
    assert viewer.runtime.display_mode is DisplayMode.CELLS
    viewer.recording.elapse(0.5)
    viewer.action("stop", screen)
    assert [
        bool(frame.ba.any())
        for frame in viewer.recording.frames()
        if isinstance(frame, Frame)
    ] == [True, False, True]


def test_cli_display_mode_overrides_legacy_scene_preference() -> None:
    """Explicit display mode wins over environment and legacy scene options."""
    runner = CliRunner()
    args = [
        "--scene-option",
        "foreground_only=true",
        "inspect",
        "fireworks",
        "--at",
        "5.55",
    ]
    glyphs = runner.invoke(app, args)
    outlines = runner.invoke(app, args, env={"ASCII_DISPLAY_MODE": "outline"})
    explicit = runner.invoke(
        app, ["--display-mode", "glyphs", *args], env={"ASCII_DISPLAY_MODE": "outline"}
    )
    assert glyphs.exit_code == outlines.exit_code == explicit.exit_code == 0
    assert outlines.output != glyphs.output == explicit.output
