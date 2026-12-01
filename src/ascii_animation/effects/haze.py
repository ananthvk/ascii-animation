"""A uniform translucent veil for distant layers."""

from dataclasses import dataclass

from ..frame import RGB, Frame, Ink, Layer, compose
from .channels import EffectChannels, select_channels


@dataclass(frozen=True)
class Haze:
    """Apply a translucent tint and optionally attenuate foreground ink."""

    color: RGB = (124, 133, 171)
    opacity: float = 0.15
    channels: EffectChannels = "both"

    def __post_init__(self) -> None:
        """Validate the haze color and opacity as cell ink."""
        Ink(bg=self.color, bg_alpha=self.opacity)

    def __call__(self, frame: Frame) -> Frame:
        """Compose a tint veil and keep the requested effect planes."""
        veil = Frame(frame.cols, frame.rows)
        veil.bg[:] = self.color
        veil.ba[:] = self.opacity
        result = compose(frame.cols, frame.rows, (Layer(frame), Layer(veil)))
        return select_channels(frame, result, self.channels)
