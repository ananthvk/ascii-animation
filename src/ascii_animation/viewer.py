"""Pygame scene player with an independent recording transport."""

import math
from collections.abc import Iterable
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from textwrap import wrap
from time import monotonic
from typing import Literal

import pygame
import structlog

from .discovery import load_scene
from .looping import EASINGS, LoopSeam, Sample, loop_frames
from .playback import Player
from .pointer import PointerInput, Position
from .raster import raster_sample
from .recording import CaptureState, ReplayRecording
from .runtime import Key, Message, Runtime
from .settings import DEFAULT_AA_SAMPLES, Settings
from .video import encode, timed_frames

MIN_VIEWER_WIDTH = 816
MIN_VIEWER_HEIGHT = 320
UNIT = 8
TOOLBAR_HEIGHT = 16 * UNIT
CONTROL_HEIGHT = 4 * UNIT
CONTROL_FONT_PX = 15
MILLISECONDS = 1000

PANEL = (17, 25, 35)
CONTROL = (26, 39, 50)
HOVER = (39, 60, 70)
EDGE = (53, 76, 84)
TEXT = (222, 235, 231)
SUBTLE = (156, 177, 185)
DISABLED = (102, 123, 133)
RECORD = (255, 154, 136)

type Action = Literal[
    "prev",
    "next",
    "play",
    "reset",
    "record",
    "hold",
    "stop",
    "save",
    "export",
    "coarser",
    "finer",
    "help",
    "loop",
    "loop_export",
    "ease",
    "aa",
]
SHORTCUTS: dict[int, Action] = {
    pygame.K_LEFT: "prev",
    pygame.K_RIGHT: "next",
    pygame.K_SPACE: "play",
    pygame.K_HOME: "reset",
    pygame.K_F5: "record",
    pygame.K_F6: "hold",
    pygame.K_F7: "stop",
    pygame.K_F8: "save",
    pygame.K_F9: "export",
    pygame.K_LEFTBRACKET: "coarser",
    pygame.K_RIGHTBRACKET: "finer",
    pygame.K_l: "loop",
}


@dataclass(frozen=True)
class Button:
    action: Action
    text: str
    rect: pygame.Rect
    enabled: bool


@dataclass(frozen=True)
class Playback:
    duration: float
    export_dir: Path
    export_width: int
    export_height: int
    ffmpeg: str
    loop: bool = False
    seam: LoopSeam = LoopSeam()
    loop_export: bool | None = None


