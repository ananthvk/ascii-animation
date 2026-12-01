# Scene authoring guide

A scene file in `scenes/` exposes `create_scene()` and returns a subclass of
`Scene[Model]`. Its public API lives in `ascii_animation`,
`ascii_animation.graphics`, `ascii_animation.effects`, and
`ascii_animation.particles`. The viewer, inspector, and exporter share the
same character frames.

## Model, messages, and view

- `init(ctx)` creates the initial model. `Loaded()` follows initialization
  and explicit restart.
- `update(model, msg)` returns `Transition(model, commands=...)`.
  Use `InputEnabled(False)` to gate pointer and keyboard input during an intro.
  Ticks and resize events still arrive while input is disabled.
- `view(model, ctx)` returns back-to-front layers. Allocate or copy any buffers
  you intend to edit during a view. The scene model and reusable layer buffers
  should stay unchanged when the same state is drawn again.
- `help(model)` optionally returns a sequence of short lines for the viewer's
  help panel. It can show state such as whether a scene option is on or off.

`Tick.number` advances at the configured simulation rate and `Tick.seconds` is simulation time. Keep
randomness and effect timing reproducible from model state and `Context.seed`.
The live viewer runs continuously unless repeat is enabled.
`view --duration` sets the source clip length for **Export scene** and the
nominal repeat duration. Recording starts and stops separately from scene time.

`SceneEvent` is the base for typed messages. For an application integration,
subclass it and send instances through `Runtime.send`. Dispatch with pattern
matching or `isinstance`. `Message` is the common type shared by built-in and
custom events.

## Input and resolution events

| Event | Contract |
| --- | --- |
| `Pointer(kind="hover")` / `Pointer(kind="leave")` | Motion inside the grid and the boundary crossing out of it. Hover also arrives while dragging. |
| `Pointer(kind="press")` | Button went down inside the grid. |
| `Pointer(kind="hold")` | Sent once when a press lasts 0.35 seconds or moves to another cell. Keep held state in the model and use `Tick` for repeated actions. |
| `Pointer(kind="release")` | Ends a tracked press, including outside the canvas. Check `inside` before using coordinates as array indices. `cancelled` is true when the viewer interrupts a gesture, such as on focus loss. |
| `Pointer(kind="click")` | Follows a quick release inside the grid when the press never became a hold. Match `button` against `PointerButton.LEFT`, `MIDDLE`, or `RIGHT`. |
| `Key(name, kind, modifiers, text)` | Normalized key down/up. `name` contains the key name from the keyboard adapter. `text` carries printable text on key down. |
| `GridResized(previous, cols, rows)` | Previous dimensions are `(cols, rows)`. Resize any stored cell data in `update`. The next view receives the new dimensions. |
| `DrawingOptionsChanged(aa_samples)` | The AA sample count has changed. The view context contains the updated value. |
| `ViewportResized(width, height)` | Initial or changed art viewport size in pixels, excluding viewer controls. Use this if a scene needs the physical aspect ratio. |

Mouse coordinates are zero-based cells with the origin at the top left.
`held_seconds` uses the viewer clock so a gesture can still finish when the
scene is paused. Viewer shortcuts are handled by the viewer. A scene may set
`capture_keys = frozenset({"space", "right"})` to take over specific shortcuts
while continuing to support the viewer buttons. The help and exit keys stay
with the viewer.

Use **Grid - / Grid +** or **[ / ]** to change detail live. Use startup
`--cols` and `--rows` for exact counts and `--width` and `--height` for the
initial art viewport. The logical grid can exceed either pixel dimension with
no engine grid cap. The renderer downsamples dense previews and looks up
pointer cells with the same mapping. Choose larger export dimensions to show
fine ASCII characters as glyphs. Live grid changes keep the model and clock.
Mixed-grid recordings are encoded at one pixel size using each frame's grid.

## Draw cells directly

Use `Frame.put(x, y, Ink(...))` for isolated cells and the arrays for bulk
drawing. The layout is row major. The flat index is `y * frame.cols + x`.

