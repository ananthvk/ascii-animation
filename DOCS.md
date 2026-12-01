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

`Tick.number` advances at 60 Hz and `Tick.seconds` is simulation time. Keep
randomness and effect timing reproducible from model state and `Context.seed`.
The live viewer runs until paused, restarted, switched, or closed.
`view --duration` sets the length of **Export scene**. Recording starts and
stops separately from scene time.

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
| `ViewportResized(width, height)` | Initial or changed art viewport size in pixels, excluding viewer controls. Use this if a scene needs the physical aspect ratio. |

Mouse coordinates are zero-based cells with the origin at the top left.
`held_seconds` uses the viewer clock so a gesture can still finish when the
scene is paused. Viewer shortcuts are handled by the viewer. A scene may set
`capture_keys = frozenset({"space", "right"})` to take over specific shortcuts
while continuing to support the viewer buttons. The help and exit keys stay
with the viewer.

Use **Grid - / Grid +** or **[ / ]** to change detail live. Use startup
`--cols` and `--rows` for exact counts and `--width` and `--height` for the
initial art viewport. You can resize the window without changing most grids.
Live grid changes keep the model and clock. Mixed-grid recordings are encoded
at one output pixel size using each frame's original cell dimensions.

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
