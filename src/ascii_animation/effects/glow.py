"""Cell-scale halos for light sources and emissive glyphs."""

from dataclasses import dataclass

from ..frame import Frame

KERNEL = (
    (0, 0, 1),
    (-1, 0, 0.7),
    (1, 0, 0.7),
    (0, -1, 0.7),
    (0, 1, 0.7),
    (-1, -1, 0.35),
    (-1, 1, 0.35),
    (1, -1, 0.35),
    (1, 1, 0.35),
)


@dataclass(frozen=True)
class Glow:
    strength: float = 0.22

    def __post_init__(self) -> None:
        if not 0 <= self.strength <= 1:
            raise ValueError("Glow strength must be between zero and one")

    def __call__(self, frame: Frame) -> Frame:
        """Copy the input, adding a halo wherever it has a transparent background."""
        result = Frame(frame.cols, frame.rows)
        result.glyph[:] = frame.glyph
        result.fg[:] = frame.fg
        result.fa[:] = frame.fa
        result.bg[:] = frame.bg
        result.ba[:] = frame.ba
        size = frame.rows, frame.cols
        ink = (frame.fa * (frame.glyph != " ")).reshape(size)
        source = frame.fg.reshape(*size, 3)
        existing = frame.ba.reshape(size)
        alpha, color = result.ba.reshape(size), result.bg.reshape(*size, 3)
        for dy, dx, weight in KERNEL:
            src_y = slice(max(0, -dy), frame.rows - max(0, dy))
            dst_y = slice(max(0, dy), frame.rows - max(0, -dy))
            src_x = slice(max(0, -dx), frame.cols - max(0, dx))
            dst_x = slice(max(0, dx), frame.cols - max(0, -dx))
            fade = self.strength * weight
            candidate = ink[src_y, src_x] * fade
            target = alpha[dst_y, dst_x]
            stronger = (candidate > target) & (existing[dst_y, dst_x] == 0)
            target[stronger] = candidate[stronger]
            color[dst_y, dst_x][stronger] = source[src_y, src_x][stronger]
        return result
