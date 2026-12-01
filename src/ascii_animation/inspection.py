"""Sample a scene headlessly and lay out timestamped diagnostic thumbnails."""

from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path

import pygame
from PIL import Image, ImageDraw

from .frame import Frame
from .raster import Rasterizer
from .runtime import Runtime
from .video import ScheduledInput

DEFAULT_SHEET_COLUMNS = 3
DEFAULT_TILE_WIDTH = 384
LABEL_HEIGHT = 24
LABEL_INSET = (8, 5)
SHEET_BACKGROUND = "#161b25"
LABEL_COLOR = "#e3e8f2"


def sample_frames[M](
    runtime: Runtime[M],
    times: Iterable[float],
    inputs: Iterable[ScheduledInput] = (),
) -> Iterator[tuple[float, Frame]]:
    """Render requested scene times in one forward pass from a fresh runtime."""
    pending = iter(sorted(inputs, key=lambda item: item.seconds))
    event = next(pending, None)
    for seconds in sorted(set(times)):
        while event is not None and event.seconds <= seconds:
            runtime.advance(event.seconds)
            runtime.send(event.message)
            event = next(pending, None)
        runtime.advance(seconds)
        yield seconds, runtime.frame()


def save_contact_sheet[M](
    runtime: Runtime[M],
    raster: Rasterizer,
    times: Sequence[float],
    output: Path,
    *,
    columns: int = DEFAULT_SHEET_COLUMNS,
    tile_width: int = DEFAULT_TILE_WIDTH,
    inputs: Iterable[ScheduledInput] = (),
) -> None:
    """Save rendered frames in request order, with a seconds label per tile."""
    if not times or min(columns, tile_width) < 1:
        raise ValueError("A contact sheet needs times, columns, and a positive width")
    if output.suffix.lower() != ".png":
        raise ValueError("Contact sheet output must have a .png extension")
    cols = min(columns, len(times))
    rows = (len(times) + cols - 1) // cols
    width, height = raster.size
    tile_height = max(1, round(tile_width * height / width))
    tile_stride = tile_height + LABEL_HEIGHT
    sheet = Image.new("RGB", (cols * tile_width, rows * tile_stride), SHEET_BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    positions: dict[float, list[int]] = {}
    for index, time in enumerate(times):
        positions.setdefault(time, []).append(index)

    # Replay in chronological order, then paste into the caller's display order.
    for time, frame in sample_frames(runtime, positions, inputs):
        surface = raster.render(frame)
        image = Image.frombytes(
            "RGB", raster.size, pygame.image.tobytes(surface, "RGB")
        )
        tile = image.resize((tile_width, tile_height), Image.Resampling.LANCZOS)
        for index in positions[time]:
            row, col = divmod(index, cols)
            x, y = col * tile_width, row * tile_stride
            sheet.paste(tile, (x, y))
            draw.text(
                (x + LABEL_INSET[0], y + tile_height + LABEL_INSET[1]),
                f"{time:.6g} s",
                fill=LABEL_COLOR,
            )
    sheet.save(output, format="PNG")
