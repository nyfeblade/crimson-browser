# Crimson Phase 4 — Track 10: Multi-Process Site Isolation, IPC & OS Sandbox

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t10-ipc-sandbox` (branch `swarm/t10-ipc-sandbox`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t10-ipc-sandbox`
- You OWN ONLY: `pkg/ipc/**` and `pkg/sandbox/**`
- NEVER touch any file outside `pkg/ipc/**` and `pkg/sandbox/**`. Keep both packages `caps: []` and zero `unsafe`!

## Mission: Real Chrome-Style Multi-Process Security Architecture
Read `AGENTS.md`, `SECURITY.md`, `pkg/ipc/src/*`, and `pkg/sandbox/src/*`.
1. **`pkg/ipc`:**
   - Complete typed IPC message suite for full Browser ↔ Renderer ↔ Network separation (`LoadHtml`, `Navigate`, `Resize`, `MouseDown/Up/Move`, `KeyInput`, `Wheel`, `Focus`, `FramePixels` with shared-tile damage rects, `LinkHover`, `DomSnapshot`, `ConsoleMessage`, `ResourceRequest`/`ResourceResponse`, `CrashReport`, `Heartbeat`/`Pong`).
   - Streaming frame ring-buffer / chunked reader (`IpcFrameDecoder`) handling partial reads, coalesced frames, strict DoS frame-size caps, and malformed-payload fuzz resistance.
2. **`pkg/sandbox`:**
   - Site-isolation process manager model (`ProcessTable`: maps `SiteKey` -> renderer process ID, enforces strict cross-origin process swap on navigation, caps max renderer processes, isolates `about:` / opaque origins).
   - Cross-platform OS sandbox policy generators: macOS Seatbelt SBPL (Renderer/Network/GPU profiles), Linux Landlock + seccomp-bpf syscall allowlist descriptor, Windows AppContainer capability policy, plus security invariants validator.
3. Add 20+ fuzz & isolation tests across `pkg/ipc` and `pkg/sandbox`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t10-ipc-sandbox
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t10-ipc-sandbox
blood lint --db /tmp/crimson-t10-ipc-sandbox
```
