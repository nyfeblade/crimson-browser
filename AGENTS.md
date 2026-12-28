# Crimson — Agent Guide (Blood v0.0.25)

**Goal:** Portable, enjoyable, human-usable web browser engine written from scratch in Blood (`v0.0.25`).
Read [ARCHITECTURE.md](ARCHITECTURE.md) and [SWARM_PLAYBOOK.md](SWARM_PLAYBOOK.md) before major changes.

## Workflow & Gates

```sh
blood test pkg/<name>/                    # fast inner loop (auto-syncs edits)
blood check && blood test && blood lint   # finish gate before commit/PR
blood build crimson.cli.main -o bin/crimson-cli
blood build crimson.browser.main -o bin/crimson-browser
```

- **Separate worktrees:** use a distinct store per git worktree (`--db .blood/store-<branch>`).
- **One package = one active writer:** never edit across unrelated `pkg/*` in a parallel sprint unless landing a `pkg/core` contract PR first.
- **Oracle ratchet:** never land a change that decreases pass counts on `html5lib`, WPT, `Test262`, or golden `image.diff` tests.

## Non-Negotiable Invariants

1. **Zero capabilities in engine core:** `pkg/{core,dom,html,css,layout,paint,js,engine}` MUST keep `caps: []` — zero filesystem, network, clock, FFI, or OS-specific code.
2. **Zero `unsafe`:** never use `std.Unsafe` anywhere in Crimson `.blood` code.
3. **Arena handles over pointers:** DOM nodes use `crimson.core.NodeId`, layout boxes use `crimson.core.BoxId`, JS heap objects use `crimson.core.ObjId`. Never introduce cyclic ownership.
4. **Portability first:** every visual feature must render identically through `crimson.paint`'s pure-Blood software RGBA8/BGRA8 rasterizer (used by both `crimson-cli` and `crimson-browser`).
5. **Visibility:** mark exported items and exported `pub struct` fields `pub`; mark internal helpers/fields `priv`. Never leave items bare.

## Blood v0.0.25 Quick Rules (Avoid Compiler Friction)

| Write | Never Write |
|---|---|
| `let x: u64 = 0`; `x += 1` | `let mut x` |
| `@derive(Copy, Eq, Show)` | `copy struct` |
| `pub fn f(x: T) -> U needs { S } fails { E }` | `needs`/`fails` before `-> U` |
| `f(mut x)`, `f(move x)` (method `mut` is auto) | omitting `mut`/`move` on free fns |
| `.Some(v)`, `.None`, `if x is .Some(v)` | `Option.Some { value: v }` |
| `x.to_u64()`, `x.to_f32()`, `x.to_u8()` | `x as u64` |
| `s.len()`, `s.byte(i)`, `v.len()` | `s.len`, `v[i]` unchecked on untrusted idx |
| `v.get_view(i)` / `v.get_cloned(i)` | `v.get(i)?` when expecting `Option` |
| `xs.filter { x => x.ok }` | `|x| x.ok` |
| `//` or `///` comments | `/* ... */` (rejected) |
| One statement per line, no trailing `;` | C-style `;` everywhere |
| `std.SecureMap` for untrusted web keys | `Map` for untrusted attacker-chosen keys |
| `s.push(t)` or `"$a $b"` | `a + b` on `str` |

## Package Ownership Map

| Package | Namespace | Caps | Owns |
|---|---|---|---|
| `pkg/extensions` | `crimson.extensions` | `[]` | Local manifest validation, per-generation grants, host patterns and script matching |
| `pkg/core` | `crimson.core` | `[]` | `Rect`, `Color`, `NodeId`/`BoxId`/`ObjId`, `Url`, `FontMetrics`, ASCII helpers |
| `pkg/dom` | `crimson.dom` | `[]` | Arena `Document`, `Node`, attributes, tree mutation, events, selectors helpers |
| `pkg/html` | `crimson.html` | `[]` | WHATWG HTML5 tokenizer, entity decoder, tree builder |
| `pkg/css` | `crimson.css` | `[]` | CSS Syntax L3 parser, Selectors L4, cascade, custom properties, `ComputedStyle`, UA CSS |
| `pkg/layout` | `crimson.layout` | `[]` | Box tree, BFC/IFC/Flexbox/Grid/Positioning/Tables, hit-testing, JSON rect dump |
| `pkg/paint` | `crimson.paint` | `[]` | `DisplayList`, pure-Blood RGBA8/BGRA8 rasterizer, font renderer, `image`/`svg` blit |
| `pkg/js` | `crimson.js` | `[]` | ES2023 lexer/parser/bytecode compiler/VM, index-based mark-and-sweep GC |
| `pkg/extract` | `crimson.extract` | `[]` | Zero-paint Markdown, link extractor, compact `@e1/@e2` agent interactive ref snapshots |
| `pkg/engine` | `crimson.engine` | `[]` | `Page` pipeline, JS ↔ DOM bridge, input/scroll/link handling, DevTools snapshot |
| `pkg/net` | `crimson.net` | `[Net,Fs,...]` | HTTP/1.1+2, HTTPS (`pkg/http`), redirects, gzip/deflate/zstd/brotli, cookies, `data:`/`file:` |
| `apps/crimson-cli` | `crimson.cli` | Host | Headless PNG render, layout-rect JSON dump, JS eval, SIMD `image.diff` oracle |
| `apps/crimson-browser` | `crimson.browser` | Host + `ui` | Cross-platform desktop GUI over `pkg/ui` (tabs, URL bar, live viewport, DevTools) |
