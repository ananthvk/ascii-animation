"""Command-line interface for viewing, inspecting and exporting scenes."""

import math
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Literal, cast

import structlog
import typer
from pydantic import ValidationError

from .discovery import discover, load_scene
from .frame import DEFAULT_RAMP
from .looping import DEFAULT_FADE_SECONDS, Easing, LoopSeam, Sample, loop_frames
from .raster import DEFAULT_GLYPH_MIN_PX
from .runtime import TICKS_PER_SECOND, Runtime
from .settings import (
    DEFAULT_AA_SAMPLES,
    DEFAULT_COLS,
    DEFAULT_DURATION,
    DEFAULT_FPS,
    DEFAULT_GRID_STEP,
    DEFAULT_HEIGHT,
    DEFAULT_PREVIEW_FPS,
    DEFAULT_ROWS,
    DEFAULT_WIDTH,
    Settings,
    default_scene_directory,
)
from .video import DEFAULT_CRF, DEFAULT_PRESET, encode, timed_frames

app = typer.Typer(no_args_is_help=True, add_completion=False)

LoopFlag = Annotated[bool, typer.Option("--loop/--no-loop", envvar="ASCII_LOOP")]
FadeOption = Annotated[
    float,
    typer.Option(
        "--loop-fade",
        envvar="ASCII_LOOP_FADE",
        min=0,
        help="Seconds of head/tail overlap.",
    ),
]
EasingOption = Annotated[Easing, typer.Option("--loop-ease", envvar="ASCII_LOOP_EASE")]


@app.callback()
def configure(
    ctx: typer.Context,
    directory: Annotated[
        Path | None, typer.Option("--scenes", envvar="ASCII_SCENES")
    ] = None,
    width: Annotated[int, typer.Option(envvar="ASCII_WIDTH")] = DEFAULT_WIDTH,
    height: Annotated[int, typer.Option(envvar="ASCII_HEIGHT")] = DEFAULT_HEIGHT,
    cols: Annotated[int, typer.Option(envvar="ASCII_COLS")] = DEFAULT_COLS,
    rows: Annotated[int, typer.Option(envvar="ASCII_ROWS")] = DEFAULT_ROWS,
    fps: Annotated[int, typer.Option(envvar="ASCII_FPS")] = DEFAULT_FPS,
    preview_fps: Annotated[
        int, typer.Option(envvar="ASCII_PREVIEW_FPS")
    ] = DEFAULT_PREVIEW_FPS,
    tick_rate: Annotated[
        int, typer.Option(envvar="ASCII_TICK_RATE")
    ] = TICKS_PER_SECOND,
    aa_samples: Annotated[
        int,
        typer.Option(
            envvar="ASCII_AA_SAMPLES",
            help="Subcell samples. Set to zero for classic strokes.",
        ),
    ] = DEFAULT_AA_SAMPLES,
    glyph_min_px: Annotated[
        int,
        typer.Option(
            envvar="ASCII_GLYPH_MIN_PX",
            help="Below this cell size, preview uses solid color.",
        ),
    ] = DEFAULT_GLYPH_MIN_PX,
    crf: Annotated[int, typer.Option(envvar="ASCII_CRF")] = DEFAULT_CRF,
    preset: Annotated[str, typer.Option(envvar="ASCII_PRESET")] = DEFAULT_PRESET,
    grid_step: Annotated[
        float, typer.Option(envvar="ASCII_GRID_STEP")
    ] = DEFAULT_GRID_STEP,
    seed: Annotated[int, typer.Option(envvar="ASCII_SEED")] = 0,
    ramp: Annotated[str, typer.Option(envvar="ASCII_RAMP")] = DEFAULT_RAMP,
    font: Annotated[str, typer.Option(envvar="ASCII_FONT")] = "monospace",
    color: Annotated[
        bool, typer.Option("--color/--monochrome", envvar="ASCII_COLOR")
    ] = True,
    dither: Annotated[
        bool, typer.Option("--dither/--no-dither", envvar="ASCII_DITHER")
    ] = False,
    log_format: Annotated[
        Literal["json", "text"], typer.Option(envvar="ASCII_LOG_FORMAT")
    ] = "json",
) -> None:
    try:
        ctx.obj = Settings(
            directory=default_scene_directory() if directory is None else directory,
            width=width,
            height=height,
            cols=cols,
            rows=rows,
            fps=fps,
            preview_fps=preview_fps,
            tick_rate=tick_rate,
            aa_samples=aa_samples,
            grid_step=grid_step,
            glyph_min_px=glyph_min_px,
            crf=crf,
            preset=preset,
            seed=seed,
            ramp=ramp,
            font=font,
            color=color,
            dither=dither,
            log_format=log_format,
        )
    except ValidationError as error:
        raise typer.BadParameter(str(error)) from error
    renderer = (
        structlog.processors.JSONRenderer()
        if log_format == "json"
        else structlog.dev.ConsoleRenderer(colors=False)
    )
    structlog.configure(
        processors=[structlog.processors.add_log_level, renderer],
        logger_factory=structlog.PrintLoggerFactory(
            file=typer.get_text_stream("stderr")
        ),
    )