| Plane | Shape | Values |
| --- | --- | --- |
| `glyph` | `(cells,)` | One printable code point |
| `fg`, `bg` | `(cells, 3)` | RGB bytes |
| `fa`, `ba` | `(cells,)` | Foreground and background alpha in `[0, 1]` |

The arrays are writable. Fill them in `view` from math, masks, sampled geometry,
or scene state. This is the logical screen in ASCII cells and works with PNG,
text, the live viewer, and MP4. A pygame surface remains part of the backend.

```python
import numpy as np

from ascii_animation import GlyphCycle, Ink

pulse = GlyphCycle("+.*@", seconds_per_glyph=0.12)

# Inside view(model, ctx)
frame = ctx.frame()
y, x = np.ogrid[: ctx.rows, : ctx.cols]
field = 0.5 + 0.5 * np.sin(x / 9 + y / 7 - model.time)
ctx.paint(frame, field, Ink(fg=(102, 220, 190)))
frame.put(ctx.cols // 2, ctx.rows // 2, Ink(pulse.at(model.time)))
```

`ctx.paint` expects one brightness value per cell and uses the scene's glyph
ramp. `--dither` or `ASCII_DITHER=true` enables ordered dithering for these
fields. Pass `dither=False` or `dither=True` to override it per call. The Bayer
pattern stays fixed to the cell grid across frames. Explicit glyph writes
such as `Frame.put` keep the character the scene chooses. Give separate cells
different `GlyphCycle.at` ages for staggered flicker, or set `loop=False` for a
one-shot glyph sequence.

## Built-in and custom effects

`Layer(frame, effects=(...))` applies transforms in order before blending the
layer into the result. Supply a function or a callable object matching
`FrameEffect`. It receives a borrowed frame and returns a frame with the same
dimensions. Use `frame.copy()` before editing its arrays.

| Effect | Use |
| --- | --- |
| `Glow(strength)` | Adds a short colored halo behind emissive glyphs where the layer background is transparent. |
| `Blur(radius)` | Smooths color across cells using alpha weighting. Glyphs stay in their original cells. |
| `Haze(color, opacity)` | Adds a tinted veil and fades the existing foreground. |
| `Trail(history, decay)` | Composites faded snapshots from oldest to newest. Use transparent historical layers and keep history in the model or derive it from time. Rebuild history when the grid changes. |
| `Ripple(center, age, ...)` | Warps a layer around an expanding ring. Radius and width are measured in cells and age is in seconds. |
| `Glitter(phase, density, seed)` | Replaces some painted glyphs with deterministic glints. Change the phase on simulation ticks. |
| `Particle`, `draw_particles` | Generate and draw glyph particles with velocity, acceleration, lifetime, and fading. |

A custom transform can live directly in a scene file.

```python
from ascii_animation import Frame, Layer


def dim_top(frame: Frame) -> Frame:
    result = frame.copy()
    result.fa[: frame.cols] *= 0.5
    return result


layer = Layer(frame, effects=(dim_top,))
```

To inspect an effect chain, render the same timestamp with each stage enabled
in turn. Check text and PNG. Text reveals glyph choices and alignment. PNG
also reveals the palette, opacity, and glyph metrics.

## Rendering scope

The engine can render layered color art, moving character sprites, curves,
particles, and math fields at selectable cell densities. A scene can implement
its own projections, camera, lighting, depth sorting, and occlusion in
Python and write the final cells. The built-in renderer composes one glyph per
cell. Media decoding, image and video conversion, detailed 3D rasterization,
and pixel-level bloom are separate features to add when a scene needs them.

## Motion, density, and timing settings

