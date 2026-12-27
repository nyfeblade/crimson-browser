# Crimson Phase 4 — Track 07: WOFF2 Web Fonts, OTF/CFF & HarfBuzz-Class Shaping

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t07-font-woff2-shaper` (branch `swarm/t07-font-woff2-shaper`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t07-font-woff2-shaper`
- You OWN ONLY: `pkg/font/**`, `pkg/woff2/**`, and `pkg/shaper/**`
- NEVER touch any file outside those 3 packages. Keep `caps: []`, zero `unsafe`, and 0-alloc glyph cache hits!

## Mission: Web Fonts (`@font-face`) & Publication-Grade International Typography
Read `AGENTS.md`, `pkg/font/src/*`, `pkg/woff2/src/*`, and `pkg/shaper/src/*`.
1. **`pkg/woff2`:** Full WOFF 2.0 (`wOF2`) decoder (base-128 UIntBase128 & 255UInt16 readers, 63 known-tag table directory, Brotli decompression, `glyf`/`loca` transformed stream reconstruction with triplet coordinate decoding, `hmtx` transform reconstruction, SFNT checksum & directory rebuild) + WOFF 1.0 full test coverage so real Google Fonts `.woff2` files load directly into `crimson.font`!
2. **`pkg/font`:** OpenType **CFF (`CFF `) cubic Bézier outlines** alongside TrueType quadratic `glyf`, `OS/2` TypoAscender/TypoDescender + `post` underline metrics, TrueType Collection (`.ttc`) face extraction (so macOS `Helvetica.ttc`/`Menlo.ttc` work natively!), and multi-face font fallback chain (Regular -> Bold -> Fallback Emoji/CJK/Symbol face).
3. **`pkg/shaper`:** Complete UAX #9 BiDi embedding/reordering, UAX #14 line-breaking opportunities (CJK/punctuation/hyphen/NBSP), OpenType `GPOS` pair-kerning lookup & `GSUB` common ligatures (`fi`, `fl`, `ffi`, `ffl`).
4. Add 20+ unit tests across `pkg/woff2`, `pkg/font`, and `pkg/shaper`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t07-font-woff2-shaper
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t07-font-woff2-shaper
blood lint --db /tmp/crimson-t07-font-woff2-shaper
```
