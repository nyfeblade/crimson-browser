# Crimson Phase 4 — Track 05: WPT Layout Engine & Chromium Rect Parity

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t05-layout` (branch `swarm/t05-layout`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t05-layout`
- You OWN ONLY: `pkg/layout/**`
- NEVER touch any file outside `pkg/layout/**`. Keep `caps: []` and zero `unsafe`, preserving all existing public fields/APIs used by `pkg/paint` and `pkg/engine`.

## Mission: Real-Site Layout Accuracy Matching Chrome
Read `AGENTS.md` and `pkg/layout/src/*`.
1. **CSS Grid L2:** `grid-template-areas` + `grid-area` placement, implicit auto-tracks (`grid-auto-rows`/`grid-auto-columns`), `align-items`/`justify-items`/`place-items` cell alignment, dense auto-placement, intrinsic `min-content`/`max-content` sizing.
2. **Flexbox WPT edge cases:** Column flex (`flex-direction: column` with `flex-grow`/`shrink`/`wrap`), baseline alignment, min-size clamping (`min-width: auto`), percentage flex-basis, nested flex inside grid/table.
3. **Tables & Scrollable Containers:** Proper automatic column-width distribution (intrinsic min/max content widths per HTML table algorithm), `rowspan` + `colspan` occupancy, `border-collapse: collapse`, inner scrollable boxes (`overflow: auto|scroll` recording `scroll_height`/`scroll_width`), `get_bounding_client_rect(node_id)` API, and caret/text-hit offset helper (`hit_text_offset(x, y)`) for text selection!
4. Add 25+ WPT-inspired layout tests in `pkg/layout/src/layout_tests.blood` and validate against `tools/oracle/oracle.py diff-chromium`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t05-layout
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t05-layout
blood lint --db /tmp/crimson-t05-layout
```
