"""Pygame scene player with an independent recording transport."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Literal

import pygame
import structlog

from .discovery import load_scene
from .frame import Frame
from .recording import BYTES_PER_MIB, CaptureState, Recording
from .runtime import Key, Pointer, Runtime
from .settings import Settings
from .video import encode, timed_frames

MIN_VIEWER_WIDTH = 816
UNIT = 8
TOOLBAR_HEIGHT = 11 * UNIT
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
    "prev", "next", "play", "reset", "record", "hold", "stop", "save", "export"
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
        self.canvas_x = (self.width - settings.width) // 2
        self.font = pygame.font.SysFont("monospace", CONTROL_FONT_PX)
        self.runtime = self._load(name)
        self.recording = Recording(settings.fps)
        self.seconds = 0.0
        self.paused = False
        self.status = ""
        self._exported = False

    @property
    def name(self) -> str:
        return self.names[self.index]

    def _load(self, name: str) -> Runtime[object]:
        return Runtime(load_scene(self.paths[name]), self.settings.context())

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
            ("save", "Save MP4", not active and bool(self.recording.frames)),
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
                        self.settings.height + 4 * UNIT,
                        width,
                        CONTROL_HEIGHT,
                    ),
                    enabled,
                )
            )
            x += width + UNIT
        return buttons

    def _save(self, action: Literal["save", "export"]) -> None:
        timestamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        source = "recording" if action == "save" else self.name
        output = self.playback.export_dir / f"{source}-{timestamp}.mp4"
        if action == "save":
            frames = iter(self.recording.frames)
        else:
            frames = timed_frames(
                self._load(self.name), self.playback.duration, self.settings.fps
            )
        encode(
            frames,
            self.export_raster,
            output,
            self.settings.fps,
            ffmpeg=self.playback.ffmpeg,
        )
        self.status = f"Saved {output.name}"

    def action(self, action: Action, screen: pygame.Surface) -> None:
        try:
            match action:
                case "prev" | "next" if len(self.names) > 1:
                    offset = 1 if action == "next" else -1
                    index = (self.index + offset) % len(self.names)
                    self.runtime = self._load(self.names[index])
                    self.index, self.seconds = index, 0
                    self.status = ""
                case "play":
                    self.paused = not self.paused
                case "reset":
                    self.runtime.reset()
                    self.seconds = 0
                case "record" if not self.recording.active:
                    self.recording.start()
                    self.status = ""
                case "hold":
                    self.recording.pause_resume()
                case "stop":
                    self.recording.stop()
                case "save" if not self.recording.active and self.recording.frames:
                    self._show_export(screen)
                    self._save("save")
                case "export":
                    self._show_export(screen)
                    self._save("export")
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
        top = self.settings.height
        screen.fill(PANEL, (0, top, self.width, TOOLBAR_HEIGHT))
        marker = "PLAYING" if not self.paused else "PAUSED"
        status = f"{self.name}  /  {marker}  {self.seconds:05.2f}s"
        screen.blit(self.font.render(status, True, TEXT), (2 * UNIT, top + UNIT))
        recording = self.recording
        if recording.active or recording.frames:
            capture = (
                f"{recording.state.name}  {len(recording.frames) / recording.fps:.2f}s"
                f"  {recording.bytes / BYTES_PER_MIB:.1f} MiB"
            )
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
        if self.status:
            note = self.font.render(self.status, True, SUBTLE)
            screen.blit(note, (2 * UNIT, top + 8 * UNIT))

    def draw(self, screen: pygame.Surface, frame: Frame) -> None:
        screen.fill(PANEL)
        screen.blit(self.raster(frame), (self.canvas_x, 0))
        self._toolbar(screen)

    def event(self, event: pygame.event.Event, screen: pygame.Surface) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            action = SHORTCUTS.get(event.key)
            if action is not None:
                self.action(action, screen)
            else:
                self.runtime.send(Key(pygame.key.name(event.key)))
        if event.type in (pygame.MOUSEMOTION, pygame.MOUSEBUTTONDOWN):
            click = event.type == pygame.MOUSEBUTTONDOWN
            if click and event.button == pygame.BUTTON_LEFT:
                for button in self.buttons():
                    if button.rect.collidepoint(event.pos):
                        if button.enabled:
                            self.action(button.action, screen)
                        return True
            x, y = event.pos
            x -= self.canvas_x
            grid = self.raster.content
            if grid.collidepoint(x, y):
                self.runtime.send(
                    Pointer(
                        "click" if click else "hover",
                        (x - grid.x) // self.raster.cell_w,
                        (y - grid.y) // self.raster.cell_h,
                        int(event.button) if click else 0,
                    )
                )
        return True

    def run(self) -> None:
        pygame.display.init()
        try:
            screen = pygame.display.set_mode(
                (self.width, self.settings.height + TOOLBAR_HEIGHT)
            )
            pygame.display.set_caption("ASCII Animation")
            clock = pygame.time.Clock()
            elapsed = 0.0
            while True:
                if not self.paused:
                    self.seconds += elapsed
                    if self.seconds >= self.playback.duration:
                        self.seconds %= self.playback.duration
                        self.runtime.reset()
                    self.runtime.advance(self.seconds)
                for event in pygame.event.get():
                    if not self.event(event, screen):
                        return
                frame = self.runtime.frame()
                self.recording.sample(frame, elapsed)
                self.draw(screen, frame)
                pygame.display.flip()
                elapsed = clock.tick(self.settings.fps) / MILLISECONDS
                # Eliminate the time spent in a synchronous encoder from playback.
                if self._exported:
                    elapsed = 0
                    self._exported = False
        finally:
            pygame.display.quit()
