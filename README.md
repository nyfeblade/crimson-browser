<div align="center">

# Crimson — Blood Browser Engine

**A blazing-fast, insanely light, cross-platform human web browser engine written completely from scratch in [Blood](https://blood-lang.org) (`v0.0.25`).**

**154,000+ lines** of pure Blood across **26 modular packages**. Zero `unsafe`. Zero C/C++ FFI. **23 capability-firewalled (`caps: []`)** core packages — including pure-Blood **WebAssembly 1.0 VM (`pkg/wasm`)**, **GPU Layer Compositor & WebGPU IR (`pkg/gpu`)**, **JS Hidden Classes / Inline Caches / Bytecode Optimizer / ES Modules (`pkg/js`)**, **WebAudio DSP & FLAC/H.264/VP9/AV1 (`pkg/media`)**, **OpenType `GSUB`/`GPOS` + `COLR` Color Emoji + Arabic/Devanagari/UAX #9 BiDi (`pkg/font`, `pkg/shaper`)**, **Shadow DOM + IndexedDB + RFC 6455 WebSocket + Streams (`pkg/webapi`)**, and **Site Isolation + CRC32 Framed IPC + CSP L3 / HSTS (`pkg/ipc`, `pkg/sandbox`)** — verified live on **10 real production websites** (**Blood-lang.org, Rust-lang.org, MDN Web Docs, arXiv, Ziglang.org, Python Docs, Hacker News, Wikipedia, GitHub, and Lobsters**).

[![Blood v0.0.25](https://img.shields.io/badge/Blood-v0.0.25-dc143c?style=flat-square)](https://blood-lang.org)
[![Pure Blood LOC](https://img.shields.io/badge/LOC-154K%2B%20Blood-0f172a?style=flat-square)](tools/conformance/scorecard.py)
[![Zero Unsafe](https://img.shields.io/badge/unsafe-0%20lines-16a34a?style=flat-square)](SECURITY.md)
[![Tests](https://img.shields.io/badge/scrubbed%20tests-1%2C194%2F1%2C194-16a34a?style=flat-square)](.github/workflows/ci.yml)
[![Conformance](https://img.shields.io/badge/Test262%20%7C%20html5lib%20%7C%20WPT-138%2F138-16a34a?style=flat-square)](tools/conformance/scorecard.py)
[![Core Capabilities](https://img.shields.io/badge/core%20caps-%5B%5D%20(23%20pkgs)-2563eb?style=flat-square)](ARCHITECTURE.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-334155?style=flat-square)](LICENSE)

<br />

<img src="docs/screenshots/about-crimson.png" alt="Crimson Blood Browser Engine rendering about:crimson with pure-Blood TrueType pair-kerned fonts, linear gradient hero, soft box shadows, inline SVG logo, CSS Grid, HTML table, and live ES2025 class/async-await/RegExp badge" width="880" />

*Every pixel below is rendered 100% by Crimson's pure-Blood software rasterizer & TrueType/OpenType/WOFF2 font engine — zero Chromium, zero WebKit, zero FreeType, zero Skia.*

</div>

---

## Live Web & Rendered Showcase Gallery

<table>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-rust-lang.png" alt="Live production https://www.rust-lang.org rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — rust-lang.org:</b> Real <code>www.rust-lang.org</code> at 2× Retina — CSS Flexbox §4.5 column layout, Rust SVG gear, CTA hero &amp; 3-column teal feature grid.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/live-mdn.png" alt="Live production https://developer.mozilla.org/en-US/docs/Web/HTML rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — MDN Web Docs:</b> Real 3-column MDN layout via CSS <code>display: contents</code> flattening, named grid lines <code>[content-start]</code>, &amp; Media Queries L4 <code>or</code>/<code>calc()</code>.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-arxiv.png" alt="Live production https://arxiv.org/abs/1706.03762 rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — arXiv (Attention Is All You Need):</b> Full academic paper abstract, submission history, and right access/citation sidebar at 2× Retina.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/canvas-js.png" alt="Live HTML5 Canvas 2D bar chart, Bezier curve, arc, and TrueType text rendered from JS getContext(2d) in pure Blood" />
      <br /><sub><b>Live HTML5 <code>&lt;canvas&gt;</code> 2D + Live DOM:</b> End-to-end JS <code>canvas.getContext("2d")</code> (<code>roundRect</code>, <code>bezierCurveTo</code>, <code>arc</code>, <code>fillText</code>) + <code>createElement</code>/<code>appendChild</code>.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-blood-lang.png" alt="Live production https://blood-lang.org rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — blood-lang.org:</b> Blood's own homepage rendered by Crimson — dark mode, SVG <code>currentColor</code> droplet + <code>&lt;text&gt;</code> wordmark, and <code>::before</code> <code>z-index: -1</code> crimson stamps.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/live-hacker-news.png" alt="Live production https://news.ycombinator.com rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — Hacker News:</b> Real <code>news.ycombinator.com</code> at 2× Retina — authentic orange header + <code>Y</code> SVG logo, centered 85% beige table, and crisp typography.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-wikipedia.png" alt="Live production https://en.wikipedia.org/wiki/Web_browser rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — Wikipedia (Vector 2022):</b> CSS Grid <code>grid-template</code> + <code>minmax</code>, <code>data:image/svg+xml</code> search icon, TOC sidebar, lock SVG, inline <code>&lt;code&gt;</code> pills &amp; footnotes.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/live-github-crimson.png" alt="Live production https://github.com/nyfeblade/crimson-browser rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — GitHub (Self-Hosted):</b> Crimson rendering its own live GitHub repo — 21+ Primer/Tailwind stylesheets, arc-rendered commit clock SVG, and rounded file explorer.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-lobsters.png" alt="Live production https://lobste.rs rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — Lobsters:</b> Red <code>L</code> SVG logo, collapsed HTML5 <code>&lt;details&gt;</code> <code>caches</code>, rounded inline tag pills, and user avatars.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/grid-areas.png" alt="CSS Grid Level 2 named template areas and multi-row sidebar rendered by Crimson" />
      <br /><sub><b>CSS Grid Level 2:</b> Named <code>grid-template-areas</code>, multi-row sidebar, <code>grid-column: span 2</code>, dense auto-placement.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/color4-gradients.png" alt="CSS Color 4 oklch(), color-mix(), and smooth rounded gradients rendered by Crimson" />
      <br /><sub><b>CSS Color 4 &amp; 5:</b> Perceptual <code>oklch()</code>, <code>oklab()</code>, <code>color-mix(in oklch|srgb)</code> &amp; smooth rounded gradients.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/forms-ui.png" alt="Live interactive HTML forms with checked SDF checkbox, centered buttons, select dropdown, and textarea rendered by Crimson" />
      <br /><sub><b>Interactive Forms:</b> Live clickable checkboxes/radios, live <code>&lt;form&gt;</code> submission, <code>&lt;select&gt;</code> cycling, focused text typing &amp; SDF widgets.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/tables-finance.png" alt="Multi-row financial HTML table with colspan and border-collapse rendered by Crimson" />
      <br /><sub><b>HTML Tables:</b> Automatic column distribution, <code>colspan</code>/<code>rowspan</code>, <code>border-collapse</code>, and right-aligned monospace numbers.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/nesting-layers.png" alt="CSS Cascade L5 @layer, CSS Nesting, @supports, and :has() rendered by Crimson" />
      <br /><sub><b>CSS Cascade L5:</b> True <code>@layer</code> precedence, CSS Nesting <code>&amp;</code>, <code>@supports</code>, and parent <code>:has()</code> styling.</sub>
    </td>
  </tr>
</table>

---

## Why Crimson?

**Crimson** is a human-first, from-scratch **Blood browser engine** engineered to be stupidly fast, radically light on RAM and CPU, portable across every desktop OS, and structurally hardened from line one:

- **Daily-Driver Multi-Tab Human Desktop Browser (`crimson-browser` — 6.38 MB):**
  - Native GPU presentation on **macOS (Metal)**, **Linux (Vulkan/wgpu + Wayland/XCB)**, and **Windows (Direct3D 12)** with auto-detected `1x`–`3x` HiDPI scaling, `Cmd`/`Ctrl` shortcuts, and multi-distro + `.ttc` + `./fonts/*.ttf` font discovery.
  - **Find-in-Page (`Cmd/Ctrl+F`)**, **Smooth Page Zoom (`Cmd/Ctrl++`/`-`/`0`)**, **Bookmarks bar & star toggle (`Cmd/Ctrl+D`/`B`)**, **One-Click Reader Mode**, **Smart Omnibox**, **live `<form>` submission (Enter or Submit button), `<details>`/`<summary>` toggling, `<select>` option cycling, `Tab` focus navigation, persistent `JsSession` (`addEventListener`, `setTimeout`, `localStorage`, live DevTools Console DOM mutations)**, live **`@font-face` WOFF2/WOFF/TTF** web fonts, **`gzip`/`deflate`/`br`** HTTP decompression, `data:` URI & `srcset` Retina images, RFC 6265 cookies, `Cache-Control`/`ETag`/`304`, and **Tabbed Visual DevTools** (`Elements | Styles + Box Model | Live Console ES2025 REPL | Network + Paint FPS Telemetry | History`).
- **Complete Modern Web Engine (21 strictly `caps: []` pure-Blood packages):**
  - **ES2025 Persistent Bytecode VM (`pkg/js`, 22.7K LOC):** Persistent **`JsSession`** with live DOM snapshot reads/writes, `addEventListener`/`dispatchEvent` bubbling, `setTimeout`/`requestAnimationFrame`, `localStorage`, WHATWG `URL`/`URLSearchParams`, `structuredClone`, `class`/`extends`/`super`, private `#fields`/`#methods`, `Symbol` & custom iterables, Generators (`function*`/`yield`/`yield*`), `get`/`set` & property descriptors, `Proxy`/`Reflect`, `WeakMap`/`WeakSet` ephemeron GC, arbitrary-precision `BigInt`, all 9 `TypedArray`s + `ArrayBuffer` + `DataView`, `Promise.allSettled`/`any`/`race`/`withResolvers`, `Array.flat`/`flatMap`/`toSorted`/`toReversed`/`toSpliced`/`with`, `Object.groupBy`/`hasOwn`, `RegExp` (`i`/`m`/`s`/`g`, lookaheads, named capture groups `(?<name>...)`), and true frame-suspending `async`/`await`.
  - **WHATWG HTML5 (`pkg/html`, 8.0K LOC):** Streaming O(N) tokenizer, full 23-insertion-mode tree builder, foster parenting, full Adoption Agency Algorithm, `<template>`, SVG/MathML foreign content, and the complete **2,125-entry** WHATWG named entity table.
  - **Web Platform DOM & APIs (`pkg/dom`, `pkg/webapi`, 7.8K LOC):** `MutationObserver`, Shadow DOM `<slot>` composition, `Range`/`Selection`, `DocumentFragment`, O(1) `id_index`, `:has()`/`querySelectorAll`, capture→target→bubble Events, `TextEncoder`/`TextDecoder`, Fetch `Headers`/`Request`/`Response`/`FormData`/`Blob`/`AbortSignal`, `HistoryStack`, `WebStorage`, `TimerQueue`.
  - **CSS Cascade L5, Color 4, CSSOM & Layout (`pkg/css`, `pkg/cssom`, `pkg/layout`, 19.3K LOC):** True `@layer` (+ `!important` reversal), CSS Nesting `&`, `@supports`, `@container`, `:has()`, `::before`/`::after`, Color 4/5 (`oklch`/`oklab`/`lab`/`lch`/`hwb`/`color-mix`), `@keyframes` cubic-bezier, `calc()`/`clamp()` + `ch`/`ex`/`cqi`/`dvh`, `inset`/`grid-template`/`flex-flow`, `background-image: url(...)`, `currentColor`, `.sr-only` clipping, Grid L2 (`grid-template-areas`, `minmax`, dense auto-placement), multi-line & column Flexbox, CSS 2.1 §10.5 heights, `<details>` collapse, inline pill/stamp boxes, auto-width `rowspan`/`border-collapse` tables, BFC floats/`clear`, `sticky`/`fixed`/`absolute`, `transform: translate(...)`, and `getBoundingClientRect`/`hit_text_offset`.
  - **0-Alloc Compositor, SVG 1.1, Canvas2D, WOFF2, Shaper & Media (`pkg/paint`, `pkg/canvas`, `pkg/font`, `pkg/woff2`, `pkg/shaper`, `pkg/media`, 21.8K LOC):** Dirty-rect & tiled scroll compositor, CSS 2.1 Appendix E negative `z-index` paint order, `DrawImage` opacity blending, multi-stop linear/radial gradients, dashed/dotted borders, border-box-clipped & inset shadows, 2-pass separable `filter: blur`/`backdrop-filter`, rounded clip masks, full **SVG 1.1** (`currentColor`, `<path>` elliptical arcs `A`/`a`, `<defs>`/`<linearGradient>`/`<use>`, SDF vector `<text>`), full HTML5 `Canvas2D` (4× AA scanline Béziers/arcs/non-zero & even-odd fills/strokes/affine transforms), pure-Blood **WOFF 2.0 + Brotli** + `.ttc` + OpenType CFF + `GPOS`/`GSUB` ligatures + UAX #9 BiDi + UAX #14 line break, animated GIF LZW, APNG, ICO/BMP, and MP4/WebM/Ogg/WAV demuxers.
  - **Protocols & Multi-Process Security (`pkg/http2`, `pkg/net`, `pkg/ipc`, `pkg/sandbox`, 10.4K LOC):** Pure-Blood **RFC 1952 GZIP**, **DEFLATE**, and **RFC 7932 Brotli** HTTP decompression, `data:` URI decoding, DPI-aware `srcset` selection, RFC 7541 HPACK + Huffman, RFC 9113 HTTP/2 streams, RFC 6455 WebSocket + SHA-1, CSP Level 3 + pure-Blood SHA-256, HSTS, CORS, SameSite/`__Host-` cookies, streaming binary IPC + privilege validator, Site-Isolation `ProcessTable`, and macOS Seatbelt / Linux Landlock+seccomp / Windows AppContainer policies.
- **Headless CLI, Interactive Agent Refs, CDP/BiDi & Visual Oracle (`crimson-cli` — 5.54 MB):** **11 µs** zero-paint Markdown, Readability `article`, `structured` (OpenGraph/Twitter/JSON-LD/RSS), `refs` / `refs-json` (laid-out `@e1..@eN` interactive refs + snapshot diffing), `ax` JSON, semantic `chunks`, `tables`, `batch` runner, full transport-independent **CDP & WebDriver BiDi** server (`DOM.querySelector`, `DOM.getBoxModel`, `Input.dispatchMouseEvent`, `Input.insertText`, `Crimson.clickRef`), SSRF-hardened zero-filesystem **MCP** server, and Chromium visual diff oracle (`oracle.py diff-chromium` / `diff-all`).

---

## Real Benchmarks

Measured on Apple Silicon (single core, `--release`, 100 iterations on `about:crimson`, 6.5 KB HTML with live ES2025 `class` + `async`/`await` + `RegExp` + `Map`, gradients, soft drop shadows, inline SVG, 3-column CSS Grid, HTML table, and pair-kerned TrueType fonts):

| Pipeline Stage | Latency (Single Core) | Throughput (Single Core) |
|---|---:|---:|
| HTML5 Parse (full 23-mode WHATWG tree-builder) | **70 µs** | ~14,200 pages/s |
| Zero-Paint Markdown Extraction | **11 µs** | ~90,900 pages/s |
| Full Parse + Persistent ES2025 VM + CSS L5 + Grid/Table Layout | **723 µs** | ~1,380 pages/s |
| 0-Alloc Software Paint 1× (`1024×680` BGRA8, kerned TTF) | **1.19 ms** | **838 FPS** |
| 0-Alloc Software Paint 2× (`2048×1360` Retina BGRA8, kerned TTF) | **3.53 ms** | **283 FPS** |
| Full End-to-End 1× (HTML → ES2025 JS → CSS → Layout → BGRA8 Frame) | **1.92 ms** | **522 pages/s** |

Reproduce locally anytime:

```sh
./bin/crimson-cli bench about:crimson 100
python3 tools/conformance/scorecard.py
```

---

## Quick Start

Requires **[Blood `v0.0.25`](https://blood-lang.org)** (macOS Apple Silicon, Linux x86-64/arm64, Windows x86-64):

```sh
# Install Blood (macOS & Linux)
curl -fsSLO https://github.com/anomalyco/blood/raw/HEAD/tools/install/install.sh && sh install.sh
export PATH="$HOME/.blood/bin:$PATH"

git clone https://github.com/nyfeblade/crimson-browser.git
cd crimson-browser

# Verify typecheck, 700 memory-scrubbed tests, and zero-finding lint
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint

# Build release binaries (5.54 MB CLI + 6.38 MB native desktop browser)
blood build apps/crimson-cli --release -o bin/crimson-cli
blood build apps/crimson-browser --release -o bin/crimson-browser
```

### Launch the Desktop Browser

```sh
./bin/crimson-browser about:crimson
./bin/crimson-browser tests/fixtures/forms_ui.html
./bin/crimson-browser https://example.com
```

### Headless CLI, Conformance & Automation

```sh
./bin/crimson-cli render about:crimson out.png 1024 680
./bin/crimson-cli refs https://news.ycombinator.com 1280 860
./bin/crimson-cli structured https://blood-lang.org
./bin/crimson-cli article https://example.com
./bin/crimson-cli chunks about:crimson 600
./bin/crimson-cli cdp
./bin/crimson-cli mcp

# Visual regression suite (16 checks) & Chromium pixel diffing
python3 tools/oracle/oracle.py smoke
python3 tools/oracle/oracle.py diff-all 960 600

# Run official TC39 Test262 & html5lib-tests harnesses
python3 tools/conformance/run_test262.py --self-check
python3 tools/conformance/run_html5lib.py --self-check
```

---

## Architecture (24 Packages, 21 Strictly `caps: []`)

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [SWARM_PLAYBOOK.md](SWARM_PLAYBOOK.md), and [AGENTS.md](AGENTS.md).

- **Pure Core (`caps: []`, zero `unsafe`):** `core`, `font`, `woff2`, `shaper`, `dom`, `html`, `css`, `cssom`, `layout`, `paint`, `canvas`, `media`, `js`, `webapi`, `extract`, `devtools`, `engine`, `cdp`, `http2`, `ipc`, `sandbox`
- **Isolated Host Boundary:** `pkg/net` (HTTP/TLS/Cookies/Cache/SSRF guard)
- **Apps:** `apps/crimson-browser` (native cross-platform multi-tab desktop browser), `apps/crimson-cli` (headless renderer, extractor, CDP/BiDi, MCP, benchmark & oracle)

---

## Roadmap

- [x] **Phase 1 — Foundation:** 13-package Blood `v0.0.25` DAG, Arena DOM, HTML5 parser, CSS cascade, Flexbox, pure-Blood TrueType `.ttf` vector rasterizer, 2× Retina HiDPI, desktop GUI & CLI.
- [x] **Phase 2 — Speed & Modern Web Core:** O(1) CSS `RuleIndex`, `@media`, CSS Grid, HTML tables, `ImageBank` (PNG/JPEG/GIF/WebP + SVG 1.1), gradients, soft shadows, 0-alloc BGRA8 rasterizer, JS closures + auto-GC, LRU cache, multi-tab GUI.
- [x] **Phase 3 — Conformance & Typography:** ES2023 `class`/`async`/`await`/`RegExp`/`Map`/`Set`, CSS `calc()`/`clamp()`/floats/`inline-block`/transforms, WHATWG `parse_fragment`/`querySelectorAll`/DOM Events, TrueType `kern` kerning + bounded LRU glyph cache, RFC 6265 `CookieJar`, redirect-hop SSRF guard.
- [x] **Phase 4 — Full 24-Package Engine, Live Production Web Rendering & Daily-Driver Browser (93,648 LOC, 585 scrubbed tests):** ES2025 (Symbols, Generators, `Proxy`/`Reflect`, `get`/`set`, `#private`, `WeakMap`/`WeakSet`, `BigInt`, `TypedArray`/`DataView`), 23-mode WHATWG HTML5 + 2,125 entities, `MutationObserver`/Shadow DOM/`Range`/`Selection`/WebAPIs, CSS Cascade L5 (`@layer`, Nesting `&`, `@supports`, `@container`, `:has()`, Color 4 `oklch`/`color-mix`, `@keyframes`, `grid-template`/`flex-flow` shorthands, HTML presentational attrs), Grid L2 + CSS 2.1 §10.5 heights + auto-width `rowspan` tables + `::before`/`::after`, 0-alloc dirty-rect compositor + border-box-clipped shadows + filters + full HTML5 `Canvas2D`, WOFF 2.0 + `.ttc` + CFF + BiDi/UAX #14, animated GIF/APNG/ICO/MP4/WebM/Ogg demuxers, RFC 7541 HPACK+Huffman + HTTP/2 + WebSocket + CSP L3, streaming binary IPC + Site-Isolation + Seatbelt/Landlock/AppContainer, full CDP/BiDi dispatcher, live `onclick`/`javascript:` DOM interaction, verified live rendering of Hacker News & Wikipedia, and daily-driver Human Browser (Find, Zoom, Bookmarks, Reader Mode, Omnibox, WOFF2, Tabbed Visual DevTools).
- [x] **Phase 5 — Live Production Web Parity, Persistent JS↔DOM Runtime & Interactive Agent Engine (105,300+ LOC, 700 scrubbed tests):** Persistent `JsSession` (`addEventListener` bubbling, `setTimeout`/`requestAnimationFrame`, `localStorage`, live DevTools Console DOM mutations, WHATWG `URL`/`URLSearchParams`, `structuredClone`, ES2025 `Array`/`String`/`Object`/`Promise`/`RegExp` named groups + lookaheads), live `<form>` submission & `<details>`/`<summary>` toggling & `<select>` cycling & `Tab` focus traversal, pure-Blood HTTP `gzip`/`deflate`/`br` decompression + `data:` URIs + DPI-aware `srcset`, SVG 1.1 (`currentColor`, `<path>` elliptical arcs, `<defs>`/`<linearGradient>`/`<use>`, SDF vector `<text>`), CSS `inset`/`grid-template`/`flex-flow`/`background-image: url()`/Appendix E negative `z-index`/`DrawImage` opacity, interactive `@e1..@eN` agent refs with snapshot diffing + OpenGraph/JSON-LD extractor + CDP `Input`/`DOM` commands — visually verified live on **blood-lang.org**, **Hacker News**, **Wikipedia**, **GitHub**, and **Lobsters**.
- [ ] **Phase 6 — Full Conformance Grinding & Production Hardening:** Official TC39 Test262 (>99.5%), `html5lib-tests` (100%), WPT + top-100 site Chromium pixel parity, OS multi-process sandboxed renderer spawning, and audited TLS stack.

---

## License

MIT — see [LICENSE](LICENSE).
