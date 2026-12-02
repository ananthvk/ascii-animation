# Implementation Steps

This checklist is the continuation point for implementation. Update it as work lands. Keep completed items checked and add discoveries or changed decisions below the relevant task before moving on.

## Milestone 1: Core frame and scene contracts

- [x] Inspect the existing package metadata and available local toolchain; retain Python 3.14 support (Python 3.14.7, project dependencies available, and FFmpeg present).
- [x] Configure project metadata and development commands for Ruff, strict mypy, pytest, Typer, Pydantic settings, and structlog; ensure lockfile matches metadata.
- [x] Define typed frame settings and a flat NumPy-backed frame with character, foreground/background RGB, foreground/background opacity, and dimensions.
- [x] Define ordered layers and explicit source-over compositing, including independent character/foreground/background coverage behavior. Add a small set of blend modes only where semantics are clear.
- [x] Define the Elm-style scene contract: model, typed messages, update, view, and explicit commands/effects; include lifecycle, tick, pointer, hover, click, and key events.
- [x] Add focused pytest coverage for frame indexing, opacity/compositing (runtime determinism verified with the example in milestone 3).

## Milestone 2: Drawing and inspectable sample scene

- [x] Implement reusable line, polyline, sampled parametric curve, quadratic/cubic Bezier, circle/ellipse, rectangle, and polygon rasterization APIs as needed for the sample.
- [x] Map line direction and style to ASCII glyphs while preserving per-cell styling; use the configurable default glyph ramp where density mapping applies.
- [x] Add a discoverable `scenes/` sine-wave scene authored only against the public framework API.
- [x] Add frame-to-text and frame-to-image inspection commands, including an explicit timestamp/frame selector.
- [x] Render representative sample timestamps; inspect both text and images, correct glyph mapping/layout/colors, and repeat until output is legible.

## Milestone 3: Display and export

- [x] Build a pygame display backend with cached glyph surfaces; retain the cache (cold/warm both about 2.2 ms on the sample, so defer an atlas).
- [x] Add deterministic fixed-time frame generation shared by viewer and exporter.
- [x] Add FFmpeg MP4 export from captured/rendered frames with configurable resolution, FPS, duration, cell dimensions, glyph ramp, and color options.
- [x] Add a Typer CLI for listing/discovering scenes, rendering/exporting, and inspecting frames.
- [x] Add environment-variable configuration for all user-facing settings, document names and precedence, and ensure explicit CLI values override environment values.
- [x] Add focused pytest coverage for curve rasterization, deterministic frame timestamps, and export frame sequencing where stable.

## Milestone 4: Interactive viewer and recording

- [x] Build the pygame viewer and CLI entry point with play/pause, restart, previous/next scene, and scene input dispatch through framework messages.
- [x] Implement start, pause/resume, stop, and export recording controls. Keep recorded frames in memory initially and expose a memory estimate/clear recording behavior.
- [x] Let scene model state control whether it reacts to user input and support progressive scene construction through tick messages.
- [x] Inspect the viewer screenshot and exercise click handling and recording with SDL dummy input.

## Milestone 5: Effects, docs, and developer workflow

- [x] Add one attachable effect and a small reusable particle system demonstration, keeping effects optional and separate from core composition.
- [x] Configure structlog JSON output by default with a centralized text-rendering switch; keep logging out of frame/pixel loops.
- [x] Add tracked pre-commit configuration and setup instructions for formatting, linting, and strict typing.
- [x] Document installation, architecture, scene authoring, commands, environment variables, viewer controls, debugging/inspection, recording, and MP4 export in README/docs and AGENTS.md.
- [x] Run relevant checks (format/lint/typecheck and targeted pytest) and fix findings.
- [x] Review the final diff and ensure no local reference material or identifying details were added to tracked files.

## Later, outside the initial implementation

- [ ] Add video-to-ASCII conversion using the shared image pipeline.
- [ ] Explore edge-aware glyph selection for media conversion.
- [ ] Revisit disk-backed recording only if actual workloads justify it.

## Decisions and implementation notes

