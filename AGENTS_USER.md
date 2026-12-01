# Guide for animation authors

Use this guide when building a scene with the engine. For API signatures,
options, and working examples, read [DOCS.md](DOCS.md). Engine development
conventions live in [AGENTS.md](AGENTS.md).

## Create and check a scene

1. Copy `scenes/_template/` to `scenes/<name>/` and edit `scene.py`. Expose
   `create_scene()` returning a `Scene[Model]` subclass. Use the directory
   name in CLI commands. Use `--scenes PATH` for a separate scene root.
2. Store state in an immutable model. Implement `init`, `update`, and
   `view`. Handle `Tick` and any needed pointer, key, or resize events
   in `update`. Use `view` to produce back-to-front layers.
3. Keep authored geometry in design coordinates with `ctx.layout()`.
   Convert pointer cells back to your design space with `Layout.inverse`.
   Use cell coordinates directly for algorithms whose behavior depends on
   the grid.
4. Give a scene useful startup defaults with `settings_defaults()`.
   Validate its own `--scene-option key=value` values in `configure`.
   Supply `help(model)` to document interactive controls.
5. Author colored cells, vibrant glyphs on empty cells, and outline-only
   contours by branching on `ctx.display_mode` in `view`. Set
   `supports_outline = True` like the scene template. **F** and the engine
   toolbar's **Mode** button cycle the styles while keeping the model and clock.
6. Inspect all three modes at representative timestamps as PNG and text.
   Check that the glyph palette stays bright and saturated against black and
   that the outline's empty interiors still leave recognizable silhouettes.
   Use a contact sheet to compare motion, framing, and any loop seam.

```sh
cp -R scenes/_template scenes/my_scene
uv run ascii-animation list
NON_INTERACTIVE=1 uv run ascii-animation inspect my_scene --at 0.5
NON_INTERACTIVE=1 uv run ascii-animation inspect interference --at 0.72 \
  --png frame.png --text frame.txt
NON_INTERACTIVE=1 uv run ascii-animation contact-sheet interference \
  --at 0 --at 0.5 --at 1 -o beats.png
NON_INTERACTIVE=1 uv run ascii-animation --tick-rate 120 \
  export interference --fps 60 --duration 4 --loop --loop-ease cut -o waves.mp4
uv run ascii-animation view interference
NON_INTERACTIVE=1 uv run ascii-animation --display-mode outline inspect fireworks \
  --at 5.55 --png outlines.png --text outlines.txt
```

Put shared options before the subcommand. Set `NON_INTERACTIVE=1` for agent
runs that should never open a window. Use `--events input.json` in
`inspect`, `contact-sheet`, or `export` to replay pointer and keyboard messages. Write a few
diagnostic frames to an ignored local output location as you refine the scene.

## Choose the smallest useful drawing API

| Need | Use |
| --- | --- |
| Shape, curve, label | `ascii_animation.graphics`, `styled_text`, `TextStyle` |
| Scalar or color field | `Layout.mesh()`, `ctx.paint()`, `Gradient.planes()` |
| Repeatable ASCII artwork | `Sprite.from_text(...)` plus `stamp()` |
| Existing image asset | `load_texture(path, ImageOptions(...))` during setup, then `Texture.stamp()` in the view |
| Sparks, rain, dust | `Particle`, `draw_particles()`, and `ctx.random` |
| Phase changes, reveals, camera paths | `progress()`, `Timeline`, and `periodic_between()` |
| Chained or simultaneous motion | `tween()`, `hold()`, `Clip`, and `parallel()` |
| Rotate, scale, or move several textures together | `Object2D`, `Transform2D`, and `draw_object()`. Bake hand-written tiles with `Sprite.as_texture()` during setup. |
| Wipe, radial reveal, or dissolve | Animate a `Mask` on the target layer. Reuse keyed thresholds across dissolve frames. |
| Typewriter captions and titles | `styled_text(reveal=..., wrap=True, width=...)` with optional `TextStyle.gradient` |
| Pan, zoom, rotation, or perspective points | `Camera2D`, `PerspectiveCamera`, `DepthBuffer` |
| Color and effects | `ascii_animation.colors` and `ascii_animation.effects` |

Use named colors such as `GOLD`, `TEAL`, or `IVORY` with `Ink`.
Use RGBA `Color` methods to tune palettes rather than duplicating channel
math. In a field, keep foreground opacity from the glyph mask when applying
gradient alpha. Attach built-in or scene-specific effects to a layer and
leave their input frames untouched.

Treat the scene instance and all values shared by model snapshots as
read-only once playback starts. Store a seed or immutable `RandomSource`
and a scene-owned count in the model. Derive a local generator from a
stable subsystem name and event number, or from a stable cell or object
identifier for procedural textures. A new call with the same keys repeats
the stream deliberately, so rendering extra frames does not change motion.

## Use an image as a texture

Put the file in your scene's `assets/` folder and use `self.asset_path()`
during setup. Keep the resulting immutable texture on the configured scene
or model. Use design coordinates to place it in the view. Put Python helpers
beside `scene.py` and import them with `from .helper import ...`.

```python
from ascii_animation import ImageOptions, load_texture

# In init(self, ctx) or configure(self, options)
texture = load_texture(
    self.asset_path("poster.png"),
    ImageOptions(cols=48, fit="contain", color_mode="both", dithering="ordered"),
)

# In view(self, model, ctx), with the stored texture
art = ctx.frame()
layout = ctx.layout()
texture.stamp(art, *layout.cell(8, 4), cols=layout.cell(40, 0)[0])
```

See [Moon Drift](scenes/moon_drift/scene.py) for a complete example with
`motion.py` and a transparent PNG. Use `self.scene_path("data/config.json")`
for package data outside `assets/`. For an optional external image, declare
a scene option and pass its path explicitly to `load_texture`. Avoid
working-directory-dependent asset lookup. Restart the viewer after editing
package Python files because it imports each package once per process.

## Minimal math scene

```python
from typing import override

import numpy as np

from ascii_animation import Context, Ink, Layer, Message, Scene, Tick, Transition
from ascii_animation.colors import CYAN


class Pulse(Scene[float]):
    """Draw a moving mathematical field from the simulation clock."""

    @override
    def init(self, ctx: Context) -> float:
        """Start at phase zero."""
        return 0.0

    @override
    def update(self, model: float, msg: Message) -> Transition[float]:
        """Take time from fixed ticks."""
        return Transition(msg.seconds if isinstance(msg, Tick) else model)

    @override
    def view(self, model: float, ctx: Context) -> tuple[Layer, ...]:
        """Evaluate the field on the entire design grid."""
        x, y = ctx.layout().mesh()
        frame = ctx.frame()
        ctx.paint(frame, 0.5 + 0.5 * np.sin(x / 5 + y / 3 - model), Ink(fg=CYAN))
        return (Layer(frame),)


def create_scene() -> Pulse:
    """Return a fresh scene for discovery."""
    return Pulse()
```

Keep engine changes generic. If an effect or helper belongs only to one
animation, define it in that animation's file. Update your scene's usage
notes and controls when changing them. If a change adds or modifies a shared
API, update `DOCS.md`, `PLAN.md`, `AGENTS.md`, and this guide before finishing.
