# Crimson Multi-Agent Swarm Playbook

This playbook is designed for high-throughput parallel development across multiple AI coding providers (**Claude Code**, **Codex**, **Antigravity**) targeting **1B–3.5B processed tokens/day** without falling into the FastRender trap (architectural drift and regression thrashing).

---

## 1. Golden Rules for Parallel Agents

1. **One Package = One Active Writer Branch/Worktree.**
   Never let two agents concurrently edit files inside the same `pkg/<name>/`. Use separate git worktrees (`git worktree add ../wt-<track> -b track/<name>`) and separate Blood stores (`--db .blood/store-<track>`).
2. **Freeze `pkg/core` Contracts Before Parallel Bursts.**
   Any change to `crimson.core` public types (`NodeId`, `Rect`, `Color`, `Url`, `FontMetrics`) lands on `main` first as its own small PR, then tracks rebase.
3. **Monotonic Oracle Ratchet.**
   Every PR must pass:
   ```sh
   blood check
   blood test
   blood lint
   ```
   AND must **never decrease** any oracle score (`html5lib`, `Test262`, WPT CSS/Layout, golden PNG diffs).
4. **Keep Cache Hit Rates > 95%.**
   Pin `AGENTS.md`, `ARCHITECTURE.md`, and the target package's `blood map --sig` output in the stable system/repo prefix. Keep sessions long-lived per subsystem milestone rather than cold-starting on every tiny issue.

---

## 2. Provider & Workstream Sharding

### Track A — JavaScript Engine & GC (`pkg/js`)
* **Recommended Lead:** Claude Code (`claude-opus-5-6` / `claude-fable-5-2`)
* **Owned files:** `pkg/js/**`
* **Oracle:** Test262 suite (`tools/oracle/run_test262.py` → `crimson-cli --eval-js`)
* **Milestones:**
  1. Lexer + Recursive-Descent AST Parser (ES2023 syntax)
  2. Bytecode Compiler + Stack/Register VM + Closures/Upvalues
  3. Index-based Mark-and-Sweep GC (`ObjId` arena, zero `unsafe`)
  4. Built-ins: `Object`, `Array`, `String`, `Number`, `Math`, `JSON`, `Map`/`Set`/`WeakMap`, `Promise`/`async`/`await`, `Proxy`/`Reflect`, `RegExp`, `TypedArray`, ES Modules
  5. Target: **≥85% Test262 core language pass rate**

### Track B — CSS Engine & Layout (`pkg/css`, `pkg/layout`)
* **Recommended Lead:** Codex (`gpt-6.3-astra`)
* **Owned files:** `pkg/css/**`, `pkg/layout/**`
* **Oracle:** WPT CSS suites + `tools/oracle/diff_chromium.py` (layout-rect JSON diff against headless Chromium)
* **Milestones:**
  1. CSS Syntax L3 tokenizer/parser, `@media`, `@supports`, `@import`, custom properties (`--var`), `calc()`/`min()`/`max()`/`clamp()`
  2. Selectors L4 (`:is()`, `:where()`, `:has()`, `:nth-child()`, attribute selectors, combinators, pseudo-elements `::before`/`::after`)
  3. Block & Inline Formatting Contexts (BFC/IFC), margin collapsing, line breaking, inline-block
  4. **Flexbox** (full CSS Flexible Box Level 1 algorithm)
  5. **CSS Grid** (CSS Grid Layout Level 1), Floats, Positioning (`relative`/`absolute`/`fixed`/`sticky`), Tables

