# Crimson Security Policy & Hardening Architecture

Because Blood (`v0.0.25`) is an early pre-alpha language attracting rapid attention—and web browsers execute untrusted, actively hostile input from the internet—Crimson treats **defense-in-depth and rapid toolchain updates** as first-class engineering invariants.

---

## 1. Honest Current Threat Boundary

* **Do NOT enter real passwords, banking credentials, or private tokens into Crimson yet.**
* Blood's `pkg/tls`, `pkg/http/tls`, and `std.crypto` are explicitly **early pre-alpha and unaudited**.
* Blood's compile-time ownership checker is pre-1.0 and has had soundness bugs fixed in recent point releases.

### Host boundaries

Crimson is an experimental engine for development and testing. The native desktop test host processes untrusted documents in the UI process. Separate JS heaps and Blood capabilities limit access through supported interfaces. A process compromise would still expose the host. The macOS sandbox smoke test exercises the separate CLI worker only. Source scans, conformance results and passing CI jobs provide regression evidence. No independent security assessment has been completed for this build.

### Embedded use

- Parse a response with `PreparedDocument.parse`, call `set_content_security_policy` before script discovery or execution and preserve the response URL. Both reference hosts use this path. A caller that uses `Page.load_html` without response metadata must supply its own trust boundary.
- Send resource, frame and worker requests through the originating `SecurityContext`. Apply the current policy before cache access and on redirects. Keep address-bar authority separate from page navigation. Never treat an untrusted URL as a user-approved local path.
- Keep extension support opt-in. Review local sources and the full grant list. Grant only from host-owned controls. Use separate disposable profiles for tests and discard document sessions on navigation. [Extension behavior and limits](docs/extensions.md) describes the permission boundary.
- The URL checks reject local and private literals for page requests. The client cannot currently bind a public DNS answer to the connected address. Run untrusted workloads with a separate network egress policy. Do not grant access to internal networks or service credentials.

### Verified mitigations and scope

| Area | Enforced behavior | Remaining limits |
| --- | --- | --- |
| Document scripts | Header-based CSP for inline code, event handlers, dynamic scripts and string compilation. Child content inherits relevant restrictions. | No full meta or report-only handling, dynamic trust propagation or external integrity hash implementation. |
| Network | Document-scoped resource checks, redirect checks, passive resource policy, separate navigation and form rules, SameSite filtering on cross-site hops. | Hostname checks alone cannot prevent private DNS resolution. Network I/O can block a host turn. |
| Cookies | Secure cookie protections, restricted Domain scope, control-character checks, public suffix rules, host-only and HttpOnly distinctions. | Cookie expiry and durable profile support remain incomplete. |
| Tools | CI checks a pinned Blood release archive digest before extraction, uses a frozen lockfile and read-only repository permissions, and runs scrubbed tests and lint. | A compromised compiler or dependency can still affect the resulting build. |
| Desktop | Error pages have an internal origin and escape untrusted diagnostics. Pages cannot request local browsing privileges. | The desktop renderer, extensions and UI currently share a process. |

The [Public Suffix List](https://publicsuffix.org/list/) snapshot is bundled for offline use under MPL 2.0. To review a data update, fetch the official file into a temporary directory, inspect its source revision and regenerate the deterministic table. The source URL, SHA-256, upstream commit and unique rule count are recorded in `pkg/sandbox/src/suffix_data.blood`. Keep both ICANN and private rules. Run the sandbox and cookie tests after reviewing the diff.

```sh
python3 -B tools/security/generate_suffixes.py /path/to/public_suffix_list.dat
python3 -B tools/security/generate_suffixes.py /path/to/public_suffix_list.dat --check
```

---

## 2. Toolchain & Dependency Hygiene (Stay Updated)

Review updates weekly and on Blood releases. Update the toolchain version, CI platform archive hashes and dependency lockfile together in a reviewed change.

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

## 3. Security requirements and release criteria

### Layer 1 — Static Capability Firewall (Active Today)
Every package that parses or executes untrusted web content (`pkg/{core,dom,html,css,layout,paint,js,extract,engine}`) declares **`caps: []`** and **zero `unsafe` / zero FFI**. The Blood compiler statically prevents parsers, layout, rasterizer, and JS VM code from touching the filesystem, sockets, environment variables, or processes.

### Layer 2 — Bounded Untrusted Input & Anti-DoS Limits (Enforce Everywhere)
The following limits are release requirements. Coverage needs verification across all entry points.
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
Authenticated browsing remains blocked pending an audited transport, isolated rendering, DNS destination checks, a sustained fuzzing program and independent review.
1. **Audited TLS backend:** Put TLS behind a clean boundary in `pkg/net` so production builds can use audited system TLS (macOS Security/Network.framework, OpenSSL/BoringSSL, or rustls) until Blood's native TLS is formally audited.
2. **Multi-process renderer sandbox:** Split `crimson-browser` into:
   * **Broker/UI process:** holds network, cookies, history (`bsqlite`), and native window.
   * **Unprivileged Renderer process(es):** runs `crimson.engine` inside macOS Seatbelt / Linux `seccomp-bpf` + Landlock / Windows AppContainer with zero filesystem and zero network access, sending only rendered frames and typed IPC messages back to the broker.

---

## 4. Continuous Fuzzing

A release candidate needs repeatable, continuously monitored coverage of parsers, VM operations, IPC and host policies. Keep minimal reproducers as regressions. The following is a local exercise for toolchains with fuzz support.

```sh
blood test --fuzz 60s pkg/html/ pkg/css/ pkg/js/ pkg/core/
```
