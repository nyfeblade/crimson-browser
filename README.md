<div align="center">

# Crimson — Blood Browser Engine

**A blazing-fast, portable human desktop browser & AI agent web engine written completely from scratch in [Blood](https://blood-lang.org) (`v0.0.25`).**

Zero `unsafe`. Zero C/C++ FFI. Capability-firewalled (`caps: []`) core. Native multi-tab GUI (macOS / Linux / Windows) + 14 µs headless agent CLI in a **4.8 MB** binary.

[![Blood v0.0.25](https://img.shields.io/badge/Blood-v0.0.25-dc143c?style=flat-square)](https://blood-lang.org)
[![Zero Unsafe](https://img.shields.io/badge/unsafe-0%20lines-16a34a?style=flat-square)](SECURITY.md)
[![Core Capabilities](https://img.shields.io/badge/engine%20caps-%5B%5D%20pure-2563eb?style=flat-square)](ARCHITECTURE.md)
[![License: MIT](https://img.shields.io/badge/License-MIT-0f172a?style=flat-square)](LICENSE)

<br />

<img src="docs/screenshots/about-crimson.png" alt="Crimson Blood Browser Engine rendering about:crimson with 2x Retina TrueType fonts, linear gradient hero, soft box shadows, inline SVG logo, CSS Grid, HTML table, and live JS closure mutations" width="880" />

*Rendered 100% by Crimson's pure-Blood software rasterizer & TrueType vector font engine — zero Chromium, zero WebKit, zero FreeType, zero Skia.*

</div>

---

## Why Crimson?

Most browser engines written from scratch are either headless-only scrapers or multi-hundred-megabyte C++ monoliths. **Crimson** is a dual-mode **Blood browser engine** architected from day one for **both** real humans and AI agents:

- **Built for Humans (`crimson-browser` — 4.8 MB):** Cross-platform native desktop browser (macOS Metal, Linux Vulkan/wgpu, Windows D3D12 via Blood `pkg/ui`) with multi-tab browsing (`Cmd+T` / `Cmd+W` / `Cmd+R`), live window resizing, smooth 2× Retina HiDPI TrueType typography, gradients, soft shadows, rounded borders, PNG/JPEG/GIF/WebP & SVG 1.1 rendering, and zero-allocation frame updates.
- **Built for AI Agents & Scrapers (`crimson-cli` — 3.8 MB):** Zero-paint Markdown extraction in **14 µs/page** (~71,000 pages/sec on a single core), structured HTML `<table>` extraction, deterministic `@e1`/`@e2` interactive accessibility refs, built-in JSON-RPC stdio **MCP server** with SSRF protection, and SIMD PNG differential oracle (`image.diff`).
- **Insanely Light on CPU & Memory:** Reusable zero-allocation BGRA8 framebuffer (verified **0 heap allocations per warmed frame**), O(1) CSS selector `RuleIndex`, O(1) glyph cache with ASCII fast tables, and a 32 MiB bounded LRU network cache.
- **Security-First by Architecture:** All 10 engine core packages (`core`, `font`, `dom`, `html`, `css`, `layout`, `paint`, `js`, `extract`, `engine`) declare **`caps: []`** — the Blood compiler statically proves the HTML/CSS/JS/font/image parsers can **never** touch the filesystem, network, clock, or OS syscalls. Every commit is verified under `BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1`. See [SECURITY.md](SECURITY.md).

---

## Real Benchmarks

Measured on Apple Silicon (single core, `--release`, 100 iterations on `about:crimson`, 6.3 KB HTML with linear gradients, soft drop shadows, inline SVG, 3-column CSS Grid, HTML table, and live JS closures + auto-GC):

| Pipeline Stage | Latency (Single Core) | Throughput (Single Core) |
|---|---:|---:|
| HTML5 Parse | **27 µs** | ~37,000 pages/s |
| Zero-Paint Markdown Extraction | **14 µs** | ~71,000 pages/s |
| Full Parse + JS VM + CSS Cascade + Grid/Table Layout | **238 µs** | ~4,200 pages/s |
| 0-Alloc Software Paint 1× (`1024×680` BGRA8, TTF cached) | **1.54 ms** | **648 FPS** |
| 0-Alloc Software Paint 2× (`2048×1360` Retina BGRA8, TTF cached) | **4.34 ms** | **230 FPS** |
| Full End-to-End 1× (HTML → JS → CSS → Layout → BGRA8 Frame) | **1.78 ms** | **561 pages/s** |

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

# Verify typecheck, memory-scrubbed tests, and zero-finding lint
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint

# Build release binaries (3.8 MB headless CLI + 4.8 MB native desktop browser)
blood build apps/crimson-cli --release -o bin/crimson-cli
blood build apps/crimson-browser --release -o bin/crimson-browser
```

> **Cross-platform support:** `crimson-cli` and all 10 `caps: []` engine packages build cleanly on **macOS, Linux (Ubuntu/Debian/Fedora/Arch/Alpine/musl), Windows x86-64, and WebAssembly**. `crimson-browser` runs natively via Metal (macOS), Vulkan/`wgpu-native` + Wayland/XCB (Linux), and Direct3D 12 (Windows), with automatic DPI scaling (`1x`–`3x`), `Cmd`/`Ctrl` shortcuts, and multi-distro font discovery (`./fonts/*.ttf` or system fonts).

### Launch the Desktop Browser

```sh
./bin/crimson-browser about:crimson
./bin/crimson-browser https://example.com
```

### Use the Headless Agent & Scraping CLI

```sh
# Render any page or HTML file to 2x Retina PNG
./bin/crimson-cli render about:crimson out.png 1024 680

# Zero-paint Markdown extraction (~14 us/page)
./bin/crimson-cli md https://example.com

# Structured HTML table extraction
./bin/crimson-cli tables about:crimson

# Interactive accessibility snapshot with @e1/@e2 refs
./bin/crimson-cli snapshot about:crimson

# Evaluate JavaScript in Crimson's pure-Blood bytecode VM
./bin/crimson-cli js "const fib = n => n <= 1 ? n : fib(n-1) + fib(n-2); fib(12)"

# Start the SSRF-guarded JSON-RPC stdio MCP server for AI agents
./bin/crimson-cli mcp
```

---

## Architecture

Crimson is structured as a strict, acyclic 13-package Blood workspace designed for parallel multi-agent development (Claude Code, Codex, Antigravity) with zero merge conflicts:

```text
                       ┌──────────────────────┐     ┌──────────────────────┐
                       │  apps/crimson-cli    │     │ apps/crimson-browser │
                       │  Headless / MCP /    │     │ Native Multi-Tab GUI │
                       │  Visual Oracle       │     │ Metal / Vulkan / D3D │
                       └──────────┬───────────┘     └──────────┬───────────┘
                                  │                            │
                         ┌────────▼────────┐          ┌────────▼────────┐
                         │    pkg/net      │          │   pkg/engine    │
                         │ HTTP/TLS/Cache  │          │   Page / Tabs   │
                         │  SSRF Guard     │          │   caps: []      │
                         └─────────────────┘          └────────┬────────┘
                                                               │
         ┌──────────────────┬──────────────────┬───────────────┼───────────────┬──────────────────┐
         ▼                  ▼                  ▼               ▼               ▼                  ▼
    pkg/html           pkg/css            pkg/layout       pkg/paint        pkg/js          pkg/extract
  HTML5 Parser      RuleIndex O(1)     Flex/Grid/Table   0-Alloc BGRA8    Bytecode VM      14us Markdown
  WHATWG Entities   @media / L4        Floats/Position   TTF/SVG/Shadow   Closures + GC    Tables / @eN
    caps: []           caps: []            caps: []         caps: []        caps: []          caps: []
         │                  │                  │               │
         └──────────────┬───┴──────────────────┘         ┌─────▼─────┐
                        ▼                                │ pkg/font  │
                     pkg/dom                             │ Pure TTF  │
                    Arena DOM                            │  caps: [] │
                     caps: []                            └─────┬─────┘
                        │                                      │
                        └──────────────────┬───────────────────┘
                                           ▼
                                       pkg/core
                             Rect / Color / URL / Handles
                                       caps: []
```

Deep-dive docs:
- [ARCHITECTURE.md](ARCHITECTURE.md) — Arena DOM, DisplayList IR, zero-alloc frame loop, and package contracts
- [SECURITY.md](SECURITY.md) — `caps: []` compile-time capability firewall, SSRF protections, and threat model
- [SWARM_PLAYBOOK.md](SWARM_PLAYBOOK.md) — Parallel `git worktree` multi-agent development protocol
- [AGENTS.md](AGENTS.md) — Blood `v0.0.25` coding rules, invariants, and verification gates

---

## Engine Status & Roadmap

- [x] **Phase 1 — Foundation:** 13-package Blood `v0.0.25` DAG, Arena DOM, HTML5 parser + entities, CSS cascade, Flexbox, pure-Blood TrueType `.ttf` vector rasterizer, 2× Retina HiDPI, cross-platform native desktop GUI, and headless CLI.
- [x] **Phase 2 — Speed & Modern Web Core:** O(1) CSS `RuleIndex`, `@media`, Selectors L4, CSS Grid, HTML tables, list markers, `ImageBank` (PNG/JPEG/GIF/WebP + SVG 1.1), linear gradients, soft SDF shadows, 0-alloc BGRA8 rasterizer (230 FPS @ 2× Retina), JS closures/arrow functions/try-catch/built-ins/auto mark-and-sweep GC, 32 MiB LRU cache, SSRF-guarded MCP server, and multi-tab desktop browser.
- [ ] **Phase 3 — Conformance & Interactivity (In Progress):**
  - JS ES2023 (`class`/`extends`, prototypes, destructuring/spread, `Map`/`Set`, pure-Blood `RegExp`, `Promise` microtasks & `async`/`await`, Test262 suite)
  - CSS `calc()`/`clamp()`, `border-box`, `flex-wrap`, Grid spans, floats & `clear`, `inline-block`, `transform: translate(...)`, form control layout
  - WHATWG `html5lib` tree-builder recovery, `querySelectorAll`, form serialization, and capture/target/bubble DOM Events
  - Smart Readability extractor, AX JSON, hardened redirect-hop SSRF guard, RFC 6265 CookieJar, CDP JSON-RPC protocol, TrueType `kern` kerning, and Chromium differential oracle
- [ ] **Phase 4 — Production Browser & Security:** 2-process OS renderer sandbox, audited TLS stack, WOFF2 web fonts, full Playwright/CDP server, and WPT / Test262 live conformance dashboards.

---

## Contributing

Crimson is actively developed and welcomes contributors (human and agent alike!). Before opening a PR, please ensure:

```sh
blood check
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood lint
```

All core packages under `pkg/{core,font,dom,html,css,layout,paint,js,extract,engine}` must maintain `caps: []` and zero `unsafe`.

---

## License

MIT — see [LICENSE](LICENSE).
