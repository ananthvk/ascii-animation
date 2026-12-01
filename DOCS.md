# Scene authoring guide

A scene package in `scenes/<name>/` has a `scene.py` entry point. Its
`create_scene()` returns a subclass of `Scene[Model]`. Its public API lives in `ascii_animation`,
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
cell. Video decoding, detailed 3D rasterization, and pixel-level bloom
remain separate features to add when a scene needs them.

## Motion, density, and timing settings

| Flag | Environment | Default and behavior |
| --- | --- | --- |
| `--aa-samples` | `ASCII_AA_SAMPLES` | Four subcell samples per column, or zero for classic strokes. Scenes opt in via their drawing code. |
| `--preview-fps` | `ASCII_PREVIEW_FPS` | Viewer draw target of 60 FPS. Presentation can fall below this target. |
| `--tick-rate` | `ASCII_TICK_RATE` | 60 simulation ticks per second. Set it at or above the export FPS for fast movement. |
| `--fps` | `ASCII_FPS` | 30 output frames per second for both fresh exports and recordings. |
| `--grid-step` | `ASCII_GRID_STEP` | Factor of 1.15 per density step. Start with explicit rows and columns to choose an exact grid. |
| `--glyph-min-px` | `ASCII_GLYPH_MIN_PX` | Use a colored fill when either physical cell dimension is below three pixels. Zero always attempts glyph rendering. |
| `--display-mode cells\|glyphs\|outline`, **F** | `ASCII_DISPLAY_MODE` | Select a starting presentation mode or cycle with **F** or the **Mode** viewer button. Outline support is declared by each scene. |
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
| `DisplayMode` | Presentation choice available through `Context.display_mode`. The values are `CELLS`, `GLYPHS`, and `OUTLINE`. |
| `SceneEvent`, `Message`, `Loaded`, `Tick` | Base and alias for extensible messages, setup notification, and fixed-step timing. A tick carries `number` and `rate`. |
| `PointerKind`, `PointerButton`, `Pointer`, `Key` | Input kinds, button identifiers, and typed input payloads. See the event table for gesture semantics. |
| `GridResized`, `ViewportResized`, `DrawingOptionsChanged` | Changes to logical size, art viewport pixels, and smoothing. |
| `Transition[M]`, `InputEnabled` | Next model plus commands. `InputEnabled` gates pointer and keyboard input. |
| `Ink`, `RGB`, `Floats` | Per-cell glyph and styling, RGB byte tuple, and float32 array alias used by alpha planes. |
| `Clip[T]`, `Timeline[T]`, `Keyframe[T]` | Pure composable motion, ordered tracks, and timed values with outgoing easing. |
| `Object2D`, `Transform2D` | Texture tree nodes, and local position, scale, clockwise angle in degrees, and pivot. |
| `Mask` | Immutable cell coverage field for layer clips and reveals. |
| `GlyphSize`, `TextStyle` | Sized glyph anchors and optional text box layout, ink, border, and horizontal gradient. |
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
`discovery.discover` lists scene packages and legacy Python files. `load_scene` calls the selected trusted factory. The `video` module exposes `timed_frames` and `encode`.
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

## Display modes

Use the same model, animation clock, and placement in all three modes.

| Mode | Draw |
| --- | --- |
| `DisplayMode.CELLS` | Use foreground and background planes together for color, shading, and optional glow. |
| `DisplayMode.GLYPHS` | Use vivid, legible colored glyphs against empty cells. Adjust the foreground palette, glyph weight, or density for contrast on black. Keep significant hues distinct. |
| `DisplayMode.OUTLINE` | Trace edges and silhouettes with sparse line glyphs and leave interiors and backgrounds empty. Use moving outlines for the scene's important actions and subjects. |

Branch on `ctx.display_mode` in `Scene.view`. Set `supports_outline = True`
on a scene that draws its own contours. The engine removes final cell fills
after composition in glyph and outline modes. Scenes that use the same view
in both Cells and Glyphs retain the composed glyphs and their original
foreground colors. The [scene template](scenes/_template/scene.py) implements
all three variants with a moving ellipse.

Use `Runtime.set_display_mode(DisplayMode.GLYPHS)` to select a mode
programmatically. The default comes from `Scene.default_display_mode()` when
the context or resolved settings supply no mode. **F**, scripted `Key("f")`,
and the toolbar's **Mode** button cycle from Cells to Glyphs to Outline
where available. New scenes should leave **F** with the engine. A scene that
already captures **F** can still use the toolbar button. Mode changes
keep the playhead and are included in recordings. **Export scene** starts
a fresh clip in the current mode.

