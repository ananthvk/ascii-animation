"""Shared normalized easing curves for keys, reveals, and clip seams."""

import math
from collections.abc import Callable
from types import MappingProxyType

type EasingCurve = Callable[[float], float]


def linear(progress: float) -> float:
    """Advance at constant speed."""
    return progress


def sine(progress: float) -> float:
    """Ease in and out with a half cosine."""
    return (1 - math.cos(math.pi * progress)) / 2


def smoothstep(progress: float) -> float:
    """Ease in and out with zero first derivative at both ends."""
    return progress * progress * (3 - 2 * progress)


def smootherstep(progress: float) -> float:
    """Ease in and out with zero first and second derivatives at both ends."""
    return progress**3 * (10 + progress * (-15 + 6 * progress))


CURVES = MappingProxyType({"linear": linear, "sine": sine, "smoothstep": smoothstep})


def weight(progress: float, curve: EasingCurve = linear) -> float:
    """Evaluate a normalized curve while keeping endpoints exact."""
    if not math.isfinite(progress):
        raise ValueError("Easing progress must be finite")
    if progress <= 0:
        return 0
    if progress >= 1:
        return 1
    value = curve(progress)
    if not math.isfinite(value):
        raise ValueError("Easing curve returned a nonfinite weight")
    return min(1, max(0, value))
