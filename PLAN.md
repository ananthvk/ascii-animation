# ASCII Animation Framework Plan

## Purpose

Build a reusable Python framework for creating ASCII animations programmatically. Animation authors should be able to write a small Python scene and get a useful result without needing to understand the rendering internals. The framework should support both interactive viewing and deterministic video rendering from the same scene.

The project has two eventual capabilities:

1. **Programmatic animation framework** — scenes composed from objects, layers, motion, and optional effects.
2. **Image/video to ASCII conversion** — convert existing visual media to character output, with color and monochrome/text output.

The animation framework and still-image conversion share the same character frame model. Video conversion remains a later capability.

The framework is an engine and component library. Individual animations are separate Python scripts/classes built on the engine; the engine should not hard-code a particular scene or storytelling style.

## Product goals

- Make expressive 2D ASCII animations, including scenes that build or reveal objects over time.
- Provide reusable 2D drawing primitives so scene scripts can express lines, curves, and shapes without reimplementing rasterization.
- Keep scene code in ordinary Python classes and scripts; scene authors should not need JSON.
- Support configuration through environment variables as well as CLI options; explicit CLI options override environment values.
- Support colored and monochrome character output.
- Provide shared Cells and Glyphs preview and export modes. Allow scenes to
  supply vivid foreground palettes and a third authored Outline mode.
- Compose a scene from a background/base and ordered layers. Each cell supports a character, foreground and background color, separate foreground and background opacity, and configurable blending where applicable.
- Make effects such as glow, haze, blur, trails, glitter, particles, and water ripples optional, attachable components.
- Let scenes receive typed pointer and keyboard gestures, grid and viewport changes, and custom application messages. Let scenes supply their own help.
- Provide continuous live playback, playback and recording controls, scene switching, on-demand help, and live cell density adjustment.
- Render a scene offline to MP4 at a selected size, frame rate, duration, and ASCII cell/glyph settings. Export and preview must use the same scene and rendering behavior.
- Support live recording: start, pause/resume, and stop capture, followed by video encoding at a configurable output resolution and FPS.
- Discover animation scripts from a project-root `scenes/` directory by default, configurable as needed, so adding a scene does not require editing framework code.
- Keep recording checkpoints in memory. Replay scene state at exact export frame times to recover frames the viewer could not present.
- Make it straightforward for a future coding agent to add a scene or effect with minimal project-specific instructions.
- Keep the implementation typed, linted, formatted, documented, and understandable.

## Initial scope and milestone

### Foundation

- Establish the package layout, public API boundaries, and project development checks.
- Create `AGENTS.md` with repository conventions, architecture guidance, and instructions for adding scenes, effects, and tests.
- Define typed Elm Architecture contracts for model, messages, update, view, and effects/commands, plus layers, objects, input, frame, and renderer.
- Create a minimal example scene (a sine wave, rotating cube projection, or similarly small animation) to exercise the full path.
- Include a small drawing API for rasterizing math-defined geometry into layers: line segments, polylines, sampled parametric paths, Bezier curves, and common filled/outlined shapes.

### First usable framework

- Run example scenes in an interactive pygame viewer with play/pause, restart, and next/previous scene controls.
- Render deterministically with separately configurable simulation ticks, viewer refresh rate, and fixed export FPS.
- Export a selected scene to MP4 through FFmpeg, with clear errors when the FFmpeg executable is unavailable. Provide a Typer CLI with explicit options for scene, output, dimensions, FPS, duration, cell/glyph settings, and other supported render settings.
- Add viewer recording controls (start, pause/resume, stop, export) that capture rendered frames and encode them at a selected resolution and FPS. Define how timestamps and frame rate behave when recording is paused or the viewer drops frames.
- Provide frame inspection as an image and as plain text so visual and character-level output can be debugged.
- Support layer ordering, transparency/coverage, and a small set of compositing/blending operations.
- Support per-cell character, foreground/background colors, separate foreground/background opacity, and an explicit blending policy.
- Demonstrate one attachable effect and one particle-based effect without making effects mandatory for every layer.

### Media conversion

- Convert still images to ASCII with Pillow. Add video decoding and frame conversion later.
- Support colored output and monochrome/text output.
- Reuse the character-cell/frame model, preview, debugging, and video export where possible.
- Keep media decoding/conversion separate from scene simulation and effects.

## Conceptual architecture