### Track C — HTML5, DOM, Paint & Browser UX (`pkg/html`, `pkg/dom`, `pkg/paint`, `pkg/net`, `apps/*`)
* **Recommended Lead:** Antigravity (`gemini-4-neon`)
* **Owned files:** `pkg/html/**`, `pkg/dom/**`, `pkg/paint/**`, `pkg/net/**`, `apps/**`, `tools/**`
* **Oracle:** `html5lib-tests` + `crimson-cli --diff-png` (SIMD `image.diff` vs Chromium screenshots)
* **Milestones:**
  1. Full WHATWG HTML5 state-machine tokenizer + tree builder (adoption agency, foster parenting, `<template>`, `<svg>`/`<math>` foreign content)
  2. Arena DOM + Event dispatch (capture/target/bubble, `preventDefault`, `stopPropagation`), Forms, `MutationObserver`
  3. Display-list stacking contexts (`z-index`), rounded borders, shadows, linear/radial gradients, `overflow: hidden/scroll`, images (`pkg/image`) & SVG (`pkg/svg`), pure-Blood TrueType/OpenType/WOFF2 font rasterizer (`pkg/font`)
  4. Human browser chrome (`apps/crimson-browser`): multi-tab strip, URL bar + history/bookmarks (`pkg/bsqlite`), Back/Forward/Reload, Find-in-page, text selection, smooth scroll, DevTools Console + DOM/Box Inspector

### Track D — Integration & Adversarial Review (`pkg/engine`, Cross-Model)
* **Owned files:** `pkg/engine/**` (serialized merges during Weeks 3–6)
* **Workflow:** Model A writes DOM↔JS bindings or top-100 site fix; Model B reviews and writes minimal regression tests in `tests/regressions/` before merge.

---

## 3. Target Phase Roadmap (Calibrated for 1B–3.5B Tokens/Day)

| Phase | Target Window | Exit Criteria |
|---|---|---|
| **Phase 1: Vertical Slice & Harness** | Days 1–3 | Workspace compiles cleanly (`blood check`/`test`/`lint`), `crimson-cli` renders HTML+CSS to PNG & diffs via `image.diff`, `crimson-browser` opens a native window, fetches a real URL, renders page, clicks links & scrolls. |
| **Phase 2: Static Web Parity** | Weeks 1–2 | `html5lib` ≥85%, CSS Selectors + Cascade + BFC/IFC + Flexbox + Grid + Images/SVG working; Wikipedia, Hacker News, MDN, Substack, and static blogs render cleanly and match Chromium layout-rect diffs closely. |
| **Phase 3: Interactive Web** | Weeks 3–5 | `crimson.js` passes ≥80% Test262; JS ↔ DOM bindings, event loop + microtasks, `fetch` + cookies + `localStorage`, forms & logins work; GitHub, Reddit, search engines, and moderate React/Next.js apps are usable interactively. |
| **Phase 4: Enjoyable Human Browser** | Weeks 6–8 | Crisp TrueType/WOFF2 font rendering, multi-tab UI, bookmarks/history (`bsqlite`), Find-in-page, text selection & copy, DevTools Inspector/Console, top-200 real-world site stability pass. |

## 4. Competitive Benchmark Targets (Beating `context-dot-dev/blood-browser`)

Reference baseline measured directly from `context-dot-dev/blood-browser` (Dec 2026, 360k LOC on Blood 0.0.21):

| Metric | `blood-browser` (v0.1.1) | Crimson Target | How Crimson Wins |
|---|---:|---:|---|
| **Interactive Human GUI** | None (headless only) | Native 60–120fps (`pkg/ui` Metal/Vulkan/D3D12) | Tabs, URL bar, live GPU viewport, DevTools, smooth scroll |
| **Test262 (all variants)** | 99.39% (103,338 / 103,970) | **≥99.5%** | Clean register/bytecode VM + strict Test262 ratchet |
| **WPT testharness.js** | 71.01% (15,399 / 21,686) | **≥80%** | Full DOM/Events/Fetch/URL/CSSOM swarm track |
| **WPT reftests** | 66.63% (18,239 / 27,375) | **≥80%** | Real Chromium layout-rect + SIMD `image.diff` oracle from day 1 |
| **Warm render latency** | 5.2 ms/frame | **< 2.0 ms/frame** | Arena pools, word-run coalescing, dirty-rect partial repaint, GPU upload |
| **Zero-paint Markdown** | 1,506 pages/s (16 cores) | **> 3,000 pages/s** | Single-pass `crimson.extract` skipping CSS/layout/paint completely |
| **Agent UX** | CDP + WebDriver + MCP | **CDP + WebDriver + MCP + `@e1` AX Refs** | Compact interactive snapshots cut LLM browsing tokens by 5–10x |
| **Blood Toolchain** | 0.0.21 | **0.0.25+ (latest)** | Faster incremental checks, `caps: []` engine firewall |