| Flag | Environment | Default and behavior |
| --- | --- | --- |
| `--aa-samples` | `ASCII_AA_SAMPLES` | Four subcell samples per column, or zero for classic strokes. Scenes opt in via their drawing code. |
| `--preview-fps` | `ASCII_PREVIEW_FPS` | Viewer draw target of 60 FPS. Presentation can fall below this target. |
| `--tick-rate` | `ASCII_TICK_RATE` | 60 simulation ticks per second. Set it at or above the export FPS for fast movement. |
| `--fps` | `ASCII_FPS` | 30 output frames per second for both fresh exports and recordings. |
| `--grid-step` | `ASCII_GRID_STEP` | Factor of 1.15 per density step. Start with explicit rows and columns to choose an exact grid. |
| `--glyph-min-px` | `ASCII_GLYPH_MIN_PX` | Use a colored fill when either physical cell dimension is below three pixels. Zero always attempts glyph rendering. |
| `--crf` | `ASCII_CRF` | x264 CRF 18. Lower is higher quality and usually larger. |
| `--preset` | `ASCII_PRESET` | x264 `medium`. Slower presets trade encode time for compression. |
| `--loop` / `--no-loop` | `ASCII_LOOP` | Off. In `view`, initialize **Repeat** and **Clip loop**. In `export`, set the clip seam. |
| `--loop-export` / `--no-loop-export` | `ASCII_LOOP_EXPORT` | Override the initial **Clip loop** toggle in `view`. |
| `--loop-fade` | `ASCII_LOOP_FADE` | 0.5 seconds. Long fades are capped at roughly half the source clip. |
| `--loop-ease` | `ASCII_LOOP_EASE` | `sine`. Options also include `linear`, `smoothstep`, and `cut`. |

Put shared flags before the subcommand. Put the loop flags after `view` or
`export`. **AA** in the viewer switches between zero and the configured
positive sample count, falling back to four if the startup flag was zero.

`graphics.smooth_graph(frame, y_at, start, end, ink, samples=...)` draws a
single-valued curve in cell coordinates. It shares coverage between neighboring
rows as the curve moves through fractional positions. The glyph is stable
and only the coverage changes. Sine Wave uses it for both traces. For a
non-single-valued shape, continue using primitives, supersample a brightness
field, or implement custom coverage. Increasing density gives a scene a finer
grid. Zoom and detail that scales with density are decisions for the scene.

### Seam behavior

Repeat blends the tail into a fresh opening. After the blend, preview
continues at the point already reached by that opening. A fresh export or
recording buffers the beginning and blends it over the tail in pixel space.
The first displayed frame follows the last blended frame by one output frame.
The overlap shortens a file by that many frames. Set `cut` or a zero fade to
preserve clip duration and use scene-authored periodic motion. A short
crossfade can hide a jump, but it cannot make unrelated motion paths identical.

### Recording behavior

The viewer journals checkpoints when user input or transport changes the
scene. Export runs the scene again at `n / fps`, independent of preview
presentation. A playback pause is visible as a stationary interval. A
recording pause removes elapsed capture time and resumes from the live state.
The exporter renders each sample before sending it to a constant-rate FFmpeg
stream. Larger grids may take longer to export while retaining their FPS.

Checkpoint replay assumes immutable scene state, including NumPy arrays owned
by the model and any state on the scene instance. Make a new value for changed
state in `update`. Derive randomness from seeds in the model. This also keeps
custom effects reproducible when their view runs at a different rate.

## Type and module reference

