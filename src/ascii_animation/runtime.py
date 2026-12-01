import math
from abc import ABC, abstractmethod
from collections.abc import Callable, Mapping, Sequence
from copy import copy
from dataclasses import dataclass, replace
from enum import IntEnum, StrEnum
from pathlib import Path
from typing import Literal

from numpy.typing import ArrayLike

from .frame import DEFAULT_RAMP, Frame, Ink, Layer, compose
from .layout import Layout
from .randomness import RandomSource
from .tone import DEFAULT_INK, paint_intensity

TICKS_PER_SECOND = 60


class DisplayMode(StrEnum):
    """Select colored cells, colored glyphs, or authored outline strokes."""

    CELLS = "cells"
    GLYPHS = "glyphs"
    OUTLINE = "outline"


@dataclass(frozen=True)
class Context:
    """Carry the logical grid, drawing options, seed, and simulation rate."""

    cols: int
    rows: int
    seed: int = 0
    ramp: str = DEFAULT_RAMP
    dither: bool = False
    aa_samples: int = 4
    tick_rate: int = TICKS_PER_SECOND
    display_mode: DisplayMode | None = None

    @property
    def random(self) -> RandomSource:
        """Derive repeatable streams without keeping a mutable generator."""
        return RandomSource(self.seed)

    def layout(self, design_cols: float = 80, design_rows: float = 30) -> Layout:
        """Map an authored design extent to this frame's grid."""
        return Layout(self.cols, self.rows, design_cols, design_rows)

    def frame(self) -> Frame:
        """Allocate an empty frame matching this context."""
        return Frame(self.cols, self.rows)

    def paint(
        self,
        frame: Frame,
        values: ArrayLike,
        ink: Ink = DEFAULT_INK,
        *,
        dither: bool | None = None,
    ) -> None:
        """Convert a scalar field to cells using the scene ramp and dithering."""
        paint_intensity(
            frame,
            values,
            ink,
            ramp=self.ramp,
            dither=self.dither if dither is None else dither,
        )

    def shade(self, brightness: float) -> str:
        """Choose a single glyph without spatial dithering."""
        level = max(0, min(1, brightness)) * (len(self.ramp) - 1)
        return self.ramp[math.floor(level + 0.5)]


class SceneEvent:
    """Base for engine events and an extension point for application messages."""


@dataclass(frozen=True)
class Loaded(SceneEvent):
    """A fresh model is ready, including after explicit restart."""


@dataclass(frozen=True)
class GridResized(SceneEvent):
    """Report new and previous logical grid dimensions."""

    previous: tuple[int, int]
    cols: int
    rows: int


@dataclass(frozen=True)
class ViewportResized(SceneEvent):
    """Report the art area in physical pixels before any viewer controls."""

    width: int
    height: int


@dataclass(frozen=True)
class DrawingOptionsChanged(SceneEvent):
    """A new antialiasing sample count is available from the view context."""

    aa_samples: int


@dataclass(frozen=True)
class Tick(SceneEvent):
    """Identify a fixed simulation step and its rate in hertz."""

    number: int
    rate: int = TICKS_PER_SECOND

    @property
    def seconds(self) -> float:
        """Return the absolute simulation time of this step."""
        return self.number / self.rate


class PointerButton(IntEnum):
    """Name common mouse buttons without importing a viewer backend."""

    NONE = 0
    LEFT = 1
    MIDDLE = 2
    RIGHT = 3


type PointerKind = Literal["hover", "leave", "press", "hold", "release", "click"]


@dataclass(frozen=True)
class Pointer(SceneEvent):
    """Deliver a typed gesture in logical grid coordinates."""

    kind: PointerKind
    x: int
    y: int
    button: int = PointerButton.NONE
    inside: bool = True
    held_seconds: float = 0
    cancelled: bool = False


@dataclass(frozen=True)
class Key(SceneEvent):
    """Deliver a normalized keyboard press or release."""

    name: str
    kind: Literal["down", "up"] = "down"
    modifiers: frozenset[str] = frozenset()
    text: str = ""


type Message = SceneEvent


@dataclass(frozen=True)
class InputEnabled:
    """Ask the runtime to gate pointer and keyboard events."""

    enabled: bool


@dataclass(frozen=True)
class Transition[M]:
    """Pair the next scene model with optional runtime commands."""

    model: M
    commands: tuple[InputEnabled, ...] = ()


