"""Shared pygame rasterizer for preview, stills and encoding."""

import os
from collections.abc import Callable
from functools import lru_cache
from pathlib import Path

import numpy as np

from .colors import BLACK, ColorInput, as_color
from .frame import DEFAULT_GLYPH_SIZE, RGB, Frame, GlyphSize
from .looping import Sample

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")

import pygame  # noqa: E402

GLYPH_CACHE_SIZE = 2048
MIN_FONT_RASTER_PX = 12
DEFAULT_GLYPH_MIN_PX = 3
LUMA = (0.2126, 0.7152, 0.0722)


class Rasterizer:
    """Convert logical character frames to pixel surfaces using glyph caches."""

    def __init__(
        self,
        width: int,
        height: int,
        cols: int,
        rows: int,
        *,
        font: str = "monospace",
        color: bool = True,
        glyph_min_px: int = DEFAULT_GLYPH_MIN_PX,
    ) -> None:
        """Fit uniform logical cells into the physical output dimensions."""
        if min(width, height, cols, rows) < 1:
            raise ValueError("Pixel and grid dimensions must be positive")
        pygame.font.init()
        self.size = width, height
        self.grid = cols, rows
        self.color = color
        self.font_name = font
        self.glyph_min_px = glyph_min_px
        # Dense grids are rasterized before downscaling. The preview pixel
        # count should never constrain the scene's logical resolution.
        self.native_size = max(width, cols), max(height, rows)
        self.cell_w = self.native_size[0] // cols
        self.cell_h = self.native_size[1] // rows
        self.content = pygame.Rect(0, 0, cols * self.cell_w, rows * self.cell_h)
        # Keep a uniform integer cell size so glyphs and pointer hits align.
        self.content.center = self.native_size[0] // 2, self.native_size[1] // 2
        self._font = lru_cache(maxsize=32)(self._make_font)
        self._glyph = lru_cache(maxsize=GLYPH_CACHE_SIZE)(self._make_glyph)

    def with_grid(self, cols: int, rows: int) -> Rasterizer:
        """Reuse the pixel settings at a different logical cell resolution."""
        if (cols, rows) == self.grid:
            return self
        return Rasterizer(
            *self.size,
            cols,
            rows,
            font=self.font_name,
            color=self.color,
            glyph_min_px=self.glyph_min_px,
        )

    def with_size(self, width: int, height: int) -> Rasterizer:
        """Reuse the grid and font settings at a different pixel size."""
        if (width, height) == self.size:
            return self
        return Rasterizer(
            width,
            height,
            *self.grid,
            font=self.font_name,
            color=self.color,
            glyph_min_px=self.glyph_min_px,
        )

    def cell_at(self, x: int, y: int) -> tuple[int, int, bool]:
        """Map physical pixels to a logical cell and canvas hit flag."""
        nx = x * self.native_size[0] // self.size[0]
        ny = y * self.native_size[1] // self.size[1]
        col = (nx - self.content.x) // self.cell_w
        row = (ny - self.content.y) // self.cell_h
        return col, row, self.content.collidepoint(nx, ny)

    def _make_font(self, height: int, bold: bool) -> pygame.font.Font:
        """Cache font variants separately from colored glyph surfaces."""
        return pygame.font.SysFont(
            self.font_name, max(height, MIN_FONT_RASTER_PX), bold=bold
        )

    def _make_glyph(
        self,
        glyph: str,
        color: RGB,
        alpha: int,
        style: GlyphSize,
    ) -> pygame.Surface:
        """Rasterize one glyph or its color fallback in the requested box."""
        width, height = self.cell_w * style.cols, self.cell_h * style.rows
        if min(width, height) < self.glyph_min_px:
            # The glyph strokes are smaller than a pixel here. Preserve the
            # painted cell as color so a dense preview remains legible.
            rendered = pygame.Surface((width, height))
            rendered.fill(color)
            rendered.set_alpha(alpha)
            return rendered
        rendered = self._font(height, style.bold).render(glyph, True, color)
        if rendered.get_width() > width or rendered.get_height() > height:
            rendered = pygame.transform.smoothscale(
                rendered,
                (
                    min(width, rendered.get_width()),
                    min(height, rendered.get_height()),
                ),
            )
        rendered.set_alpha(alpha)
        return rendered

    def __call__(self, frame: Frame) -> pygame.Surface:
        """Rasterize foreground glyphs over the painted cell backgrounds."""
        return self.render(frame)

    def render(
        self,
        frame: Frame,
        *,
        transparent: bool = False,
        matte: ColorInput = BLACK,
    ) -> pygame.Surface:
        """Render with straight RGBA transparency or composite onto an opaque matte."""
        if (frame.cols, frame.rows) != self.grid:
            raise ValueError("Rasterizer grid differs from frame")
        surface = pygame.Surface(
            self.native_size, pygame.SRCALPHA if transparent else 0
        )
        fg = frame.fg
        bg = frame.bg
        base = as_color(matte).rgb
        if not transparent:
            alpha = frame.ba[:, None]
            composite = bg * alpha
            if base != BLACK.rgb:
                surface.fill(base)
                composite += np.asarray(base, np.float32) * (1 - alpha)
            bg = np.rint(composite).astype(np.uint8)
        if not self.color:
            bg = np.repeat(np.rint(bg @ LUMA).astype(np.uint8)[:, None], 3, axis=1)
            fg = np.repeat(np.rint(fg @ LUMA).astype(np.uint8)[:, None], 3, axis=1)
            if not transparent:
                gray = round(float(np.asarray(base) @ LUMA))
                surface.fill((gray, gray, gray))
        if transparent:
            rgba = np.column_stack((bg, np.rint(frame.ba * 255).astype(np.uint8)))
            rgba[rgba[:, 3] == 0, :3] = 0
            grid = pygame.image.frombytes(rgba.tobytes(), self.grid, "RGBA")
        else:
            grid = pygame.surfarray.make_surface(
                bg.reshape(frame.rows, frame.cols, 3).transpose(1, 0, 2)
            )
        surface.blit(pygame.transform.scale(grid, self.content.size), self.content)
        batch: list[tuple[pygame.Surface, pygame.Rect]] = []
        for index in np.flatnonzero((frame.glyph != " ") & (frame.fa > 0)):
            row, col = divmod(int(index), frame.cols)
            style = frame.glyph_sizes.get(int(index), DEFAULT_GLYPH_SIZE)
            red, green, blue = map(int, fg[index])
            glyph = self._glyph(
                str(frame.glyph[index]),
                (red, green, blue),
                round(float(frame.fa[index]) * 255),
                style,
            )
            target = glyph.get_rect(
                center=(
                    self.content.x + col * self.cell_w + self.cell_w * style.cols // 2,
                    self.content.y + row * self.cell_h + self.cell_h * style.rows // 2,
                )
            )
            batch.append((glyph, target))
        surface.set_clip(self.content)
        surface.blits(batch, doreturn=False)
        surface.set_clip(None)
        if self.native_size != self.size:
            if transparent:
                return _scale_rgba(surface, self.size)
            return pygame.transform.smoothscale(surface, self.size)
        return surface

    def save_png(
        self,
        frame: Frame,
        path: Path,
        *,
        transparent: bool = False,
        matte: ColorInput = BLACK,
    ) -> None:
        """Write PNG pixels with an optional alpha channel or matte."""
        pygame.image.save(
            self.render(frame, transparent=transparent, matte=matte), path
        )


