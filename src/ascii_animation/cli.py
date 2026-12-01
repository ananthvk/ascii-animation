"""Command-line interface for viewing, inspecting and exporting scenes."""

import math
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import Annotated, Literal, cast

import structlog
import typer
from pydantic import ValidationError

from .discovery import discover, load_scene
from .frame import DEFAULT_RAMP
from .image_cli import asciify
from .inspection import (
    DEFAULT_SHEET_COLUMNS,
    DEFAULT_TILE_WIDTH,
    sample_frames,
    save_contact_sheet,
)
from .looping import DEFAULT_FADE_SECONDS, LoopSeam, Sample, loop_frames
from .raster import DEFAULT_GLYPH_MIN_PX
from .runtime import TICKS_PER_SECOND, DisplayMode, Runtime, Scene
from .scripted import load_inputs
from .settings import (
    DEFAULT_AA_SAMPLES,
    DEFAULT_COLS,
    DEFAULT_DURATION,
    DEFAULT_FPS,
    DEFAULT_GRID_STEP,
    DEFAULT_HEIGHT,
    DEFAULT_LOOP_FADE_STEP,
    DEFAULT_PREVIEW_FPS,
    DEFAULT_ROWS,
    DEFAULT_SPEED,
    DEFAULT_SPEED_STEP,
    DEFAULT_WIDTH,
    CliSettings,
    Settings,
)
from .video import DEFAULT_CRF, DEFAULT_PRESET, encode, timed_frames

app = typer.Typer(no_args_is_help=True, add_completion=False)
app.command()(asciify)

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
EasingOption = Annotated[str, typer.Option("--loop-ease", envvar="ASCII_LOOP_EASE")]


def _explicit(ctx: typer.Context, key: str) -> bool:
    """Identify parameters resolved from CLI, environment, or a caller map."""
    source = ctx.get_parameter_source(key)
    return source is not None and source.name != "DEFAULT"


def _scene_options(entries: list[str]) -> dict[str, str]:
    """Parse repeatable KEY=VALUE arguments for script-specific settings."""
    result = {}
    for entry in entries:
        key, sep, value = entry.partition("=")
        if not key or not sep:
            raise typer.BadParameter("Scene options must be KEY=VALUE")
        result[key] = value
    return result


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
    display_mode: Annotated[
        DisplayMode | None,
        typer.Option(
            envvar="ASCII_DISPLAY_MODE", help="Cells, glyphs, or authored outlines."
        ),
    ] = None,
    dither: Annotated[
        bool, typer.Option("--dither/--no-dither", envvar="ASCII_DITHER")
    ] = False,
    speed: Annotated[float, typer.Option(envvar="ASCII_SPEED")] = DEFAULT_SPEED,
    speed_step: Annotated[
        float, typer.Option(envvar="ASCII_SPEED_STEP")
    ] = DEFAULT_SPEED_STEP,
    hud: Annotated[bool, typer.Option("--hud/--no-hud", envvar="ASCII_HUD")] = True,
    fullscreen: Annotated[
        bool, typer.Option("--fullscreen/--windowed", envvar="ASCII_FULLSCREEN")
    ] = False,
    non_interactive: Annotated[
        bool, typer.Option("--non-interactive", envvar="NON_INTERACTIVE")
    ] = False,
    scene_option: Annotated[
        list[str] | None,
        typer.Option(
            envvar="ASCII_SCENE_OPTIONS",
            help="Repeat KEY=VALUE for script-specific settings.",
        ),
    ] = None,
    log_format: Annotated[
        Literal["json", "text"], typer.Option(envvar="ASCII_LOG_FORMAT")
    ] = "json",
) -> None:
    """Collect command-wide options and configure diagnostic logging."""
    values = {
        key: value
        for key, value in locals().items()
        if key in Settings.model_fields and value is not None
    }
    try:
        settings = Settings.model_validate(values)
    except ValidationError as error:
        raise typer.BadParameter(str(error)) from error
    explicit = frozenset(key for key in values if _explicit(ctx, key))
    ctx.obj = CliSettings(settings, explicit, _scene_options(scene_option or []))
    _configure_logging(settings.log_format)


def _configure_logging(log_format: Literal["json", "text"]) -> None:
    """Send logs to stderr so headless text output remains machine readable."""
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


def _resolve(
    config: CliSettings,
    paths: Mapping[str, Path],
    name: str,
    ctx: typer.Context,
    options: Mapping[str, object],
) -> tuple[Scene[object], Settings]:
    """Resolve an authored scene and validate merged settings for one command."""
    if name not in paths:
        raise ValueError(
            f"Unknown scene {name!r}. Available: {', '.join(paths) or '(none)'}"
        )
    subcommand = {
        key: value
        for key, value in options.items()
        if key in Settings.model_fields and value is not None and _explicit(ctx, key)
    }
    scene = load_scene(paths[name])
    scene.configure(config.scene_options)
    values = config.settings.model_dump()
    values.update(subcommand)
    merged = Settings.model_validate(values)
    resolved = merged.for_scene(scene, config.explicit | subcommand.keys())
    _configure_logging(resolved.log_format)
    return scene, resolved


def _runtime(scene: Scene[object], settings: Settings) -> Runtime[object]:
    """Start the engine with settings whose scene precedence is already applied."""
    runtime = Runtime(scene, settings.context(), apply_scene_ramp=False)
    runtime.set_viewport(settings.width, settings.height)
    return runtime