class Scene[M](ABC):
    """Define an Elm-style scene using a caller-selected model type."""

    ramp: str | None = None
    capture_keys: frozenset[str] = frozenset()
    supports_outline: bool = False

    _scene_directory: Path | None = None

    @property
    def scene_dir(self) -> Path:
        """Return the scene directory bound by discovery before setup."""
        if self._scene_directory is None:
            raise ValueError(
                "Load the scene before resolving assets; no directory is bound."
            )
        return self._scene_directory

    def scene_path(self, relative: str | Path) -> Path:
        """Resolve a data file or helper path inside this scene directory."""
        return self._local_path(self.scene_dir, relative)

    def asset_path(self, relative: str | Path) -> Path:
        """Resolve an image or other asset inside the scene's assets directory."""
        return self._local_path(self.scene_path("assets"), relative)

    @staticmethod
    def _local_path(directory: Path, relative: str | Path) -> Path:
        """Keep scene-relative paths inside their designated directory."""
        path = Path(relative)
        candidate = (directory / path).resolve()
        if path.is_absolute() or not candidate.is_relative_to(directory):
            raise ValueError(
                f"Expected a relative path inside {directory.name}: {path}"
            )
        return candidate

    def configure(self, options: Mapping[str, str]) -> None:
        """Validate optional scene parameters before the model is initialized."""
        if options:
            raise ValueError(f"Unknown scene options: {', '.join(options)}")

    def settings_defaults(self) -> Mapping[str, object]:
        """Supply engine setting defaults for this scene by field name."""
        return {}

    def default_display_mode(self) -> DisplayMode:
        """Choose the scene's starting mode when no setting overrides it."""
        return DisplayMode.CELLS

    def easing_functions(self) -> Mapping[str, Callable[[float], float]]:
        """Expose named pure easing curves for preview and clip seams."""
        return {}

    def help(self, model: M) -> Sequence[str]:
        """Optional scene controls shown by the viewer; may depend on model state."""
        return ()

    @abstractmethod
    def init(self, ctx: Context) -> M:
        """Construct the initial model for the resolved context."""
        ...

    @abstractmethod
    def update(self, model: M, msg: Message) -> Transition[M]:
        """Return the next model and commands for a message."""
        ...

    @abstractmethod
    def view(self, model: M, ctx: Context) -> Sequence[Layer]:
        """Describe the current model as back-to-front layers."""
        ...


class Runtime[M]:
    """Apply scene transitions and render the current composed frame."""

    def __init__(
        self,
        scene: Scene[M],
        ctx: Context,
        *,
        apply_scene_ramp: bool = True,
    ) -> None:
        """Start a runtime with authored or already resolved view settings."""
        self.scene = scene
        self.ctx = (
            replace(ctx, ramp=scene.ramp)
            if apply_scene_ramp and scene.ramp is not None
            else ctx
        )
        self.set_display_mode(ctx.display_mode or scene.default_display_mode())
        self.viewport: tuple[int, int] | None = None
        self.reset()

    def fork(self) -> Runtime[M]:
        """Checkpoint the runtime using the immutable model values."""
        return copy(self)

    def reset(self) -> None:
        """Reinitialize the model and report load and viewport state."""
        self.tick = 0
        self.input_enabled = True
        self.model = self.scene.init(self.ctx)
        self.send(Loaded())
        if self.viewport is not None:
            self.send(ViewportResized(*self.viewport))

    def send(self, msg: Message) -> None:
        """Apply a message and handle any returned commands."""
        if (
            isinstance(msg, Key)
            and msg.name == "f"
            and "f" not in self.scene.capture_keys
        ):
            if msg.kind == "down":
                self.cycle_display_mode()
            return
        if isinstance(msg, Pointer | Key) and not self.input_enabled:
            return
        result = self.scene.update(self.model, msg)
        self.model = result.model
        for command in result.commands:
            self.input_enabled = command.enabled

    def set_viewport(self, width: int, height: int) -> None:
        """Notify the scene when the physical art area changes."""
        if min(width, height) <= 0:
            raise ValueError("Viewport dimensions must be positive")
        if self.viewport != (width, height):
            self.viewport = width, height
            self.send(ViewportResized(width, height))

    def resize(self, cols: int, rows: int) -> None:
        """Change the cell grid while preserving the model and clock."""
        if min(cols, rows) <= 0:
            raise ValueError("Grid dimensions must be positive")
        previous = self.ctx.cols, self.ctx.rows
        if previous != (cols, rows):
            # Preserve the model and clock; scenes decide how to remap cell state.
            self.ctx = replace(self.ctx, cols=cols, rows=rows)
            self.send(GridResized(previous, cols, rows))

    def set_aa_samples(self, samples: int) -> None:
        """Change the drawing sample count without resetting the scene."""
        if samples < 0:
            raise ValueError("Antialiasing samples must be nonnegative")
        if samples != self.ctx.aa_samples:
            self.ctx = replace(self.ctx, aa_samples=samples)
            self.send(DrawingOptionsChanged(samples))

    @property
    def display_mode(self) -> DisplayMode:
        """Report the resolved presentation used for the next frame."""
        return self.ctx.display_mode or DisplayMode.CELLS

    def set_display_mode(self, mode: DisplayMode) -> None:
        """Change presentation independently of the scene model and clock."""
        if mode is DisplayMode.OUTLINE and not self.scene.supports_outline:
            raise ValueError("This scene does not provide outline mode")
        self.ctx = replace(self.ctx, display_mode=mode)

    def cycle_display_mode(self) -> None:
        """Cycle from cells to glyphs, then through outlines if authored."""
        modes = (
            tuple(DisplayMode)
            if self.scene.supports_outline
            else (DisplayMode.CELLS, DisplayMode.GLYPHS)
        )
        self.set_display_mode(modes[(modes.index(self.display_mode) + 1) % len(modes)])

    def advance(self, seconds: float) -> None:
        """Dispatch fixed ticks through the requested simulation time."""
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Time must be finite and nonnegative")
        target = int(seconds * self.ctx.tick_rate + 1e-9)
        if target < self.tick:
            self.reset()
        while self.tick < target:
            self.tick += 1
            self.send(Tick(self.tick, self.ctx.tick_rate))

    def frame(self) -> Frame:
        """Compose the layers returned by the scene view."""
        frame = compose(
            self.ctx.cols, self.ctx.rows, self.scene.view(self.model, self.ctx)
        )
        if self.display_mode is not DisplayMode.CELLS:
            frame.bg.fill(0)
            frame.ba.fill(0)
        return frame
