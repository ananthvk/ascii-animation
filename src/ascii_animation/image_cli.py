"""Headless command for the shared image-to-texture converter."""

from pathlib import Path
from typing import Annotated, Literal, cast

import typer

from .colors import BLACK, WHITE, Color, named
from .images import (
    DEFAULT_BACKGROUND_BRIGHTNESS,
    DEFAULT_CELL_ASPECT,
    DEFAULT_CELL_HEIGHT,
    ColorMode,
    Dithering,
    Fit,
    ImageOptions,
    Mapping,
    Sampling,
    load_texture,
)
from .settings import CliSettings
from .textures import Texture

type OutputKind = Literal["text", "ansi", "png"]
_EXTENSIONS: dict[str, OutputKind] = {
    ".txt": "text",
    ".ansi": "ansi",
    ".png": "png",
}


def _color(value: str) -> Color:
    """Resolve an explicit hex value or named palette entry from the CLI."""
    if value.startswith("#"):
        return Color.from_hex(value)
    return named(value)


def _outputs(
    source: Path,
    output: Path | None,
    text: Path | None,
    ansi: Path | None,
    png: Path | None,
) -> dict[OutputKind, Path]:
    """Validate output paths before decoding or overwriting any image."""
    entries: tuple[tuple[OutputKind, Path | None], ...] = (
        ("text", text),
        ("ansi", ansi),
        ("png", png),
    )
    destinations = {kind: path for kind, path in entries if path is not None}
    if output is not None:
        kind = _EXTENSIONS.get(output.suffix.lower())
        if kind is None:
            raise ValueError("--output requires a .txt, .ansi, or .png extension")
        if kind in destinations:
            raise ValueError(f"Set only one output path for {kind}")
        destinations[kind] = output
    paths = [path.resolve() for path in destinations.values()]
    if len(paths) != len(set(paths)) or source.resolve() in paths:
        raise ValueError("Use distinct input and output paths")
    return destinations


def _pixel_size(
    texture: Texture,
    config: CliSettings,
    cell_height: int,
    cell_aspect: float,
    width: int | None,
    height: int | None,
) -> tuple[int, int]:
    """Pick natural cell-sized pixels unless the caller sets canvas dimensions."""
    settings = config.settings
    width = width or (settings.width if "width" in config.explicit else None)
    height = height or (settings.height if "height" in config.explicit else None)
    if width is None and height is None:
        return texture.cols * max(
            1, round(cell_height * cell_aspect)
        ), texture.rows * cell_height
    aspect = texture.cols * cell_aspect / texture.rows
    if width is None:
        assert height is not None
        return max(1, round(height * aspect)), height
    return width, height or max(1, round(width / aspect))