```sh
uv run ascii-animation --display-mode glyphs view fireworks
NON_INTERACTIVE=1 uv run ascii-animation --display-mode outline inspect fireworks \
  --at 5.55 --png harbor-outline.png
```

## Scene options and easing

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

Glasswater shows how to keep an ambient loop and pointer-driven behavior in
the same model. Its fish, current, and bubbles use a wrapped 24-second phase.
Food age, reaction delays, and bite cooldowns use absolute simulation time,
so a feeding click near the seam can carry into the next cycle. The scene
converts pointer cells into design coordinates before storing the food.

## Colors, palettes, and fields

`ascii_animation.colors` exposes common named swatches and a read-only
`NAMED_COLORS` mapping. `named("sky-blue")` resolves a string name. Every
`Color` is immutable RGBA with byte RGB and alpha from zero to one. `RGB`,
`RGBA`, and `ColorInput` describe the tuples accepted by `as_color` and
`Ink`. `HSL` uses degrees, normalized saturation, and normalized lightness.
`HSV` uses degrees, normalized saturation, and normalized value.

`Ink.foreground` and `Ink.background` return complete `Color` values. The
frame stores RGB and opacity in separate arrays for efficient composition.
Passing an RGBA color to `Ink` uses its alpha. Explicit `fg_alpha` or
`bg_alpha` multiplies that alpha as coverage. An RGB-only background
continues to default to transparent unless a background opacity is supplied.
`Frame.fill_background` accepts a color and fills both background planes.

```python
from ascii_animation import Color, Frame, Ink
from ascii_animation.colors import GOLD, as_color, named

frame = Frame(20, 6)
frame.fill_background(Color.from_hex("#151521"))
brass = GOLD.darken(0.14).saturate(-0.18)
highlight = brass.lighten(0.17).with_alpha(0.75)
frame.put(4, 2, Ink("*", highlight))
frame.put(5, 2, Ink("+", named("sky blue").shift_hue(-12).brightness(0.85)))

rgb = as_color((120, 100, 60)).rgb
tinted = Color.from_hsl(32, 0.8, 0.48)
satellite = Color.from_hsv(235, 0.65, 0.8, alpha=0.75)
hsl, hsv = tinted.to_hsl(), satellite.to_hsv()
transition_color = brass.mix(satellite, 0.35)
css = transition_color.to_hex(alpha=True)
```

`Gradient` interpolates channel values across ordered color stops.
`from_colors` spaces stops evenly. `sample` returns a color for a scalar
input. `planes` returns arrays matching a field's leading shape, with RGB
on the last axis and normalized alpha in a separate plane. Use the alpha
plane to preserve the glyph mask while fading the colored ink.

```python
import numpy as np

from ascii_animation import Gradient, Ink
from ascii_animation.colors import CYAN, NAVY, TRANSPARENT, WHITE

# Inside view(model, ctx)
x, y = ctx.layout().mesh()
intensity = 0.5 + 0.5 * np.sin(x / 5 + y / 8 - model)
palette = Gradient.from_colors(TRANSPARENT, NAVY.with_alpha(0.6), CYAN, WHITE)
glint = palette.sample(0.85)
frame = ctx.frame()
ctx.paint(frame, intensity, Ink(fg=glint.with_alpha(1)))
rgb, alpha = palette.planes(intensity)
frame.fg[:] = rgb.reshape(-1, 3)
frame.fa *= alpha.ravel()
```

## Keyed random streams

`ctx.random` returns an immutable `RandomSource` for the configured seed.
`RandomKey` is a string or integer. `seed_for` exposes the derived integer
seed, `branch` creates a subsystem namespace, and `stream` and `numpy` create
fresh local generators. The same keys always select the same starting stream
in the same environment. Change an event count or a stable item ID to sample
a new result, and keep mutable generators out of replay checkpoints.

```python
from ascii_animation import Context, RandomSource

ctx = Context(80, 30, seed=42)
weather = ctx.random.branch("weather")
rain_seed = weather.seed_for("rain")
rain = RandomSource(rain_seed)
gust = weather.stream("gust", 17).uniform(-1, 1)
drops = rain.numpy("initial-positions").uniform(0, 1, size=(100, 2))
assert gust == weather.stream("gust", 17).uniform(-1, 1)
```

