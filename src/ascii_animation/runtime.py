import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from copy import copy
from dataclasses import dataclass, replace
from enum import IntEnum
from typing import Literal

from numpy.typing import ArrayLike

from .frame import DEFAULT_RAMP, Frame, Ink, Layer, compose
from .layout import Layout
from .tone import DEFAULT_INK, paint_intensity

TICKS_PER_SECOND = 60


@dataclass(frozen=True)
class Context:
    cols: int
    rows: int
    seed: int = 0
    ramp: str = DEFAULT_RAMP
    dither: bool = False
    aa_samples: int = 4
    tick_rate: int = TICKS_PER_SECOND

    def layout(self, design_cols: float = 80, design_rows: float = 30) -> Layout:
        """Map an authored design extent to this frame's grid."""
        return Layout(self.cols, self.rows, design_cols, design_rows)

    def frame(self) -> Frame:
        return Frame(self.cols, self.rows)

    def paint(
        self,
        frame: Frame,
        values: ArrayLike,
        ink: Ink = DEFAULT_INK,
        *,
        dither: bool | None = None,
    ) -> None:
        paint_intensity(
            frame,
            values,
            ink,
            ramp=self.ramp,
            dither=self.dither if dither is None else dither,
        )

    def shade(self, brightness: float) -> str:
        level = max(0, min(1, brightness)) * (len(self.ramp) - 1)
        return self.ramp[math.floor(level + 0.5)]


class SceneEvent:
    """Base for engine events and an extension point for application messages."""


@dataclass(frozen=True)
class Loaded(SceneEvent):
    """A fresh model is ready, including after explicit restart."""


@dataclass(frozen=True)
class GridResized(SceneEvent):
    previous: tuple[int, int]
    cols: int
    rows: int


@dataclass(frozen=True)
class ViewportResized(SceneEvent):
    width: int
    height: int


@dataclass(frozen=True)
class DrawingOptionsChanged(SceneEvent):
    """A new antialiasing sample count is available from the view context."""

    aa_samples: int


@dataclass(frozen=True)
class Tick(SceneEvent):
    number: int
    rate: int = TICKS_PER_SECOND

    @property
    def seconds(self) -> float:
        return self.number / self.rate


class PointerButton(IntEnum):
    NONE = 0
    LEFT = 1
    MIDDLE = 2
    RIGHT = 3


type PointerKind = Literal["hover", "leave", "press", "hold", "release", "click"]


@dataclass(frozen=True)
class Pointer(SceneEvent):
    kind: PointerKind
    x: int
    y: int
    button: int = PointerButton.NONE
    inside: bool = True
    held_seconds: float = 0
    cancelled: bool = False


@dataclass(frozen=True)
class Key(SceneEvent):
    name: str
    kind: Literal["down", "up"] = "down"
    modifiers: frozenset[str] = frozenset()
    text: str = ""


type Message = SceneEvent


@dataclass(frozen=True)
class InputEnabled:
    enabled: bool


@dataclass(frozen=True)
class Transition[M]:
    model: M
    commands: tuple[InputEnabled, ...] = ()


class Scene[M](ABC):
    ramp: str | None = None
    capture_keys: frozenset[str] = frozenset()

    def help(self, model: M) -> Sequence[str]:
        """Optional scene controls shown by the viewer; may depend on model state."""
        return ()

    @abstractmethod
    def init(self, ctx: Context) -> M: ...

    @abstractmethod
    def update(self, model: M, msg: Message) -> Transition[M]: ...

    @abstractmethod
    def view(self, model: M, ctx: Context) -> Sequence[Layer]: ...


class Runtime[M]:
    def __init__(self, scene: Scene[M], ctx: Context) -> None:
        self.scene = scene
        self.ctx = replace(ctx, ramp=scene.ramp if scene.ramp is not None else ctx.ramp)
        self.viewport: tuple[int, int] | None = None
        self.reset()

    def fork(self) -> Runtime[M]:
        """Checkpoint the runtime using the immutable model values."""
        return copy(self)

    def reset(self) -> None:
        self.tick = 0
        self.input_enabled = True
        self.model = self.scene.init(self.ctx)
        self.send(Loaded())
        if self.viewport is not None:
            self.send(ViewportResized(*self.viewport))

    def send(self, msg: Message) -> None:
        if isinstance(msg, Pointer | Key) and not self.input_enabled:
            return
        result = self.scene.update(self.model, msg)
        self.model = result.model
        for command in result.commands:
            self.input_enabled = command.enabled

    def set_viewport(self, width: int, height: int) -> None:
        if min(width, height) <= 0:
            raise ValueError("Viewport dimensions must be positive")
        if self.viewport != (width, height):
            self.viewport = width, height
            self.send(ViewportResized(width, height))

    def resize(self, cols: int, rows: int) -> None:
        if min(cols, rows) <= 0:
            raise ValueError("Grid dimensions must be positive")
        previous = self.ctx.cols, self.ctx.rows
        if previous != (cols, rows):
            # Preserve the model and clock; scenes decide how to remap cell state.
            self.ctx = replace(self.ctx, cols=cols, rows=rows)
            self.send(GridResized(previous, cols, rows))

    def set_aa_samples(self, samples: int) -> None:
        if samples < 0:
            raise ValueError("Antialiasing samples must be nonnegative")
        if samples != self.ctx.aa_samples:
            self.ctx = replace(self.ctx, aa_samples=samples)
            self.send(DrawingOptionsChanged(samples))

    def advance(self, seconds: float) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Time must be finite and nonnegative")
        target = int(seconds * self.ctx.tick_rate + 1e-9)
        if target < self.tick:
            self.reset()
        while self.tick < target:
            self.tick += 1
            self.send(Tick(self.tick, self.ctx.tick_rate))

    def frame(self) -> Frame:
        return compose(
            self.ctx.cols, self.ctx.rows, self.scene.view(self.model, self.ctx)
        )