```text
Animation script (Python)
        │
        ▼
Scene ── Elm Architecture: Model + Message → Update → new Model / Commands
        │
        ├── Init / on-load: initial model and optional setup commands
        ├── Update: time ticks, script progression, and normalized input messages
        ├── View: model → ordered layers / drawable scene description
        └── Commands/effects: explicit side effects, such as input subscriptions or asset loading
        │
        ▼
Layer composition + optional effects
        │
        ▼
Frame representation (NumPy-backed character, color, and coverage data)
        │
        ├── Pygame viewer/display
        ├── Text and image inspection output
        └── Offline video exporter → FFmpeg → MP4
```

### Scene and simulation

- A scene is defined in Python, not as a required serialized format. Scene behavior follows Elm Architecture: a model holds state, messages describe events, update maps model plus message to a new model and optional commands, and view maps model to renderable scene/layer descriptions.
- Keep update logic predictable and testable; isolate side effects behind explicit commands/subscriptions managed by the runtime. Rendering/view code should not mutate the model.
- A scene can control its own lifecycle and pacing. On load it may begin with interaction disabled, progressively add/reveal layers or objects over tick messages, then enable interaction, or remain non-interactive. This is ordinary scene state and update logic, not a fixed engine timeline.
- Support scene hooks through the Elm message/update path rather than requiring one callback style. The runtime translates lifecycle, tick, pointer move/hover, click, keyboard, and playback events into typed messages that a scene can handle. A hover event should include coordinates (and, where available, the hovered object/cell).
- Scene updates should support explicit time/tick information so playback, frame inspection, deterministic export, and live recording have defined behavior. The runtime should expose both elapsed time and fixed-step ticks where useful.
- Animation scripts are independent Python modules/classes loaded from a configured scenes/examples directory. Adding a scene should not require modifying the viewer or engine. Define a small protocol/factory convention and report import/validation errors usefully.
- Objects may be geometric/math-driven, text-based, or procedural. A 2D coordinate system is the initial model. A 3D-looking object can be projected into 2D by scene code; a general 3D engine is not an initial requirement.
- Gradual construction/reveal is expressed as time-dependent object state, visibility, masks, or effects rather than a special hard-coded renderer feature.

### Layers and composition

- A scene contains ordered layers, starting with a base/background layer. Higher layers composite over lower layers.
- Each layer has a clear coordinate space and can hold drawable content and optional effects. Each cell can define its character, foreground RGB, background RGB, foreground opacity, and background opacity.
- Layer composition should define how the character, both colors, and both opacity values interact when cells overlap. Blending should be configurable at the layer/cell boundary where meaningful; avoid a large unvalidated blend-mode catalog in the first milestone.
- Blending and compositing operations should be separate, replaceable components. Start with a small understandable set (for example, normal/over and additive/lighten) and extend when a scene needs more.
- Effects should be opt-in and attachable at an appropriate scope (object, layer, or scene). Effect ordering and whether an effect reads/writes a whole frame must be explicit.

### Drawing primitives and math-driven scenes

- The engine provides reusable rasterization primitives; a scene script owns scene-specific equations, coordinates, timing, and object behavior.
- Initial primitives should cover line segments, polylines, sampled parametric curves, quadratic/cubic Bezier curves, circles/ellipses, rectangles, and polygons, with outline/fill options where applicable.
- Primitives draw into a layer/frame abstraction and set character, colors, opacity, and coverage consistently with the cell model. Direction-aware line glyphs and glyph-density choices can be offered as optional styles.
- A scene can define a curve from time-dependent math and redraw it each update/view. For example, seaweed can be a stem path whose points sway with a sine function; the engine handles sampling and mapping that path to ASCII cells.
- Support gradual construction by allowing a primitive to draw only a parameter interval or by having the scene vary its endpoints/control points over time.
- Keep primitive APIs generic. Do not put seaweed, fish, or other scene-specific formulas in the core graphics package.
- Prefer a small, well-tested set of primitives over a full vector graphics engine. Add additional path/fill features when scenes need them.

### Frame data and rendering

- Keep presentation mode in the resolved scene context so live playback,
  inspection, and recorded checkpoints use the same view. Clear cell
  backgrounds after composition for glyphs and outlines, and let the scene
  draw any brighter palette or geometric contour variant it provides.

