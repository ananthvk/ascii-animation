# Repository Guide for Coding Agents

## Project intent

This repository builds a reusable Python framework for interactive and exported ASCII animations. Read [PLAN.md](PLAN.md) before making architectural changes. Resume implementation from [STEPS.md](STEPS.md), mark completed steps there, and commit each completed milestone with a conventional commit message. Read [DOCS.md](DOCS.md) for the runtime and scene contracts. The engine is the product; example animations are consumers of its public API.

Keep scene definitions as ordinary Python modules/classes. Do not introduce a required JSON scene format. New scenes should be discoverable from the project-root `scenes/` directory by default, or a configured alternative, without editing engine or viewer internals.

## If you want to create a scene

Read [AGENTS_USER.md](AGENTS_USER.md) first. Copy the [scene template](scenes/_template/scene.py)
into a named scene folder, or use [Moon Drift](scenes/moon_drift/scene.py) to see how
local helper modules and image assets fit together. Start by editing the scene
package and use the headless commands in the author guide to verify it.

## Architecture requirements

- Follow Elm Architecture at the scene/runtime boundary:
  - **Model** owns scene state.
  - **Message** represents time ticks, lifecycle events, normalized input, and other events.
  - **Update** maps a model and message to the next model plus optional commands/effects.
  - **View** maps model state to a renderable description and does not mutate the model.
  - Side effects are explicit commands/subscriptions handled by the runtime.
- Use a 2D layer model. Scene code may use formulas or 3D projections to produce 2D content; do not add a general-purpose 3D engine without a concrete need and an update to the plan.
- Keep simulation, scene view, layer composition, effects, input adaptation, pygame display, recording, and video encoding in separate responsibilities.
- Make layers ordered and compositing rules explicit. Effects are optional components, not hidden behavior in the renderer.
- Put reusable 2D rasterization primitives (lines, paths/curves, and shapes) in the graphics layer. Scene scripts provide their own math, geometry, timing, and behavior; do not add scene-specific formulas to core graphics code.
- Route pygame events through typed scene messages. Keep button gestures, key down/up, grid and viewport resizing, and scene help backend independent. Live scenes keep their model and clock across resizing. Continuous playback is the default. Repeat preview and clip looping are independent controls.
- Author three presentation modes for new scenes. Use `Context.display_mode` to select colored cells, vivid foreground glyphs on empty cells, or contour strokes with empty interiors and backgrounds. Set `Scene.supports_outline = True` when the scene draws its outline variant. The engine owns the **F** shortcut and the **Mode** toolbar button.
- Share the Pillow image converter between the CLI and the texture API. Decode and convert assets during scene configuration or initialization. Keep textures immutable across model checkpoints, and use `stamp` when drawing them. Resolve packaged assets through `Scene.asset_path()` during setup. Keep CLI-supplied external paths explicit.
- Write math fields and individual glyph changes to the logical cell buffers. Use opt-in dithering when mapping brightness to characters; explicit glyphs retain their identity.
- Keep simulation ticks, viewer presentation, and output frame rate independent. Replay recordings from model checkpoints so presentation delays do not get baked into MP4s. Treat scene model values, shared arrays, and scene instances as immutable across updates. Use `Context.random` to derive seeded streams. Keep event counts and seeds in immutable model state.
- Allow cell grids to exceed pixel dimensions and keep pointer mapping tied to the actual raster geometry. Use configurable subcell coverage where smooth motion matters, with unchanged glyph identity across positions.
- Sample reusable animation clips from model time in the view. Keep child transforms local, and use masks as explicit layer effects.
- Keep authored geometry and particle motion in design units using `Context.layout`. Use explicit cell coordinates for simulations whose behavior depends on the grid. For overlay text, use `TextStyle` and sized glyphs.
- Resolve config in order from engine defaults to scene defaults, environment, and explicit CLI values. Use `Scene.configure` for typed scene-specific options and `Scene.easing_functions` for named pure curves. Do not start the viewer in noninteractive mode.
- Use flat contiguous arrays for per-cell storage when suitable. Access them through typed frame abstractions; do not spread array layout assumptions throughout scene code. Benchmark NumPy against simpler alternatives for relevant workloads before cementing low-level details.
- Provide a default glyph ramp (`" .:-=+*#@"`) ordered from sparse/light to dense/dark for typical monospace fonts, and allow scenes to override it. Glyph density varies by font; keep raw scene-authored characters independent of luminance mapping.
- Keep the renderer backend replaceable. Cache glyph surfaces, and introduce a glyph atlas if profiling supports it.
- Treat examples as executable trusted Python code. Provide clear errors when a script fails to import or does not meet the scene protocol.
- Support environment variables for user-facing configuration. Document names and precedence; explicit CLI options override environment variables.
- Use `structlog` for diagnostics outside rendering hot loops. Configure JSON output by default and keep the text/JSON choice in one centralized setting.
- Use descriptive named constants for meaningful tunable values. Self-explanatory literals such as `0.5` are fine; unexplained coordinates, durations, thresholds, or effect strengths need names and units.