| Type | Role and important fields |
| --- | --- |
| `Scene[M]`, `Context` | Authoring interface and read-only view settings. Context includes grid dimensions, seed, glyph ramp, dithering, AA samples and tick rate. `frame`, `paint`, and `shade` allocate cells or map brightness. |
| `SceneEvent`, `Message`, `Loaded`, `Tick` | Base and alias for extensible messages, setup notification, and fixed-step timing. A tick carries `number` and `rate`. |
| `PointerKind`, `PointerButton`, `Pointer`, `Key` | Input kinds, button identifiers, and typed input payloads. See the event table for gesture semantics. |
| `GridResized`, `ViewportResized`, `DrawingOptionsChanged` | Changes to logical size, art viewport pixels, and smoothing. |
| `Transition[M]`, `InputEnabled` | Next model plus commands. `InputEnabled` gates pointer and keyboard input. |
| `Ink`, `RGB`, `Floats` | Per-cell glyph and styling, RGB byte tuple, and float32 array alias used by alpha planes. |
| `Frame`, `Layer`, `Blend`, `FrameEffect` | Mutable cell buffer, ordered layer, `over` or `add` color rule, and same-grid callable contract. `Frame.copy` copies planes, `text` reads glyphs and `nbytes` counts array storage. |
| `Point`, `GlyphCycle`, `Particle` | Floating point cell coordinate, time-based character sequence, and particle with origin, velocity, acceleration, birth, lifetime and ink. |
| `Glow`, `Blur`, `Haze`, `Trail`, `Ripple`, `Glitter` | Optional layer transforms. Their units and behavior are in the effects table. |
| `Settings` | Pydantic settings resolved from CLI and environment. `context` and `rasterizer` build engine objects. |
| `Runtime[M]`, `Player[M]` | Elm update driver and continuous/repeat transport. The runtime owns the current model and tick. The player advances relative time, pauses, restarts, and samples a frame or seam. `fork` creates a playback checkpoint sharing immutable states. |
| `LoopSeam`, `Easing`, `BlendSample`, `Sample` | Fade seconds/curve, supported easing names, outgoing/incoming samples with an incoming weight from zero to one, and the union of a grid frame or a blend. |
| `ReplayRecording[M]`, `Recording`, `CaptureState` | Replay recorder used by the viewer, optional recorder for presented frames, and idle/recording/paused/stopped transport states. `ReplayRecording.frames` yields export samples at fixed FPS. |
| `ScheduledInput`, `Rasterizer` | Timestamp and pointer/key message for procedural export, and the pygame cell-to-pixel backend. Rasterizer includes grid/size variants, PNG output and pixel-to-cell mapping. |
| `PointerInput`, `Position` | Viewer gesture recognizer using a monotonic clock, and its `(column, row, inside)` input tuple. |
| `Viewer`, `Playback`, `Button`, `Action` | pygame application, viewer startup/export parameters, hit-tested toolbar control, and internal viewer action identifiers. |

Use `graphics` for `line`, `polyline`, `curve`, `bezier`, `polygon`,
`rectangle`, `ellipse`, `circle`, `label`, and `smooth_graph`. Drawing
functions write to the supplied frame. `frame.compose` blends layers and
`tone.paint_intensity` writes a field without needing a scene context.
`particles.draw_particles` plots the particles alive at a supplied time.
`discovery.discover` lists scene files and `load_scene` calls the selected
trusted factory. The `video` module exposes `timed_frames` and `encode`.
`looping.loop_frames` applies a seam to an iterable with a declared length.
`raster.raster_sample` resolves a frame or blend to pixels.

## Design coordinates and text

`ctx.layout(design_cols=80, design_rows=30)` returns a `Layout`. The design
extent is independent of both screen pixels and the current render grid.
`point(x, y)` scales positions or displacements, `cell(x, y)` rounds a
position to a cell, and `inverse(x, y)` maps a pointer cell back to design
space. Store moving objects in design coordinates, then map when drawing.
On a resize, update any grid dimensions needed for input interpretation.
The viewport preserves its aspect ratio when resized or fullscreen. Headless
runs with a different output aspect intentionally use that new art rectangle.

```python
from ascii_animation import GlyphSize, Ink, TextStyle, styled_text

# Inside view(model, ctx)
layout = ctx.layout()
brand = ctx.frame()
style = TextStyle(
    glyph=GlyphSize(*layout.text_size(2), bold=True),
    ink=Ink(fg=(242, 232, 203), bg=(31, 26, 32), bg_alpha=0.85),
    padding=1,
    align="center",
    border=Ink("+", (164, 128, 100)),
)
styled_text(brand, *layout.cell(2, 1), "OPEN", style)
```

