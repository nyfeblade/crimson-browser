# Crimson Phase 4 — Track 09: HTTP/2, HPACK, WebSockets & Web Security Policy

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t09-net-http2` (branch `swarm/t09-net-http2`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t09-net-http2`
- You OWN ONLY: `pkg/http2/**` and `pkg/net/**`
- NEVER touch any file outside `pkg/http2/**` and `pkg/net/**`. Keep `pkg/http2` strictly `caps: []` and zero `unsafe`.

## Mission: Modern Networking, HTTP/2 & Hardened Browser Security
Read `AGENTS.md`, `SECURITY.md`, `pkg/http2/src/*`, and `pkg/net/src/*`.
1. **`pkg/http2` (`caps: []`):**
   - Complete **RFC 7541 HPACK** encoder/decoder (all 61 static table entries, bounded dynamic table with FIFO eviction, integer prefix codec, and RFC 7541 Huffman decoder!).
   - Complete **RFC 9113 HTTP/2** stream state machine (`SETTINGS`, `HEADERS`, `DATA`, `CONTINUATION`, `WINDOW_UPDATE`, `PING`, `RST_STREAM`, `GOAWAY`, flow-control window accounting).
   - Full **CSP Level 3** (nonce/hash/host/scheme matching for `script-src`, `style-src`, `img-src`, `connect-src`, `frame-ancestors`), **HSTS** preloaded/dynamic domain table, **SameSite** cookie policy (`Strict`/`Lax`/`None`), and **CORS** preflight validator.
   - **RFC 6455 WebSocket** frame codec (masking/unmasking, fragmentation, ping/pong/close control frames).
2. **`pkg/net`:**
   - Persistent `Cache-Control` (`max-age`, `no-store`, `no-cache`, `must-revalidate`) + `Last-Modified`/`If-Modified-Since` alongside `ETag`/`304`, `CookieJar` `SameSite`/`HttpOnly`/`__Host-`/`__Secure-` prefix enforcement, and download-to-file streaming helper.
3. Add 25+ protocol & security tests across `pkg/http2` and `pkg/net`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t09-net-http2
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t09-net-http2
blood lint --db /tmp/crimson-t09-net-http2
```
