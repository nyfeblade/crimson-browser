# Crimson Architecture

See the [Phase 10 implementation notes](docs/phase-10.md) for script loading, browsing context boundaries, desktop input and verified coverage.

**Crimson** is a portable, human-usable web browser engine written from scratch in **Blood**, architected from day one for:

1. **Enjoyable human browsing** — real visual layout (BFC, IFC, Flexbox, Grid, positioning, stacking contexts), interactive DOM + ES2023 JavaScript, forms, scrolling, tabs, and DevTools (not a scraping-only headless stub).
2. **Works anywhere** — 100% of the browser engine core (`pkg/{core,dom,html,css,layout,paint,js,engine}`) declares `caps: []` (zero host I/O, zero FFI, zero `unsafe`). It builds and tests identically on macOS, Linux, Windows, headless servers, CI, and WebAssembly.
3. **High-parallelism multi-agent development** — clean package boundaries with narrow, frozen core data contracts so 10–15 parallel agent threads can push independent subsystems without merge contention.

---

## 1. Package Dependency DAG & Capability Firewall

```text
crimson.core          (caps: [])  Geometry, Color, Handles, URL, FontMetrics
 ├── crimson.dom      (caps: [])  Arena DOM tree, Attrs, Events, Mutation log
 │    ├── crimson.html (caps: []) WHATWG HTML5 tokenizer + tree builder
 │    └── crimson.css  (caps: []) CSS Syntax L3, Selectors L4, Cascade, ComputedStyle
 ├── crimson.layout   (caps: [])  Box tree, BFC/IFC/Flex/Grid/Tables, Hit-test, JSON dump
 ├── crimson.paint    (caps: [])  DisplayList IR, Pure-Blood RGBA8 Rasterizer, Font/Image/SVG
 ├── crimson.gpu      (caps: [])  Retained viewport, scrolling, damage tracking, tile accounting
 ├── crimson.js       (caps: [])  ES2023 parser, bytecode compiler/VM, index-based GC
 ├── crimson.extensions (caps: []) Manifest validation, site matching and permission grants
 ├── crimson.engine   (caps: [])  Page/Frame pipeline, JS<->DOM bindings, Input, DevTools data
 └── crimson.net      (caps: Net/Fs/Clock/Random/Process/Scheduler) HTTP/1.1+2, TLS, Brotli/Gzip, Cookies
        ├── apps/crimson-host     Shared script, XHR, image, frame and worker request dispatch
        ├── apps/crimson-cli      Headless PNG render, layout-rect JSON dump, SIMD image.diff oracle
        └── apps/crimson-browser  Cross-platform native GUI (pkg/ui: Metal / Vulkan / D3D12)
```

### Optional extension host

The [extension contract](docs/extensions.md) separates pure policy, separate JS sessions and restricted document edits from host-owned file access, signature verification, storage and grant prompts. Embedders choose whether to expose this facility. The CLI and desktop app share the Blood implementation in `apps/crimson-host`.

### Host and document ownership

`crimson.engine.Page` owns its document, script queue, frame tree and worker runtime. Each child or worker gets its own JS heap. Navigation invalidates stale frame handles. The engine builds requests and consumes responses. The shared Blood host in `apps/crimson-host` applies network policy, resolves imports, checks redirects and feeds results back to the requesting realm. Worker turns are cooperative. The sandboxed CLI renderer process uses a separate IPC protocol.

The engine recomputes style and layout after live DOM or CSSOM edits. A layout revision lets the desktop app revalidate selections against current painted geometry. The app owns native clipboard access and checks focused controls and ancestors before reading clipboard contents.

**Script measurements.** The [CSSOM View bridge](pkg/js/src/view_geometry.blood) uses the [reachable layout boxes](pkg/layout/src/view_geometry.blood) for element rectangles, offsets, client and scroll dimensions. Each page publishes a layout revision. The first geometry read indexes the committed box tree. Further reads reuse that index until invalidation. Ordinary panning reuses document coordinates. Sticky positioning invalidates the projection.

