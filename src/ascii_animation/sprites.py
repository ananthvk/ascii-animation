"""Reusable ASCII tiles with transparency, palette overrides, and reflection."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from textwrap import dedent
from types import MappingProxyType

from .frame import DEFAULT_GLYPH_SIZE, Frame, GlyphSize, Ink
from .textures import Texture

_DEFAULT_INK = Ink()
_MIRROR = str.maketrans("/\\()[]{}<>", "\\/)(][}{><")
_FLIP_VERTICAL = str.maketrans("/\\^v", "\\/v^")


@dataclass(frozen=True)
class Sprite:
    """An immutable glyph tile whose palette can style individual symbols."""

    rows: tuple[str, ...]
    palette: Mapping[str, Ink] = field(default_factory=dict)
    transparent: str = " "

    def __post_init__(self) -> None:
        """Validate printable rows and snapshot the palette for replay."""
        rows = tuple(self.rows)
        width = max(map(len, rows), default=0)
        if not width or any(ch and not ch.isprintable() for ch in rows):
            raise ValueError("A sprite needs printable character rows")
        if len(self.transparent) != 1 or not self.transparent.isprintable():
            raise ValueError("Sprite transparency must be one printable glyph")
        if any(len(ch) != 1 or not ch.isprintable() for ch in self.palette):
            raise ValueError("Palette keys must be printable single glyphs")
        object.__setattr__(
            self, "rows", tuple(row.ljust(width, self.transparent) for row in rows)
        )
        object.__setattr__(self, "palette", MappingProxyType(dict(self.palette)))

    @classmethod
    def from_text(
        cls,
        text: str,
        *,
        palette: Mapping[str, Ink] | None = None,
        transparent: str = " ",
    ) -> Sprite:
        """Load a multiline tile while removing only its shared indentation."""
        return cls(
            tuple(dedent(text).strip("\n").splitlines()), palette or {}, transparent
        )

    @property
    def cols(self) -> int:
        """Return the padded width in logical tile cells."""
        return len(self.rows[0])

    def as_texture(self, *, ink: Ink = _DEFAULT_INK) -> Texture:
        """Bake this tile and palette once for transformed object drawing."""
        frame = Frame(self.cols, len(self.rows))
        self.stamp(frame, 0, 0, ink=ink)
        return Texture(frame)

    def stamp(
        self,
        frame: Frame,
        x: int,
        y: int,
        *,
        ink: Ink = _DEFAULT_INK,
        size: GlyphSize = DEFAULT_GLYPH_SIZE,
        flip_x: bool = False,
        flip_y: bool = False,
    ) -> None:
        """Paint a clipped tile with optional reflected glyphs and scaled cells."""
        for row, line in enumerate(reversed(self.rows) if flip_y else self.rows):
            target_y = y + row * size.rows
            if not 0 <= target_y < frame.rows:
                continue
            for col, symbol in enumerate(reversed(line) if flip_x else line):
                if symbol == self.transparent:
                    continue
                target_x = x + col * size.cols
                if not 0 <= target_x < frame.cols:
                    continue
                style = self.palette.get(symbol)
                glyph = symbol if style is None else style.glyph
                if flip_x:
                    glyph = glyph.translate(_MIRROR)
                if flip_y:
                    glyph = glyph.translate(_FLIP_VERTICAL)
                frame.put(target_x, target_y, style or ink, glyph, glyph_size=size)