@app.command("list")
def list_scenes(ctx: typer.Context) -> None:
    """List available scene names."""
    for name in discover(cast(CliSettings, ctx.obj).settings.directory):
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
    events: Annotated[Path | None, typer.Option(envvar="ASCII_EVENTS")] = None,
) -> None:
    """Dump a scene at a time or a zero-based output frame number."""
    if at is not None and frame_number is not None:
        raise typer.BadParameter("Choose either --at or --frame")
    config = cast(CliSettings, ctx.obj)
    try:
        script, settings = _resolve(
            config, discover(config.settings.directory), scene, ctx, {}
        )
        seconds = at if at is not None else (frame_number or 0) / settings.fps
        if not math.isfinite(seconds):
            raise ValueError("Time must be finite")
        inputs = load_inputs(events) if events is not None else ()
        _, frame = next(sample_frames(_runtime(script, settings), (seconds,), inputs))
        if png is not None:
            settings.rasterizer().save_png(frame, png)
        if text is not None:
            text.write_text(frame.text() + "\n", encoding="utf-8")
        elif png is None:
            typer.echo(frame.text())
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error


@app.command()
def contact_sheet(
    ctx: typer.Context,
    scene: Annotated[str, typer.Argument(envvar="ASCII_SCENE")],
    output: Annotated[Path, typer.Option("--output", "-o", envvar="ASCII_OUTPUT")],
    at: Annotated[
        list[float] | None,
        typer.Option(envvar="ASCII_AT", min=0, help="Repeat for multiple times."),
    ] = None,
    frame_number: Annotated[
        list[int] | None,
        typer.Option("--frame", envvar="ASCII_FRAME", min=0, help="Repeat for frames."),
    ] = None,
    columns: Annotated[
        int, typer.Option(envvar="ASCII_SHEET_COLUMNS", min=1)
    ] = DEFAULT_SHEET_COLUMNS,
    tile_width: Annotated[
        int, typer.Option(envvar="ASCII_SHEET_TILE_WIDTH", min=1)
    ] = DEFAULT_TILE_WIDTH,
    events: Annotated[Path | None, typer.Option(envvar="ASCII_EVENTS")] = None,
) -> None:
    """Compare scene timestamps side by side in a labeled PNG."""
    if bool(at) == bool(frame_number):
        raise typer.BadParameter("Supply --at or --frame at least once")
    config = cast(CliSettings, ctx.obj)
    try:
        script, settings = _resolve(
            config, discover(config.settings.directory), scene, ctx, {}
        )
        times = at or [index / settings.fps for index in frame_number or []]
        if any(not math.isfinite(seconds) for seconds in times):
            raise ValueError("Time must be finite")
        save_contact_sheet(
            _runtime(script, settings),
            settings.rasterizer(),
            times,
            output,
            columns=columns,
            tile_width=tile_width,
            inputs=load_inputs(events) if events is not None else (),
        )
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error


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
    fps: Annotated[int | None, typer.Option("--fps", min=1)] = None,
    loop: LoopFlag = False,
    loop_fade: FadeOption = DEFAULT_FADE_SECONDS,
    loop_ease: EasingOption = "sine",
    events: Annotated[Path | None, typer.Option(envvar="ASCII_EVENTS")] = None,
) -> None:
    """Render a scene to MP4 at a fixed frame rate."""
    config = cast(CliSettings, ctx.obj)
    options = locals()
    try:
        script, settings = _resolve(
            config, discover(config.settings.directory), scene, ctx, options
        )
        runtime = _runtime(script, settings)
        frames: Iterable[Sample] = timed_frames(
            runtime,
            settings.duration,
            settings.fps,
            load_inputs(events) if events is not None else (),
            speed=settings.speed,
        )
        if settings.loop:
            seam = LoopSeam.named(
                settings.loop_fade, settings.loop_ease, script.easing_functions()
            )
            frames = loop_frames(
                frames, math.ceil(settings.duration * settings.fps), settings.fps, seam
            )
        encode(
            frames,
            settings.rasterizer(),
            output,
            settings.fps,
            ffmpeg=settings.ffmpeg,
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
    non_interactive: Annotated[bool, typer.Option("--non-interactive")] = False,
    loop: LoopFlag = False,
    loop_export: Annotated[
        bool | None,
        typer.Option("--loop-export/--no-loop-export", envvar="ASCII_LOOP_EXPORT"),
    ] = None,
    loop_fade: FadeOption = DEFAULT_FADE_SECONDS,
    loop_fade_step: Annotated[
        float,
        typer.Option(envvar="ASCII_LOOP_FADE_STEP"),
    ] = DEFAULT_LOOP_FADE_STEP,
    loop_ease: EasingOption = "sine",
) -> None:
    """Play continuously or loop at the clip duration."""
    config = cast(CliSettings, ctx.obj)
    if config.settings.non_interactive or non_interactive:
        raise typer.BadParameter(
            "Viewer disabled in noninteractive mode. "
            "Use inspect, contact-sheet, or export."
        )
    scenes = discover(config.settings.directory)
    name = scene if scene is not None else next(iter(scenes), "")
    options = locals()

    def resolve(name: str) -> tuple[Scene[object], Settings]:
        """Apply this invocation's overrides when a new scene is selected."""
        return _resolve(config, scenes, name, ctx, options)

    try:
        script, settings = resolve(name)
        if settings.non_interactive:
            raise ValueError("Viewer disabled in noninteractive mode")
        from .viewer import Playback, Viewer

        Viewer(
            settings,
            scenes,
            name,
            Playback(
                settings.duration,
                settings.export_dir,
                settings.export_width or settings.width,
                settings.export_height or settings.height,
                settings.ffmpeg,
                settings.loop,
                LoopSeam.named(
                    settings.loop_fade, settings.loop_ease, script.easing_functions()
                ),
                settings.loop_export,
            ),
            resolve_scene=resolve,
        ).run()
    except (OSError, ValueError) as error:
        raise typer.BadParameter(str(error)) from error


if __name__ == "__main__":
    app()
