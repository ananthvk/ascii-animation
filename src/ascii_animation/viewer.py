"""Pygame scene player with an independent recording transport."""

import math
from collections.abc import Callable, Iterable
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
from .runtime import DisplayMode, Key, Message, Runtime, Scene
from .settings import DEFAULT_AA_SAMPLES, Settings
from .video import encode, timed_frames

MIN_VIEWER_WIDTH = 816
MIN_VIEWER_HEIGHT = 320
UNIT = 8
TOOLBAR_HEIGHT = 21 * UNIT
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
    "shorter_fade",
    "longer_fade",
    "aa",
    "display_mode",
    "hide",
    "fullscreen",
    "slower",
    "faster",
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
    pygame.K_f: "display_mode",
    pygame.K_COMMA: "shorter_fade",
    pygame.K_PERIOD: "longer_fade",
    pygame.K_MINUS: "slower",
    pygame.K_KP_MINUS: "slower",
    pygame.K_PLUS: "faster",
    pygame.K_EQUALS: "faster",
    pygame.K_KP_PLUS: "faster",
}

DISPLAY_LABELS = {
    DisplayMode.CELLS: "Cells",
    DisplayMode.GLYPHS: "Glyphs",
    DisplayMode.OUTLINE: "Outline",
}


@dataclass(frozen=True)
class Button:
    """Describe a labeled, hit-tested viewer action and its availability."""

    action: Action
    text: str
    rect: pygame.Rect
    enabled: bool


@dataclass(frozen=True)
class Playback:
    """Configure preview repeat and the viewer's export destinations and dimensions."""

    duration: float
    export_dir: Path
    export_width: int
    export_height: int
    ffmpeg: str
    loop: bool = False
    seam: LoopSeam = LoopSeam()
    loop_export: bool | None = None


