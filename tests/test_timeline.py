"""Stable math tests for scene tracks and cue boundaries."""

import pytest

from ascii_animation import Keyframe, Timeline, hold, parallel, sequence, tween
from ascii_animation.easing import smoothstep
from ascii_animation.timeline import lerp, periodic_between, progress


def test_track_holds_endpoints_and_eases_out_of_each_key() -> None:
    """The outgoing key selects the shape and exact key times stay exact."""
    track = Timeline((Keyframe(1.0, 0.0, smoothstep), Keyframe(3.0, 16.0)), lerp)
    assert track.sample(0) == 0
    assert track.sample(1.5) == pytest.approx(2.5)
    assert track.sample(3) == 16
    assert track.sample(7) == 16
    assert track.crossed(1, 3) == (track.keys[1],)
    assert progress(0, 1, 2) == 0


def test_periodic_cues_include_float_boundaries_without_double_emission() -> None:
    """A slow tick can cross several beats and the next tick must not replay them."""
    assert periodic_between(0.0, 0.45, 0.15) == pytest.approx((0.15, 0.30, 0.45))
    assert periodic_between(0.45, 0.5, 0.15) == ()
    assert periodic_between(0.4, 1, 0.25, phase=0.5) == (0.5, 0.75, 1)


def test_clips_compose_over_one_clock() -> None:
    """Delays and short parallel tracks hold their endpoint values."""
    move = tween(0.0, 8.0, 1.0, lerp, ease=smoothstep)
    clip = sequence(hold(0.0, 0.5), move, hold(8.0, 0.25))
    assert clip.duration == 1.75
    assert clip.sample(-1) == 0
    assert clip.sample(0.5) == 0
    assert clip.sample(0.75) == pytest.approx(1.25)
    assert clip.sample(1.5) == 8
    assert parallel(move, clip).sample(1.5) == (8, 8)
    assert move.delay(1).pair(hold("a", 0)).sample(1.5) == (4, "a")


def test_clip_repeat_and_local_key_time() -> None:
    """Relative keys and repeat seams retain deterministic endpoints."""
    track = Timeline((Keyframe(2, 0.0), Keyframe(3, 10.0)), lerp).as_clip()
    assert track.sample(0.5) == 5
    ping_pong = track.repeat(2, ping_pong=True)
    assert ping_pong.duration == 4
    assert [ping_pong.sample(t) for t in (1, 1.5, 2, 3, 4)] == [10, 5, 0, 10, 0]
    assert track.repeat(2).sample(2) == 10
    assert track.repeat().sample(3.5) == 5
    with pytest.raises(ValueError, match="only last"):
        track.repeat().then(track)
