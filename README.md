<div align="center">

# Crimson — Blood Browser Engine

**A blazing-fast, insanely light, cross-platform human web browser engine written completely from scratch in [Blood](https://blood-lang.org) (`v0.0.25`).**

Zero `unsafe`. Zero C/C++ FFI. Capability-firewalled (`caps: []`) core. Native multi-tab desktop browser (macOS / Linux / Windows) in **5.2 MB** — plus a **12 µs** headless CLI & CDP/MCP mode.

[![Blood v0.0.25](https://img.shields.io/badge/Blood-v0.0.25-dc143c?style=flat-square)](https://blood-lang.org)
[![Zero Unsafe](https://img.shields.io/badge/unsafe-0%20lines-16a34a?style=flat-square)](SECURITY.md)
[![Tests](https://img.shields.io/badge/scrubbed%20tests-147%2F147-16a34a?style=flat-square)](.github/workflows/ci.yml)
[![Core Capabilities](https://img.shields.io/badge/engine%20caps-%5B%5D%20pure-2563eb?style=flat-square)](ARCHITECTURE.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f172a?style=flat-square)](LICENSE)

<br />

<img src="docs/screenshots/about-crimson.png" alt="Crimson Blood Browser Engine rendering about:crimson with pure-Blood TrueType pair-kerned fonts, linear gradient hero, soft box shadows, inline SVG logo, CSS Grid, HTML table, and live ES2023 class/async-await/RegExp badge" width="880" />

*Rendered 100% by Crimson's pure-Blood software rasterizer & TrueType vector font engine — zero Chromium, zero WebKit, zero FreeType, zero Skia.*

</div>

---

## Why Crimson?

**Crimson** is a human-first **Blood browser engine** (~36,000 lines of pure Blood `v0.0.25`) engineered to be stupidly fast, radically light on RAM and CPU, portable across every desktop OS, and structurally hardened from line one:

- **Native Multi-Tab Human Browser (`crimson-browser` — 5.2 MB):** Runs natively on **macOS (Metal)**, **Linux (Vulkan/wgpu + Wayland/XCB)**, and **Windows (Direct3D 12)** with auto-detected `1x`–`3x` HiDPI scaling, `Cmd`/`Ctrl` shortcuts, multi-distro font discovery, RFC 6265 cookies, `ETag`/`304` caching, 32 MiB bounded LRU cache, pure-Blood TrueType vector fonts with pair kerning (`kern` Format 0) and a bounded 2,048-glyph LRU cache, linear gradients, soft shadows, rounded & per-side borders, PNG/JPEG/GIF/WebP & SVG 1.1 decoding, and **zero heap allocations per warmed frame**.
- **Real Modern Web Core (`caps: []`):**
  - **WHATWG HTML5 & Interactive DOM:** 3-state `<script>` tokenizer, adoption-agency recovery, 260+ named HTML5 entities + Windows-1252 numeric replacement, `parse_fragment`, full CSS `querySelector`/`querySelectorAll`/`closest`, live form state, and capture→target→bubble DOM Events.
  - **CSS L4 & Layout:** O(1) `RuleIndex`, `calc()`/`min()`/`max()`/`clamp()`, `box-sizing: border-box`, `@media`, Color 4 `rgb(r g b / a)` + `currentColor`, multi-line Flexbox (`flex-wrap`, `order`, `flex-grow`/`shrink`), 2D occupancy CSS Grid (`grid-column`/`row` spans, negative lines), HTML tables, BFC floats & `clear`, `inline-block`, `position: sticky`/`fixed`/`absolute`, `white-space`/`ellipsis`, and `transform: translate(...)`.
  - **ES2023 Bytecode VM:** `class`/`extends`/`super`, GC-traced prototype chains, recursive destructuring/spread/rest/defaults, `?.`/`??`/`??=`, `Map`/`Set`, pure-Blood step-bounded `RegExp` (captures, backrefs, lookaheads, `i/g/m/s`), `Error` hierarchy, **true frame-suspending `async`/`await` + `Promise` microtask queue**, and automatic mark-and-sweep GC.
- **Security-First by Architecture:** All 10 engine core packages (`core`, `font`, `dom`, `html`, `css`, `layout`, `paint`, `js`, `extract`, `engine`) declare **`caps: []`** — the Blood compiler statically proves the HTML/CSS/JS/font/image parsers can **never** touch the filesystem, network, clock, or OS syscalls. Every commit is tested under `BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1` (**147/147 passing**, **0 lint findings**). See [SECURITY.md](SECURITY.md).
- **Bonus Headless / Scraping / Automation CLI (`crimson-cli` — 4.4 MB):** Built on the exact same engine for scripts, benchmarks, visual testing, and AI agents — **12 µs** zero-paint Markdown, smart Readability `article` extraction, JSON-LD/OpenGraph/forms `meta` JSON, Playwright-style `ax` JSON, structured `tables`, Chromium visual diff oracle (`oracle.py diff-chromium`), and SSRF-hardened stdio **CDP** & **MCP** servers (with zero filesystem capability!).

---

## Real Benchmarks

Measured on Apple Silicon (single core, `--release`, 100 iterations on `about:crimson`, 6.5 KB HTML with linear gradients, soft drop shadows, inline SVG, 3-column CSS Grid, HTML table, kerned TrueType fonts, and live ES2023 `class` + `async`/`await` + `RegExp` + `Map` execution):

| Pipeline Stage | Latency (Single Core) | Throughput (Single Core) |
|---|---:|---:|
| HTML5 Parse (WHATWG tree-builder) | **47 µs** | ~21,200 pages/s |
| Zero-Paint Markdown Extraction | **12 µs** | ~83,300 pages/s |
| Full Parse + ES2023 Async VM + CSS L4 + 2D Grid/Table Layout | **350 µs** | ~2,850 pages/s |
| 0-Alloc Software Paint 1× (`1024×680` BGRA8, kerned TTF) | **1.21 ms** | **824 FPS** |
| 0-Alloc Software Paint 2× (`2048×1360` Retina BGRA8, kerned TTF) | **6.10 ms** | **164 FPS** |
| Full End-to-End 1× (HTML → ES2023 JS → CSS → Layout → BGRA8 Frame) | **1.56 ms** | **640 pages/s** |

Reproduce locally anytime:

```sh
./bin/crimson-cli bench about:crimson 100
```

---

## Rendered Gallery

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/about-test.png" alt="Crimson stress test page with ordered lists, inline links, JSON parsing, closures, and DOM classList mutation" />
      <br /><sub><b>Typography, Lists &amp; JS Closures:</b> Ordered lists, entities, inline links, <code>JSON.parse</code> + <code>classList</code> mutation.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/flex-cascade.png" alt="Crimson dark mode visual oracle fixture testing CSS custom properties and Flexbox layout" />
      <br /><sub><b>Dark Mode Flexbox Oracle:</b> CSS custom properties, <code>space-between</code>, rounded borders, and VM evaluation.</sub>
    </td>
  </tr>
</table>

---

## Quick Start

Requires **[Blood `v0.0.25`](https://blood-lang.org)** (macOS Apple Silicon, Linux x86-64/arm64, Windows x86-64):

```sh
# Install Blood (macOS & Linux)
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/nyfeblade/crimson-browser.git
cd crimson-browser

# Verify typecheck, 147 memory-scrubbed tests, and zero-finding lint
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint

# Build release binaries (4.4 MB headless CLI + 5.2 MB native desktop browser)
blood build apps/crimson-cli --release -o bin/crimson-cli
blood build apps/crimson-browser --release -o bin/crimson-browser
```

> **Works everywhere:** `crimson-cli` and all 10 `caps: []` engine packages build cleanly on **macOS, Linux (Ubuntu/Debian/Fedora/Arch/Alpine/NixOS/musl), Windows x86-64, and WebAssembly**. `crimson-browser` runs natively via Metal (macOS), Vulkan/`wgpu-native` + Wayland/XCB (Linux), and Direct3D 12 (Windows), with automatic DPI scaling (`1x`–`3x`), `Cmd`/`Ctrl` shortcuts, and multi-distro + `./fonts/*.ttf` font discovery.

### Launch the Desktop Browser

```sh
./bin/crimson-browser about:crimson
./bin/crimson-browser https://example.com
```

### Headless CLI, Oracle & Automation Tools

```sh
# Render any page or HTML file to 2x Retina PNG
./bin/crimson-cli render about:crimson out.png 1024 680

# Zero-paint Markdown (~12 us), Readability article, metadata JSON, tables, AX JSON
./bin/crimson-cli md https://example.com
./bin/crimson-cli article https://example.com
./bin/crimson-cli meta https://example.com
./bin/crimson-cli ax about:crimson
./bin/crimson-cli tables about:crimson
./bin/crimson-cli snapshot about:crimson

# Evaluate ES2023 JavaScript (classes, RegExp, Map/Set, async/await)
./bin/crimson-cli js "class A { constructor(x){this.x=x} } new A(21).x * 2"

# Diff Crimson against real headless Chrome/Chromium
python3 tools/oracle/oracle.py diff-chromium tests/fixtures/flex_cascade.html

# Start SSRF-guarded stdio CDP or MCP JSON-RPC servers
./bin/crimson-cli cdp
./bin/crimson-cli mcp
```

---

## Architecture

Crimson is structured as a strict, acyclic 13-package Blood workspace designed for parallel multi-agent development with zero merge conflicts:

```text
                       ┌──────────────────────┐     ┌──────────────────────┐
                       │  apps/crimson-cli    │     │ apps/crimson-browser │
                       │  Headless / CDP /    │     │ Native Multi-Tab GUI │
                       │  MCP / Visual Oracle │     │ Metal / Vulkan / D3D │
                       └──────────┬───────────┘     └──────────┬───────────┘
                                  │                            │
                         ┌────────▼────────┐          ┌────────▼────────┐
                         │    pkg/net      │          │   pkg/engine    │
                         │ HTTP/TLS/Cache  │          │   Page / Tabs   │
                         │ CookieJar/SSRF  │          │   caps: []      │
                         └─────────────────┘          └────────┬────────┘
                                                               │
         ┌──────────────────┬──────────────────┬───────────────┼───────────────┬──────────────────┐
         ▼                  ▼                  ▼               ▼               ▼                  ▼
    pkg/html           pkg/css            pkg/layout       pkg/paint        pkg/js          pkg/extract
  WHATWG HTML5      RuleIndex O(1)     Flex-wrap/2D Grid 0-Alloc BGRA8    ES2023 VM        12us Markdown
  260+ Entities     calc/clamp/L4      Floats/Tables     TTF+Kern/SVG     async/RegExp     Readability/AX
    caps: []           caps: []            caps: []         caps: []        caps: []          caps: []
         │                  │                  │               │
         └──────────────┬───┴──────────────────┘         ┌─────▼─────┐
                        ▼                                │ pkg/font  │
                     pkg/dom                             │ Pure TTF  │
              Arena DOM + Selectors                      │ Kern+LRU  │
              Forms + Events (caps:[])                   │  caps: [] │
                        │                                └─────┬─────┘
                        └──────────────────┬───────────────────┘
                                           ▼
                                       pkg/core
                             Rect / Color / URL / Handles
                                       caps: []
```

Deep-dive docs:
- [ARCHITECTURE.md](ARCHITECTURE.md) — Arena DOM, DisplayList IR, zero-alloc frame loop, and package contracts
- [SECURITY.md](SECURITY.md) — `caps: []` compile-time capability firewall, redirect-hop SSRF protections, and threat model
- [SWARM_PLAYBOOK.md](SWARM_PLAYBOOK.md) — Parallel `git worktree` multi-agent development protocol
- [AGENTS.md](AGENTS.md) — Blood `v0.0.25` coding rules, invariants, and verification gates

---

## Engine Status & Roadmap

- [x] **Phase 1 — Foundation:** 13-package Blood `v0.0.25` DAG, Arena DOM, HTML5 parser + entities, CSS cascade, Flexbox, pure-Blood TrueType `.ttf` vector rasterizer, 2× Retina HiDPI, cross-platform native desktop GUI, and headless CLI.
- [x] **Phase 2 — Speed & Modern Web Core:** O(1) CSS `RuleIndex`, `@media`, Selectors L4, CSS Grid, HTML tables, list markers, `ImageBank` (PNG/JPEG/GIF/WebP + SVG 1.1), linear gradients, soft SDF shadows, 0-alloc BGRA8 rasterizer, JS closures/try-catch/built-ins/auto mark-and-sweep GC, 32 MiB LRU cache, and multi-tab desktop browser.
- [x] **Phase 3 — Conformance, Typography & Modern JS (35,959 LOC, 147 scrubbed tests):**
  - ES2023 `class`/`extends`/`super`, GC-traced prototypes, destructuring/spread/rest/defaults, `?.`/`??`, `Map`/`Set`, pure-Blood step-bounded `RegExp`, `Promise` microtasks & true frame-suspending `async`/`await`
  - CSS `calc()`/`min()`/`max()`/`clamp()`, `border-box`, Color 4 + `currentColor`, multi-line `flex-wrap`, 2D Grid spans, BFC floats & `clear`, `inline-block`, `sticky`, `white-space`/`ellipsis`, `transform: translate(...)`, per-side borders & outlines, Chrome-like form control layout
  - WHATWG 3-state `<script>` tokenizer, adoption-agency recovery, 260+ HTML5 entities, `parse_fragment` (`innerHTML`), full `querySelector`/`querySelectorAll`/`closest`, form serialization, capture→target→bubble DOM Events
  - TrueType `kern` Format 0 pair kerning + bounded 2,048-glyph LRU cache + synthetic bold, RFC 6265 `CookieJar`, `ETag`/`304`, redirect-hop SSRF guard, Readability/metadata/AX JSON extractors, CDP stdio server, and Chromium differential oracle
- [ ] **Phase 4 — Daily-Driver Human Browser & Security:** Live interactive `<input>`/`<form>` typing & submission, live JS `addEventListener` click/keyboard dispatch, `@font-face` WOFF2 web fonts, bookmarks/history/omnibox autocomplete, 2-process OS renderer sandbox, audited TLS stack, and WPT / Test262 dashboards.

---

## Contributing

Crimson is actively developed and welcomes contributors! Before opening a PR, please ensure:

```sh
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint
```

All core packages under `pkg/{core,font,dom,html,css,layout,paint,js,extract,engine}` must maintain `caps: []` and zero `unsafe`.

---

## License

MIT — see [LICENSE](LICENSE).