## Sprites and reuse

`Sprite` is an immutable ASCII tile. Pass explicit rows or call
`from_text` to dedent a multiline tile. A palette maps input symbols
to `Ink`, including the replacement glyph. Space is transparent by default.
`stamp` clips at the frame edge, supports horizontal or vertical flips,
and can give every sprite cell a `GlyphSize`. The same tile can be drawn
many times with different positions and fallback ink.

```python
from ascii_animation import Frame, GlyphSize, Ink, Sprite
from ascii_animation.colors import CYAN, GOLD

fish = Sprite.from_text("><>", palette={"<": Ink("<", GOLD)})
frame = Frame(32, 8)
fish.stamp(frame, 4, 2, ink=Ink(fg=CYAN))
fish.stamp(frame, 18, 4, size=GlyphSize(2, 2), flip_x=True)
```

## Timing and staged motion

`Keyframe[T]` binds a typed value to a simulation time. Its easing applies
to the segment leaving that key. `Timeline[T]` takes ordered keys and a
value interpolator. Call `sample` for a value or `crossed` to detect keys in
`(previous, current]`. Use `progress` for a single timed reveal, `lerp` for
scalar interpolation, and `periodic_between` to recover every periodic cue
crossed by a tick. These functions keep no playback state.
`easing.weight` evaluates any `EasingCurve` with exact endpoints. Built-in
curve functions include `linear`, `sine`, `smoothstep`, and `smootherstep`.

```python
from ascii_animation import Keyframe, Timeline
from ascii_animation.easing import sine, smoothstep, weight
from ascii_animation.timeline import lerp, periodic_between, progress

camera_x = Timeline((Keyframe(0.0, 20.0, sine), Keyframe(4.0, 48.0)), lerp)
center_x = camera_x.sample(1.25)
arrived = camera_x.crossed(3.9, 4.1)
reveal = progress(2.0, start=1.0, duration=2.5, curve=smoothstep)
beats = periodic_between(0.30, 0.61, 0.15)
eased_opacity = weight(0.25, sine)
```

## Camera and depth helpers

`Camera2D` maps world points into a `Layout`. It accepts a center, zoom,
and rotation in degrees. `project` maps world to cells, and `unproject`
does the reverse for pointer picking. Animate the inputs with a timeline
if the camera itself should move.

```python
from ascii_animation import Camera2D, Layout

layout = Layout(120, 48)
camera = Camera2D(center=(40, 15), zoom=1.5, rotation_degrees=10)
screen_point = camera.project((48, 12), layout)
world_point = camera.unproject(screen_point, layout)
```

`PerspectiveCamera` takes camera-space `Point3D` tuples with positive Z
forward and positive Y up. Set its aspect to the physical output aspect
ratio. It rejects points outside the frustum and returns a
`ProjectedPoint` with normalized viewport coordinates and depth.
`DepthBuffer.put` draws the nearer sample into a cell.
Call `clear` before reusing a depth buffer for another frame.
These helpers handle point transforms and cell occlusion. Scene code
still supplies world geometry, lighting, and surface sampling.

```python
from ascii_animation import DepthBuffer, Frame, Ink, Layout, PerspectiveCamera
from ascii_animation.colors import IVORY

layout = Layout(100, 50)
frame = Frame(layout.cols, layout.rows)
projector = PerspectiveCamera(fov_degrees=55, aspect=16 / 9, near=0.1, far=40)
depth = DepthBuffer(frame.cols, frame.rows)
for world_in_camera_space in ((0.3, 0.2, 4.5), (0.3, 0.2, 2.5)):
    if projected := projector.project(world_in_camera_space):
        depth.put(frame, *projected.cell(layout), projected.depth, Ink("*", IVORY))
```

## Images and cell textures

`ascii_animation.images` converts Pillow-readable still images to
`Texture`. It honors EXIF orientation and reads the first frame of animated
formats. The same conversion code drives the CLI and the scene API.

```sh
NON_INTERACTIVE=1 uv run ascii-animation asciify photo.png --cols 96 \
  --glyphs ' .:-=+*#@' --mapping luminance --dithering floyd-steinberg \
  --color-mode both --palette 'navy,#407ca8,ivory' \
  --text photo.txt --ansi photo.ansi --png photo-ascii.png
```

