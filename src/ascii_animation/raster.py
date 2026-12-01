"""Shared pygame rasterizer for preview, stills and encoding."""

import os
from functools import lru_cache
from pathlib import Path

import numpy as np

from .frame import RGB, Frame

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

GLYPH_CACHE_SIZE = 2048
LUMA = (0.2126, 0.7152, 0.0722)


class Rasterizer:
    def __init__(
        self,
        width: int,
        height: int,
        cols: int,
        rows: int,
        *,
        font: str = "monospace",
        color: bool = True,
    ) -> None:
        if width < cols or height < rows or min(cols, rows) < 1:
            raise ValueError("Each grid cell needs at least one pixel")
        pygame.font.init()
        self.size = width, height
        self.grid = cols, rows
        self.color = color
        self.font_name = font
        self.cell_w, self.cell_h = width // cols, height // rows
        self.content = pygame.Rect(0, 0, cols * self.cell_w, rows * self.cell_h)
        # Keep a uniform integer cell size so glyphs and pointer hits align.
        self.content.center = width // 2, height // 2
        self.font = pygame.font.SysFont(font, self.cell_h)
        self._glyph = lru_cache(maxsize=GLYPH_CACHE_SIZE)(self._make_glyph)

    def with_grid(self, cols: int, rows: int) -> Rasterizer:
        if (cols, rows) == self.grid:
            return self
        return Rasterizer(*self.size, cols, rows, font=self.font_name, color=self.color)

    def with_size(self, width: int, height: int) -> Rasterizer:
        if (width, height) == self.size:
            return self
        return Rasterizer(
            width, height, *self.grid, font=self.font_name, color=self.color
        )

    def _make_glyph(self, glyph: str, color: RGB, alpha: int) -> pygame.Surface:
        rendered = self.font.render(glyph, True, color)
        if rendered.get_width() > self.cell_w or rendered.get_height() > self.cell_h:
            rendered = pygame.transform.smoothscale(
                rendered,
                (
                    min(self.cell_w, rendered.get_width()),
                    min(self.cell_h, rendered.get_height()),
                ),
            )
        rendered.set_alpha(alpha)
        return rendered

    def __call__(self, frame: Frame) -> pygame.Surface:
        if (frame.cols, frame.rows) != self.grid:
            raise ValueError("Rasterizer grid differs from frame")
        surface = pygame.Surface(self.size)
        bg = np.rint(frame.bg * frame.ba[:, None]).astype(np.uint8)
        fg = frame.fg
        if not self.color:
            bg = np.repeat(np.rint(bg @ LUMA).astype(np.uint8)[:, None], 3, axis=1)
            fg = np.repeat(np.rint(fg @ LUMA).astype(np.uint8)[:, None], 3, axis=1)
        grid = pygame.surfarray.make_surface(
            bg.reshape(frame.rows, frame.cols, 3).transpose(1, 0, 2)
        )
        surface.blit(pygame.transform.scale(grid, self.content.size), self.content)
        batch: list[tuple[pygame.Surface, pygame.Rect]] = []
        for index in np.flatnonzero((frame.glyph != " ") & (frame.fa > 0)):
            row, col = divmod(int(index), frame.cols)
            red, green, blue = map(int, fg[index])
            glyph = self._glyph(
                str(frame.glyph[index]),
                (red, green, blue),
                round(float(frame.fa[index]) * 255),
            )
            target = glyph.get_rect(
                center=(
                    self.content.x + col * self.cell_w + self.cell_w // 2,
                    self.content.y + row * self.cell_h + self.cell_h // 2,
                )
            )
            batch.append((glyph, target))
        surface.blits(batch, doreturn=False)
        return surface

    def save_png(self, frame: Frame, path: Path) -> None:
        pygame.image.save(self(frame), path)
