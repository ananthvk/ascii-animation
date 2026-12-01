"""Terminal-style text boxes with sized glyphs and a cell-based layout."""

from dataclasses import dataclass, replace
from typing import Literal

from .frame import Frame, GlyphSize, Ink
from .graphics import rectangle

type Alignment = Literal["left", "center", "right"]


@dataclass(frozen=True)
class TextStyle:
    """Define glyph size, emphasis, color, and optional text box decoration."""

    glyph: GlyphSize = GlyphSize()
    ink: Ink = Ink()
    padding: int = 0
    align: Alignment = "left"
    border: Ink | None = None

    def __post_init__(self) -> None:
        """Reject negative padding and unsupported alignment."""
        if self.padding < 0 or self.align not in ("left", "center", "right"):
            raise ValueError("Text needs nonnegative padding and a supported alignment")


DEFAULT_TEXT_STYLE = TextStyle()


def styled_text(
    frame: Frame,
    x: int,
    y: int,
    value: str,
    style: TextStyle = DEFAULT_TEXT_STYLE,
    *,
    width: int | None = None,
) -> None:
    """Draw multiline text at a cell origin, with optional minimum box width."""
    lines = value.splitlines() or [""]
    glyph = style.glyph
    inset = style.padding + int(style.border is not None)
    content = max(len(line) for line in lines) * glyph.cols
    box_width = max(content + 2 * inset, width or 0)
    box_height = len(lines) * glyph.rows + 2 * inset
    if style.ink.bg_alpha:
        for row in range(max(0, y), min(frame.rows, y + box_height)):
            first, last = max(0, x), min(frame.cols, x + box_width)
            if first < last:
                run = slice(row * frame.cols + first, row * frame.cols + last)
                frame.bg[run] = style.ink.bg
                frame.ba[run] = style.ink.bg_alpha
    if style.border is not None:
        border = style.border
        if not border.bg_alpha:
            border = replace(border, bg=style.ink.bg, bg_alpha=style.ink.bg_alpha)
        rectangle(frame, (x, y), (x + box_width - 1, y + box_height - 1), border)
    for row, line in enumerate(lines):
        spare = box_width - 2 * inset - len(line) * glyph.cols
        offset = {"left": 0, "center": spare // 2, "right": spare}[style.align]
        for col, char in enumerate(line):
            if char != " ":
                frame.put(
                    x + inset + offset + col * glyph.cols,
                    y + inset + row * glyph.rows,
                    style.ink,
                    char,
                    glyph_size=glyph,
                )