When no output file is specified, the command prints plain text. Use
`--stdout ansi` for terminal color, or `--output/-o FILE` to select the
format by extension. Plain text includes the chosen glyph grid with
fully transparent source cells blanked. PNG is transparent by default.
Use `--opaque --matte '#101522'` for an opaque background. ANSI has no alpha
channel, so its colors use `--matte` as the assumed terminal backdrop.

| Setting | Options and units |
| --- | --- |
| Grid | `--cols`, `--rows`, `--cell-aspect` (cell width divided by height, default 0.55). Give either dimension to infer the other. Default is 80 columns with inferred rows. |
| Fit | `--fit contain` keeps the source with transparent padding. `cover` fills the grid by cropping. `stretch` maps the whole source directly to both grid dimensions. |
| Fit placement | `--align-x`, `--align-y` from 0 to 1, default 0.5. They place padding or choose the crop. |
| Sampling | `--resampling nearest`, `box`, `bilinear`, `hamming`, `bicubic`, or `lanczos` (default). Use nearest for pixel art. |
| Glyphs and tone | `--glyphs` from low to high coverage. `--mapping` accepts `luminance` (Rec. 709), `average`, `value` (HSV), `lightness` (HSL), `red`, `green`, `blue`, or `alpha`. |
| Tone adjustments | `--normalize` stretches the visible range. Apply `--invert`, `--contrast` around 0.5, `--brightness` as an offset, then `--gamma`. Greater gamma lightens midtones. |
| Dithering | `--dithering none`, `ordered`, or `floyd-steinberg`. They apply to glyph density. Transparent cells stay outside the error diffusion. |
| Color modes | `--color-mode foreground` colors glyphs from the source and leaves their background clear. `background` uses sampled background and fixed foreground ink. `both` samples both planes and scales background RGB by `--background-brightness`. `mono` uses fixed ink. |
| Color controls | `--foreground` sets fixed ink for `mono` and `background`. `--background` selects a fixed color under visible source cells. `--palette` takes comma-separated names and hex colors and matches sampled colors by nearest RGB. |
| Alpha controls | `--alpha-threshold` discards source cells below the threshold. The other cells retain source alpha, scaled by palette or ink alpha and `--foreground-opacity` or `--background-opacity`. All opacity settings use 0 to 1. |
| PNG pixels | `--cell-height` defaults to 16 pixels for natural sizing. Use `--pixel-width`, `--pixel-height`, or shared `--width` and `--height` for an explicit canvas. The shared font and color settings apply. |

Use the `ASCII_IMAGE_` prefix with upcased flag names and underscores for
image-specific environment variables, for example `ASCII_IMAGE_GLYPHS`,
`ASCII_IMAGE_PALETTE`, and `ASCII_IMAGE_ALPHA_THRESHOLD`. Cell aspect and
cell height use `ASCII_CELL_ASPECT` and `ASCII_CELL_HEIGHT`. As in other
commands, explicit flags take precedence over environment values.

### Scene loading and placement

`ImageOptions` holds the options in the table, apart from output file and
pixel settings. `load_texture` and `convert_image` return the same immutable
`Texture` type. The named mode types are `Fit`, `Sampling`, `Mapping`,
`Dithering`, and `ColorMode`. A custom `PixelMapper` can take the resized
`(rows, cols, 4)` RGBA bytes and return a finite `(rows, cols)` tone field.
The normal glyph, color, and alpha handling is still applied.

Load disk assets in `configure` or `init`. Reusing a texture in `view` does
no disk I/O. The file loader caches recent textures by resolved path and
options. Use `cache=False` or `clear_texture_cache()` to pick up edited
files. Calls with a custom mapper bypass the cache. A scene should still
store and reuse their result.

```python
from pathlib import Path

from ascii_animation import Frame, ImageOptions, load_texture
from ascii_animation.colors import NAVY, SKY_BLUE, WHITE

# Once during setup
options = ImageOptions(
    cols=64,
    glyphs=" .:-=+*#@",
    palette=(NAVY, SKY_BLUE, WHITE),
    color_mode="both",
    alpha_threshold=0.06,
)
poster = load_texture(Path("assets") / "poster.png", options)

# Each frame
canvas = Frame(120, 45)
poster.stamp(canvas, 12, 5, cols=40, opacity=0.85)
```