During [a script turn](pkg/js/src/page_turn.blood), the page lends its document, fonts and available layout to a pure Blood service. Initial reads use the host document directly. After DOM writes, the first read creates a private copy and applies pending edits with the same function used for commit. Later reads apply only new edits to that copy. Style and geometry reads share the cascade. Measurements preserve decoded dimensions for unchanged image sources. Script scheduling and permanent node bindings happen only on commit. The standalone VM keeps its portable fallback. [The text consistency check](tools/oracle/text_geometry.cjs) compares JavaScript rectangles with the next committed layout before and after a font-size change.

The visual viewport currently tracks the single CSS viewport. Full transforms, nested scrolling and separate pinch zoom remain open. Run [the comparison](tools/oracle/geometry.cjs) against a release desktop worker and a local Chromium executable.

### Desktop process boundary

The window owns the address bar, tab identities, history, cookie jar, native clipboard, and texture uploads. A navigation task handles the top-level fetch, including startup and form submission. It stages the response bytes alongside a browser-authored loading page. A unique request ID guards history, cookie and cache updates. Escape cancels the pending request or restores the address. Back and Forward update the committed history position when a matching result arrives.

An active web document gets its own child of the desktop executable. Each tab can retain its child while inactive. Up to eight broker tasks take blocking pipe operations off the event loop. The broker launches a fresh process on document replacement, even for a same-URL reload. The child loads system fonts and uses an in-memory filesystem for page work. It parses markup and styles, executes scripts, lays out the document and paints. Frames and dedicated web workers within that document still share the child process. Built-in pages and escaped error pages remain in the window process. A failed renderer shows a local error with a reload path.

The desktop protocol in `apps/crimson-browser/src/desktop_wire.blood` uses a four-byte little-endian length, a JSON control message up to 256 KiB and an optional raw body. Documents and individual resources are limited to 16 MiB. The subresource broker accepts up to 256 GET requests and 128 MiB per document. It rejects private literals, local destinations, HTTPS downgrades and arbitrary request headers. The child performs resource-specific policy checks and redirects. The broker rechecks destinations against the document policy but does not independently identify the exact resource type. The desktop cookie jar stays out of subresource requests.

The window submits at most one request per active document at a time. Adjacent pointer moves and wheel events coalesce. A request can also carry a resize, zoom, text, find or console input. The receiver checks frame size, viewport dimensions, format and document identity before upload. A full pixel buffer may use up to 64 MiB. On a retained frame the window shifts existing rows and copies the changed band, including all newly exposed rows. New documents, tab switches and resizes require a full frame. The window overlays the scrollbar for presentation and restores its backing pixels afterward. Idle replies carry no pixels.

DevTools only requests the selected panel. Elements sends up to six labels with document-local node handles. The child validates selections before inspecting computed styles or the box model. Pointer moves and idle ticks can reuse the previous element list. The Network panel combines the broker’s request log with the renderer’s compositor and JS counters. The console evaluates input in the document process. History remains in the window.

A font change can rebuild layout using the existing computed styles. A viewport change must also reevaluate media queries. The animation sampler tracks affected elements and rebuilds its box index after layout. Changes to opacity alone update those boxes in place. Other animated style changes still require layout.

Layout chooses each image source from preceding `<picture>` sources or the `<img>` fallback. It evaluates media conditions and `sizes` with the CSS engine at the layout viewport, then compares candidate densities against the current 2× target. The image request queue and paint use that same key. `Page.image_requests()` inventories all sources. `Page.take_image_loads()` consumes eligible requests after layout or scrolling and captures SVG sizing and color. `Page.take_image_requests()` gives embedders the same selection as key and URL pairs. The scheduler reuses paint offsets for fixed and sticky boxes and skips discovery between viewport thresholds when layout stays unchanged.

The CLI uses `crimson.host.dispatch_images` for deterministic capture. The isolated desktop renderer presents the first frame before image loading. Each later turn can fetch and decode up to two eligible images, in sequence. A slow response can delay the next frame in that tab. Other tabs use independent renderer pipes. Closing a tab or replacing a document discards late replies.

`Page.install_image` invalidates incremental paint and reconciles the image's intrinsic dimensions with the selected density for each element. SVG dimensions come from the source geometry. Two elements can use the same decoded pixels at different CSS sizes. The CLI uses `Page.queue_image` and `Page.finish_images` to update layout once per batch when automatic dimensions change. The desktop passes the tab's fonts through the same layout path on delivery. Both paths update child viewports, scroll bounds and layout observers before painting.

