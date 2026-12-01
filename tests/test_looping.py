from ascii_animation import Frame, Ink
from ascii_animation.looping import BlendSample, LoopSeam, loop_frames


def test_loop_seam_joins_head_to_next_frame_without_duplicate_endpoint() -> None:
    """Loop seam joins head to next frame without duplicate endpoint."""
    frames = [Frame(1, 1) for _ in range(10)]
    for index, frame in enumerate(frames):
        frame.put(0, 0, Ink(str(index)))
    loop = list(loop_frames(frames, len(frames), 10, LoopSeam(0.3)))
    assert len(loop) == 7
    assert loop[0] is frames[3]
    blend = loop[-1]
    assert isinstance(blend, BlendSample)
    assert blend.weight == 1
    assert blend.incoming is frames[2]
    assert list(loop_frames(frames, 10, 10, LoopSeam(0.3, "cut"))) == frames


def test_scene_easing_overrides_builtin_and_has_exact_endpoints() -> None:
    """Resolve custom easing by name while pinning the clip seam endpoints."""
    seam = LoopSeam.named(0.5, "sine", {"sine": lambda value: value**2})
    assert seam.weight(0) == 0
    assert seam.weight(0.5) == 0.25
    assert seam.weight(1) == 1
