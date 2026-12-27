# Crimson Security Policy & Hardening Architecture

Because Blood (`v0.0.25`) is an early pre-alpha language attracting rapid attention—and web browsers execute untrusted, actively hostile input from the internet—Crimson treats **defense-in-depth and rapid toolchain updates** as first-class engineering invariants.

---

## 1. Honest Current Threat Boundary

* **Do NOT enter real passwords, banking credentials, or private tokens into Crimson yet.**
* Blood's `pkg/tls`, `pkg/http/tls`, and `std.crypto` are explicitly **early pre-alpha and unaudited**.
* Blood's compile-time ownership checker is pre-1.0 and has had soundness bugs fixed in recent point releases.

---

## 2. Toolchain & Dependency Hygiene (Stay Updated)

Run this cadence weekly (and immediately on any Blood release):

```sh
blood update --check
blood update
# Bump `toolchain: "X.Y.Z"` in workspace.blood
blood pkg update
blood pkg lock
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test
blood check && blood lint
```

* Pin exact versions in `workspace.blood` and `package.lock`.
* Never disable `BLOOD_RT_SCRUB=1` in security CI runs—scrubbing catches allocator/ownership regressions immediately.

---

## 3. Defense-in-Depth Architecture

### Layer 1 — Static Capability Firewall (Active Today)
Every package that parses or executes untrusted web content (`pkg/{core,dom,html,css,layout,paint,js,extract,engine}`) declares **`caps: []`** and **zero `unsafe` / zero FFI**. The Blood compiler statically prevents parsers, layout, rasterizer, and JS VM code from touching the filesystem, sockets, environment variables, or processes.

### Layer 2 — Bounded Untrusted Input & Anti-DoS Limits (Enforce Everywhere)
All parsers and VMs must enforce hard ceilings against malicious web pages:
* **Decompression bombs:** Bounded max output on `brotli`, `gzip`, `deflate`, `zstd` and HTTP response size (`16 MiB`).
* **DOM / HTML / CSS bombs:** Bounded recursion depths (`<= 128`–`256`), node caps, selector matching budgets.
* **JavaScript VM:** Instruction step ceiling (`500,000` steps per script slice), call-stack depth cap (`64`), and bounded `JsHeap` object count + index-based GC.
* **Image & SVG bombs:** `pkg/image` `Caps` header pixel limits before allocation; `pkg/svg` bounded XML/path budgets.
* **HashDoS protection:** Pass a per-page random seed from the host into engine hash tables (replacing unseeded `Map` on attacker-controlled keys like CSS custom properties, JS object properties, and DOM IDs) while preserving `caps: []`.

### Layer 3 — SSRF & Agent-Mode Isolation (Critical for `crimson-cli` / MCP)
When AI agents browse untrusted pages, prompt injection can try to redirect the browser to `http://127.0.0.1`, `http://169.254.169.254`, or `file://`:
* `crimson.net` must block private/loopback/link-local RFC 6890 IPs and `file://` navigation by default in HTTP/agent mode unless explicitly opt-in.
* Strip sensitive headers (`Authorization`, `Cookie`) on cross-origin redirects and refuse HTTPS → HTTP downgrades by default.

### Layer 4 — Audited TLS & OS Process Sandboxing (Pre-Beta Gate)
Before Crimson is ever recommended for authenticated human browsing:
1. **Audited TLS backend:** Put TLS behind a clean boundary in `pkg/net` so production builds can use audited system TLS (macOS Security/Network.framework, OpenSSL/BoringSSL, or rustls) until Blood's native TLS is formally audited.
2. **Multi-process renderer sandbox:** Split `crimson-browser` into:
   * **Broker/UI process:** holds network, cookies, history (`bsqlite`), and native window.
   * **Unprivileged Renderer process(es):** runs `crimson.engine` inside macOS Seatbelt / Linux `seccomp-bpf` + Landlock / Windows AppContainer with zero filesystem and zero network access, sending only rendered frames and typed IPC messages back to the broker.

---

## 4. Continuous Fuzzing

Every parser (`crimson.html`, `crimson.css`, `crimson.js`, `crimson.core.Url`) must ship property/fuzz tests executed under Blood's native fuzzer:

```sh
blood test --fuzz 60s pkg/html/ pkg/css/ pkg/js/ pkg/core/
```