### Capability Invariant
* **No engine package may ever declare host capabilities.** All network fetches, file reads, timers, and OS window events cross strictly into `crimson.engine` as explicit data values (bytes, timestamps, input events) and come back out as explicit effect requests (`LoadRequest`, `TimerRequest`, `NavigationAction`, `FrameBuffer`).
* Every engine test is **100% deterministic**, runs offline in milliseconds under `blood test`, and can be property-tested with `pkg/verify`.

---

## 2. Blood-Native Memory Model (Zero `unsafe`)

Traditional C++ browser engines rely heavily on raw cyclic pointer graphs (`Node* parent`, `JSObject* wrapper`), which cause use-after-free bugs and clash with value-semantics ownership. Crimson uses **arena-indexed pools** across every core subsystem:

### 2.1 Arena DOM (`crimson.dom`)
* Nodes are stored contiguously in `Document.nodes: Vec<NodeSlot>`.
* References use copyable integer handles (`NodeId { raw: u32 }`, where `0` is `NodeId.none()`).
* Tree links (`parent`, `first_child`, `last_child`, `prev_sibling`, `next_sibling`) are `NodeId` values.
* Benefits: zero aliasing issues, zero reference cycles, cache-friendly traversals, trivial serialization/snapshotting for DevTools and tests.

### 2.2 Arena Style & Layout (`crimson.css`, `crimson.layout`)
* `StyleSheet` rules and `ComputedStyle` values are plain value structs stored in indexed tables (`StyleTable` keyed by `NodeId`).
* The cascade allocates node-indexed style and text tables independently for `::before` and `::after`. The first generated value on each side creates its tables. An empty string generates a box, while `content: none` leaves the tables unused. Use the `StyleTable` accessors for lookups.
* `LayoutTree` stores `LayoutBox` nodes in a flat `Vec<LayoutBox>` addressed by `BoxId`, with explicit `content_rect`, `padding_rect`, `border_rect`, `margin_rect`, plus inline `TextRun` fragments.
* Layout emits a deterministic JSON layout-rect dump (`LayoutTree.to_json()`) so the differential oracle can compare Crimson's computed coordinates box-for-box against headless Chromium.

The style cascade resolves animation targets to their base computed style and winning keyframe rule. Layout records the affected boxes. A tick samples those targets, skips unchanged styles and updates opacity on existing boxes. Geometry changes rebuild layout. A new cascade replaces the bindings, and an image reflow refreshes box indices. Finite effects stop requesting ticks after applying their fill mode.

Layout supplies the same fixed and sticky offsets to painting, lazy image scheduling and hit testing. Paint and pointer traversal use the same sibling order in opposite directions. Backgrounds separate their positioning area from the visible paint bounds. The document canvas propagates root or body backgrounds, and fixed backgrounds use the viewport.

#### Control sizing

