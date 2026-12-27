# Crimson Phase 4 — Track 11: Daily-Driver Human Desktop Browser & Visual DevTools

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t11-browser-devtools` (branch `swarm/t11-browser-devtools`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t11-browser-devtools`
- You OWN ONLY: `pkg/devtools/**` and `apps/crimson-browser/**`
- NEVER touch any file outside `pkg/devtools/**` and `apps/crimson-browser/**`. Keep `pkg/devtools` strictly `caps: []`!

## Mission: Make Crimson genuinely enjoyable for humans every day on macOS, Linux & Windows
Read `AGENTS.md`, `pkg/devtools/src/*`, and `apps/crimson-browser/src/main.blood`.
1. **Interactive Human UX in `apps/crimson-browser`:**
   - **Find-in-Page (`Cmd/Ctrl+F`)** bar highlighting/jumping to matches on the page!
   - **Zoom (`Cmd/Ctrl++`, `Cmd/Ctrl+-`, `Cmd/Ctrl+0`)** smoothly scaling page zoom (`0.5x`–`2.5x`) independently of display DPI!
   - **Bookmarks Bar & History Panel:** one-click star bookmark button, quick-access bookmarks strip (pre-seeded with clean links), and full session history viewer!
   - **Reader Mode Toggle:** one-click clean reading view using `crimson.extract.extract_article` rendered in crisp Crimson typography!
   - **Omnibox Search:** typing non-URL text into the address bar automatically searches cleanly instead of failing DNS!
   - **Live Visual DevTools Drawer (tabbed):** switch cleanly between **Elements** (powered by `crimson.devtools.build_dom_tree_rows`), **Console** (live JS REPL input evaluating inside `crimson.js`!), **Network** (live cache hit/miss & cookie stats), and **Performance** (live frame render µs & memory/cache telemetry!).
2. **`pkg/devtools`:** Full Elements tree search/filter, Computed Styles inspector rows, Box Model formatter, Console REPL history, and Network request waterfall entries + 15+ unit tests.

## Commit Gate
```sh
blood check --db /tmp/crimson-t11-browser-devtools
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t11-browser-devtools
blood lint --db /tmp/crimson-t11-browser-devtools
blood build apps/crimson-browser --release --db /tmp/crimson-t11-browser-devtools -o /tmp/crimson-browser-t11
```