def _scale_rgba(surface: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    """Filter premultiplied pixels, then restore straight alpha for a PNG."""
    scaled = pygame.transform.smoothscale(surface.premul_alpha(), size)
    alpha = pygame.surfarray.array_alpha(scaled)[..., None]
    rgb = pygame.surfarray.pixels3d(scaled)
    straight = np.divide(
        rgb.astype(np.float32) * 255,
        alpha,
        out=np.zeros_like(rgb, dtype=np.float32),
        where=alpha > 0,
    )
    rgb[:] = np.rint(straight).clip(0, 255).astype(np.uint8)
    del rgb
    return scaled


def raster_sample(
    sample: Sample, raster_for_grid: Callable[[int, int], Rasterizer]
) -> pygame.Surface:
    """Blend in pixel space to preserve glyphs from both sides of a seam."""
    if isinstance(sample, Frame):
        return raster_for_grid(sample.cols, sample.rows)(sample)
    if sample.weight <= 0:
        return raster_sample(sample.outgoing, raster_for_grid)
    if sample.weight >= 1:
        return raster_sample(sample.incoming, raster_for_grid)
    base = raster_sample(sample.outgoing, raster_for_grid)
    overlay = raster_sample(sample.incoming, raster_for_grid)
    overlay.set_alpha(round(255 * sample.weight))
    base.blit(overlay, (0, 0))
    return base