- Frame and scene implementation should keep the Elm Architecture boundary and use scene-authored Python modules in the project-root `scenes/` directory by default.
- The first scene should be a sine wave so it exercises curve drawing with minimal scene-specific machinery.
- Keep tests focused on stable math and core contracts; do not optimize for coverage metrics or add brittle screenshot snapshots.
- Use descriptive named constants for meaningful tunable values. Avoid unexplained numeric literals.
- Keep this file current as each milestone/task completes so another run can resume without reconstructing context.

## Initial version verification

- `uv run --locked task check` passed formatting, lint, strict mypy, spelling, and seven pytest cases.
- Inspected PNG and text output at representative times in both scenes and a frame decoded from the sine wave MP4. FFprobe confirmed 120 frames at 960 × 540 and 30 FPS.
- Exercised scene switching, pointer messages, playback pause, recording controls, offline export, and recording export through SDL dummy video. The recording was encoded at 1280 × 720 from the 960 × 540 viewer.
- The initial viewer encodes synchronously. Recording is memory backed and the final character grid resolves to one glyph per cell.
- Wrapper and input setup remain separate from scene code. For visual checks or new scenes, see the command examples in the README.

## Milestone 6: Live controls and scene messages

- [x] Keep live play continuous. Translate keyboard and pointer press, hold, release, click, and hover into scene messages.
- [x] Add scene help and live grid controls with resize events. Keep the simulation model and playback clock across viewport changes.
- [x] Check live recording and fresh export with grid changes, then test the viewer with SDL input.

## Milestone 7: Direct drawing, built-in effects, and authoring docs

- [x] Add direct intensity and glyph animation helpers with optional ordered dithering.
- [x] Add composable blur, haze, trails, ripples, and glitter helpers. Keep custom effects in ordinary Python.
- [x] Document contracts and assumptions in code and the authoring guide. Inspect generated previews and compare engine capabilities against the animation styles reviewed.

### Verification

- Live playback passed the export time limit without resetting. Scripted SDL input exercised click and hold, help, key presses, viewport resize, and a live grid change.
- FFprobe confirmed fixed 960 × 540 output for a recording captured across two grids, and 120 frames at 30 FPS for the dithered clip.
- Reviewed help and density screenshots and compared dithered and plain text and PNG renders. The documented scope distinguishes cell rendering from 3D projection, lighting, and asset preparation.
- The aggregate format, lint, type, spelling, and test checks passed with 17 focused tests.

## Milestone 8: Smooth and high density rendering

- [x] Replace quantized sine strokes with optional subcell coverage. Separate simulation, preview, and export rates.
- [x] Remove grid caps imposed by preview and export pixel sizes. Verify scaled preview and pointer mapping.

## Milestone 9: Looping and fixed rate recording

- [x] Add continuous and looping playback with configurable overlap and easing. Apply the same seam to fresh clips and recordings.
- [x] Replay recorded scene state and input at exact export timestamps. Exercise slow preview, resize, pause, and playback transitions.
- [x] Document settings and public classes and types. Inspect the new output and run focused checks.

### Verification

- Inspected classic and subcell sine previews, plus a 1,100 × 620 grid in a 960 × 540 viewport and at native export detail.
- Exported a four-second source with a half-second overlap. FFprobe reported 210 frames at 60 FPS, and decoded adjacent frames continued across the seam.
- Exercised the viewer with an 8 FPS preview and 30 FPS recording, changed grid and AA during capture, and enabled the clip seam independently. FFprobe reported 41 frames at 30 FPS, with 41 distinct decoded images.
- Format, lint, strict typing, spelling, and all 23 focused tests passed.

## Milestone 10: Resolution independent layout, text, and effects

- [x] Add design coordinates and use them for the bundled scenes, including interactive geometry.
- [x] Add per-block glyph size and terminal-style text layout.
- [x] Support foreground, background, and combined built-in effects. Keep Embers on foreground effects.
- [x] Compare previews across cell grids and output resolutions.

## Milestone 11: Scene settings, viewer controls, and headless operation

- [x] Resolve scene defaults, custom options and easing alongside CLI and environment settings.
- [x] Add HUD visibility, fullscreen, speed controls, and a noninteractive guard.
- [x] Document API definitions, update the guide and plan, and verify viewer and headless paths.

