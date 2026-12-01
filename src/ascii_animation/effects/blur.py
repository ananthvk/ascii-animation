"""Cell-scale color blur that preserves glyph identities."""

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

from ..frame import Floats, Frame
from .channels import EffectChannels, select_channels


def _mean(values: Floats, radius: int) -> Floats:
    # Integral sums keep the work per cell independent of the box diameter.
    padded = np.pad(values, ((radius + 1, radius), (radius + 1, radius), (0, 0)))
    sums = padded.cumsum(axis=0).cumsum(axis=1)
    span = 2 * radius + 1
    return (
        sums[span:, span:]
        - sums[:-span, span:]
        - sums[span:, :-span]
        + sums[:-span, :-span]
    ) / np.float32(span**2)


@dataclass(frozen=True)
class Blur:
    radius: int = 1
    channels: EffectChannels = "both"

    def __post_init__(self) -> None:
        if self.radius < 1:
            raise ValueError("Blur radius must be at least one cell")

    def __call__(self, frame: Frame) -> Frame:
        result = frame.copy()
        self._blur_plane(frame, frame.bg, frame.ba, result.bg, result.ba)
        self._blur_plane(frame, frame.fg, frame.fa, result.fg)
        return select_channels(frame, result, self.channels)

    def _blur_plane(
        self,
        frame: Frame,
        color: NDArray[np.uint8],
        alpha: Floats,
        result: NDArray[np.uint8],
        result_alpha: Floats | None = None,
    ) -> None:
        size = (frame.rows, frame.cols)
        averaged = _mean(alpha.reshape(*size, 1), self.radius).reshape(-1)
        # Average premultiplied colors to avoid darkening edges next to empty cells.
        weighted = (color * alpha[:, None]).reshape(*size, 3)
        mean = _mean(weighted, self.radius).reshape(-1, 3)
        scale = np.where(averaged > 0, averaged, 1)
        result[:] = np.rint(mean / scale[:, None]).clip(0, 255)
        if result_alpha is not None:
            result_alpha[:] = averaged.clip(0, 1)
