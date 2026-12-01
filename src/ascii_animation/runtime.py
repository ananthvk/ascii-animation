import math
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from .frame import DEFAULT_RAMP, Frame, Layer, compose

TICKS_PER_SECOND = 60


@dataclass(frozen=True)
class Context:
    cols: int
    rows: int
    seed: int = 0
    ramp: str = DEFAULT_RAMP

    def frame(self) -> Frame:
        return Frame(self.cols, self.rows)

    def shade(self, brightness: float) -> str:
        return self.ramp[round(max(0, min(1, brightness)) * (len(self.ramp) - 1))]


@dataclass(frozen=True)
class Loaded: ...


@dataclass(frozen=True)
class Tick:
    number: int

    @property
    def seconds(self) -> float:
        return self.number / TICKS_PER_SECOND


@dataclass(frozen=True)
class Pointer:
    kind: Literal["hover", "click"]
    x: int
    y: int
    button: int = 0


@dataclass(frozen=True)
class Key:
    name: str


type Message = Tick | Pointer | Key | Loaded


@dataclass(frozen=True)
class InputEnabled:
    enabled: bool


@dataclass(frozen=True)
class Transition[M]:
    model: M
    commands: tuple[InputEnabled, ...] = ()


class Scene[M](ABC):
    ramp: str | None = None

    @abstractmethod
    def init(self, ctx: Context) -> M: ...

    @abstractmethod
    def update(self, model: M, msg: Message) -> Transition[M]: ...

    @abstractmethod
    def view(self, model: M, ctx: Context) -> Sequence[Layer]: ...


class Runtime[M]:
    def __init__(self, scene: Scene[M], ctx: Context) -> None:
        self.scene = scene
        self.ctx = Context(ctx.cols, ctx.rows, ctx.seed, scene.ramp or ctx.ramp)
        self.reset()

    def reset(self) -> None:
        self.tick = 0
        self.input_enabled = True
        self.model = self.scene.init(self.ctx)
        self.send(Loaded())

    def send(self, msg: Message) -> None:
        if isinstance(msg, Pointer | Key) and not self.input_enabled:
            return
        result = self.scene.update(self.model, msg)
        self.model = result.model
        for command in result.commands:
            self.input_enabled = command.enabled

    def advance(self, seconds: float) -> None:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Time must be finite and nonnegative")
        target = int(seconds * TICKS_PER_SECOND + 1e-9)
        if target < self.tick:
            self.reset()
        while self.tick < target:
            self.tick += 1
            self.send(Tick(self.tick))

    def frame(self) -> Frame:
        return compose(
            self.ctx.cols, self.ctx.rows, self.scene.view(self.model, self.ctx)
        )
