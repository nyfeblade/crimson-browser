<div align="center">

# Crimson — Blood Browser Engine

**A cross-platform browser engine written from scratch in [Blood](https://blood-lang.org) (`v0.0.25`).**

**204,027 lines of Blood** across **352 files** and **28 packages**. All 24 core packages declare `caps: []`. The workspace scan found zero uses of `unsafe`.

The engine and its optional [extension host](docs/extensions.md) are written in Blood. The native browser and headless CLI are reference applications. **For development only.** See [security limits](SECURITY.md) before browsing.

[Phase 10](docs/phase-10.md) passes **506/506** pinned Test262 cases, up from **131/506** on the Phase 9 baseline. The pinned WPT sample passes **184/184** HTML tree cases and **13/13** exact CSS reference images. These samples cover selected features.

[Generated rendering cases](docs/phase-10.md#generated-rendering-cases) matched Chromium on **192/240** pages at tolerance 8. The focused scroll suite matched **140/140** captures and the broader scroll suite matched **0/66**. A separate [flexible grid comparison](docs/phase-10.md#flexible-grid-tracks) matched **480/480** layouts within 0.05 CSS pixels. The [form and flex comparison](docs/phase-10.md#form-controls-and-flex-sizing) matched **153/153** layout cases at that tolerance. General browsing readiness remains unmeasured.

[![Blood v0.0.25](https://img.shields.io/badge/Blood-v0.0.25-dc143c?style=flat-square)](https://blood-lang.org)
[![Pure Blood LOC](https://img.shields.io/badge/LOC-204.0K%20Blood-0f172a?style=flat-square)](tools/conformance/scorecard.py)
[![Zero Unsafe](https://img.shields.io/badge/unsafe-0%20lines-16a34a?style=flat-square)](SECURITY.md)
[![Tests](https://img.shields.io/badge/scrubbed%20tests-1%2C783%2F1%2C783-16a34a?style=flat-square)](.github/workflows/ci.yml)
[![Built-in checks](https://img.shields.io/badge/built--in%20checks-515%2F515-16a34a?style=flat-square)](tools/conformance/scorecard.py)
[![Core Capabilities](https://img.shields.io/badge/core%20caps-%5B%5D%20(24%20pkgs)-2563eb?style=flat-square)](ARCHITECTURE.md)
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
      <br /><sub><b>Live Web — MDN Web Docs:</b> Real 3-column MDN layout + overlap-free flex header via CSS <code>display: contents</code>, named grid lines <code>[content-start]</code>, real <code>min-content</code> grid tracks &amp; Media Queries L4 <code>or</code>/<code>calc()</code>.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-python.png" alt="Live production https://docs.python.org/3/ rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — Python Docs (Sphinx):</b> Real <code>docs.python.org/3/</code> via recursive CSS <code>@import url("basic.css")</code>, dark-mode form controls, horizontal Sphinx navbar &amp; 2-column docs grid.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/live-ziglang.png" alt="Live production https://ziglang.org/ rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — ziglang.org:</b> Pure-Blood 1000-UPM analytical AA Unicode fallback glyphs (crisp <code>⚡</code> lightning bolts &amp; arrows with zero tofu), nav bar &amp; typography.</sub>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/screenshots/live-arxiv.png" alt="Live production https://arxiv.org/abs/1706.03762 rendered at 2x Retina by Crimson" />
      <br /><sub><b>Live Web — arXiv (Attention Is All You Need):</b> Full academic abstract, submission history, and overlap-free inline-block browse sidebar (<code>&lt; prev | next &gt;</code>) at 2× Retina.</sub>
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
      <img src="docs/screenshots/css-fx.png" alt="CSS filters, backdrop-filter frosted glass blur, and mix-blend-mode compositing rendered by Crimson" />
      <br /><sub><b>CSS Effects &amp; Compositing:</b> Pure-Blood <code>backdrop-filter: blur()</code> frosted glass, <code>filter: grayscale/invert/contrast/saturate</code>, &amp; <code>mix-blend-mode</code> compositing.</sub>
    </td>
    <td width="50%">
      <img src="docs/screenshots/nesting-layers.png" alt="CSS Cascade L5 @layer, CSS Nesting, @supports, and :has() rendered by Crimson" />
      <br /><sub><b>CSS Cascade L5:</b> True <code>@layer</code> precedence, CSS Nesting <code>&amp;</code>, <code>@supports</code>, and parent <code>:has()</code> styling.</sub>
    </td>
  </tr>
</table>

---

## Why Crimson?

The desktop browser and headless CLI share the same engine. The following sections describe the subsystems under development.

- **Multi-Tab Desktop Browser (`crimson-browser` — 8.63 MiB):**
  - Native GPU presentation on **macOS (Metal)**, **Linux (Vulkan/wgpu + Wayland/XCB)**, and **Windows (Direct3D 12)** with auto-detected `1x`–`3x` HiDPI scaling, retained CPU framebuffer with 256×256 damage tracking, CSS `@keyframes` sampled at intervals of at least 16 ms while active, background navigation and image loading, recursive CSS `@import` stylesheet resolution, `Cmd`/`Ctrl` shortcuts, and multi-distro + `.ttc` + `./fonts/*.ttf` font discovery.
  - **Find-in-Page (`Cmd/Ctrl+F`)**, **Smooth Page Zoom (`Cmd/Ctrl++`/`-`/`0`)**, **Bookmarks bar & star toggle (`Cmd/Ctrl+D`/`B`)**, **One-Click Reader Mode**, **Smart Omnibox**, **live `[HTTPS|HSTS|CSP]` security indicator**, **live `<form>` GET and URL-encoded POST submission, `<details>`/`<summary>` toggling, `<select>` option cycling, `Tab` focus navigation, persistent `JsSession` (native `WebAssembly.instantiate`, `attachShadow`, `customElements`, `indexedDB`, `WebSocket`, `<canvas>` 2D, `<script type="module">`, `fetch()`, `addEventListener`, `setTimeout`, `localStorage`, live DevTools Console DOM mutations)**, live **`@font-face` WOFF2/WOFF/TTF** web fonts, **`gzip`/`deflate`/`br`** HTTP decompression, `data:` URI & `srcset` Retina images, RFC 6265 cookies, `Cache-Control`/`ETag`/`304`, and **Tabbed Visual DevTools** with Elements, Styles, Console, Network, Audit and History for isolated documents.
- **Engine (24 core packages with `caps: []`):**
  - **ES2025 Persistent Bytecode VM + Native JS↔Wasm + Inline Caches & ES Modules (`pkg/js`, 46.3K LOC):** Native `WebAssembly.validate`/`Module`/`compile`/`Instance`/`instantiate`/`Memory`/`Global`/`Table` + `i64`↔`BigInt` over `pkg/wasm`, `attachShadow`/`ShadowRoot`, `HTMLElement`/`customElements`, `indexedDB`, `new WebSocket(url)`, Hidden Classes/Shapes, Monomorphic/Polymorphic Inline Caches, Bytecode Optimizer, ES Modules, ES2025 `Promise.try`/`Iterator` helpers/`RegExp.escape`/`Error.isError`/`Math.sumPrecise`/`Float16Array`, plus SPA Web Platform Globals (`EventTarget`, `AbortController`, `TextEncoder`/`TextDecoder`, `Headers`/`FormData`/`Request`/`Response`, `crypto.randomUUID`, `location`/`history`, `MutationObserver`, `Canvas2D`, `fetch()`).
  - **Pure-Blood WebAssembly 1.0 VM (`pkg/wasm`, 6.0K LOC):** Binary `.wasm` decoder, validator, linear memory, globals, indirect tables, closure-free resumable `WasmSandbox`, and sandboxed stack interpreter — **`74/74`** real `.wasm` + JS-interop spec checks passing (`crimson-cli wasm`).
  - **WHATWG HTML5 (`pkg/html`, 8.9K LOC):** Streaming O(N) tokenizer, full 23-insertion-mode tree builder, foster parenting, Adoption Agency Algorithm, `<template>`, `<base href>`, `<meta charset/refresh>`, Windows-1252/Latin-1 UTF-8 transcoder, SVG/MathML foreign content, and the complete **2,125-entry** WHATWG named entity table (**`100/100`** html5lib checks).
  - **Web Platform DOM & APIs (`pkg/dom`, `pkg/webapi`):** Live `createElement`/`appendChild`/`remove`/`dataset`/`style.setProperty`, live Shadow DOM `<slot>` flat-tree composition + `:host` scoped CSS + Custom Elements, IndexedDB (key ranges, cursors, unique indexes, rollback transactions), WHATWG Streams (`tee`/`pipe_to`), CORS evaluator, `MutationObserver`, `Range`/`Selection`, `DocumentFragment`, O(1) `id_index`, `:has()`/`querySelectorAll`, capture→target→bubble Events, `HistoryStack`, `WebStorage`, and `TimerQueue`.
  - **CSS Cascade L5, Color 4, `@import`, `@keyframes` & Layout (`pkg/css`, `pkg/cssom`, `pkg/layout`):** Recursive `@import` parsing (`url()`, media, `layer()`, `supports()`), live W3C cubic-bezier/`steps()` `@keyframes` style evaluator, Shadow DOM `:host` & `<slot>` flat-tree layout, space-separated `rgb(R G B / A)` & Color 4/5 (`oklch`/`oklab`/`color-mix`), `@layer`, CSS Nesting `&`, `@supports`, `@container`, `:has()`, Media Queries L4 `or`/`calc()`, `display: contents`, named Grid lines & `min/max/fit-content` tracks, Flexbox §4.5/`inline-flex`, CSS 2.1 §10.8.1 inline-block baseline alignment, live **UAX #9 BiDi / Arabic / Devanagari / UAX #14 CJK Kinsoku & Emoji ZWJ** shaping (**`120/120`** WPT Layout checks).
  - **Retained Compositor, Bilinear Paint, Canvas2D, OpenType & Media (`pkg/gpu`, `pkg/paint`, `pkg/canvas`, `pkg/font`, `pkg/woff2`, `pkg/shaper`, `pkg/media`):** CPU viewport reuse on scroll, 256×256 damage accounting in `FrameCompositor` + `DamageTracker` + `Mat4` 3D + validated WebGPU Command-Buffer IR, premultiplied 2×2 bilinear image sampling, arbitrary-angle `linear-gradient` & `conic-gradient`, `box-shadow` spread, `TransformOrigin2D` 2D `rotate`/`scale`, `filter`/`backdrop-filter`/`mix-blend-mode`, `COLR`/`CPAL` color emoji + 1000-UPM analytical AA Unicode symbol fallback glyphs (`⚡→←•✓` with zero tofu), Canvas2D `draw_image`/shadows/conic/`ellipse`/`lineDash`, and unified `decode_audio_auto` (WAV/FLAC/QOA/IMA-ADPCM) + WebAudio DSP/FFT + `AnimatedImageTimeline`.
  - **Protocols, Live WebSocket, Persistent Storage & Multi-Process Sandbox (`pkg/http2`, `pkg/net`, `pkg/ipc`, `pkg/sandbox`):** Recursive `@import` stylesheet fetcher, live RFC 6455 `ws://`/`wss://` client, atomic disk-backed `OriginStorageStore` (5 MB/origin quota, separate from the desktop session), GZIP/DEFLATE/Brotli, `POST`/`PUT`/`DELETE` + `multipart/form-data`, per-hop SSRF guard, HPACK+HTTP/2, wired **HSTS / CSP L3 / Mixed-Content L2 / COOP / COEP / CORP**, CRC32 binary `WorkerProtocol` (`WorkerRequest`/`WorkerResponse`), and live OS-sandboxed `--renderer-worker` execution (verified under strict macOS Seatbelt `(deny default)` + Linux/Windows specs).
- **Headless CLI, Interactive Agent Refs, Multi-Process Worker & Visual Oracle (`crimson-cli` — 7.38 MiB):** **`11 µs`** zero-paint Markdown, Readability `article`, `structured`, `a11y`, `wasm`, `--renderer-worker` + `worker-check`, `refs`/`refs-json` (`@e1..@eN` + diff), `ax` JSON, `chunks`, `tables`, `batch`, **CDP & WebDriver BiDi**, SSRF-hardened **MCP**, and Chromium visual diff oracle.

---

## Local benchmarks

Apple Silicon release build. The table shows the median run by total time across five batches of 100 iterations on `about:crimson` with concurrent development activity. These are local timings for a single page. Network, startup and display presentation are outside the measurement.

| Pipeline stage | Mean per operation |
|---|---:|
| HTML parse | 53 µs |
| Markdown extraction | 11 µs |
| Parse, JavaScript, CSS and layout | 603 µs |
| Software paint 1× (1024 × 680) | 1,077 µs |
| Software paint 2× (2048 × 1360) | 4,078 µs |
| Layout pipeline and 1× paint | 1,680 µs |

The five batches ranged from 1,590 to 1,626 µs for the layout pipeline and 1× paint. The [text wrapping measurements](docs/phase-10.md#text-wrapping) compare this build with `7df1a42` across 40 alternating pairs per workload.

The earlier [ordered list benchmark](docs/phase-10.md#list-layout-and-numbering) went from 8.19 ms at `f0bd07f` to 3.94 ms at `7df1a42` for 1,000 items. All 16 pairs improved at that size. At 100 items the difference was inconclusive.

The [scroll measurements](docs/phase-10.md#reusing-pixels-on-scroll) compare complete repaints with retained frames, including local workloads, the live page sample and the limits of the comparison.

To repeat one batch locally, run the following commands.

```sh
./bin/crimson-cli bench about:crimson 100
python3 tools/conformance/scorecard.py
```

---

## Quick Start

Install [Blood v0.0.25](https://github.com/anomalyco/blood/releases/tag/v0.0.25) for your operating system. Verify the release archive against its published SHA-256 digest before extraction. Keep the extracted toolchain together and add its directory to your `PATH`. The [CI workflow](.github/workflows/ci.yml) contains the exact archive hashes used for Apple Silicon and Linux x86-64.

```sh
blood --version
git clone https://github.com/nyfeblade/crimson-browser.git
cd crimson-browser
# For this development checkpoint
git switch phase10/integration

# Verify typecheck, 1,783 memory-scrubbed tests, and zero-finding lint
blood pkg fetch
git diff --exit-code -- package.lock
blood pkg fetch --frozen
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint

# Build release binaries (7.38 MiB CLI + 8.63 MiB native desktop browser)
mkdir -p bin
blood build apps/crimson-cli --release -o bin/crimson-cli
blood build apps/crimson-browser --release -o bin/crimson-browser

# Verify live OS-sandboxed multi-process renderer worker over CRC32 binary IPC
./bin/crimson-cli worker-check "$PWD/bin/crimson-cli" about:crimson
```

### Launch the Desktop Browser

Each top-level web document runs in a separate child process. The macOS build uses Seatbelt. Linux and Windows still lack verified OS sandbox enforcement. Local browser pages remain in the window. Desktop DevTools can inspect isolated documents. Extension edits are still unavailable there. Subresource GETs omit profile cookies. Use public test data only.

Run `./bin/crimson-browser --renderer-check` to exercise two isolated tabs without opening a window. See [desktop verification](docs/phase-10.md#isolated-desktop-documents).

Launch without a URL to open the local new tab. Press `Cmd+K` or `Ctrl+K` to search, or `Cmd+L` or `Ctrl+L` to focus the address bar. The **…** button opens zoom, find, bookmarks and developer tools. The bookmarks bar starts hidden. Toggle it with `Cmd+B` or `Ctrl+B`. The engine demo is still available at `about:crimson`.

```sh
./bin/crimson-browser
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

# Visual regression suite (18 checks) & Chromium pixel diffing
python3 tools/oracle/oracle.py smoke
python3 tools/oracle/oracle.py diff-all 960 600

# Run the repository’s 515 built-in checks
python3 tools/conformance/scorecard.py --conformance
```

---

## Architecture (28 packages, 24 with `caps: []`)

See [ARCHITECTURE.md](ARCHITECTURE.md), [SECURITY.md](SECURITY.md), [SWARM_PLAYBOOK.md](SWARM_PLAYBOOK.md), and [AGENTS.md](AGENTS.md).

- **Pure Core (`caps: []`, zero `unsafe`):** `core`, `font`, `woff2`, `shaper`, `dom`, `html`, `css`, `cssom`, `layout`, `paint`, `canvas`, `gpu`, `media`, `js`, `wasm`, `webapi`, `extract`, `devtools`, `engine`, `cdp`, `http2`, `ipc`, `sandbox`, `extensions`
- **Host packages** include `apps/crimson-host` and `pkg/net` (HTTP/TLS/Cookies/Cache/HSTS/CSP/SSRF guard)
- **Apps:** `apps/crimson-browser` (native cross-platform multi-tab desktop browser), `apps/crimson-cli` (headless renderer, extractor, Wasm runner, A11y auditor, CDP/BiDi, MCP, benchmark & oracle)

---

## Roadmap

- [x] **Phase 1 — Foundation:** 13-package Blood `v0.0.25` DAG, Arena DOM, HTML5 parser, CSS cascade, Flexbox, pure-Blood TrueType `.ttf` vector rasterizer, 2× Retina HiDPI, desktop GUI & CLI.
- [x] **Phase 2 — Speed & Modern Web Core:** O(1) CSS `RuleIndex`, `@media`, CSS Grid, HTML tables, `ImageBank` (PNG/JPEG/GIF/WebP + SVG 1.1), gradients, soft shadows, 0-alloc BGRA8 rasterizer, JS closures + auto-GC, LRU cache, multi-tab GUI.
- [x] **Phase 3 — Conformance & Typography:** ES2023 `class`/`async`/`await`/`RegExp`/`Map`/`Set`, CSS `calc()`/`clamp()`/floats/`inline-block`/transforms, WHATWG `parse_fragment`/`querySelectorAll`/DOM Events, TrueType `kern` kerning + bounded LRU glyph cache, RFC 6265 `CookieJar`, redirect-hop SSRF guard.
- [x] **Phase 4 — Full 24-Package Engine & Daily-Driver Browser (93,648 LOC, 585 scrubbed tests):** ES2025, 23-mode WHATWG HTML5 + 2,125 entities, CSS Cascade L5, Grid L2, Canvas2D, WOFF 2.0 + Brotli, HTTP/2 + HPACK, CDP/BiDi, and daily-driver Human Browser.
- [x] **Phase 5 — Live Production Web Parity & Interactive Agent Engine (105,300+ LOC, 700 scrubbed tests):** Persistent `JsSession`, live forms/`<details>`/`<select>`, HTTP `gzip`/`deflate`/`br`, SVG 1.1, interactive `@e1..@eN` agent refs, visually verified on 5 live production sites.
- [x] **Phase 6 (`v0.6.0`) — Live HTML5 `<canvas>` 2D, Host `fetch()`, Real-Web Layout Parity & A11y Audit (117,791 LOC, 858 scrubbed tests, 138/138 conformance):** Live JS `<canvas>` 2D, queued `fetch()`, HTTP `POST`/`PUT`/`DELETE` + `multipart/form-data`, `display: contents` + named Grid lines + Flexbox §4.5 + Media Queries L4, Windows-1252 transcoder, DevTools Box Model & Accessibility Auditor — visually verified across 10 production websites.
- [x] **Phase 7 (`v0.7.0`) — All 6 Chromium-75% Core Pillars (154,073 LOC, 26 packages, 1,194 scrubbed tests):** Pure-Blood **WebAssembly 1.0 VM (`pkg/wasm`)**, **GPU Compositor & WebGPU IR (`pkg/gpu`)**, **JS Hidden Classes / Inline Caches / Bytecode Optimizer / ES Modules (`pkg/js`)**, **OpenType `GSUB`/`GPOS` + `COLR`/`CPAL` + Arabic/Devanagari/BiDi (`pkg/font`, `pkg/shaper`)**, **Shadow DOM + IndexedDB + WebSocket + Streams (`pkg/webapi`)**, **WebAudio DSP + FLAC/H.264/VP9/AV1 (`pkg/media`)**, **CSS `filter`/`backdrop-filter`/`mix-blend-mode` (`pkg/paint`)**, and **Site isolation primitives + CRC32 Framed IPC v2 + HSTS/CSP L3 (`pkg/ipc`, `pkg/sandbox`)**.
- [x] **Phase 8 (`v0.8.0`) — Codebase Modularity, Live Engine Wiring & 337/337 Conformance (164,573 LOC across 193 modular files, 1,372 scrubbed tests, 337/337 conformance):** Refactored `pkg/js`, `pkg/css`, `pkg/layout`, and `pkg/html` into crisp modular files (<92 KB each); wired live UAX #9 BiDi / Arabic / Devanagari / CJK Kinsoku shaping directly into inline layout; wired pixel-exact dirty-rect incremental paint (`Page.render_incremental`), 2D `rotate`/`scale` rasterization, and `COLR`/`CPAL` color emoji blitting; added full SPA Web Globals + `<script type="module">` execution; fixed MDN top-nav flex/grid overlap; wired live HSTS/CSP/JS IC profiler telemetry into `crimson-browser`; scaled conformance to `337/337` (including 33 real `.wasm` binary tests) with green Linux & macOS CI.
- [x] **Phase 9 (`v0.9.0`) — Live JS↔Wasm, CSS `@import`, Shadow DOM Layout, CSS `@keyframes` & OS-Sandboxed Worker (183,451 LOC across 229 files, 1,453 scrubbed tests, 515/515 built-in checks):** Native JS `WebAssembly.validate`/`compile`/`instantiate`/`Memory` over `pkg/wasm`, JS `attachShadow`/`customElements`/`indexedDB`/`WebSocket` + ES2025 `Promise.try`/`Iterator`/`Math.sumPrecise`/`Float16Array`, recursive CSS `@import` fetching (fixing `docs.python.org/3/`), Shadow DOM `<slot>` flat-tree layout & `:host` scoped CSS, live CSS `@keyframes` ticker + stateful 256×256 tiled `FrameCompositor` in `crimson-browser`, bilinear image scaling & arbitrary-angle/conic gradients, 1000-UPM AA Unicode fallback glyphs (`ziglang.org` `⚡`), arXiv inline-block fix, live RFC 6455 `ws://`/`wss://` TCP/TLS client, atomic disk-backed `OriginStorageStore`, and verified macOS Seatbelt `(deny default)` multi-process `--renderer-worker` over CRC32 binary IPC.
- [x] **[Phase 10 development milestone](docs/phase-10.md)** covers nested browsing contexts, worker messaging, observers, dynamic script loading, XHR, CSSOM, desktop selection and clipboard, and upstream regression gates.

---

## License

MIT — see [LICENSE](LICENSE).