A single stamp dimension scales the other proportionally in cell units.
Specify both to stretch or to adapt to another grid. Stamping clips at the
frame edges and does source-over cell composition by default. It skips
transparent holes. Place the canvas on its own `Layer` to move the texture
independently or apply a scene effect. `Texture.frame()` returns a writable
copy, `text()` returns the raw glyph grid, and `ansi(matte=...)` returns
truecolor text. The rasterizer also accepts
`save_png(texture.frame(), path, transparent=True)`.

```python
import numpy as np
from PIL import Image

from ascii_animation import ImageOptions, convert_image

image = Image.open("poster.png")
texture = convert_image(
    image,
    ImageOptions(cols=48, color_mode="mono"),
    mapper=lambda rgba: np.max(rgba[..., :3], axis=-1) / 255,
)
image.close()
```

## Scene package layout

Use the directory name as the scene name. The entry point is always
`scene.py`. An optional `__init__.py` can initialize the package, and
helper modules are imported with relative Python syntax. Packages with
the same name in different roots have isolated imports.

```text
scenes/moon_drift/
  __init__.py
  scene.py
  motion.py
  assets/
    moon.png
```

`load_scene(path)` accepts the folder, its entry file, or a legacy
`<name>.py` file. If a scene root contains both a package and a legacy file
with the same name, the package wins. Names starting with `_` or `.` are
hidden from discovery. Package code is imported once per process. Restarting
a scene resets its model. Restart the viewer to pick up edits to its code.

Once discovery creates the scene, `self.scene_dir` is its resolved directory.
`self.scene_path(relative)` resolves data relative to the scene directory.
`self.asset_path(relative)` resolves inside its `assets/` child. Use them
in `configure` and `init`, after the factory has returned. The viewer and
headless commands can run from any working directory. Absolute paths and
paths that leave the designated directory are rejected by these methods.
CLI-supplied external assets can be opened by passing their explicit paths
to the loader.

```python
from ascii_animation import ImageOptions, load_texture

from .motion import moon_center

# In init(self, ctx)
moon = load_texture(self.asset_path("moon.png"), ImageOptions(cols=48))

# In view(self, model, ctx), using the saved texture
x, y = ctx.layout().cell(*moon_center(model.time))
moon.stamp(layer_frame, x, y, cols=30)
```

## Loop HUD controls

The repeat HUD shows scene playhead versus total source length. **Cycle**
reports the wall time between repeat joins at the current playback speed,
excluding the overlapped opening. FPS shows measured viewer presentation
rate, independent of export FPS and the simulation tick rate.

**Fade - / +** or **, / .** change the requested overlap. Use
`view --loop-fade-step` or `ASCII_LOOP_FADE_STEP` to set its increment.
The HUD also shows the applied overlap when the curve is `cut` or when the
fade is clamped. If repeat is on, adjustments affect the current preview
and are recorded as playback checkpoints. The **Clip loop** toggle and
current fade settings still control how a saved file's seam is encoded.

```sh
uv run ascii-animation view moon_drift --loop --loop-fade 0.8 --loop-fade-step 0.2
```

## Compose motion and group objects

A `Clip[T]` is a pure function of local seconds with a duration. Use
`Timeline.as_clip()` to play existing keyframes from their first key,
`tween()` to interpolate between two poses, and `hold()` for a static pose.
`sequence()` and `Clip.then()` start each clip after the previous one ends.
`parallel()` collects tracks of one type and `Clip.pair()` combines two
different types. Short tracks hold their final value. Use `delay()` to hold
the initial pose, `map()` to convert sampled values, and
`repeat(count=None, ping_pong=False)` for repetition. A ping-pong repetition
counts one forward and one return trip. At an internal sequence boundary the
next clip supplies the value.

`Object2D` draws an optional `Texture` followed by its children in order.
Each child inherits its parent's transform and effective opacity. The
transform scales about its pivot, rotates clockwise in screen coordinates,
then translates. A texture occupies its original grid dimensions in local
units. Use `Sprite.as_texture()` during setup to bake an authored glyph tile. Rotation moves character cells while glyphs remain upright. Pass
`ctx.layout()` to `draw_object()` for stable design-space placement when the
grid changes. `Transform2D.apply()` maps a point to parent coordinates, and
`Transform2D.mix()` can interpolate full turns.