def asciify(
    ctx: typer.Context,
    image: Annotated[Path, typer.Argument(envvar="ASCII_IMAGE")],
    output: Annotated[
        Path | None, typer.Option("--output", "-o", envvar="ASCII_IMAGE_OUTPUT")
    ] = None,
    text: Annotated[Path | None, typer.Option(envvar="ASCII_IMAGE_TEXT")] = None,
    ansi: Annotated[Path | None, typer.Option(envvar="ASCII_IMAGE_ANSI")] = None,
    png: Annotated[Path | None, typer.Option(envvar="ASCII_IMAGE_PNG")] = None,
    stdout: Annotated[
        Literal["text", "ansi"], typer.Option(envvar="ASCII_IMAGE_STDOUT")
    ] = "text",
    cols: Annotated[int | None, typer.Option(min=1, envvar="ASCII_IMAGE_COLS")] = None,
    rows: Annotated[int | None, typer.Option(min=1, envvar="ASCII_IMAGE_ROWS")] = None,
    cell_aspect: Annotated[
        float, typer.Option(envvar="ASCII_CELL_ASPECT")
    ] = DEFAULT_CELL_ASPECT,
    cell_height: Annotated[
        int, typer.Option(min=1, envvar="ASCII_CELL_HEIGHT")
    ] = DEFAULT_CELL_HEIGHT,
    pixel_width: Annotated[
        int | None, typer.Option(min=1, envvar="ASCII_IMAGE_PIXEL_WIDTH")
    ] = None,
    pixel_height: Annotated[
        int | None, typer.Option(min=1, envvar="ASCII_IMAGE_PIXEL_HEIGHT")
    ] = None,
    fit: Annotated[Fit, typer.Option(envvar="ASCII_IMAGE_FIT")] = "contain",
    resampling: Annotated[
        Sampling, typer.Option(envvar="ASCII_IMAGE_RESAMPLING")
    ] = "lanczos",
    align_x: Annotated[float, typer.Option(envvar="ASCII_IMAGE_ALIGN_X")] = 0.5,
    align_y: Annotated[float, typer.Option(envvar="ASCII_IMAGE_ALIGN_Y")] = 0.5,
    glyphs: Annotated[
        str | None, typer.Option("--glyphs", "--ramp", envvar="ASCII_IMAGE_GLYPHS")
    ] = None,
    mapping: Annotated[
        Mapping, typer.Option(envvar="ASCII_IMAGE_MAPPING")
    ] = "luminance",
    invert: Annotated[bool, typer.Option(envvar="ASCII_IMAGE_INVERT")] = False,
    normalize: Annotated[bool, typer.Option(envvar="ASCII_IMAGE_NORMALIZE")] = False,
    brightness: Annotated[float, typer.Option(envvar="ASCII_IMAGE_BRIGHTNESS")] = 0,
    contrast: Annotated[float, typer.Option(envvar="ASCII_IMAGE_CONTRAST")] = 1,
    gamma: Annotated[float, typer.Option(envvar="ASCII_IMAGE_GAMMA")] = 1,
    dithering: Annotated[
        Dithering | None, typer.Option(envvar="ASCII_IMAGE_DITHERING")
    ] = None,
    color_mode: Annotated[
        ColorMode, typer.Option(envvar="ASCII_IMAGE_COLOR_MODE")
    ] = "foreground",
    foreground: Annotated[
        str | None, typer.Option(envvar="ASCII_IMAGE_FOREGROUND")
    ] = None,
    background: Annotated[
        str | None, typer.Option(envvar="ASCII_IMAGE_BACKGROUND")
    ] = None,
    palette: Annotated[
        str | None,
        typer.Option(
            envvar="ASCII_IMAGE_PALETTE", help="Comma-separated names or hex colors."
        ),
    ] = None,
    foreground_opacity: Annotated[
        float, typer.Option(envvar="ASCII_IMAGE_FOREGROUND_OPACITY")
    ] = 1,
    background_opacity: Annotated[
        float, typer.Option(envvar="ASCII_IMAGE_BACKGROUND_OPACITY")
    ] = 1,
    background_brightness: Annotated[
        float, typer.Option(envvar="ASCII_IMAGE_BACKGROUND_BRIGHTNESS")
    ] = DEFAULT_BACKGROUND_BRIGHTNESS,
    alpha_threshold: Annotated[
        float, typer.Option(envvar="ASCII_IMAGE_ALPHA_THRESHOLD")
    ] = 0,
    transparent: Annotated[
        bool, typer.Option("--transparent/--opaque", envvar="ASCII_IMAGE_TRANSPARENT")
    ] = True,
    matte: Annotated[str | None, typer.Option(envvar="ASCII_IMAGE_MATTE")] = None,
) -> None:
    """Convert a Pillow-readable image to glyph text, ANSI colors, or a PNG."""
    config = cast(CliSettings, ctx.obj)
    settings = config.settings
    try:
        outputs = _outputs(image, output, text, ansi, png)
        options = ImageOptions(
            cols=cols
            if cols is not None
            else settings.cols
            if "cols" in config.explicit
            else None,
            rows=rows
            if rows is not None
            else settings.rows
            if "rows" in config.explicit
            else None,
            cell_aspect=cell_aspect,
            fit=fit,
            resampling=resampling,
            align_x=align_x,
            align_y=align_y,
            glyphs=settings.ramp if glyphs is None else glyphs,
            mapping=mapping,
            invert=invert,
            normalize=normalize,
            brightness=brightness,
            contrast=contrast,
            gamma=gamma,
            dithering=dithering or ("ordered" if settings.dither else "none"),
            color_mode=color_mode,
            foreground=_color(foreground) if foreground is not None else WHITE,
            background=_color(background) if background is not None else None,
            palette=tuple(_color(item.strip()) for item in palette.split(","))
            if palette is not None
            else (),
            foreground_opacity=foreground_opacity,
            background_opacity=background_opacity,
            background_brightness=background_brightness,
            alpha_threshold=alpha_threshold,
        )
        backdrop = _color(matte) if matte is not None else BLACK
        texture = load_texture(image, options)
        if not outputs:
            typer.echo(
                texture.ansi(backdrop) if stdout == "ansi" else texture.text(),
                color=stdout == "ansi",
            )
        for kind, path in outputs.items():
            if kind == "png":
                size = _pixel_size(
                    texture, config, cell_height, cell_aspect, pixel_width, pixel_height
                )
                raster = settings.rasterizer(*size).with_grid(
                    texture.cols, texture.rows
                )
                raster.save_png(
                    texture.frame(), path, transparent=transparent, matte=backdrop
                )
            else:
                content = texture.ansi(backdrop) if kind == "ansi" else texture.text()
                path.write_text(content + "\n", encoding="utf-8")
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error
