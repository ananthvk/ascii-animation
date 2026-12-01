from ascii_animation import PointerButton
from ascii_animation.pointer import HOLD_SECONDS, PointerInput


def test_quick_right_click_produces_release_and_click() -> None:
    """Quick right click produces release and click."""
    pointer = PointerInput()
    button = PointerButton.RIGHT
    pos = 5, 7, True
    assert pointer.press(button, 0, pos) is not None
    events = pointer.release(button, HOLD_SECONDS / 2, pos)
    assert [event.kind for event in events] == ["release", "click"]
    assert all(event.button == button for event in events)


def test_hold_releases_outside_without_click() -> None:
    """Hold releases outside without click."""
    pointer = PointerInput()
    pointer.press(PointerButton.LEFT, 0, (0, 0, True))
    assert [event.kind for event in pointer.holds(HOLD_SECONDS)] == ["hold"]
    assert pointer.holds(HOLD_SECONDS * 2) == []
    events = pointer.release(PointerButton.LEFT, 1.0, (-1, 0, False))
    assert [event.kind for event in events] == ["release"]
    assert not events[0].inside


def test_drag_starts_hold_and_focus_loss_cancels_it() -> None:
    """Drag starts hold and focus loss cancels it."""
    pointer = PointerInput()
    pointer.press(PointerButton.LEFT, 0, (1, 1, True))
    assert [event.kind for event in pointer.motion((3, 5, True), 0.1)] == [
        "hold",
        "hover",
    ]
    cancelled = pointer.cancel(0.15)
    assert [event.kind for event in cancelled] == ["release", "leave"]
    assert cancelled[0].cancelled
    assert pointer.release(PointerButton.LEFT, 0.2, (3, 5, True)) == []
