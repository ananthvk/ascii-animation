from ascii_animation import (
    Context,
    GridResized,
    Ink,
    Layer,
    Message,
    Pointer,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.runtime import Runtime
from ascii_animation.video import ScheduledInput, timed_frames


class Counter(Scene[int]):
    def init(self, ctx: Context) -> int:
        return 0

    def update(self, model: int, msg: Message) -> Transition[int]:
        if isinstance(msg, Tick):
            return Transition(model + 1)
        if isinstance(msg, Pointer):
            return Transition(model + 2)
        return Transition(model)

    def view(self, model: int, ctx: Context) -> tuple[Layer, ...]:
        frame = ctx.frame()
        frame.put(0, 0, Ink(str(model % 10)))
        return (Layer(frame),)


def test_export_time_grid_and_event_replay() -> None:
    runtime = Runtime(Counter(), Context(1, 1))
    events = [ScheduledInput(1 / 60, Pointer("click", 0, 0))]
    runtime.advance(12)
    expected = ["0", "4", "6", "8"]
    for _ in range(2):
        assert [f.text() for f in timed_frames(runtime, 0.11, 30, events)] == expected


class ResizeCounter(Counter):
    def update(self, model: int, msg: Message) -> Transition[int]:
        if isinstance(msg, GridResized):
            return Transition(model + msg.cols)
        return super().update(model, msg)


def test_grid_resize_preserves_timeline_and_dispatches_event_once() -> None:
    runtime = Runtime(ResizeCounter(), Context(2, 2))
    runtime.advance(2)
    runtime.resize(3, 5)
    runtime.resize(3, 5)
    assert runtime.tick == 120
    assert runtime.model == 123
    assert (runtime.frame().cols, runtime.frame().rows) == (3, 5)