class Viewer:
    def __init__(
        self, settings: Settings, paths: dict[str, Path], name: str, playback: Playback
    ) -> None:
        self.paths = paths
        self.names = list(paths)
        self.index = self.names.index(name)
        self.settings = settings
        self.playback = playback
        self.raster = settings.rasterizer()
        self.export_raster = settings.rasterizer(
            playback.export_width, playback.export_height
        )
        self.width = max(MIN_VIEWER_WIDTH, settings.width)
        self.canvas_size = settings.width, settings.height
        self.cols, self.rows = settings.cols, settings.rows
        self.canvas_x = (self.width - settings.width) // 2
        self.pointer = PointerInput()
        self.keys: set[str] = set()
        self.show_help = False
        self.help_scroll = 0
        self.font = pygame.font.SysFont("monospace", CONTROL_FONT_PX)
        self.aa_samples = settings.aa_samples
        self.seam = playback.seam
        self.loop_export = (
            playback.loop if playback.loop_export is None else playback.loop_export
        )
        runtime = self._load(name)
        runtime.set_viewport(*self.canvas_size)
        self.player = Player(
            runtime, playback.duration, self.seam if playback.loop else None
        )
        self.recording: ReplayRecording[object] = ReplayRecording(settings.fps)
        self.status = ""
        self._exported = False

    @property
    def name(self) -> str:
        return self.names[self.index]

    @property
    def runtime(self) -> Runtime[object]:
        return self.player.runtime

    @property
    def seconds(self) -> float:
        return self.player.seconds

    @property
    def paused(self) -> bool:
        return self.player.paused

    def _send(self, message: Message) -> None:
        model, enabled = self.runtime.model, self.runtime.input_enabled
        self.runtime.send(message)
        if self.runtime.model is not model or self.runtime.input_enabled != enabled:
            self.recording.checkpoint(self.player)

    def _load(self, name: str) -> Runtime[object]:
        ctx = replace(
            self.settings.context(),
            cols=self.cols,
            rows=self.rows,
            aa_samples=self.aa_samples,
        )
        return Runtime(load_scene(self.paths[name]), ctx)

    def _grid_target(self, finer: bool) -> tuple[int, int]:
        if not finer:
            return (
                max(1, min(self.cols - 1, round(self.cols / self.settings.grid_step))),
                max(1, min(self.rows - 1, round(self.rows / self.settings.grid_step))),
            )
        return (
            max(self.cols + 1, round(self.cols * self.settings.grid_step)),
            max(self.rows + 1, round(self.rows * self.settings.grid_step)),
        )

    def _resize_grid(self, cols: int, rows: int) -> None:
        if (cols, rows) == (self.cols, self.rows):
            return
        self._cancel_input()
        raster = self.raster.with_grid(cols, rows)
        self.runtime.resize(cols, rows)
        self.raster = raster
        self.cols, self.rows = cols, rows
        self.recording.checkpoint(self.player)

    def _resize_window(self, width: int, height: int) -> None:
        self.width = width
        self.canvas_x = 0
        self._cancel_input()
        size = width, height - TOOLBAR_HEIGHT
        self.canvas_size = size
        self.raster = self.raster.with_size(*size)
        self.runtime.set_viewport(*size)
        self.recording.checkpoint(self.player)

    def buttons(self) -> list[Button]:
        active = self.recording.active
        paused = self.recording.state is CaptureState.PAUSED
        switch = len(self.names) > 1
        controls: tuple[tuple[Action, str, bool], ...] = (
            ("prev", "Prev", switch),
            ("next", "Next", switch),
            ("play", "Play" if self.paused else "Pause", True),
            ("reset", "Restart", True),
            ("record", "Record", not active),
            ("hold", "Resume rec" if paused else "Pause rec", active),
            ("stop", "Stop rec", active),
            ("save", "Save MP4", not active and self.recording.available),
            ("export", "Export scene", True),
        )
        x = 2 * UNIT
        buttons = []
        for action, text, enabled in controls:
            width = self.font.size(text)[0] + 2 * UNIT
            buttons.append(
                Button(
                    action,
                    text,
                    pygame.Rect(
                        x,
                        self.canvas_size[1] + 4 * UNIT,
                        width,
                        CONTROL_HEIGHT,
                    ),
                    enabled,
                )
            )
            x += width + UNIT
        x = 2 * UNIT
        grid_actions: tuple[tuple[Action, str], ...] = (
            ("coarser", "Grid -"),
            ("finer", "Grid +"),
            ("help", "? Help"),
            ("loop", "Repeat on" if self.player.loop else "Repeat off"),
            ("loop_export", "Clip loop" if self.loop_export else "Clip once"),
            ("ease", f"Ease {self.seam.easing}"),
            ("aa", "AA on" if self.aa_samples else "AA off"),
        )
        for action, title in grid_actions:
            grid_enabled = self._grid_target(action == "finer") != (
                self.cols,
                self.rows,
            )
            width = self.font.size(title)[0] + 2 * UNIT
            buttons.append(
                Button(
                    action,
                    title,
                    pygame.Rect(
                        x, self.canvas_size[1] + 9 * UNIT, width, CONTROL_HEIGHT
                    ),
                    grid_enabled if action in ("coarser", "finer") else True,
                )
            )
            x += width + UNIT
        return buttons

    def _save(self, action: Literal["save", "export"]) -> None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        source = "recording" if action == "save" else self.name
        output = self.playback.export_dir / f"{source}-{timestamp}.mp4"
        frames: Iterable[Sample]
        if action == "save":
            frames = self.recording.frames()
            count = self.recording.frame_count
        else:
            runtime = self._load(self.name)
            runtime.set_viewport(*self.export_raster.size)
            frames = timed_frames(runtime, self.playback.duration, self.settings.fps)
            count = math.ceil(self.playback.duration * self.settings.fps)
        if self.loop_export:
            frames = loop_frames(frames, count, self.settings.fps, self.seam)
        encode(
            frames,
            self.export_raster.with_grid(self.cols, self.rows),
            output,
            self.settings.fps,
            ffmpeg=self.playback.ffmpeg,
            crf=self.settings.crf,
            preset=self.settings.preset,
        )
        self.status = f"Saved {output.name}"

    def action(self, action: Action, screen: pygame.Surface) -> None:
        try:
            match action:
                case "prev" | "next" if len(self.names) > 1:
                    offset = 1 if action == "next" else -1
                    index = (self.index + offset) % len(self.names)
                    next_runtime = self._load(self.names[index])
                    self._cancel_input()
                    next_runtime.set_viewport(*self.canvas_size)
                    self.player.runtime = next_runtime
                    self.player.restart()
                    self.index = index
                    self.status = ""
                case "play":
                    self.player.paused = not self.paused
                case "reset":
                    self._cancel_input()
                    self.player.restart()
                case "coarser" | "finer":
                    self._resize_grid(*self._grid_target(action == "finer"))
                case "loop":
                    self._cancel_input()
                    self.player.set_loop(
                        None if self.player.loop is not None else self.seam
                    )
                case "loop_export":
                    self.loop_export = not self.loop_export
                case "ease":
                    easing = EASINGS[
                        (EASINGS.index(self.seam.easing) + 1) % len(EASINGS)
                    ]
                    self.seam = replace(self.seam, easing=easing)
                    if self.player.loop is not None:
                        self.player.set_loop(self.seam)
                case "aa":
                    self.aa_samples = (
                        0
                        if self.aa_samples
                        else self.settings.aa_samples or DEFAULT_AA_SAMPLES
                    )
                    self.runtime.set_aa_samples(self.aa_samples)
                case "help":
                    self._cancel_input()
                    self.show_help = not self.show_help
                    self.help_scroll = 0
                case "record" if not self.recording.active:
                    self.recording.start(self.player)
                    self.status = ""
                case "hold":
                    self.recording.pause_resume(self.player)
                case "stop":
                    self.recording.stop()
                case "save" if not self.recording.active and self.recording.available:
                    self._show_export(screen)
                    self._save("save")
                case "export":
                    self._show_export(screen)
                    self._save("export")
            if action in ("prev", "next", "play", "reset", "loop", "ease", "aa"):
                self.recording.checkpoint(self.player)
        except (OSError, ValueError) as error:
            self.status = str(error)
            structlog.get_logger().error(
                "viewer_action_failed", action=action, error=str(error)
            )

    def _show_export(self, screen: pygame.Surface) -> None:
        self._exported = True
        self.status = "Encoding MP4..."
        self._toolbar(screen)
        pygame.display.flip()

    def _toolbar(self, screen: pygame.Surface) -> None:
        top = self.canvas_size[1]
        screen.fill(PANEL, (0, top, self.width, TOOLBAR_HEIGHT))
        marker = "PLAYING" if not self.paused else "PAUSED"
        status = f"{self.name}  /  {marker}  {self.seconds:05.2f}s"
        screen.blit(self.font.render(status, True, TEXT), (2 * UNIT, top + UNIT))
        recording = self.recording
        if recording.available:
            capture = f"{recording.state.name}  {recording.seconds:.2f}s"
            note = self.font.render(
                capture, True, RECORD if recording.active else SUBTLE
            )
            screen.blit(note, (self.width - 2 * UNIT - note.get_width(), top + UNIT))
        mouse = pygame.mouse.get_pos()
        for button in self.buttons():
            hovered = button.enabled and button.rect.collidepoint(mouse)
            color = TEXT if button.enabled else DISABLED
            pygame.draw.rect(screen, HOVER if hovered else CONTROL, button.rect)
            pygame.draw.rect(screen, EDGE if hovered else PANEL, button.rect, width=1)
            title = self.font.render(button.text, True, color)
            screen.blit(title, title.get_rect(center=button.rect.center))
        grid = f"{self.cols} x {self.rows} cells / {self.canvas_size[0]} x {top} px"
        size_note = self.font.render(grid, True, SUBTLE)
        screen.blit(
            size_note, (self.width - 2 * UNIT - size_note.get_width(), top + 13 * UNIT)
        )
        if self.status:
            note = self.font.render(self.status, True, SUBTLE)
            screen.blit(note, (2 * UNIT, top + 13 * UNIT))

    def draw(self, screen: pygame.Surface, frame: Sample) -> None:
        screen.fill(PANEL)
        screen.blit(raster_sample(frame, self.raster.with_grid), (self.canvas_x, 0))
        self._toolbar(screen)
        if self.show_help:
            self._help_overlay(screen)

    def _help_overlay(self, screen: pygame.Surface) -> None:
        padding = 3 * UNIT
        area = pygame.Rect(
            padding,
            padding,
            min(self.width - 2 * padding, 680),
            max(MIN_VIEWER_HEIGHT - TOOLBAR_HEIGHT, self.canvas_size[1]) - 2 * padding,
        )
        area.height = min(area.height, screen.get_height() - 2 * padding)
        scene_help = self.runtime.scene.help(self.runtime.model) or (
            "No scene controls listed.",
        )
        lines = (
            f"{self.name}  /  Help",
            "",
            *scene_help,
            "",
            "Space: play/pause   Home: restart   Arrows: switch scene",
            "[ / ]: change grid   F5-F8: record / pause / stop / save",
            "L: repeat preview   Clip loop: crossfade exported clips",
            "Ease: choose the curve for the loop seam",
            "AA: toggle subcell smoothing   F9: export scene",
            "? or Esc: close help",
        )
        char_width = max(1, self.font.size("M")[0])
        width = max(1, (area.width - 2 * padding) // char_width)
        wrapped = [part for line in lines for part in (wrap(line, width) or [""])]
        line_height = self.font.get_linesize()
        area.height = min(area.height, len(wrapped) * line_height + 2 * padding)
        pygame.draw.rect(screen, PANEL, area)
        pygame.draw.rect(screen, EDGE, area, width=1)
        visible = max(1, (area.height - 2 * padding) // line_height)
        self.help_scroll = min(self.help_scroll, max(0, len(wrapped) - visible))
        for row, line in enumerate(
            wrapped[self.help_scroll : self.help_scroll + visible]
        ):
            image = self.font.render(line, True, TEXT)
            screen.blit(image, (area.x + padding, area.y + padding + row * line_height))

    def _cell(self, pos: tuple[int, int]) -> Position:
        x, y = pos
        x -= self.canvas_x
        return self.raster.cell_at(x, y)

    def _cancel_input(self) -> None:
        for message in self.pointer.cancel(monotonic()):
            self._send(message)
        for name in self.keys:
            self._send(Key(name, "up"))
        self.keys.clear()

    def _key(self, event: pygame.event.Event, screen: pygame.Surface) -> bool:
        down = event.type == pygame.KEYDOWN
        name = pygame.key.name(event.key)
        if not down:
            if name in self.keys:
                self.keys.remove(name)
                self._send(Key(name, "up", _modifiers(getattr(event, "mod", 0))))
            return True
        if event.key == pygame.K_ESCAPE:
            if not self.show_help:
                return False
            self.action("help", screen)
            return True
        if getattr(event, "unicode", "") == "?" or event.key == pygame.K_QUESTION:
            self.action("help", screen)
        elif self.show_help:
            if event.key in (pygame.K_UP, pygame.K_DOWN):
                self.help_scroll = max(
                    0, self.help_scroll + (1 if event.key == pygame.K_DOWN else -1)
                )
        elif (
            name not in self.runtime.scene.capture_keys
            and (action := SHORTCUTS.get(event.key)) is not None
        ):
            self.action(action, screen)
        elif self.runtime.input_enabled:
            self.keys.add(name)
            self._send(
                Key(
                    name,
                    modifiers=_modifiers(getattr(event, "mod", 0)),
                    text=getattr(event, "unicode", ""),
                )
            )
        return True

    def event(self, event: pygame.event.Event, screen: pygame.Surface) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type in (pygame.KEYDOWN, pygame.KEYUP):
            return self._key(event, screen)
        if event.type == pygame.WINDOWFOCUSLOST:
            self._cancel_input()
        if event.type == pygame.VIDEORESIZE:
            width = max(MIN_VIEWER_WIDTH, event.w)
            height = max(MIN_VIEWER_HEIGHT, event.h)
            if (width, height) != event.size:
                pygame.display.set_mode((width, height), pygame.RESIZABLE)
            self._resize_window(width, height)
        if self.show_help:
            if (
                event.type == pygame.MOUSEBUTTONDOWN
                and event.button == pygame.BUTTON_LEFT
            ):
                if any(
                    button.action == "help" and button.rect.collidepoint(event.pos)
                    for button in self.buttons()
                ):
                    self.action("help", screen)
            if event.type == pygame.MOUSEWHEEL:
                self.help_scroll = max(0, self.help_scroll - event.y)
            return True
        now = monotonic()
        if event.type == pygame.WINDOWLEAVE:
            x, y, _ = self.pointer.position
            for message in self.pointer.motion((x, y, False), now):
                self._send(message)
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == pygame.BUTTON_LEFT and self._toolbar_click(
                event, screen
            ):
                return True
            if self.runtime.input_enabled:
                pressed = self.pointer.press(event.button, now, self._cell(event.pos))
                if pressed is not None:
                    self._send(pressed)
        elif event.type == pygame.MOUSEBUTTONUP:
            for message in self.pointer.release(
                event.button, now, self._cell(event.pos)
            ):
                self._send(message)
        elif event.type == pygame.MOUSEMOTION:
            for message in self.pointer.motion(self._cell(event.pos), now):
                self._send(message)
        return True

    def _toolbar_click(self, event: pygame.event.Event, screen: pygame.Surface) -> bool:
        for button in self.buttons():
            if button.rect.collidepoint(event.pos):
                if button.enabled:
                    self.action(button.action, screen)
                return True
        return False

    def run(self) -> None:
        pygame.display.init()
        try:
            screen = pygame.display.set_mode(
                (self.width, self.canvas_size[1] + TOOLBAR_HEIGHT), pygame.RESIZABLE
            )
            pygame.display.set_caption("ASCII Animation")
            clock = pygame.time.Clock()
            elapsed = 0.0
            while True:
                self.recording.elapse(elapsed)
                if self.player.advance(elapsed):
                    self._cancel_input()
                for event in pygame.event.get():
                    if not self.event(event, screen):
                        return
                for message in self.pointer.holds(monotonic()):
                    self._send(message)
                screen = pygame.display.get_surface() or screen
                self.draw(screen, self.player.sample())
                pygame.display.flip()
                elapsed = clock.tick(self.settings.preview_fps) / MILLISECONDS
                # Eliminate the time spent in a synchronous encoder from playback.
                if self._exported:
                    elapsed = 0
                    self._exported = False
        finally:
            pygame.display.quit()


def _modifiers(bits: int) -> frozenset[str]:
    return frozenset(
        name
        for name, flag in (
            ("shift", pygame.KMOD_SHIFT),
            ("ctrl", pygame.KMOD_CTRL),
            ("alt", pygame.KMOD_ALT),
            ("meta", pygame.KMOD_GUI),
        )
        if bits & flag
    )