The cascade sets defaults for controls before applying author declarations. Layout measures text fields using the current font and column count. Buttons measure their actual children. In a flex row, a percentage width may depend on the parent width it helps determine. Crimson resolves this cycle against zero for a compressible control’s minimum contribution, retaining padding and borders. An auto width with only a percentage maximum is a deliberate compatibility choice. Chromium 161 retained the natural minimum in our tests, so Crimson applies the cap after the parent resolves its width. See the [CSS Sizing rules for cyclic percentages](https://www.w3.org/TR/css-sizing-3/#cyclic-percentage-contribution) and the [control tests](tools/oracle/controls.py).

Flex layout counts outer sizes when computing the space to recover. It weights each item’s share by its shrink factor times its inner basis, excluding borders and padding, following [CSS Flexbox §9.7](https://www.w3.org/TR/css-flexbox-1/#resolve-flexible-lengths). Collapsed whitespace between items creates no gap.

Fields paint the live value with the same positioned text runs used by the insertion caret. Passwords use masked runs. Empty fields position the caret at the start of the placeholder. Edits currently append or erase at the end. Text clips to the content box. Root scrolling rounds the final extent to a CSS pixel and preserves fractional intermediate positions.

#### Flexible grid tracks

A bare `fr` track and `minmax(auto, …fr)` use the same automatic minimum. An explicit zero keeps the minimum fixed at zero. For a single flexible column, layout measures the item’s minimum contribution, including margins, borders and padding. A declared minimum or scrollable overflow can allow content to shrink. Clipping alone retains the automatic minimum.

Columns resolve before rows. Flexible rows collect item heights during normal layout. Both axes use [CSS Grid’s fraction calculation](https://www.w3.org/TR/css-grid-2/#algo-find-fr-size) for definite space. Each pass sets aside the tracks that cannot fit their share, then divides the remaining space by the remaining weight with a denominator of at least one. The fraction only decreases, so the solver needs no per-pass allocation. Indefinite rows use the largest measured size per fraction. Contributions from items spanning multiple flexible tracks and percentage-dependent descendants remain incomplete.

#### Line breaking

Intrinsic sizing and final layout share a `WrapCursor`. It scans ASCII text for spaces and breakable hyphens and uses the shaper’s boundary table for Unicode and keep-all text. The same loop fits both kinds of text around floats and handles overflow. Each segment borrows its range from the line until layout appends it to a text fragment. A break after a hyphen preserves the hyphen without inserting a space.

Text lines retain the parent’s baseline and minimum line height. A decorated inline span can paint its padding above and below the line. Minimum-only sizing can scan ordinary ASCII words without allocating a normalized line. In the font reader, a bounded filter skips searches for impossible kerning pairs. A filter hit still checks the original font data. Large tables fall back to the full lookup.

#### List items

The cascade resolves direction before logical spacing. It records each list item on entry and numbers the group when its parent finishes. Nested groups finish first. Even a reversed list without an explicit start needs only a scan of the completed group. Layout can reuse each ordinal across line breaks and resizes.

An inside marker consumes space in the first line. An outside marker sits beyond the inline-start border and shares the first in-flow baseline without changing the text width. Paint uses the same fragment for text labels and the bounds of geometric bullets.

#### Retained viewport

The desktop `FrameCompositor` and an embedder calling `Page.render_incremental` share `crimson.gpu.repaint_scroll`. The caller keeps one framebuffer between frames. The renderer compares the old and new display lists in document coordinates. For a vertical scroll of whole device pixels at 1× or 2×, it can move the overlapping rows in place. Fractional device offsets, incompatible clip or group changes, surface changes and stale image generations trigger a full repaint. Callers replacing an entire document, image bank or font set must invalidate the retained frame.

A new strip is exposed at the leading edge. Pinned elements and edits add their old and new bounds. The planner projects each outer transform in its own subtree, expands damage across connected blur regions and merges touching bands. This keeps a pinned header and an exposed bottom strip from invalidating the rows between them. It replays the original display list in paint order for each band. The scrollbar is a separate overlay with a narrow saved strip so the thumb never moves with the document.

Tile counts describe the 256 × 256 device-pixel tiles touched by repaint. They exclude row copies, overlay work and texture upload. The backing store covers the visible viewport. Rasterization and scrolling still run on the CPU, and the desktop uploads the complete surface.

### 2.3 Index-Based Tracing GC for JavaScript (`crimson.js`)
* All heap-allocated JS values (Objects, Arrays, Functions, Closures, Scopes, Bound DOM Wrappers) live in flat arenas indexed by `ObjId` (`u32`).
* `JsValue` is a compact `@derive(Copy)` value (primitives inline + `ObjId` handles; interned string handles `StrId`).
* Garbage collection is a **pure-Blood mark-and-sweep collector** operating over integer IDs and a `Vec<bool>` mark bitset — **zero raw pointers, zero `std.Unsafe`**.
* Because DOM nodes are also indexed by `NodeId`, cross-boundary JS ↔ DOM reference cycles (e.g., DOM node → event listener closure → DOM node) are traced uniformly in a single mark phase.
* **Execution tier:** Bytecode compiler + stack/register bytecode VM (QuickJS / early LibJS style). No JIT in Phases 1–4 — maximizing Test262 spec compliance and simplicity.

---

## 3. Portable "Works Anywhere" Rendering Pipeline

Crimson separates **what to draw** from **where it is shown**:

1. **Stacking and display lists.** Layout builds a shared paint order after positioning and updates it when animated opacity crosses a stacking boundary. Ordinary parents keep their child list. Parents whose painting differs from layout use an entry in `LayoutTree.paint_orders`. A positioned box with automatic `z-index` can contribute descendants to an enclosing context. Explicit zero on a positioned box, a flex item or a grid item creates a separate context. Overflow clips travel with descendants that paint outside their immediate parent. The display list walks this order forward. Links, form controls and text selection walk it backward. Call `rebuild_stacking()` after constructing a tree by hand. [The offline comparison](tools/oracle/stacking.cjs) checks a sampled color and a link target per document against Chromium.
2. **`crimson.paint.Rasterizer` (Pure Blood):**
   * Renders any `DisplayList` deterministically into a tightly packed `Framebuffer` (`RGBA8` or `BGRA8`) in pure Blood.
   * Uses a pluggable `FontMetrics` / glyph rasterizer interface: starts with a crisp embedded pure-Blood bitmap/vector font (zero external font dependencies, works identically on any OS/CI/Wasm), with a clean upgrade slot for a pure-Blood TrueType/OpenType/WOFF2 outline rasterizer (`pkg/font` in Phase 3/4).
   * Decodes PNG, JPEG, GIF, WebP via Blood's `pkg/image` and renders SVG via Blood's `pkg/svg`.
3. **Dual Frontends Sharing the Exact Same Pixels:**
   * **`apps/crimson-cli`:** Renders pages to PNG via `pkg/image`, compares against golden/Chromium PNGs via `image.diff`, dumps DOM/layout JSON, and evaluates JS. Works on any terminal or CI server with zero display server.
   * **`apps/crimson-browser`:** Opens a cross-platform native desktop window via Blood's `pkg/ui` (Metal on macOS, Vulkan/wgpu on Linux, D3D12 on Windows). Browser chrome (URL bar, tabs, Back/Forward/Reload, status bar, DevTools drawer) uses native `pkg/ui` widgets; the webpage viewport uploads Crimson's rendered framebuffer to a GPU texture (`upload_external` / `upload_image`) and forwards pointer, click, wheel, and keyboard events straight to `crimson.engine`.

Because both headless tests and the live GUI display the **exact same `Framebuffer`**, visual regressions caught by `image.diff` match 1-to-1 with what humans see on screen.

---

## 4. Verification Oracles (Convergence Engine)

High-throughput agent swarms only converge when gated by automated, unforgiving oracles:

| Subsystem | Automated Oracle | Gate Rule |
|---|---|---|
| `crimson.html` | `html5lib-tests` tokenizer & tree-construction suites | Pass count strictly monotonic |
| `crimson.css` | WPT `css-syntax`, `selectors`, `css-cascade`, `css-variables` | Pass count strictly monotonic |
| `crimson.layout` | Headless Chromium layout-rect JSON diff (`tools/oracle`) + WPT `css-flexbox`/`css-grid` | Max box delta shrinking, zero regressions |
| `crimson.paint` | `crimson-cli --diff-png` using SIMD `image.diff` against Chromium screenshots | Pixel mismatch % strictly decreasing |
| `crimson.js` | **Test262** runner via `crimson-cli --eval-js` | Pass count strictly monotonic |
| `crimson.engine` | Top-100 real-world site smoke corpus (no panic, renders, links clickable) | Zero crashes / hangs |

---

## 5. Security posture

The engine accepts an enforcing CSP header before script discovery. It evaluates script, handler and string-compilation permissions in each document. The host applies resource policy before network dispatch and on redirects. Cookie scope and site keys use the same pinned public suffix table. Explicit browser navigation and page-initiated requests follow separate paths. See [security requirements](SECURITY.md) for the limits that remain before authenticated use.

The macOS CLI and desktop launchers use the Seatbelt renderer profile. The Linux and Windows paths start new processes without verified OS policy enforcement. The optional extension host stays in the broker and has no bridge to an isolated document. See [security limits](SECURITY.md).

Crimson is engineered first as a **fast, enjoyable, portable human browsing experiment**:
* Blood's `pkg/http` / `pkg/tls` are explicitly **early pre-alpha and unaudited**. Do **not** enter banking credentials or sensitive secrets into Crimson until audited TLS and OS process sandboxing land.
* Basic web hygiene *is* implemented as part of normal browsing compatibility: same-origin checks, `HttpOnly`/`Secure` cookie flags, bounded allocations/recursion depths to prevent runaway OOM crashes on hostile pages.
