from ascii_animation import Frame, Ink
from ascii_animation.recording import Recording


def test_capture_holds_missed_slots_and_excludes_paused_time() -> None:
    """Capture holds missed slots and excludes paused time."""
    first, second, third = Frame(1, 1), Frame(1, 1), Frame(1, 1)
    for frame, glyph in zip((first, second, third), "abc", strict=True):
        frame.put(0, 0, Ink(glyph))
    recording = Recording(10)
    recording.start()
    recording.sample(first, 0)
    recording.sample(second, 0.3)
    recording.pause_resume()
    recording.sample(third, 20)
    recording.pause_resume()
    recording.sample(third, 0.1)
    recording.stop()
    assert [frame.text() for frame in recording.frames] == list("aaabc")
    assert recording.bytes == first.nbytes + second.nbytes + third.nbytes
