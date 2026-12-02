# ASCII Animation

A Python 3.14 framework for drawing layered, animated ASCII scenes. Play scenes
interactively in pygame, inspect the character grid, and export MP4 clips.

## Demo gallery

| Lotus Pond | Moon Valley | Harbor Fireworks |
| :---: | :---: | :---: |
| [![Lotus flowers and rain on a pond](examples/previews/lotus_pond.gif)](examples/lotus_pond.mp4) | [![A moonlit waterfall and valley](examples/previews/moon_valley.gif)](examples/moon_valley.mp4) | [![Fireworks over a harbor and suspension bridge](examples/previews/fireworks.gif)](examples/fireworks.mp4) |
| [Full MP4](examples/lotus_pond.mp4) | [Full MP4](examples/moon_valley.mp4) | [15-second loop MP4](examples/fireworks.mp4) |

| Glasswater Aquarium | Tidal Lanterns | Zen Garden |
| :---: | :---: | :---: |
| [![Koi and tetras swimming among aquarium plants](examples/previews/glasswater.gif)](examples/glasswater.mp4) | [![Lanterns floating on a moonlit sea](examples/previews/tidal_lanterns.gif)](examples/tidal_lanterns.mp4) | [![Raked sand and mossy stones in a quiet garden](examples/previews/zen_garden.gif)](examples/zen_garden.mp4) |
| [Full MP4](examples/glasswater.mp4) | [Full MP4](examples/tidal_lanterns.mp4) | [Full MP4](examples/zen_garden.mp4) |

| Alpine Observatory | Snowglobe |
| :---: | :---: |
| [![An observatory under a mountain night sky](examples/previews/alpine_observatory.gif)](examples/alpine_observatory.mp4) | [![Slow snowfall around a lamplit cabin inside a glass globe](examples/previews/snowglobe.gif)](examples/snowglobe.mp4) |
| [Full MP4](examples/alpine_observatory.mp4) | [Full MP4](examples/snowglobe.mp4) |

## Quick start

```sh
uv sync --locked
uv run ascii-animation list
uv run ascii-animation view interference
```

FFmpeg on your `PATH` with the `libx264` encoder is required for MP4. Preview and
frame inspection work without the encoder.

## View, inspect, and export

```sh
uv run ascii-animation view embers --export-width 1280 --export-height 720
uv run ascii-animation inspect sine_wave --at 2.2 --png frame.png --text frame.txt
uv run ascii-animation --fps 60 inspect embers --frame 144
uv run ascii-animation contact-sheet moon_drift --at 0 --at 2 --at 4 -o poses.png
uv run ascii-animation --width 1280 --height 720 --cols 100 --rows 38 \
  --fps 30 export sine_wave --duration 4 --output wave.mp4
```

Put shared settings such as `--fps` before the subcommand. Inspect without output
paths to print plain text. `--at` takes seconds and `--frame` counts from zero at the
configured output FPS. Contact sheets accept repeatable `--at` or `--frame`
options and save labeled thumbnails. Set `--columns` or `--tile-width` to
adjust the layout. Export renders from scene load at the requested FPS and
uses a 60 Hz simulation clock by default. The MP4 uses even pixel dimensions and rounds the
frame count up when duration falls between frames. Create the destination
directory first. Use `--overwrite` to replace an existing MP4.

The viewer runs continuously by default. **Repeat / L** switches the preview to
looping playback. **Clip loop** independently applies the seam to exported
clips and recordings. **Ease** cycles through sine, linear, smoothstep, and
cut. **AA** toggles subcell smoothing for scenes that use it. Use **Space**
to play or pause, **Home** to restart, and **Left/Right** to switch scenes.
Press **?** for controls or **Esc** to close help or quit. While repeating,
the HUD shows the playhead and total source duration, the effective period
between repeats, and measured preview FPS. Use **Fade - / +** or **, / .**
to change the overlap. `view --loop-fade-step` sets the step (0.1 seconds
by default). **H** hides or restores the engine HUD. **F11** toggles fullscreen. **+ / −** adjust playback speed by
0.25× per press by default. The HUD shows the current speed and cell grid.

Press **F** or click **Mode** to cycle colored cells, colored glyphs on empty
cells, and outline strokes on scenes that provide an outline variant. Use
`--display-mode cells`, `--display-mode glyphs`, or `--display-mode outline`
before `view`, `inspect`, `contact-sheet`, or `export` to pick the starting
mode. While browsing scenes, an outline startup preference uses Glyphs
where a scene has no authored contour view.

Use **Grid - / Grid +** or **[ / ]** to change the number of ASCII cells.
For exact grid dimensions, use `--cols` and `--rows`. Use `--width` and
`--height` for the initial art viewport and resize the window during playback.
The bundled scenes keep their framing as the grid changes. A denser grid
adds samples inside the same design area. The cell grid can exceed both
preview and export pixel dimensions. Tiny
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

## Lotus Pond

Watch a quiet monsoon morning from a fixed view across the pond. Lotus plants
sway and collect rain, and the reflected pavilion and lantern shimmer behind
the drifting petals. The scene repeats naturally every 24 seconds.
Press **F** in the viewer to switch between colored cells and foreground-only
ASCII. Use `--display-mode glyphs` to open, inspect, or export the glyph-only
version directly.