def _scene(settings: Settings, name: str) -> Runtime[object]:
    matches = discover(settings.directory)
    try:
        if name not in matches:
            raise ValueError(
                f"Unknown scene {name!r}. Available: {', '.join(matches) or '(none)'}"
            )
        runtime = Runtime(load_scene(matches[name]), settings.context())
        runtime.set_viewport(settings.width, settings.height)
        return runtime
    except ValueError as error:
        raise typer.BadParameter(str(error)) from error


@app.command("list")
def list_scenes(ctx: typer.Context) -> None:
    """List available scene names."""
    for name in discover(cast(Settings, ctx.obj).directory):
        typer.echo(name)


@app.command()
def inspect(
    ctx: typer.Context,
    scene: Annotated[str, typer.Argument(envvar="ASCII_SCENE")],
    at: Annotated[float | None, typer.Option(envvar="ASCII_AT", min=0)] = None,
    frame_number: Annotated[
        int | None, typer.Option("--frame", envvar="ASCII_FRAME", min=0)
    ] = None,
    png: Annotated[Path | None, typer.Option(envvar="ASCII_PNG")] = None,
    text: Annotated[Path | None, typer.Option(envvar="ASCII_TEXT")] = None,
) -> None:
    """Dump a scene at a time or a zero-based output frame number."""
    if at is not None and frame_number is not None:
        raise typer.BadParameter("Choose either --at or --frame")
    settings = cast(Settings, ctx.obj)
    seconds = at if at is not None else (frame_number or 0) / settings.fps
    if not math.isfinite(seconds):
        raise typer.BadParameter("Time must be finite")
    runtime = _scene(settings, scene)
    runtime.advance(seconds)
    frame = runtime.frame()
    if png is not None:
        settings.rasterizer().save_png(frame, png)
    if text is not None:
        text.write_text(frame.text() + "\n", encoding="utf-8")
    elif png is None:
        typer.echo(frame.text())


@app.command()
def export(
    ctx: typer.Context,
    scene: Annotated[str, typer.Argument(envvar="ASCII_SCENE")],
    output: Annotated[Path, typer.Option("--output", "-o", envvar="ASCII_OUTPUT")],
    duration: Annotated[
        float, typer.Option(envvar="ASCII_DURATION", min=0, clamp=False)
    ] = DEFAULT_DURATION,
    ffmpeg: Annotated[str, typer.Option(envvar="ASCII_FFMPEG")] = "ffmpeg",
    overwrite: Annotated[bool, typer.Option(envvar="ASCII_OVERWRITE")] = False,
    loop: LoopFlag = False,
    loop_fade: FadeOption = DEFAULT_FADE_SECONDS,
    loop_ease: EasingOption = "sine",
) -> None:
    """Render a scene to MP4 at a fixed frame rate."""
    settings = cast(Settings, ctx.obj)
    runtime = _scene(settings, scene)
    try:
        frames: Iterable[Sample] = timed_frames(runtime, duration, settings.fps)
        if loop:
            if not math.isfinite(duration) or duration <= 0:
                raise ValueError("Duration must be finite and positive")
            frames = loop_frames(
                frames,
                math.ceil(duration * settings.fps),
                settings.fps,
                LoopSeam(loop_fade, loop_ease),
            )
        encode(
            frames,
            settings.rasterizer(),
            output,
            settings.fps,
            ffmpeg=ffmpeg,
            overwrite=overwrite,
            crf=settings.crf,
            preset=settings.preset,
        )
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error


@app.command()
def view(
    ctx: typer.Context,
    scene: Annotated[str | None, typer.Argument(envvar="ASCII_SCENE")] = None,
    duration: Annotated[
        float, typer.Option(envvar="ASCII_DURATION", min=0)
    ] = DEFAULT_DURATION,
    export_dir: Annotated[Path, typer.Option(envvar="ASCII_EXPORT_DIR")] = Path("."),
    export_width: Annotated[
        int | None, typer.Option(envvar="ASCII_EXPORT_WIDTH")
    ] = None,
    export_height: Annotated[
        int | None, typer.Option(envvar="ASCII_EXPORT_HEIGHT")
    ] = None,
    ffmpeg: Annotated[str, typer.Option(envvar="ASCII_FFMPEG")] = "ffmpeg",
    loop: LoopFlag = False,
    loop_export: Annotated[
        bool | None,
        typer.Option("--loop-export/--no-loop-export", envvar="ASCII_LOOP_EXPORT"),
    ] = None,
    loop_fade: FadeOption = DEFAULT_FADE_SECONDS,
    loop_ease: EasingOption = "sine",
) -> None:
    """Play continuously or loop at the clip duration."""
    from .viewer import Playback, Viewer

    settings = cast(Settings, ctx.obj)
    scenes = discover(settings.directory)
    if scene is None:
        scene = next(iter(scenes), None)
    if scene not in scenes:
        raise typer.BadParameter(
            f"Unknown scene {scene!r}. Available: {', '.join(scenes) or '(none)'}"
        )
    if not math.isfinite(duration) or duration <= 0:
        raise typer.BadParameter("Duration must be finite and positive")
    width = settings.width if export_width is None else export_width
    height = settings.height if export_height is None else export_height
    try:
        Viewer(
            settings,
            scenes,
            scene,
            Playback(
                duration,
                export_dir,
                width,
                height,
                ffmpeg,
                loop,
                LoopSeam(loop_fade, loop_ease),
                loop_export,
            ),
        ).run()
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error


if __name__ == "__main__":
    app()
