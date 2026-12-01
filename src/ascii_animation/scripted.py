"""Load typed input for headless scene runs."""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from .runtime import Key, Pointer, PointerKind
from .video import ScheduledInput


class PointerSpec(BaseModel):
    """JSON fields for a timestamped logical pointer gesture."""

    model_config = ConfigDict(extra="forbid")
    type: Literal["pointer"]
    at: float = Field(ge=0, allow_inf_nan=False)
    kind: PointerKind
    x: int
    y: int
    button: int = 0
    inside: bool = True
    held_seconds: float = Field(default=0, ge=0, allow_inf_nan=False)
    cancelled: bool = False

    def event(self) -> ScheduledInput:
        """Translate serialized pointer input to the engine payload."""
        return ScheduledInput(
            self.at,
            Pointer(
                self.kind,
                self.x,
                self.y,
                self.button,
                self.inside,
                self.held_seconds,
                self.cancelled,
            ),
        )


class KeySpec(BaseModel):
    """JSON fields for a timestamped key press or release."""

    model_config = ConfigDict(extra="forbid")
    type: Literal["key"]
    at: float = Field(ge=0, allow_inf_nan=False)
    name: str
    kind: Literal["down", "up"] = "down"
    modifiers: frozenset[str] = frozenset()
    text: str = ""

    def event(self) -> ScheduledInput:
        """Translate serialized keyboard input to the engine payload."""
        return ScheduledInput(
            self.at, Key(self.name, self.kind, self.modifiers, self.text)
        )


type InputSpec = Annotated[PointerSpec | KeySpec, Field(discriminator="type")]
_INPUTS = TypeAdapter(list[InputSpec])


def load_inputs(path: Path) -> list[ScheduledInput]:
    """Read a JSON event list in timestamp order, preserving equal-time order."""
    return sorted(
        (item.event() for item in _INPUTS.validate_json(path.read_bytes())),
        key=lambda item: item.seconds,
    )