## Extending the project

### Add a scene

1. Create `scenes/<name>/scene.py` with a zero-argument `create_scene()` factory. Put local helpers beside it and bundled assets in `assets/`.
2. Implement the scene factory/protocol and Elm Architecture model, messages, update, view, and optional commands.
3. Keep scene-specific math and object behavior in the scene or reusable scene components; do not add scene-specific branches to the core renderer.
4. Add focused tests when the scene demonstrates reusable engine behavior or deterministic transitions.
5. Verify all three modes through the viewer and the text/image frame inspection tools. Check that glyph-only colors stay bright and saturated on black, and that outlines still convey the scene's shapes and motion.

### Add an effect

1. Put the effect in its own module under `src/ascii_animation/effects/` or `particles/` as appropriate.
2. Define its scope (object, layer, or frame), input/output data, update order, and time behavior explicitly.
3. Keep it opt-in and configurable with typed settings. Return a same-sized frame and leave input buffers untouched. Custom effects can be defined in a scene file. Expose foreground, background, and combined channels for built-ins and preserve untouched planes. Keep any frame history explicit so skipped draws do not change export output.
4. Add deterministic tests for its model/update or frame transformation.

### Add an output backend or exporter

Consume the public frame representation. Do not reimplement scene simulation or mutate scene models from an output backend. Keep encoding separate from frame generation/capture.

## Code quality

- Use Python 3.14 features only; the package minimum is Python 3.14 unless the plan is deliberately revised.
- Use Typer for the CLI and Pydantic to validate settings/configuration at external boundaries when useful; do not make scene authors construct unnecessary validation models. Use `structlog` for application logs; never log from per-cell or per-pixel loops.
- Add type annotations to public APIs and core implementation. Configure and pass strict type checking.
- Use the configured formatter, linter, import sorter, type checker, and spelling checker. Avoid suppressions; when necessary, scope them narrowly and explain why.
- Keep functions and classes focused, names concrete, and public APIs small. Prefer composition and typed protocols over deep inheritance.
- Follow SRP and OCP where they clarify responsibilities and extension points; do not add abstractions without a concrete use.
- Give each class, dataclass, and function a concise docstring. Follow PEP 8 for additional comments that explain intent, assumptions, or pitfalls. Prefer `@override` on scene interface methods and use decorators for their actual language behavior. Let names and types explain straightforward code.
- Use conventional commit messages.
- Add focused tests for stable math, frame/composition contracts, and reproducible timing where they prevent regressions. Do not add brittle snapshots or chase coverage metrics. Run relevant tests when requested or when needed to verify an implementation milestone, and report what was run.

## Developer commands and hooks

Keep the canonical format, lint, typecheck, test, spelling, and aggregate check commands documented in `pyproject.toml` and the README once configured. Use Ruff for formatting/lint/import sorting where possible, and strict mypy for typing unless implementation constraints require a documented alternative.

Add a tracked pre-commit configuration and document how to install its local Git hook. It should run fast formatting/lint/type checks before commit. Keep the full check command available separately. Do not claim a hook is active unless its setup has been completed in the working clone.

## Debugging workflow

The framework should provide agent-friendly inspection commands/tools that can:

- dump a selected frame as plain text characters;
- save the rendered frame as an image;
- render a chosen frame/time without launching the interactive viewer;
- compare timestamps or output frame numbers with the headless `contact-sheet` command;
- optionally create a short diagnostic clip or frame sequence for inspection.

When creating or revising an animation, inspect both the character output and rendered image at representative timestamps, then adjust the scene and inspect again. Save diagnostic renders to a local ignored output location. This visual iteration is a required workflow for scene authoring once the engine tools exist.

## Documentation and privacy

- At the end of each change, update the affected Markdown docs. Keep README commands, PLAN.md decisions, STEPS.md checkpoints, and the developer and author guides current. Update DOCS.md with usage examples for new or changed public types and functions. Update this file and AGENTS_USER.md when workflow or authoring guidance changes.
- Keep this guide focused on this repository's intended architecture and workflow.
- Do not add local reference material, its paths, or its project names to tracked documentation or source files.