- Use flat one-dimensional contiguous arrays for per-cell frame fields when that simplifies composition and improves locality; retain explicit rows/columns and coordinate conversion at API boundaries. NumPy supports flat arrays and reshaping views, so a 2D view can be exposed for debugging without requiring nested Python lists.
- Validate NumPy as the frame-data foundation with a small benchmark/prototype before expanding the API. It fits vectorized image and frame operations, but simple Python or pygame surfaces may be better for some sparse scene operations. Keep storage behind a frame abstraction so this choice can be revised based on measurements.
- The initial frame representation needs character/glyph identity, foreground/background color data, and coverage/opacity; exact dtypes and channel layout are an implementation decision to validate with a prototype.
- Keep simulation data separate from rendered frame data. Renderers consume a composed frame rather than owning scene behavior.
- The pygame backend displays the same final frame representation used by inspection and export.
- Text inspection should expose the actual character grid; image inspection should save a view of the frame for visual debugging.
- Expose grid and pixel dimensions and font settings. Support configurable sampling and alpha coverage for subcell movement. Favor a stable glyph in smooth strokes so quantized direction changes do not flicker.
- Use colored cells when physical cell dimensions fall below the configurable glyph rendering threshold. Retain the full logical character grid for scene state and text output.
- Define a global default glyph ramp/character set for density mapping, with a per-scene override when a scene needs a different look. A glyph ramp is an ordered set of characters from visually sparse/light to dense/dark (starter default: `" .:-=+*#@"`; character ink density depends on the selected font). Raw cell characters remain explicitly controllable by scene code.
- Support direct per-cell edits and sampled math fields as alternatives to primitives. A field can use ordered dithering, and a scene can select or animate explicit glyphs independently. Still-image conversion shares glyph quantization and adds luminance weighting and contrast normalization. Edge-aware glyph selection remains an extension.
- Cache glyph surfaces. Evaluate a pre-rendered glyph texture atlas for pygame display and export if profiling shows font rendering is material; avoid rendering each character from a font on every frame.

### Effects and particles

- Effects are modular components with typed configuration and a defined update/render/composition boundary.
- A reusable particle system should support common particles (position, velocity, lifetime, appearance, and optional acceleration) and be usable for glitter, sparks, rain, bubbles, and similar effects.
- Trails and ripples may need frame history or a field simulation; they should build on shared effect/frame interfaces where practical rather than being forced into the basic particle model.
- Provide separate optional transforms for glow, haze, blur, trails, ripples, and glitter. Scene authors can attach any same-grid callable that preserves its input. Effects with history or time receive it explicitly.
- Effects should be deterministic under a scene-controlled random seed when rendering/export needs repeatability.

### Input and interactive playback

- Normalize pygame input into framework-level events before delivering them to a scene, so scene behavior is not tightly coupled to the pygame event API.
- Use pygame for the initial viewer and event loop; it is already the display/rendering dependency and provides windowing, input, and surface operations suited to this project. Keep the viewer boundary replaceable if later needs justify another toolkit.
- The viewer supports continuous play, pause, explicit restart, scene switching, help, and recording. Export duration only applies to clips.
- Provide left, middle, and right button press, hold, release, and click, plus hover and leave. Pass keyboard down/up and modifiers to scenes. Keep custom event types open to scene and application code.
- Keep viewport size in pixels independent of ASCII rows and columns. The logical grid may exceed the raster dimensions; the backend downsamples for display. Resizing sends explicit messages and preserves scene time and model.
- Make continuous preview the default, with an optional timed repeat. For seamless loops, overlap the end with a fresh opening using configurable sine, linear, or smoothstep easing. Allow a hard cut for already-periodic scenes. The clip loop option is independent of preview repeat.
- Scene input should affect model state through normalized messages (for example, pointer position, hover coordinates, click-triggered ripple) without coupling scene code to pygame or changing the renderer contract.
- Scene scripts can enable or disable input handling as their own state changes. The runtime routes messages consistently; the scene decides whether to act on them.
- Offline export is driven by deterministic scene time and optional scripted messages. Live recording captures what the interactive viewer renders, including interactive changes; export should not silently invent user input.

### Export and command line

- Offline export evaluates the scene at fixed timestamps for the requested duration and FPS. It should not depend on the viewer's real-time frame rate.
- MP4 is the primary video target. FFmpeg is an external runtime executable; the Python wrapper alone does not supply the encoder binary.
- A Typer command-line interface should select a scene script and accept output path, dimensions, FPS, duration, cell size, glyph ramp/character set, color mode, and relevant export settings. Command-line options are sufficient initially; scene construction stays in Python.
- Use Pydantic for validation of external/settings data where it provides value (such as CLI/export settings or future presets); do not require Pydantic models for ordinary in-process scene construction.
- Resolve settings from defaults, environment variables, and CLI options in a documented order; explicit CLI options override environment values.
- The same scene factory and runtime should be callable from viewer and CLI. Keep JSON optional and limited to settings/presets if later useful, never required to define a scene.
- Separate recording from preview drawing. Keep state checkpoints on input, resize, and transport changes. Regenerate each output frame on the fixed FPS timeline and rasterize it at export size. Provide an explicit presented-frame recorder for integrations that need literal preview capture.
- Preserve export color with configurable x264 CRF and preset. The encoder receives frames at one pixel size and frame rate even when the recording includes several cell grids.
- Export should report progress and preserve a useful intermediate frame/debug path when encoding fails.