```python
from ascii_animation import (
    Frame,
    Ink,
    Object2D,
    Texture,
    Transform2D,
    draw_object,
    hold,
    tween,
)
from ascii_animation.easing import smoothstep
from ascii_animation.timeline import lerp

marker = Frame(1, 1)
marker.put(0, 0, Ink("+"))
child = Object2D(Texture(marker), Transform2D(position=(5, 0)))
start = Transform2D(position=(20, 10))
end = Transform2D(position=(32, 14), rotation=360)
travel = tween(start, end, 3, Transform2D.mix, ease=smoothstep)
fade = hold(0.0, 0.25).then(tween(0.0, 1.0, 0.75, lerp))
motion = travel.repeat(ping_pong=True).pair(fade)

# Inside view(model, ctx), using elapsed scene time from the model
pose, opacity = motion.sample(model.seconds)
frame = ctx.frame()
draw_object(
    frame,
    Object2D(transform=pose, children=(child,), opacity=opacity),
    layout=ctx.layout(),
)
```

The same `tween()` API accepts `lerp` for scalar channels such as opacity,
or `Color.mix` for RGBA.

## Masks and wipes

Apply `Mask(coverage)` as a layer effect. Coverage is a finite
`(rows, cols)` field in the range 0–1. It multiplies both foreground
and background alpha and leaves the source frame available for reuse.
`Mask.circle()` and `Mask.rectangle()` describe shapes in cell coordinates.
Their `feather` is the width of the soft edge centered on the boundary,
in cell units. `coverage()` returns a read-only field, and `inverted()`
swaps the visible and hidden portions. For oversized text, the mask
samples coverage at the glyph anchor and applies it to the whole glyph.

```python
from ascii_animation import Layer, Mask

# Inside view, with a prepared foreground, center, and sampled radius in cells
mask = Mask.circle(ctx.cols, ctx.rows, center, radius, feather=2)
layers = (Layer(background), Layer(foreground, effects=(mask,)))
```

Animate the circle radius for a radial reveal or move a rectangle edge for
a wipe. For a dissolve, make a stable threshold field using the scene's seed,
then reveal cells as progress crosses their thresholds. Keep backgrounds and
elements that should stay visible on separate layers.

```python
from ascii_animation import Mask

# Keep thresholds stable for the duration and grid of the transition
thresholds = ctx.random.numpy("dissolve").random((ctx.rows, ctx.cols))
mask = Mask(thresholds < fraction)
```

## Typewriter text and gradients

`styled_text(reveal=n)` displays the first `n` characters of the laid-out
text. Spaces count toward the reveal and line breaks carry no delay.
The full layout, background, and border determine placement from the
first frame. Set `wrap=True` with a `width` in cells to wrap text in that
width, accounting for padding, border, and glyph size. Without wrapping,
`width` sets a minimum box width. `TextStyle.gradient` samples horizontally
across the box interior and multiplies its stop alpha by the text ink alpha.

```python
from ascii_animation import Gradient, TextStyle, styled_text, tween
from ascii_animation.colors import CYAN, GOLD
from ascii_animation.timeline import lerp

caption = "The lights of the city come on."
letters = tween(0.0, float(len(caption)), 1.6, lerp)
style = TextStyle(
    align="center",
    padding=1,
    gradient=Gradient.from_colors(CYAN, GOLD),
)
# Inside view, where seconds is elapsed scene time
styled_text(
    frame,
    2,
    2,
    caption,
    style,
    width=24,
    wrap=True,
    reveal=int(letters.sample(seconds)),
)
```

## Headless contact sheets

Use `contact-sheet` to compare several frames with the same seed, settings,
and scripted input. Repeat `--at` for scene seconds, or `--frame` for
zero-based frame numbers at the configured output FPS. The command renders
in one chronological simulation pass and displays tiles in the order
requested. It uses the configured raster size before downscaling thumbnails.
Use `inspect` to see any tile at its original pixel size and read its text.

```sh
NON_INTERACTIVE=1 uv run ascii-animation --fps 30 contact-sheet moon_drift \
  --frame 0 --frame 60 --frame 120 --columns 3 --tile-width 480 -o poses.png
```

Set `ASCII_SHEET_COLUMNS` and `ASCII_SHEET_TILE_WIDTH` to change the sheet
layout defaults. `ASCII_AT` and `ASCII_FRAME` take space-separated values
for this command, and `ASCII_EVENTS` supplies a scripted input file.
