"""Stable math tests for scene tracks and cue boundaries."""

import pytest

from ascii_animation import Keyframe, Timeline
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
