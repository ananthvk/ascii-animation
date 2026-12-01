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
uses a 60 Hz simulation clock by default. The MP4 uses even pixel dimensions and rounds the
frame count up when duration falls between frames. Create the destination
directory first. Use `--overwrite` to replace an existing MP4.

The viewer runs continuously by default. **Repeat / L** switches the preview to
looping playback. **Clip loop** independently applies the seam to exported
clips and recordings. **Ease** cycles through sine, linear, smoothstep, and
cut. **AA** toggles subcell smoothing for scenes that use it. Use **Space**
to play or pause, **Home** to restart, and **Left/Right** to switch scenes.
Press **?** for controls or **Esc** to close help or quit.

Use **Grid - / Grid +** or **[ / ]** to change the number of ASCII cells.
For exact grid dimensions, use `--cols` and `--rows`. Use `--width` and
`--height` for the initial art viewport and resize the window during playback.
The cell grid can exceed both preview and export pixel dimensions. Tiny
glyphs then appear as colored cells unless you change `--glyph-min-px`.

In Embers, left click scatters sparks, holding the left button feeds the
fire, and right click clears the sparks. Use **D** to toggle ground dithering.

- **Record / F5** starts a fresh recording in memory.
- **Pause rec / F6** pauses or resumes capture while playback can continue.
- **Stop rec / F7** stops capture.
- **Save MP4 / F8** encodes the stopped recording.
- **Export scene / F9** renders a fresh clip from scene load.

Both export buttons save timestamped clips to `--export-dir`, which defaults to
the current directory. View accepts separate export pixel dimensions. Recording
keeps the scene state at input and playback changes and renders it again at
exact `--fps` timestamps. A slow preview does not add duplicate presentation
frames to the export. Capture pause cuts elapsed capture time. Playback pause
holds the scene in place and is visible in the clip. Encoding currently
pauses the viewer until FFmpeg finishes.

```sh
uv run ascii-animation --preview-fps 60 --fps 60 --tick-rate 120 --aa-samples 4 \
  view sine_wave --no-loop --loop-export --loop-fade 0.5
uv run ascii-animation --fps 60 export sine_wave --duration 4 --loop \
  --loop-fade 0.5 --loop-ease sine --output sine-loop.mp4
```

A loop overlaps the clip end with its opening. The four-second example
produces a 3.5-second video. Play it on repeat in your video player or use it
as a looping background. Use `--loop-ease cut` or `--loop-fade 0` to keep the
full duration, for example when a scene is already periodic.

## Configuration

Explicit CLI values win over environment variables, which win over built-in
defaults. A Python scene can override its glyph ramp.

| Scope | Environment variables |
| --- | --- |
| Shared settings | `ASCII_SCENES`, `ASCII_WIDTH`, `ASCII_HEIGHT`, `ASCII_COLS`, `ASCII_ROWS`, `ASCII_FPS`, `ASCII_PREVIEW_FPS`, `ASCII_TICK_RATE`, `ASCII_AA_SAMPLES`, `ASCII_GRID_STEP`, `ASCII_GLYPH_MIN_PX`, `ASCII_CRF`, `ASCII_PRESET`, `ASCII_SEED`, `ASCII_RAMP`, `ASCII_FONT`, `ASCII_COLOR`, `ASCII_DITHER`, `ASCII_LOG_FORMAT` |
| Scene selection | `ASCII_SCENE` |
| Inspect | `ASCII_AT`, `ASCII_FRAME`, `ASCII_PNG`, `ASCII_TEXT` |
| Export | `ASCII_DURATION`, `ASCII_OUTPUT`, `ASCII_FFMPEG`, `ASCII_OVERWRITE`, `ASCII_LOOP`, `ASCII_LOOP_FADE`, `ASCII_LOOP_EASE` |
| View | `ASCII_DURATION`, `ASCII_EXPORT_DIR`, `ASCII_EXPORT_WIDTH`, `ASCII_EXPORT_HEIGHT`, `ASCII_FFMPEG`, `ASCII_LOOP`, `ASCII_LOOP_EXPORT`, `ASCII_LOOP_FADE`, `ASCII_LOOP_EASE` |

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