### Verification

- Compared the same Embers time at 720p on an 80 × 30 grid and 1080p on a 160 × 60 grid. The lantern, title, and particles keep their design framing.
- Exercised grid resizing, speed steps, HUD hiding, and fullscreen entry and exit in the pygame viewer. Verified that recording speed changes keep the output sample cadence.
- Checked scene-default, environment, and CLI precedence. Exported headlessly at 24 FPS with a named scene easing and replayed typed input in inspection.
- Verified concise docstrings on every class and function in source, scenes and tests. All 30 tests, type, format, lint, and spelling checks passed.

## Milestone 12: Shared color and deterministic random APIs

- [x] Add immutable RGBA colors, a named palette, hue and brightness transforms, and color gradients.
- [x] Accept RGBA ink while keeping existing RGB and alpha calls compatible.
- [x] Add seed-derived random streams and use them in Embers and Glitter.
- [x] Verify conversions, alpha handling, and replay-safe random sampling.

## Milestone 13: Scene authoring helpers and a math field

- [x] Add reusable sprites, keyframes and cues, and generic camera and depth helpers.
- [x] Build a vectorized 2D wave example directly from a mathematical field.
- [x] Document usage with examples and create the scene-author guide. Inspect the wave PNG, text grid, and exported clip.

### Verification

- Rendered and inspected the Interference PNG and text at 0.72 seconds and exported a four-second, 240-frame clip at 60 FPS. The uncompressed frame at four seconds matched time zero exactly.
- Inspected the bundled Embers and Sine Wave output after moving them onto the shared color and timing APIs.
- Loaded the complete AGENTS_USER.md example from a separate scenes directory and rendered it with the headless CLI.
- All 38 focused tests, strict typing, Ruff, formatting, and spelling checks passed.

## Milestone 14: Image conversion and reusable textures

- [x] Add Pillow image loading, grid fit and resampling, intensity mapping, glyph quantization, configurable palettes, and transparency.
- [x] Cache converted textures and make them reusable and scalable in scene layers.
- [x] Add headless image conversion to plain text, terminal color, and PNG through the same library API.
- [x] Verify transparent output, cache reuse, and scene placement. Document authoring and CLI usage while leaving scene directory discovery for the next revision.

### Verification

- Asciified a transparent image to plain text, truecolor ANSI, and an RGBA PNG. Inspected the glyph output and verified that transparent cells have zero alpha.
- Exercised a separate scene that loads the texture in setup and stamps it at changing positions and sizes. Inspected a frame and verified 30 frames at 30 FPS in the exported clip.
- The focused tests cover aspect-aware fit and crop, palette mapping, custom intensity mapping, both dithering paths, cache reuse, alpha preservation, and scaled compositing. All 46 tests and quality checks passed.

## Milestone 15: Scene packages and bundled textures

- [x] Discover folder-based scenes with relative Python imports and explicit scene asset paths.
- [x] Migrate bundled scenes and add a small package that moves a loaded image texture.
- [x] Verify package isolation, asset resolution from another working directory, and headless export.

## Milestone 16: Loop HUD and scene author workflow

- [x] Show loop playhead and total length, effective repeat period, and measured preview FPS.
- [x] Add live overlap controls and a configurable fade step. Verify that recording checkpoints retain fade changes.
- [x] Provide a scene template, update the scene author guide and engine docs, and inspect the new HUD and demo.

### Verification

- Exported the packaged Moon Drift scene from outside the checkout. FFprobe reported 180 frames at 30 FPS for its six-second orbit.
- Inspected Moon Drift as PNG and text and exercised the HUD with live fade adjustments. The HUD reported source duration, actual repeat period, and measured FPS.
- Copied the starter into a separate scene root and inspected it headlessly. Tests cover same-name package isolation, lazy relative imports, asset paths, and recorded fade changes. All 50 tests and code checks passed.

## Milestone 17: Composable animation and object trees

