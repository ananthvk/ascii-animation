"""Button gesture recognition independent of pygame and scene time."""

from dataclasses import dataclass

from .runtime import Pointer

HOLD_SECONDS = 0.35
type Position = tuple[int, int, bool]


@dataclass
class _Press:
    """Track an active button from its initial cell and timestamp."""

    origin: Position
    seconds: float
    held: bool = False


class PointerInput:
    """Recognize pointer gestures without depending on pygame or scene time."""

    def __init__(self) -> None:
        """Start with no buttons pressed and the pointer outside."""
        self.presses: dict[int, _Press] = {}
        self.position: Position = (0, 0, False)

    def press(self, button: int, at: float, position: Position) -> Pointer | None:
        """Track a button pressed inside the scene."""
        self.position = position
        x, y, inside = position
        if not inside or button in self.presses:
            return None
        self.presses[button] = _Press(position, at)
        return Pointer("press", x, y, button)

    def motion(self, position: Position, at: float) -> list[Pointer]:
        """Report hover or leave and recognize motion-triggered holds."""
        was_inside = self.position[2]
        self.position = position
        x, y, inside = position
        events = self.holds(at)
        if inside:
            events.append(Pointer("hover", x, y))
        elif was_inside:
            events.append(Pointer("leave", x, y, inside=False))
        return events

    def holds(self, at: float) -> list[Pointer]:
        """Emit each hold once after the time or motion threshold."""
        x, y, inside = self.position
        events = []
        for button, press in self.presses.items():
            elapsed = at - press.seconds
            if not press.held and (
                elapsed >= HOLD_SECONDS or self.position != press.origin
            ):
                press.held = True
                events.append(Pointer("hold", x, y, button, inside, elapsed))
        return events

    def release(self, button: int, at: float, position: Position) -> list[Pointer]:
        """End a tracked press and emit a click for a quick inside release."""
        self.position = position
        if button not in self.presses:
            return []
        events = self.holds(at)
        press = self.presses.pop(button)
        x, y, inside = position
        elapsed = at - press.seconds
        events.append(Pointer("release", x, y, button, inside, elapsed))
        if inside and not press.held:
            events.append(Pointer("click", x, y, button, held_seconds=elapsed))
        return events

    def cancel(self, at: float) -> list[Pointer]:
        # An interrupted gesture must release scene state without triggering a click.
        """Release interrupted gestures without dispatching clicks."""
        x, y, inside = self.position
        events = [
            Pointer("release", x, y, button, inside, at - press.seconds, cancelled=True)
            for button, press in self.presses.items()
        ]
        if inside:
            events.append(Pointer("leave", x, y, inside=False))
        self.presses.clear()
        self.position = (x, y, False)
        return events