## Proposed package organization

Exact filenames can change as the public API becomes clearer, but responsibilities should remain separated:

```text
src/ascii_animation/
  core/          model/update/view, scene lifecycle, clock, object, layer, event, and frame contracts
  graphics/      drawing primitives, glyph/color ramps, composition
  effects/       effect interfaces and optional effect implementations
  particles/     particle data, emitters, and particle system
  backends/      pygame display and frame/image output
  export/        fixed-time rendering and FFmpeg video encoding
  viewer/        pygame playback, recording controls, and scene selection UI
  cli/           Typer command-line entry points and environment configuration
scenes/          discoverable scene directories with local helpers and assets
tests/           focused tests for contracts and deterministic behavior
```

Avoid splitting code into modules without a clear responsibility or introducing abstractions before a real scene needs them. Keep the user-facing API small and stable; internal implementations can evolve behind it.

## Engineering principles

- Follow single responsibility: simulation, composition, effects, display, and encoding should not be entangled.
- Follow open/closed design where it improves extension: new scenes, effects, blend modes, and output backends should usually be addable without rewriting the core.
- Prefer composition and small typed protocols/base contracts over deep inheritance trees.
- Apply Elm Architecture at the scene/runtime boundary: model is state, messages are events, update is the transition, view describes output, and commands represent side effects.
- Use explicit units, coordinate conventions, ownership, and update order.
- Keep time and randomness controllable for reproducible offline output.
- Use strict static typing and explicit types for public APIs and core data.
- Use a formatter, linter, import sorting, type checker, and spelling check, configured in `pyproject.toml` and documented in `AGENTS.md`.
- Use `structlog` for diagnostics outside the per-cell/per-frame render path. Default to JSON structured logs, with a centralized one-line choice for human-readable text logs. Never emit routine logs from inner rendering loops.
- Name and document meaningful constants instead of embedding unexplained numeric values. Small conventional factors (such as 0.5) can remain inline when their meaning is clear; unexplained coordinates, durations, thresholds, or effect strengths should have descriptive names.
- Add a tracked pre-commit configuration and setup instructions for formatting, linting, and typing. Keep the hook fast and provide a documented command to run the full checks.
- Add tests for behavior and contracts as they are implemented; prioritize composition, time determinism, and export frame sequencing.
- Document how to create an animation, attach an effect, run the viewer, inspect a frame, and export a video.
- Use conventional commit messages when creating commits.

## Decisions recorded

- Use pygame for the initial viewer and event loop.
- Keep the engine's spatial model 2D; scenes can use math or projections to create 3D-looking output.
- Discover trusted local Python scenes from a project-root `scenes/` directory by default. Make the location configurable.
- Use CLI options for rendering/export. Keep scene definitions in Python; JSON is optional for settings/presets only.
- Support interactive recording with start, pause/resume, stop, and export. Keep replay checkpoints in memory.
- Keep Python 3.14 as the minimum supported version.
- Store character, foreground/background color, foreground/background opacity, and blending information per cell/layer as appropriate.
- Use a global configurable glyph ramp with optional per-scene overrides. The default ramp is `" .:-=+*#@"`, ordered from low ink density to high ink density for a typical monospace font; allow future font-aware calibration.
- Configure through environment variables as well as CLI options; CLI options override environment values.
- Use `structlog` JSON output by default, with a centralized one-line choice for text output. Keep logs out of the frame-rendering hot path.
- Use a tracked pre-commit configuration and document its installation.
- Use descriptive named constants for meaningful tunable values. Use PEP 8 comments to capture non-obvious assumptions and reasoning, and `@override` for scene methods implementing the public interface.

## Not in the first milestone

- Video-to-ASCII conversion.
- A full 3D renderer or physics engine (scene-authored 2D projections remain in scope).
- A comprehensive effect catalog before the effect API is validated.
- A visual scene editor or required scene serialization format.
- Platform-specific packaging/distribution of a desktop application.


## Resolution independent authoring and presentation