- [x] Add pure, composable clips for keyframes, sequences, parallel tracks, delays, easing, and repetition.
- [x] Draw reusable texture objects with local transforms, pivots, and inherited transforms.
- [x] Verify clip timing and transformed parent-child placement.

## Milestone 18: Reveals and headless visual review

- [x] Add custom, circle, and rectangle layer masks with optional feathering.
- [x] Add stable text reveals, wrapping, and gradient ink.
- [x] Add a headless contact sheet command and exercise the helpers in an authoring example.
- [x] Update public docs, author guidance, and the plan. Inspect representative output and run code checks.

### Verification

- Inspected a six-timestamp contact sheet plus a full-size PNG and text dump from a diagnostic scene. The scene exercises grouped transforms, a feathered reveal, and typewriter text with animated color.
- Exported the diagnostic scene to MP4. FFprobe reported 960 × 480 and 108 frames at 30 FPS.
- Verified that a scene outside the checkout passes strict typing against the public API. All 59 tests and repository checks passed.

## Bundled scene: Lotus Pond

- [x] Build a stationary monsoon pond with animated lotus plants, seeded rain,
  water ripples and reflections, and drifting mist.
- [x] Refine the scene across three passes of headless PNG, text, and contact
  sheet review. Verify the 24-second loop and export it at 30 FPS.
- [x] Add a foreground-only presentation with a live toggle and a scene
  option. Verify transparent cell backgrounds and longer rain strokes on a
  282 × 105 grid.

## Bundled scene: Moon Valley

- [x] Draw a fixed moonlit valley with procedural terrain, a meadow, and a
  split waterfall. Animate its pool, spray, mist, grass, and canopy edges.
- [x] Switch between colored cells and glyph-only ink with **F** or the
  `foreground_only` scene option.
- [x] Inspect PNGs, plain-text frames, and contact sheets across three passes.
  Verify the natural 24-second seam and export both modes at 30 FPS.
- [x] Lift glyph-only brightness and chroma on black and review the revised
  PNGs, contact sheet, and 30 FPS export.

## Bundled scene: Harbor Fireworks

- [x] Draw a procedural harbor, suspension bridge, and night skyline with
  animated reflections and five distinct firework burst shapes.
- [x] Add a natural 12-second show and seeded, pointer-aimed launches that
  remain active across the seam. Switch between colored cells and vivid
  foreground-only ink with **F** or the `foreground_only` scene option.
- [x] Review PNGs, text frames, and contact sheets across three passes,
  including scripted clicks. Verify the natural seam and export both modes.

## Shared display modes

- [x] Add a shared **Mode** button and **F** shortcut with Cells and Glyphs
  available for every scene. Keep authored palettes, startup preferences,
  and replayable mode changes.
- [x] Draw Fireworks contours, verify the three-mode cycle and exact loop,
  and inspect a 12-second Outline export.
- [x] Document three-mode scene authoring and link the side-by-side GIF
  previews to the bundled demo videos in the README.
- [x] Replace the Harbor Fireworks demo with a 15-second MP4 and matching
  looping GIF. Verify that each frame in the 0.5-second sine overlap
  matches its paired opening frame pixel for pixel.

## Bundled scene: Glasswater Aquarium

- [x] Draw a side-view aquarium with four kinds of fish, swaying plants,
  rising bubbles, and a 24-second ambient loop.
- [x] Add replayable click-to-feed behavior with staggered approaches,
  distinct feeding depths, and a gradual return to idle.
- [x] Use the shared display mode control and brighten the fish with
  saturated, bold ink in Glyphs mode.
- [x] Review color and glyph PNGs, text frames, and a scripted feeding
  contact sheet. Verify the loop seam and export at 30 FPS.
- [x] Add the 24-second MP4 and a looping GIF to the README gallery.

## Bundled scenes: Quiet loops

- [x] Add Tidal Lanterns, Zen Garden, Alpine Observatory, and Snowglobe.
  Each offers Cells, Glyphs, and Outline modes.
- [x] Inspect PNG and plain-text frames across the loops. Exercise the
  viewer's **F** shortcut with SDL's dummy display driver.
- [x] Export the four eight-second loops and add their MP4s and animated
  GIFs to the README gallery.