class Viewer:
    """Host the scene transport, mouse adapter, and optional pygame toolbar."""

    def __init__(
        self,
        settings: Settings,
        paths: dict[str, Path],
        name: str,
        playback: Playback,
        *,
        resolve_scene: Callable[[str], tuple[Scene[object], Settings]] | None = None,
    ) -> None:
        """Prepare the viewer without opening a native window."""
        self.resolve_scene = resolve_scene
        self.paths = paths
        self.names = list(paths)
        self.index = self.names.index(name)
        self.settings = settings
        self.playback = playback
        self.raster = settings.rasterizer()
        self.export_raster = settings.rasterizer(
            playback.export_width, playback.export_height
        )
        self.hud = settings.hud
        self.fullscreen = settings.fullscreen
        self._windowed_size = (
            max(MIN_VIEWER_WIDTH, settings.width),
            max(
                MIN_VIEWER_HEIGHT, settings.height + (TOOLBAR_HEIGHT if self.hud else 0)
            ),
        )
        self.window_size = self._windowed_size
        self.width = self.window_size[0]
        self.canvas_rect = self._canvas_rect()
        self.canvas_size = self.canvas_rect.size
        self.raster = self.raster.with_size(*self.canvas_size)
        self.cols, self.rows = settings.cols, settings.rows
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
            runtime,
            playback.duration,
            self.seam if playback.loop else None,
            speed=settings.speed,
        )
        self.recording: ReplayRecording[object] = ReplayRecording(settings.fps)
        self.status = ""
        self.preview_fps = 0.0
        self._exported = False

    @property
    def name(self) -> str:
        """Return the discovery name of the selected scene."""
        return self.names[self.index]

    @property
    def runtime(self) -> Runtime[object]:
        """Expose the runtime currently owned by the player."""
        return self.player.runtime

    @property
    def seconds(self) -> float:
        """Return the current simulation playhead."""
        return self.player.seconds

    @property
    def paused(self) -> bool:
        """Report whether the simulation clock is paused."""
        return self.player.paused

    def _send(self, message: Message) -> None:
        """Route input to the scene and checkpoint any resulting state change."""
        model, enabled = self.runtime.model, self.runtime.input_enabled
        self.runtime.send(message)
        if self.runtime.model is not model or self.runtime.input_enabled != enabled:
            self.recording.checkpoint(self.player)

    def _load(self, name: str) -> Runtime[object]:
        """Load a scene with resolved preferences and the active viewer grid."""
        if self.resolve_scene is None:
            scene = load_scene(self.paths[name])
            preferences = self.settings.for_scene(scene, ())
        else:
            scene, preferences = self.resolve_scene(name)
        if preferences.non_interactive:
            raise ValueError(f"Viewer disabled for scene {name!r}")
        mode = preferences.display_mode
        if mode is DisplayMode.OUTLINE and not scene.supports_outline:
            mode = DisplayMode.GLYPHS
        ctx = replace(
            preferences.context(),
            cols=self.cols,
            rows=self.rows,
            aa_samples=self.aa_samples,
            display_mode=mode,
        )
        return Runtime(scene, ctx, apply_scene_ramp=False)

    @property
    def _toolbar_top(self) -> int:
        """Return the first row of the toolbar in window pixels."""
        return self.window_size[1] - TOOLBAR_HEIGHT

    def _canvas_rect(self) -> pygame.Rect:
        """Fit the authored viewport aspect into the available window area."""
        w, h = self.window_size
        height = max(1, h - (TOOLBAR_HEIGHT if self.hud else 0))
        ideal = pygame.Rect(0, 0, self.settings.width, self.settings.height)
        return ideal.fit(pygame.Rect(0, 0, w, height))

    def _sync_canvas(self, size: tuple[int, int]) -> None:
        """Update pointer mapping and renderer without changing the grid."""
        self.window_size = size
        self.width = size[0]
        self._cancel_input()
        self.canvas_rect = self._canvas_rect()
        self.canvas_size = self.canvas_rect.size
        self.raster = self.raster.with_size(*self.canvas_size)
        self.runtime.set_viewport(*self.canvas_size)
        self.recording.checkpoint(self.player)

    def _set_window(self) -> pygame.Surface:
        """Select desktop fullscreen or restore the last windowed size."""
        if self.fullscreen:
            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            screen = pygame.display.set_mode(self._windowed_size, pygame.RESIZABLE)
        self._sync_canvas(screen.get_size())
        return screen

    def _curve_names(self) -> tuple[str, ...]:
        """Combine engine and current scene easing names for the UI."""
        return tuple(dict.fromkeys((*EASINGS, *self.runtime.scene.easing_functions())))

    def _seam(self, name: str) -> LoopSeam:
        """Resolve an easing for the active scene without changing the fade time."""
        return LoopSeam.named(
            self.seam.seconds, name, self.runtime.scene.easing_functions()
        )

    def _grid_target(self, finer: bool) -> tuple[int, int]:
        """Compute the next grid size from the density step."""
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
        """Change cell density without changing art bounds or resetting time."""
        if (cols, rows) == (self.cols, self.rows):
            return
        self._cancel_input()
        raster = self.raster.with_grid(cols, rows)
        self.runtime.resize(cols, rows)
        self.raster = raster
        self.cols, self.rows = cols, rows
        self.recording.checkpoint(self.player)

    def buttons(self) -> list[Button]:
        """Lay out the controls visible and active in the current HUD state."""
        if not self.hud:
            return []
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
                        self._toolbar_top + 4 * UNIT,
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
                    pygame.Rect(x, self._toolbar_top + 9 * UNIT, width, CONTROL_HEIGHT),
                    grid_enabled if action in ("coarser", "finer") else True,
                )
            )
            x += width + UNIT
        x = 2 * UNIT
        window_actions: tuple[tuple[Action, str], ...] = (
            ("display_mode", f"Mode {DISPLAY_LABELS[self.runtime.display_mode]}"),
            ("slower", "- Speed"),
            ("faster", "+ Speed"),
            ("shorter_fade", "- Fade"),
            ("longer_fade", "+ Fade"),
            ("hide", "Hide HUD"),
            ("fullscreen", "Windowed" if self.fullscreen else "Fullscreen"),
        )
        for action, title in window_actions:
            width = self.font.size(title)[0] + 2 * UNIT
            buttons.append(
                Button(
                    action,
                    title,
                    pygame.Rect(
                        x, self._toolbar_top + 14 * UNIT, width, CONTROL_HEIGHT
                    ),
                    True,
                )
            )
            x += width + UNIT
        return buttons

    def _save(self, action: Literal["save", "export"]) -> None:
        """Export a recording or a fresh clip at the configured output rate."""
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        source = "recording" if action == "save" else self.name
        output = self.playback.export_dir / f"{source}-{timestamp}.mp4"
        frames: Iterable[Sample]
        if action == "save":
            frames = self.recording.frames()
            count = self.recording.frame_count
        else:
            runtime = self._load(self.name)
            runtime.set_display_mode(self.runtime.display_mode)
            runtime.set_viewport(*self.export_raster.size)
            frames = timed_frames(
                runtime,
                self.playback.duration,
                self.settings.fps,
                speed=self.player.speed,
            )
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
        """Apply a toolbar or keyboard action to the active session."""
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
                    name = (
                        self.seam.easing
                        if self.seam.easing in self._curve_names()
                        else "sine"
                    )
                    self.seam = self._seam(name)
                    if self.player.loop is not None:
                        self.player.set_loop(self.seam)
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
                    names = self._curve_names()
                    easing = names[(names.index(self.seam.easing) + 1) % len(names)]
                    self.seam = self._seam(easing)
                    if self.player.loop is not None:
                        self.player.set_loop(self.seam)
                case "shorter_fade" | "longer_fade":
                    step = self.settings.loop_fade_step
                    adjustment = step if action == "longer_fade" else -step
                    seconds = max(0, self.seam.seconds + adjustment)
                    self.seam = replace(self.seam, seconds=seconds)
                    if self.player.loop is not None:
                        self.player.set_loop(self.seam)
                case "slower" | "faster":
                    step = self.settings.speed_step
                    speed = self.player.speed
                    self.player.speed = max(
                        min(step, speed),
                        speed + (step if action == "faster" else -step),
                    )
                case "hide":
                    self.hud = not self.hud
                    self.show_help = False
                    self._sync_canvas(screen.get_size())
                case "fullscreen":
                    self.fullscreen = not self.fullscreen
                    self._set_window()
                case "aa":
                    self.aa_samples = (
                        0
                        if self.aa_samples
                        else self.settings.aa_samples or DEFAULT_AA_SAMPLES
                    )
                    self.runtime.set_aa_samples(self.aa_samples)
                case "display_mode":
                    self.runtime.cycle_display_mode()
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
            if action in (
                "prev",
                "next",
                "play",
                "reset",
                "loop",
                "ease",
                "shorter_fade",
                "longer_fade",
                "aa",
                "display_mode",
                "slower",
                "faster",
            ):
                self.recording.checkpoint(self.player)
        except (OSError, ValueError) as error:
            self.status = str(error)
            structlog.get_logger().error(
                "viewer_action_failed", action=action, error=str(error)
            )

    def _show_export(self, screen: pygame.Surface) -> None:
        """Present export status before the synchronous encoder starts."""
        self._exported = True
        self.status = "Encoding MP4..."
        if self.hud:
            self._toolbar(screen)
        pygame.display.flip()

    def _toolbar(self, screen: pygame.Surface) -> None:
        """Draw status and controls outside the scene viewport."""
        top = self._toolbar_top
        screen.fill(PANEL, (0, top, self.width, TOOLBAR_HEIGHT))
        marker = "PLAYING" if not self.paused else "PAUSED"
        time_label = f"{self.seconds:05.2f}s"
        if self.player.loop is not None:
            time_label = f"{self.seconds:05.2f} / {self.player.duration:05.2f}s"
        status = (
            f"{self.name} / {marker} {time_label} / {self.player.speed:.4g}x"
            f" / Grid {self.cols} x {self.rows}"
        )
        self._toolbar_text(screen, status)
        mouse = pygame.mouse.get_pos()
        for button in self.buttons():
            hovered = button.enabled and button.rect.collidepoint(mouse)
            color = TEXT if button.enabled else DISABLED
            pygame.draw.rect(screen, HOVER if hovered else CONTROL, button.rect)
            pygame.draw.rect(screen, EDGE if hovered else PANEL, button.rect, width=1)
            title = self.font.render(button.text, True, color)
            screen.blit(title, title.get_rect(center=button.rect.center))
        metrics = f"{self.canvas_size[0]} x {self.canvas_size[1]} px"
        fade = f"Fade {self.seam.seconds:.2f}s"
        if self.player.loop is not None:
            applied = self.seam.overlap(self.player.duration)
            if not math.isclose(applied, self.seam.seconds):
                fade += f" ({applied:.2f}s used)"
        if (cycle := self.player.cycle_seconds) is not None:
            fade += f" / Cycle {cycle:.2f}s"
        footer_x = self._toolbar_top + 18 * UNIT
        right = self.font.render(f"{fade} / {metrics}", True, SUBTLE)
        screen.blit(right, (self.width - 2 * UNIT - right.get_width(), footer_x))
        if self.status:
            clip = screen.get_clip()
            screen.set_clip(
                (
                    2 * UNIT,
                    footer_x,
                    max(0, self.width - right.get_width() - 5 * UNIT),
                    self.font.get_linesize(),
                )
            )
            screen.blit(
                self.font.render(self.status, True, SUBTLE), (2 * UNIT, footer_x)
            )
            screen.set_clip(clip)

    def _toolbar_text(self, screen: pygame.Surface, status: str) -> None:
        """Fit the playhead status beside capture state and measured FPS."""
        top = self._toolbar_top + UNIT
        fps = f"{self.preview_fps:.1f} FPS" if self.preview_fps > 0 else "-- FPS"
        recording = self.recording
        capture = (
            f"{recording.state.name} {recording.seconds:.2f}s / "
            if recording.available
            else ""
        )
        note = self.font.render(
            capture + fps, True, RECORD if recording.active else SUBTLE
        )
        right = self.width - 2 * UNIT - note.get_width()
        screen.blit(note, (right, top))
        clip = screen.get_clip()
        screen.set_clip(
            (2 * UNIT, top, max(0, right - 3 * UNIT), self.font.get_linesize())
        )
        screen.blit(self.font.render(status, True, TEXT), (2 * UNIT, top))
        screen.set_clip(clip)

    def draw(self, screen: pygame.Surface, frame: Sample) -> None:
        """Present the scene and any enabled viewer controls."""
        screen.fill((0, 0, 0))
        screen.blit(raster_sample(frame, self.raster.with_grid), self.canvas_rect)
        if self.hud:
            self._toolbar(screen)
        if self.show_help:
            self._help_overlay(screen)

    def _help_overlay(self, screen: pygame.Surface) -> None:
        """Present scrollable scene help and viewer shortcuts."""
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
            "Ease: choose the loop curve   , / .: change fade duration",
            "AA: toggle subcell smoothing   F9: export scene",
            "F: cycle display mode   Cells / Glyphs / Outline (where available)",
            "+ / -: change speed    H: hide or restore the viewer HUD",
            "F11: toggle fullscreen   ? or Esc: close help",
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
        """Translate a window pointer position into logical scene cells."""
        x, y = pos
        return self.raster.cell_at(x - self.canvas_rect.x, y - self.canvas_rect.y)

    def _cancel_input(self) -> None:
        """Clear interrupted mouse and keyboard state before a transition."""
        for message in self.pointer.cancel(monotonic()):
            self._send(message)
        for name in self.keys:
            self._send(Key(name, "up"))
        self.keys.clear()

    def _key(self, event: pygame.event.Event, screen: pygame.Surface) -> bool:
        """Route viewer shortcuts and scene keyboard events."""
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
        elif event.key == pygame.K_h:
            self.action("hide", screen)
        elif event.key == pygame.K_F11:
            self.action("fullscreen", screen)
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
        """Translate a pygame event and report whether to keep the window open."""
        if event.type == pygame.QUIT:
            return False
        if event.type in (pygame.KEYDOWN, pygame.KEYUP):
            return self._key(event, screen)
        if event.type == pygame.WINDOWFOCUSLOST:
            self._cancel_input()
        if event.type == pygame.VIDEORESIZE and not self.fullscreen:
            self._windowed_size = (
                max(MIN_VIEWER_WIDTH, event.w),
                max(MIN_VIEWER_HEIGHT, event.h),
            )
            if self._windowed_size != event.size:
                self._set_window()
            else:
                self._sync_canvas(self._windowed_size)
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
        """Consume mouse presses over a viewer control."""
        for button in self.buttons():
            if button.rect.collidepoint(event.pos):
                if button.enabled:
                    self.action(button.action, screen)
                return True
        return False

    def run(self) -> None:
        """Open and drive the native viewer unless prohibited by settings."""
        if self.settings.non_interactive:
            raise ValueError("Viewer disabled in noninteractive mode")
        pygame.display.init()
        try:
            screen = self._set_window()
            pygame.display.set_caption("ASCII Animation")
            clock = pygame.time.Clock()
            elapsed = 0.0
            while True:
                self.recording.elapse(elapsed)
                if self.player.advance(elapsed):
                    self._cancel_input()
                for event in pygame.event.get():
                    screen = pygame.display.get_surface() or screen
                    if not self.event(event, screen):
                        return
                for message in self.pointer.holds(monotonic()):
                    self._send(message)
                screen = pygame.display.get_surface() or screen
                self.draw(screen, self.player.sample())
                pygame.display.flip()
                elapsed = clock.tick(self.settings.preview_fps) / MILLISECONDS
                self.preview_fps = clock.get_fps()
                # Eliminate the time spent in a synchronous encoder from playback.
                if self._exported:
                    elapsed = 0
                    self._exported = False
        finally:
            pygame.display.quit()


def _modifiers(bits: int) -> frozenset[str]:
    """Read backend flags as backend-neutral modifier names."""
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