- Map authored geometry through a design extent. Increasing grid density should preserve positions and sizes in the viewport while providing more samples. Retain direct cell access for scenes that deliberately use a discrete grid. Keep the preview aspect ratio through window resizing, fullscreen, and HUD changes.
- Support text sizing independent of the baseline cell glyph, with foreground and background color, emphasis, alignment, padding, and optional borders. Keep plain text inspection as a grid of glyph origins.
- Expose the current grid and speed in the viewer. Provide separate HUD visibility and fullscreen toggles, and playback rate controls with a configurable step. Preserve the chosen rate in recording checkpoints while keeping export FPS fixed and configurable.
- Resolve engine defaults, scene defaults, environment variables, and explicit CLI or viewer settings in that order. Let scripts validate arbitrary user-provided scene values and register named easing functions.
- Support noninteractive inspection and export with optional timestamped inputs. Refuse to open the viewer when noninteractive mode is set.
- Allow built-in effects to target foreground, background, or both. A foreground-only glow uses neighboring low-opacity glyphs. Embers uses foreground effects so the night backdrop stays intact.

## Shared scene authoring APIs

- Make RGBA colors reusable across scenes through named swatches, hex and HSL/HSV conversion, opacity and color transforms, and scalar or vectorized gradients. Keep the RGB and alpha planes separate inside the framebuffer.
- Give scenes an immutable random source derived from the configuration seed. Key streams by subsystem, object, or event so inspection and extra draws do not advance simulation randomness.
- Provide generic glyph sprites, eased keyframes and time cues, and 2D camera transforms. Offer point projection and a cell depth buffer for perspective scenes while keeping world geometry, surfaces, and lighting scene-owned.
- Include a math-only example that evaluates two radial waves over a 2D NumPy grid. It uses color and glyph quantization directly and demonstrates how field-based animation fits the same pipeline as geometry.
- Maintain a dedicated scene-author agent guide and runnable usage examples as the public library grows.

## Image conversion and assets

- Use Pillow to decode a still image and shared options to fit it to an aspect-correct cell grid. Map image channels to glyph intensity with optional normalization, brightness, contrast, gamma, inversion, and dithering. Support source colors, fixed ink, custom palettes, and separate foreground and background opacity.
- Expose conversion both as a headless CLI and as an immutable texture loader. Cache disk-backed conversions by path and options. Keep decoder work in scene setup, so rendering only positions, scales, and composites textures.
- Export plain glyph grids, truecolor ANSI, and transparent or matted PNGs from the same texture. A scene uses the existing layer model and compositor.
- Use named scene folders with a `scene.py` entry point, isolated relative imports, and scene-relative asset resolution. Continue accepting legacy single-file scenes.

## Scene packages and playback feedback

- Bundle scene code and assets without a global working-directory change. Expose the resolved scene directory and separate path helpers for general package data and the `assets/` directory.
- Keep a runnable starter package and a complete asset-driven example. Give agents a scene-author guide with explicit discover, inspect, and export commands.
- Show repeat playhead and total source duration, applied overlap, effective repeat period, and measured preview FPS. Expose a configurable fade adjustment step and carry live changes through recording checkpoints.

## Choreography, composition, and review

- Use pure clips for delays, sequencing, simultaneous tracks, easing, and repetition. Scene state and the simulation clock remain the authoritative sources for time and interaction.
- Give texture objects local position, scale, rotation, and pivot. Compose parent and child transforms before rasterizing character cells. Keep object trees optional beside direct drawing and shape primitives.
- Make rectangle, circle, and custom coverage fields reusable as opt-in layer masks. Animate coverage with clips to build wipes and dissolves. The existing output crossfade controls the repeat seam.
- Provide typography helpers for progressive reveal, word wrapping, alignment, and horizontal color gradients. Keep animation text and timing in scenes.
- Use headless contact sheets to compare representative renders at selected times or frame numbers. Keep individual image and text inspection for closer debugging, and share input replays between both inspection tools.
- Revisit audio and additional transition presets when a scene requires them.

## Rendering follow-ups

Start with a scene and a visible issue or performance target. For example,
“The pond scene’s ripples flicker in motion. Use this checklist to diagnose
the issue and make the smallest change that fixes it.”

- Add opt-in half-block or Braille rendering when a scene needs more detail. Keep standard ASCII as the default and provide a fallback for missing glyphs.
- Calibrate glyph density for the selected font. Check adjacent frames for flicker in moving gradients and edges.
- Profile a representative scene at preview and export resolutions. Measure simulation, compositing, and glyph drawing separately.
- Optimize the measured bottleneck. Consider static layer caching, a glyph atlas, or dirty regions. Give preview and export separate quality controls if preview needs to trade detail for speed.
- Compare before-and-after timings and inspect PNGs, text frames, and a short MP4. Document any new settings.
