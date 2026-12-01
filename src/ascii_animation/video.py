"""Generate timed frames and stream RGB pixels into FFmpeg."""

import math
import os
import shutil
import subprocess
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

import pygame
import structlog

from .frame import Frame
from .looping import Sample
from .raster import Rasterizer, raster_sample
from .runtime import Key, Pointer, Runtime

CODEC = "libx264"
PIXEL_FORMAT = "yuv420p"
DEFAULT_CRF = 18
DEFAULT_PRESET = "medium"


@dataclass(frozen=True)
class ScheduledInput:
    """Pair a clip timestamp with a typed input event."""

    seconds: float
    message: Pointer | Key


def timed_frames[M](
    runtime: Runtime[M],
    duration: float,
    fps: int,
    inputs: Iterable[ScheduledInput] = (),
    *,
    speed: float = 1,
) -> Iterator[Frame]:
    """Replay from scene load and sample time on an evenly spaced output grid."""
    if not math.isfinite(duration) or duration <= 0 or fps <= 0:
        raise ValueError("Duration and FPS must be finite and positive")
    if not math.isfinite(speed) or speed <= 0:
        raise ValueError("Playback speed must be finite and positive")
    events = sorted(inputs, key=lambda item: item.seconds)
    if any(not math.isfinite(event.seconds) or event.seconds < 0 for event in events):
        raise ValueError("Input timestamps must be finite and nonnegative")
    count = math.ceil(duration * fps)
    runtime.reset()
    pending = iter(events)
    event = next(pending, None)
    for index in range(count):
        seconds = index / fps
        while event is not None and event.seconds <= seconds:
            runtime.advance(event.seconds * speed)
            runtime.send(event.message)
            event = next(pending, None)
        runtime.advance(seconds * speed)
        yield runtime.frame()


def encode(
    frames: Iterable[Sample],
    raster: Rasterizer,
    output: Path,
    fps: int,
    *,
    ffmpeg: str = "ffmpeg",
    overwrite: bool = False,
    crf: int = DEFAULT_CRF,
    preset: str = DEFAULT_PRESET,
) -> int:
    """Send a constant-rate pixel stream to FFmpeg and publish the completed MP4."""
    if not 0 <= crf <= 51:
        raise ValueError("x264 quality must be a CRF value from 0 to 51")
    if output.suffix.lower() != ".mp4":
        raise ValueError("Output must have an .mp4 extension")
    if not overwrite and output.exists():
        raise FileExistsError(f"Output already exists: {output}")
    executable = shutil.which(ffmpeg)
    if executable is None:
        raise ValueError(f"FFmpeg executable not found: {ffmpeg}")
    width, height = raster.size
    if width % 2 or height % 2 or fps <= 0:
        raise ValueError("MP4 requires even pixel dimensions and a positive FPS")
    # FFmpeg needs one pixel size even when a live recording changes cell density.
    raster_for_grid = lru_cache(maxsize=4)(raster.with_grid)
    log = structlog.get_logger()
    log.info("export_started", output=str(output), width=width, height=height, fps=fps)
    with TemporaryDirectory(prefix=".ascii-export-", dir=output.parent) as work:
        temp = Path(work) / "video.mp4"
        log_path = Path(work) / "encoder.log"
        cmd = [
            executable,
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{width}x{height}",
            "-framerate",
            str(fps),
            "-i",
            "pipe:0",
            "-an",
            "-c:v",
            CODEC,
            "-crf",
            str(crf),
            "-preset",
            preset,
            "-pix_fmt",
            PIXEL_FORMAT,
            "-movflags",
            "+faststart",
            str(temp),
        ]
        # Write stderr to disk so a noisy encoder cannot block the input pipe.
        with (
            log_path.open("wb") as errors,
            subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stderr=errors,
                stdout=subprocess.DEVNULL,
            ) as process,
        ):
            assert process.stdin is not None
            count = 0
            try:
                for frame in frames:
                    surface = raster_sample(frame, raster_for_grid)
                    process.stdin.write(pygame.image.tobytes(surface, "RGB"))
                    count += 1
                process.stdin.close()
            except BrokenPipeError:
                process.wait()
                detail = log_path.read_text(errors="replace").strip()
                raise ValueError(
                    f"FFmpeg stopped early: {detail or process.returncode}"
                ) from None
            except BaseException:
                process.kill()
                raise
            if process.wait():
                raise ValueError(
                    f"FFmpeg failed: {log_path.read_text(errors='replace').strip()}"
                )
        if count == 0:
            raise ValueError("No frames to export")
        if overwrite:
            temp.replace(output)
        else:
            os.link(temp, output)
    log.info("export_completed", output=str(output), frames=count)
    return count
