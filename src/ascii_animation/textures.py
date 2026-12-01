"""Immutable cell textures that a scene can position and scale repeatedly."""

import math
from dataclasses import dataclass, field

import numpy as np
from numpy.typing import NDArray

from .colors import BLACK, ColorInput, as_color
from .frame import Blend, Floats, Frame, _over


@dataclass(frozen=True, init=False)
class Texture:
    """An immutable, single-glyph-per-cell snapshot suitable for a scene model."""

    cols: int
    rows: int
    _glyph: bytes = field(repr=False)
    _fg: bytes = field(repr=False)
    _bg: bytes = field(repr=False)
    _fa: bytes = field(repr=False)
    _ba: bytes = field(repr=False)

    def __init__(self, frame: Frame) -> None:
        """Copy the source planes into bytes so callers cannot mutate shared art."""
        if frame.glyph_sizes:
            raise ValueError("A texture needs a single-cell glyph grid")
        object.__setattr__(self, "cols", frame.cols)
        object.__setattr__(self, "rows", frame.rows)
        for name in ("glyph", "fg", "bg", "fa", "ba"):
            object.__setattr__(self, f"_{name}", getattr(frame, name).tobytes())

    def _planes(
        self,
    ) -> tuple[NDArray[np.str_], NDArray[np.uint8], NDArray[np.uint8], Floats, Floats]:
        """View the packed planes without copying the pixel data."""
        return (
            np.frombuffer(self._glyph, dtype="U1"),
            np.frombuffer(self._fg, dtype=np.uint8).reshape(-1, 3),
            np.frombuffer(self._bg, dtype=np.uint8).reshape(-1, 3),
            np.frombuffer(self._fa, dtype=np.float32),
            np.frombuffer(self._ba, dtype=np.float32),
        )

    def frame(self) -> Frame:
        """Return a writable copy for independent effects or rasterization."""
        frame = Frame(self.cols, self.rows)
        glyph, fg, bg, fa, ba = self._planes()
        frame.glyph[:] = glyph
        frame.fg[:] = fg
        frame.bg[:] = bg
        frame.fa[:] = fa
        frame.ba[:] = ba
        return frame

    def text(self) -> str:
        """Return the plain glyph grid, preserving leading and trailing spaces."""
        glyph, _, _, _, _ = self._planes()
        return "\n".join("".join(row) for row in glyph.reshape(self.rows, self.cols))

    def ansi(self, matte: ColorInput = BLACK) -> str:
        """Return truecolor terminal text composited against a chosen matte."""
        glyph, fg, bg, fa, ba = self._planes()
        base = np.asarray(as_color(matte).rgb, dtype=np.float32)
        composite_bg = np.rint(bg * ba[:, None] + base * (1 - ba[:, None]))
        composite_fg = np.rint(fg * fa[:, None] + composite_bg * (1 - fa[:, None]))
        lines = []
        for row in range(self.rows):
            previous = ""
            line = []
            for i in range(row * self.cols, (row + 1) * self.cols):
                foreground = _ansi_color(38, composite_fg[i]) if fa[i] > 0 else "39"
                background = _ansi_color(48, composite_bg[i]) if ba[i] > 0 else "49"
                style = (
                    f"\x1b[{foreground};{background}m"
                    if foreground != "39" or background != "49"
                    else ""
                )
                if style != previous:
                    line.append(style or "\x1b[0m")
                    previous = style
                line.append(str(glyph[i]) if fa[i] > 0 else " ")
            if previous:
                line.append("\x1b[0m")
            lines.append("".join(line))
        return "\n".join(lines)

    def stamp(
        self,
        frame: Frame,
        x: int,
        y: int,
        *,
        cols: int | None = None,
        rows: int | None = None,
        opacity: float = 1,
        blend: Blend = "over",
    ) -> None:
        """Composite into a frame using clipped, nearest-cell scaling."""
        if cols is None and rows is not None and rows > 0:
            cols = max(1, round(self.cols * rows / self.rows))
        if rows is None and cols is not None and cols > 0:
            rows = max(1, round(self.rows * cols / self.cols))
        width = self.cols if cols is None else cols
        height = self.rows if rows is None else rows
        if (
            min(width, height) < 1
            or not math.isfinite(opacity)
            or not 0 <= opacity <= 1
        ):
            raise ValueError(
                "Texture size must be positive and opacity between zero and one"
            )
        if blend not in ("over", "add"):
            raise ValueError("Unknown texture blend mode")
        left, top = max(0, x), max(0, y)
        right, bottom = min(frame.cols, x + width), min(frame.rows, y + height)
        if left >= right or top >= bottom or opacity == 0:
            return

        # Sample from the unclipped destination rectangle so moving offscreen
        # crops the texture rather than changing its scale.
        dy, dx = np.ogrid[top:bottom, left:right]
        dst = (dy * frame.cols + dx).ravel()
        sy = (dy - y) * self.rows // height
        sx = (dx - x) * self.cols // width
        src = (sy * self.cols + sx).ravel()
        self._stamp_samples(frame, dst, src, opacity, blend)

    def _stamp_samples(
        self,
        frame: Frame,
        dst: NDArray[np.intp],
        src: NDArray[np.intp],
        opacity: float,
        blend: Blend,
    ) -> None:
        """Composite cell pairs for both rectangular and transformed stamps."""
        glyph, fg, bg, fa, ba = self._planes()
        ink_alpha, paper_alpha = fa[src] * opacity, ba[src] * opacity
        painted = (ink_alpha > 0) | (paper_alpha > 0)
        if not painted.any():
            return
        dst, src = dst[painted], src[painted]
        ink_alpha, paper_alpha = ink_alpha[painted], paper_alpha[painted]

        # Follow layer compositing: a painted background attenuates lower ink.
        target_bg, target_ba = frame.bg[dst], frame.ba[dst]
        _over(target_bg, target_ba, bg[src], paper_alpha, blend)
        frame.bg[dst], frame.ba[dst] = target_bg, target_ba
        target_fg, target_fa = frame.fg[dst], frame.fa[dst] * (1 - paper_alpha)
        _over(target_fg, target_fa, fg[src], ink_alpha, blend)
        frame.fg[dst], frame.fa[dst] = target_fg, target_fa
        visible = ink_alpha > 0
        frame.glyph[dst[visible]] = glyph[src[visible]]
        frame.glyph[dst[target_fa == 0]] = " "
        if frame.glyph_sizes:
            for index in dst[visible | (target_fa == 0)]:
                frame.glyph_sizes.pop(int(index), None)


def _ansi_color(channel: int, rgb: NDArray[np.float32]) -> str:
    """Format a foreground or background truecolor terminal parameter."""
    red, green, blue = map(int, rgb)
    return f"{channel};2;{red};{green};{blue}"