```sh
uv run ascii-animation --no-hud view lotus_pond
uv run ascii-animation --cols 282 --rows 105 --display-mode glyphs \
  view lotus_pond
NON_INTERACTIVE=1 uv run ascii-animation export lotus_pond --duration 24 \
  --fps 30 --loop --loop-ease cut -o lotus-pond.mp4
```

## Moon Valley

A waterfall threads around a rock ledge into a moonlit pool. Under an old
tree, grass and leaves stir while mist drifts between three mountain ridges.
The scene loops naturally every 24 seconds.

Press **F** to switch between colored cell backgrounds and colored glyphs
on an empty background. The glyph-only palette lifts the greens and blues
for visibility on black. Use `--display-mode glyphs` to start in glyph-only
mode, including for headless inspection and export. PNGs and MP4s show the
color palette. Plain-text dumps store the characters alone.

```sh
uv run ascii-animation --no-hud view moon_valley
uv run ascii-animation --display-mode glyphs view moon_valley
NON_INTERACTIVE=1 uv run ascii-animation export moon_valley --duration 24 \
  --fps 30 --loop --loop-ease cut -o moon-valley.mp4
```

## Harbor Fireworks

Watch a 12-second fireworks show over a suspension bridge and a city
waterfront. Left-click the sky to launch a rocket toward the pointer.
Each click picks a burst shape and palette from a seeded stream. **F** and
the **Mode** button cycle glowing cell backgrounds, bright colored glyphs,
and outline-only bursts over a traced skyline. The show loops during
continuous playback, so clicks can carry across the 12-second seam.

The demo is a seamless 15-second clip, and the README GIF repeats it
continuously. At 0.8× speed, the scene's natural cycle takes 15 seconds.
The 0.5-second sine overlap blends matching phases and trims the
15.5-second source to one complete cycle.

```sh
uv run ascii-animation --no-hud view fireworks
uv run ascii-animation --display-mode glyphs view fireworks
NON_INTERACTIVE=1 uv run ascii-animation --width 960 --height 540 --seed 0 \
  --display-mode glyphs --speed 0.8 export fireworks --duration 15.5 --fps 30 \
  --loop --loop-fade 0.5 --loop-ease sine -o harbor-fireworks-loop.mp4
```

## Glasswater Aquarium

Koi cruise through a planted aquarium alongside angelfish, schooling tetras,
and cory catfish. Bubbles rise through broken surface light and the plants
sway in the current. The quiet scene repeats every 24 seconds.

Left-click anywhere in the tank to drop sinking food. Nearby fish investigate
at their own pace while the rest keep swimming. Tetras dart in for bites,
koi take wider turns, and cory catfish pick up crumbs near the gravel. Press
**F** for bright colored glyphs on black, or use the **Mode** button.

```sh
uv run ascii-animation --no-hud view glasswater
uv run ascii-animation --display-mode glyphs view glasswater
NON_INTERACTIVE=1 uv run ascii-animation export glasswater --duration 24 \
  --fps 30 --loop --loop-ease cut -o glasswater.mp4
```

## Quiet loops

Press **F** in any of these four scenes to cycle Cells, Glyphs, and Outline.

| Scene | What to watch for |
| --- | --- |
| `tidal_lanterns` | Amber lanterns bob on moonlit water. |
| `zen_garden` | Autumn leaves drift over sand raked around mossy stones. |
| `alpine_observatory` | An aurora drifts above snowy peaks and a small observatory. |
| `snowglobe` | Snow falls around a tiny cabin with a golden window. |

```sh
uv run ascii-animation --no-hud view snowglobe
NON_INTERACTIVE=1 uv run ascii-animation export snowglobe --duration 8 \
  --fps 24 --loop --loop-ease cut -o snowglobe.mp4
```

## Convert an image

```sh
NON_INTERACTIVE=1 uv run ascii-animation asciify art.png --cols 96 \
  --fit contain --color-mode both --dithering ordered \
  --png art-ascii.png --text art-ascii.txt --ansi art-ascii.ansi
```

`asciify` prints plain text if no destination is supplied. Use `--stdout ansi`
for terminal color or `-o` with a `.txt`, `.ansi`, or `.png` extension to save
a result. PNG preserves alpha by default. A single grid dimension preserves
the image aspect using `--cell-aspect`. With two dimensions, use `contain`,
`cover`, or `stretch` to control fit.

Scenes use the same `load_texture(path, ImageOptions(...))` conversion.
Load it once during configuration or initialization, then call
`Texture.stamp` to place or scale it. See [DOCS.md](DOCS.md) for all
conversion settings and examples.

## Configuration

Explicit CLI values win over environment variables, followed by the scene's
defaults and then the engine defaults. At startup a scene can set defaults for
grid size, font, playback, encoding, and the other engine settings. Use
`--scene-option KEY=VALUE` for options specific to a scene.

