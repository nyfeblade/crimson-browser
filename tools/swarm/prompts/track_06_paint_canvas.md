# Crimson Phase 4 — Track 06: High-Speed Compositor, Effects & HTML5 Canvas2D

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t06-paint-canvas` (branch `swarm/t06-paint-canvas`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t06-paint-canvas`
- You OWN ONLY: `pkg/paint/**` and `pkg/canvas/**`
- NEVER touch any file outside `pkg/paint/**` and `pkg/canvas/**`. Keep `caps: []`, zero `unsafe`, and preserve **0 heap allocations per warmed frame**!

## Mission: Insanely Fast 240 FPS Compositor & Full HTML5 Canvas2D
Read `AGENTS.md`, `pkg/paint/src/*`, and `pkg/canvas/src/*`.
1. **`pkg/paint`:**
   - Dirty-rect / tile-based damage culling (`rasterize_dirty_rect`) so scrolling and hover highlights only re-rasterize changed bands (pushing 2× Retina scroll to **< 1 ms / 1,000 FPS**!).
   - Multi-stop linear & radial gradients, dashed/dotted borders, `box-shadow: inset`, fast 2-pass separable box-blur for CSS `filter: blur(...)` / `backdrop-filter`, rounded clip masks (`overflow: hidden` with `border-radius`!), and native form control widgets (clean modern text inputs, checkboxes with checkmarks, radio dots, buttons, select carets).
2. **`pkg/canvas`:**
   - Complete `CanvasRenderingContext2D` paths: `quadratic_curve_to`, `bezier_curve_to`, `arc`, `ellipse`, `rect`, `round_rect`, `close_path`, non-zero & even-odd scanline polygon `fill()`, thick antialiased `stroke()` with line caps/joins, 2D affine transform matrix (`scale`/`rotate`/`translate`/`transform`), `linear_gradient`, `clip`, `draw_image`, `get_image_data`/`put_image_data`, and `fill_text`.
3. Add 20+ tests across `pkg/paint` and `pkg/canvas` (verifying 0-alloc invariant + RGBA8/BGRA8 parity!).

## Commit Gate
```sh
blood check --db /tmp/crimson-t06-paint-canvas
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t06-paint-canvas
blood lint --db /tmp/crimson-t06-paint-canvas
```
