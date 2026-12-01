# ASCII Animation

A Python 3.14 framework for drawing layered, animated ASCII scenes. Play scenes
interactively in pygame, inspect the character grid, and export MP4 clips.

```sh
uv sync --locked
uv run ascii-animation list
uv run ascii-animation view sine_wave
```

FFmpeg on your `PATH` with the `libx264` encoder is required for MP4. Preview and
frame inspection work without the encoder.

## View, inspect, and export

```sh
uv run ascii-animation view embers --export-width 1280 --export-height 720
uv run ascii-animation inspect sine_wave --at 2.2 --png frame.png --text frame.txt
uv run ascii-animation --fps 60 inspect embers --frame 144
uv run ascii-animation --width 1280 --height 720 --cols 100 --rows 38 \
  --fps 30 export sine_wave --duration 4 --output wave.mp4
```

Put shared settings such as `--fps` before the subcommand. Inspect without output
paths to print plain text. `--at` takes seconds and `--frame` counts from zero at the
configured output FPS. Export renders from scene load at the requested FPS and
uses a 60 Hz simulation clock. The MP4 uses even pixel dimensions and rounds the
frame count up when duration falls between frames. Create the destination
directory first. Use `--overwrite` to replace an existing MP4.

The viewer runs continuously. On the view command, `--duration` sets clip
length for **Export scene**. Use **Space** to play or pause, **Home** to restart,
and **Left/Right** to switch scenes. Press **?** for scene and viewer controls,
or **Esc** to close help or quit. Use **Grid - / Grid +** or **[ / ]** to change
ASCII detail while the scene is running. Startup `--cols` and `--rows` set
exact grid dimensions. `--width` and `--height` set the initial art viewport,
and the window can be resized.

In Embers, left click scatters sparks, holding the left button feeds the
fire, and right click clears the sparks. Use **D** to toggle ground dithering.

- **Record / F5** starts a fresh recording in memory.
- **Pause rec / F6** pauses or resumes capture while playback can continue.
- **Stop rec / F7** stops capture.
- **Save MP4 / F8** encodes the stopped recording.
- **Export scene / F9** renders a fresh clip from scene load.

Both export buttons save timestamped clips to `--export-dir`, which defaults to
the current directory. View accepts separate export pixel dimensions. Recordings
keep the grid for each frame and share the viewer FPS. The captured cell frames
are drawn again at export size, leaving out the toolbar. Paused capture time is
omitted, and missed frames repeat the last visible frame. The toolbar shows
captured duration and approximate cell buffer size. The first implementation
encodes synchronously and retains the recording until replaced or the viewer
closes.

## Configuration

Explicit CLI values win over environment variables, which win over built-in
defaults. A Python scene can override its glyph ramp.

| Scope | Environment variables |
| --- | --- |
| Shared settings | `ASCII_SCENES`, `ASCII_WIDTH`, `ASCII_HEIGHT`, `ASCII_COLS`, `ASCII_ROWS`, `ASCII_FPS`, `ASCII_SEED`, `ASCII_RAMP`, `ASCII_FONT`, `ASCII_COLOR`, `ASCII_DITHER`, `ASCII_LOG_FORMAT` |
| Scene selection | `ASCII_SCENE` |
| Inspect | `ASCII_AT`, `ASCII_FRAME`, `ASCII_PNG`, `ASCII_TEXT` |
| Export | `ASCII_DURATION`, `ASCII_OUTPUT`, `ASCII_FFMPEG`, `ASCII_OVERWRITE` |
| View | `ASCII_DURATION`, `ASCII_EXPORT_DIR`, `ASCII_EXPORT_WIDTH`, `ASCII_EXPORT_HEIGHT`, `ASCII_FFMPEG` |

For grayscale, use `--monochrome`. Logs go to stderr as JSON. Set
`ASCII_LOG_FORMAT=text` to make them easier to read interactively.

## Write a scene

See [DOCS.md](DOCS.md) for the full scene API, input messages, and drawing examples.

Add a trusted Python file to `scenes/`, exposing a zero-argument `create_scene()`
that returns a `Scene` subclass. Run it by filename stem. Use `--scenes` or
`ASCII_SCENES` to point the engine at another directory.

- `init(ctx)` creates the model. Seed local randomness from `ctx.seed`.
- `update(model, msg)` returns a `Transition` with the next model. Messages
  include `Loaded`, `Tick`, `Pointer`, `Key`, and resize events. Use `InputEnabled` commands
  to gate input during an intro or for the whole scene.
- `view(model, ctx)` returns layers in back-to-front order. Allocate layer
  frames with `ctx.frame()` and draw with `Ink` and the primitives in
  `ascii_animation.graphics`. Coordinates start at the top left, in cells.
  For density mapped glyphs, call `ctx.shade(brightness)` with a value from
  zero to one and optionally set `Scene.ramp`.
- Write directly into the cell arrays or use `ctx.paint` for a sampled math
  field with optional dithering.
- Apply effects with `Layer(frame, effects=(Glow(),))`. Effects run in order
  before a layer is composited. Use `Particle` and `draw_particles` for
  time-based motion and fading. See `scenes/embers.py` for both examples.

Each layer cell contains a character, foreground and background RGB, and two
alpha channels. `Frame.put` sets the whole cell. A layer's `over` or `add` mode
affects color compositing. A covering background attenuates the underlying ink.
The final grid resolves each cell to one visible glyph, so the upper glyph wins
when two occupy the same cell. Plain text reflects this resolved grid.

Use `inspect` at multiple timestamps when authoring. Compare both the rendered
PNG and the text dump, then adjust and render again. For deterministic user
input in a clip, library callers can provide `ScheduledInput` events to
`ascii_animation.video.timed_frames`.

## Development

```sh
uv run --locked pre-commit install
uv run --locked task format
uv run --locked task check
```

The hook checks Ruff formatting, Ruff lint, and strict mypy. `task check` also
runs the focused pytest suite and spelling checks. See
[PLAN.md](PLAN.md) for design, [STEPS.md](STEPS.md) for implementation checkpoints,
and [AGENTS.md](AGENTS.md) for contribution guidance.
