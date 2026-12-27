# Crimson Phase 4 — Track 03: Live Interactive DOM & Web Platform APIs

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t03-dom-webapi` (branch `swarm/t03-dom-webapi`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t03-dom-webapi`
- You OWN ONLY: `pkg/dom/**` and `pkg/webapi/**`
- NEVER touch any file outside `pkg/dom/**` and `pkg/webapi/**`. Keep `caps: []` and zero `unsafe` / FFI.

## Mission: Real Web Platform DOM + WebAPIs
Read `AGENTS.md`, `pkg/dom/src/*`, and `pkg/webapi/src/*`.
1. **`pkg/dom`:** Full `MutationObserver` record queue (childList, attributes, characterData, subtree), Shadow DOM (`attach_shadow`, slot distribution), `Range` & `Selection` (text selection anchor/focus offsets + copy text extraction!), `DOMTokenList`, `dataset`, `:has()` selector support in `selector.blood`, `DocumentFragment`, and fast ID/class index caches invalidated on `doc.revision`.
2. **`pkg/webapi`:** `URL` / `URLSearchParams` full WHATWG conformance, `TextEncoder`/`TextDecoder` (UTF-8, Latin-1, UTF-16LE/BE), `Headers` (case-insensitive multi-value + forbidden header guard), `Request`/`Response` models, `FormData` (including multipart boundary encoder), `Blob`/`File`, `AbortController`/`AbortSignal`, `EventTarget` JS bridge helpers, `History` stack (`pushState`/`replaceState`), `WebStorage` quota/events, `TimerQueue` (`setInterval`/`requestAnimationFrame`).
3. Add 30+ WPT-derived unit tests across `pkg/dom` and `pkg/webapi`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t03-dom-webapi
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t03-dom-webapi
blood lint --db /tmp/crimson-t03-dom-webapi
```
