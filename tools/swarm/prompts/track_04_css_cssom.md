# Crimson Phase 4 — Track 04: CSS Cascade L5, Modern Color & CSSOM

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t04-css-cssom` (branch `swarm/t04-css-cssom`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t04-css-cssom`
- You OWN ONLY: `pkg/css/**` and `pkg/cssom/**`
- NEVER touch any file outside `pkg/css/**` and `pkg/cssom/**`. Keep `caps: []` and `ComputedStyle` `@derive(Copy, Eq, Show)` with backwards-compatible defaults!

## Mission: WPT-Grade Modern CSS Engine
Read `AGENTS.md`, `pkg/css/src/*`, and `pkg/cssom/src/*`.
1. **`pkg/css`:** True `@layer` cascade ordering (layered vs unlayered priority), CSS Nesting (`&` parent selector desugaring), `@supports (prop: val)` feature queries, `@container` size queries, `:has(...)` relational pseudo-class, `:nth-child(An+B of S)`, `:nth-of-type`/`:first-of-type`/`:last-of-type`, `::before`/`::after` pseudo-element content rules, CSS Color 4 (`oklch()`, `oklab()`, `lab()`, `lch()`, `hwb()`, `color-mix(in srgb, ...)`), `background-image` multi-stop linear/radial gradients, `filter` (`blur`, `brightness`, `grayscale`, `opacity`), `transition`/`animation` declarations, `writing-mode`, `direction`, `cursor`, `pointer-events`, `user-select`.
2. **`pkg/cssom`:** Complete `getComputedStyle` coverage (all layout/color/typography/border/flex/grid properties), `@keyframes` rule parser + cubic-bezier/linear keyframe interpolator at `t in [0, 1]`, full `@font-face` descriptor parser (`unicode-range`, `font-display`, multi-src fallback list), stylesheet rule mutation helpers (`insertRule`/`deleteRule`).
3. Add 30+ WPT-derived tests across `pkg/css` and `pkg/cssom`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t04-css-cssom
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t04-css-cssom
blood lint --db /tmp/crimson-t04-css-cssom
```
