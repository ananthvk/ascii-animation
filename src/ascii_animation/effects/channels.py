"""Select which cell planes an effect may replace."""

from typing import Literal

from ..frame import Frame

type EffectChannels = Literal["foreground", "background", "both"]


def select_channels(original: Frame, changed: Frame, channels: EffectChannels) -> Frame:
    """Keep the untouched planes from the borrowed input frame."""
    if channels == "both":
        return changed
    result = original.copy()
    if channels == "foreground":
        result.glyph[:] = changed.glyph
        result.fg[:] = changed.fg
        result.fa[:] = changed.fa
        result.glyph_sizes = changed.glyph_sizes.copy()
    elif channels == "background":
        result.bg[:] = changed.bg
        result.ba[:] = changed.ba
    else:
        raise ValueError(f"Unknown effect channels: {channels}")
    return result
