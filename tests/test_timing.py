import pytest

from ascii_animation import (
    Context,
    Frame,
    GridResized,
    Ink,
    Layer,
    Message,
    Pointer,
    Scene,
    Tick,
    Transition,
)
from ascii_animation.looping import BlendSample, LoopSeam
from ascii_animation.playback import Player
from ascii_animation.recording import ReplayRecording
from ascii_animation.runtime import Runtime
from ascii_animation.video import ScheduledInput, timed_frames


class Counter(Scene[int]):
    """Expose the tick count as a glyph for transport tests."""

    def init(self, ctx: Context) -> int:
        """Initialize the test scene at tick zero."""
        return 0

    def update(self, model: int, msg: Message) -> Transition[int]:
        """Apply the test scene transition for the given input."""
        if isinstance(msg, Tick):
            return Transition(model + 1)
        if isinstance(msg, Pointer):
            return Transition(model + 2)
        return Transition(model)

    def view(self, model: int, ctx: Context) -> tuple[Layer, ...]:
        """Make the transition count visible in a test frame."""
        frame = ctx.frame()
        frame.put(0, 0, Ink(str(model % 10)))
        return (Layer(frame),)


def test_export_time_grid_and_event_replay() -> None:
    """Export time grid and event replay."""
    runtime = Runtime(Counter(), Context(1, 1))
    events = [ScheduledInput(1 / 60, Pointer("click", 0, 0))]
    runtime.advance(12)
    expected = ["0", "4", "6", "8"]
    for _ in range(2):
        assert [f.text() for f in timed_frames(runtime, 0.11, 30, events)] == expected


class ResizeCounter(Counter):
    """Record grid resize changes without losing tick state."""

    def update(self, model: int, msg: Message) -> Transition[int]:
        """Apply the test scene transition for the given input."""
        if isinstance(msg, GridResized):
            return Transition(model + msg.cols)
        return super().update(model, msg)


def test_grid_resize_preserves_timeline_and_dispatches_event_once() -> None:
    """Grid resize preserves timeline and dispatches event once."""
    runtime = Runtime(ResizeCounter(), Context(2, 2))
    runtime.advance(2)
    runtime.resize(3, 5)
    runtime.resize(3, 5)
    assert runtime.tick == 120
    assert runtime.model == 123
    assert (runtime.frame().cols, runtime.frame().rows) == (3, 5)


def test_replay_draws_missing_preview_frames_and_keeps_input() -> None:
    """Replay draws missing preview frames and keeps input."""
    player = Player(Runtime(Counter(), Context(1, 1, tick_rate=10)), 4.0)
    recording: ReplayRecording[int] = ReplayRecording(5)
    recording.start(player)
    # Two slow preview draws with a click in between.
    recording.elapse(0.4)
    player.advance(0.4)
    player.runtime.send(Pointer("click", 0, 0))
    recording.checkpoint(player)
    recording.elapse(0.4)
    player.advance(0.4)
    recording.stop()
    rendered = list(recording.frames())
    assert all(isinstance(frame, Frame) for frame in rendered)
    assert [frame.text() for frame in rendered if isinstance(frame, Frame)] == [
        "0",
        "2",
        "6",
        "8",
    ]


def test_recording_pause_skips_wall_time_but_resumes_from_live_state() -> None:
    """Recording pause skips wall time but resumes from live state."""
    player = Player(Runtime(Counter(), Context(1, 1, tick_rate=10)), 4.0)
    recording: ReplayRecording[int] = ReplayRecording(5)
    recording.start(player)
    recording.elapse(0.4)
    player.advance(0.4)
    recording.pause_resume(player)
    recording.elapse(0.3)
    player.advance(0.3)
    recording.pause_resume(player)
    recording.elapse(0.4)
    player.advance(0.4)
    recording.stop()
    assert [
        frame.text() for frame in recording.frames() if isinstance(frame, Frame)
    ] == ["0", "2", "7", "9"]


def test_live_loop_continues_after_the_overlapped_opening() -> None:
    """Live loop continues after the overlapped opening."""
    player = Player(Runtime(Counter(), Context(1, 1)), 1, LoopSeam(0.25))
    assert not player.advance(0.9)
    fade = player.sample()
    assert isinstance(fade, BlendSample)
    assert 0 < fade.weight < 1
    assert player.advance(0.1)
    assert player.seconds == 0.25
    assert player.runtime.tick == 15


def test_replay_speed_changes_preserve_output_timestamps() -> None:
    """Changing transport speed changes scene time while sample spacing stays fixed."""
    player = Player(Runtime(Counter(), Context(1, 1, tick_rate=10)), 4.0)
    recording: ReplayRecording[int] = ReplayRecording(5)
    recording.start(player)
    recording.elapse(0.4)
    player.advance(0.4)
    player.speed = 2.0
    recording.checkpoint(player)
    recording.elapse(0.4)
    player.advance(0.4)
    recording.stop()
    frames = list(recording.frames())
    assert [frame.text() for frame in frames if isinstance(frame, Frame)] == [
        "0",
        "2",
        "4",
        "8",
    ]


def test_repeat_period_uses_overlap_and_playback_speed() -> None:
    """Report actual repeat duration rather than the source playhead limit."""
    player = Player(Runtime(Counter(), Context(1, 1)), 6, LoopSeam(0.8), speed=2)
    assert player.cycle_seconds == 2.6
    player.set_loop(LoopSeam(0.8, "cut"))
    assert player.cycle_seconds == 3
    player.set_loop(None)
    assert player.cycle_seconds is None


def test_replay_uses_the_fade_at_each_checkpoint() -> None:
    """Fade changes made during capture affect later samples only."""
    player = Player(Runtime(Counter(), Context(1, 1)), 2, LoopSeam(0.2))
    recording: ReplayRecording[int] = ReplayRecording(4)
    recording.start(player)
    recording.elapse(1.1)
    player.advance(1.1)
    player.set_loop(LoopSeam(0.8, "linear"))
    recording.checkpoint(player)
    recording.elapse(0.6)
    player.advance(0.6)
    recording.stop()
    frames = list(recording.frames())
    assert isinstance(frames[4], Frame)  # 1.00s, before the adjustment
    assert isinstance(frames[5], BlendSample)  # 1.25s, inside the new overlap
    assert frames[5].weight == pytest.approx(0.0625)