`GlyphSize` measures an anchored glyph's bounding box in cell columns and
rows. `TextStyle` groups glyph size, ink, alignment, padding, and optional
border ink. `Alignment` accepts `left`, `center`, or `right`.
`styled_text` lays out multiline text and accepts a minimum box width in
cells. Use a separate top layer for labels when their glyphs span multiple
cells. Styled text stays text in the grid: inspection shows each glyph at
its origin, while PNG and MP4 show the larger raster glyph.

`EffectChannels` accepts `foreground`, `background`, or `both`. Foreground
includes glyph identity, text size metadata, color and opacity. Background
includes fill color and opacity. All built-in effects accept `channels`.
`Glow` defaults to `background` and `Glitter` defaults to `foreground`; the
others default to `both`. Use `Glow(channels="foreground", glyph=".")` for a
halo drawn from neighboring ASCII characters. `select_channels` supports
the same contract in custom effects.

## Script overrides and presentation settings

A scene can override `settings_defaults()` with a mapping from `Settings`
field names to defaults. Base engine defaults come first, then scene
defaults, environment, and explicit CLI. For example, return
`{"cols": 160, "rows": 60, "font": "monospace", "fps": 60}` for a dense scene.
The legacy `Scene.ramp` acts as a scene default. Select a scene by name on the
CLI to use its startup defaults. Switching scenes inside the viewer retains
live window, grid, smoothing, and recording controls. The incoming scene
gets its own model and resolved drawing context.

Override `configure(options)` to accept scene-specific values. The mapping
contains strings from repeated `--scene-option key=value` flags or the
space-separated `ASCII_SCENE_OPTIONS` variable. Validate them before creating
the model. For example, Sine Wave accepts `period`, `cycles`, and `title_size`.

Override `easing_functions()` to return names mapped to pure
`EasingCurve` callables accepting progress from zero to one. Scene names
appear in the **Ease** control and work in headless `--loop-ease` as well.
A custom curve may replace an engine curve of the same name. Endpoints are
pinned to zero and one, values are clamped to that interval, and `cut`
remains the hard seam. Sine Wave provides `quintic`.

| Flag or control | Environment | Contract |
| --- | --- | --- |
| `--speed`, **+ / −** | `ASCII_SPEED` | Starting playback rate; defaults to 1×. |
| `--speed-step` | `ASCII_SPEED_STEP` | Rate increment; defaults to 0.25×. |
| `--hud` / `--no-hud`, **H** | `ASCII_HUD` | Toggle the engine toolbar. Scene-drawn titles remain visible. |
| `--fullscreen` / `--windowed`, **F11** | `ASCII_FULLSCREEN` | Toggle desktop fullscreen and restore the prior window size. |
| `export --fps` | `ASCII_FPS` | Override output FPS for a single export. The shared `--fps` also sets recording output FPS. |
| `--non-interactive` | `NON_INTERACTIVE` | Refuse to start the native viewer. Inspection and export still work. |
| `--events PATH` | `ASCII_EVENTS` | Replay timestamped keyboard and pointer input in `inspect` or `export`. |

Preview speed scales the scene clock, and recordings preserve speed changes
without altering output frame cadence. In a fresh export, `--duration` is
the output duration before overlap; a speed of 2× advances the simulation by
two seconds per second of video. Preview repeat uses scene time. The HUD
reports the live multiplier and the cell grid.

For headless input, provide a JSON list such as:

```json
[
  {"type": "pointer", "at": 1.8, "kind": "click", "x": 54, "y": 12, "button": 1},
  {"type": "key", "at": 2.5, "name": "d", "kind": "down"}
]
```

`PointerSpec` and `KeySpec` validate the two shapes in `InputSpec`.
`scripted.load_inputs` converts them into sorted `ScheduledInput` values.
Coordinates use the configured logical grid, and events carry the same
fields described in the input table. Export timestamps refer to clip time,
while inspection timestamps are scene time. Input gating still applies.
