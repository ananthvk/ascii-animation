"""A uniform translucent veil for distant layers."""

from dataclasses import dataclass

from ..frame import RGB, Frame, Ink, Layer, compose


@dataclass(frozen=True)
class Haze:
    color: RGB = (124, 133, 171)
    opacity: float = 0.15

    def __post_init__(self) -> None:
        Ink(bg=self.color, bg_alpha=self.opacity)

    def __call__(self, frame: Frame) -> Frame:
        veil = Frame(frame.cols, frame.rows)
        veil.bg[:] = self.color
        veil.ba[:] = self.opacity
        return compose(frame.cols, frame.rows, (Layer(frame), Layer(veil)))
