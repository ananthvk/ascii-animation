"""Fade explicitly supplied layer snapshots behind the current frame."""

from dataclasses import dataclass

from ..frame import Frame, Layer, compose
from .channels import EffectChannels, select_channels


@dataclass(frozen=True)
class Trail:
    """Place explicitly supplied snapshots behind the current layer."""

    history: tuple[Frame, ...]
    decay: float = 0.5
    channels: EffectChannels = "both"

    def __post_init__(self) -> None:
        """Validate the opacity retained per historical frame."""
        if not 0 <= self.decay <= 1:
            raise ValueError("Trail decay must be between zero and one")

    def __call__(self, frame: Frame) -> Frame:
        # Keeping history in the scene lets seek and export replay the same
        # trail even if the viewer skips renders between simulation ticks.
        """Compose the faded historical frames from oldest to newest."""
        layers = []
        for age, old in zip(range(len(self.history), 0, -1), self.history, strict=True):
            faded = old.copy()
            faded.fa *= self.decay**age
            faded.ba *= self.decay**age
            if self.channels == "foreground":
                faded.ba[:] = 0
            layers.append(Layer(faded))
        latest = frame
        if self.channels == "foreground":
            latest = frame.copy()
            latest.ba[:] = 0
        result = compose(frame.cols, frame.rows, (*layers, Layer(latest)))
        return select_channels(frame, result, self.channels)