```sh
NON_INTERACTIVE=1 uv run ascii-animation --scene-option period=6 --speed 1.25 \
  export sine_wave --fps 60 --duration 3 --loop --loop-ease quintic --output scope.mp4
uv run ascii-animation --no-hud --fullscreen view embers
```

`NON_INTERACTIVE=1` and `--non-interactive` block `view` before pygame opens a
window. `list`, `asciify`, `inspect`, and `export` still work, including with scripted
pointer or keyboard input via `--events`.

| Scope | Environment variables |
| --- | --- |
| Shared settings | `ASCII_SCENES`, `ASCII_WIDTH`, `ASCII_HEIGHT`, `ASCII_COLS`, `ASCII_ROWS`, `ASCII_FPS`, `ASCII_PREVIEW_FPS`, `ASCII_TICK_RATE`, `ASCII_AA_SAMPLES`, `ASCII_GRID_STEP`, `ASCII_GLYPH_MIN_PX`, `ASCII_CRF`, `ASCII_PRESET`, `ASCII_SEED`, `ASCII_RAMP`, `ASCII_FONT`, `ASCII_COLOR`, `ASCII_DISPLAY_MODE`, `ASCII_DITHER`, `ASCII_LOG_FORMAT`, `ASCII_SPEED`, `ASCII_SPEED_STEP`, `ASCII_HUD`, `ASCII_FULLSCREEN`, `NON_INTERACTIVE`, `ASCII_SCENE_OPTIONS` |
| Scene selection | `ASCII_SCENE` |
| Inspect | `ASCII_AT`, `ASCII_FRAME`, `ASCII_PNG`, `ASCII_TEXT`, `ASCII_EVENTS` |
| Export | `ASCII_DURATION`, `ASCII_OUTPUT`, `ASCII_EVENTS`, `ASCII_FFMPEG`, `ASCII_OVERWRITE`, `ASCII_LOOP`, `ASCII_LOOP_FADE`, `ASCII_LOOP_EASE` |
| View | `ASCII_DURATION`, `ASCII_EXPORT_DIR`, `ASCII_EXPORT_WIDTH`, `ASCII_EXPORT_HEIGHT`, `ASCII_FFMPEG`, `ASCII_LOOP`, `ASCII_LOOP_EXPORT`, `ASCII_LOOP_FADE`, `ASCII_LOOP_FADE_STEP`, `ASCII_LOOP_EASE` |

For grayscale, use `--monochrome`. Logs go to stderr as JSON. Set
`ASCII_LOG_FORMAT=text` to make them easier to read interactively.

## Write a scene

See [DOCS.md](DOCS.md) for the scene API, inputs, and examples for each helper.
Use [AGENTS_USER.md](AGENTS_USER.md) to guide an agent that is writing animations
with the library.

Copy `scenes/_template/` to `scenes/<name>/`, then edit its `scene.py`.
That file exposes a zero-argument `create_scene()` factory that returns a
`Scene` subclass. Run it by directory name. Use `--scenes` or `ASCII_SCENES`
to point the engine at another scene root.

```text
scenes/<name>/
  scene.py
  motion.py
  assets/
    poster.png
```

Use `from .motion import ...` for local helpers and
`self.asset_path("poster.png")` during setup. The bundled `moon_drift` scene
demonstrates this pattern. Legacy single-file scenes still load by stem.

- `init(ctx)` creates the model. Use `ctx.random` to derive deterministic random streams for this scene.
- `update(model, msg)` returns a `Transition` with the next model. Messages
  include `Loaded`, `Tick`, `Pointer`, `Key`, and resize events. Use `InputEnabled` commands
  to gate input during an intro or for the whole scene.
- `view(model, ctx)` returns layers in back-to-front order. Allocate layer
  frames with `ctx.frame()` and draw with `Ink` and the primitives in
  `ascii_animation.graphics`. Use `ctx.layout()` to map design positions and
  sizes onto the current cell grid. `styled_text` adds sized glyphs, bold text,
  alignment, padding, colors, and borders.
  For density mapped glyphs, call `ctx.shade(brightness)` with a value from
  zero to one and optionally set `Scene.ramp`.
- Write directly into the cell arrays or use `ctx.paint` for a sampled math
  field with optional dithering. Interference draws a pure 2D wave this way,
  using `Layout.mesh` and a `Gradient`.
- Use named RGBA colors from `ascii_animation.colors` and their HSL/HSV
  transforms to set a palette. Use `Clip` to compose motion, `Object2D` for
  grouped textures, and `Mask` for reveals. Use `Sprite`, `Timeline`, `Camera2D`,
  `PerspectiveCamera`, and `DepthBuffer` for reusable scene behavior.
- Apply effects with `Layer(frame, effects=(Glow(),))`. Effects run in order
  before a layer is composited. Use `channels="foreground"`, `"background"`,
  or `"both"` to select the affected planes. Use `Particle` and `draw_particles` for
  time-based motion and fading. See `scenes/embers/scene.py` for both examples.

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

## License

This project is licensed under the [MIT License](LICENSE).

## AI use disclosure

100% of this project was built using Codex agents running GPT-6.2-Sol with high
reasoning effort.
