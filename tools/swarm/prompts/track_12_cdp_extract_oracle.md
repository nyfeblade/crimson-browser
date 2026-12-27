# Crimson Phase 4 — Track 12: Full CDP/BiDi Automation, Extractors & Visual Oracle

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t12-cdp-extract-oracle` (branch `swarm/t12-cdp-extract-oracle`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t12-cdp-extract-oracle`
- You OWN ONLY: `pkg/cdp/**`, `pkg/extract/**`, `apps/crimson-cli/**`, and `tools/oracle/**`
- NEVER touch any file outside those 4 paths. Keep `pkg/cdp` and `pkg/extract` strictly `caps: []` and zero `unsafe`!

## Mission: Drop-In Playwright/CDP Power & Real Chromium Visual Regression Suite
Read `AGENTS.md`, `pkg/cdp/src/*`, `pkg/extract/src/*`, `apps/crimson-cli/src/main.blood`, and `tools/oracle/oracle.py`.
1. **`pkg/cdp` (`caps: []`):**
   - Full CDP domain dispatcher (`Page.{navigate,reload,getFrameTree,captureScreenshot}`, `DOM.{getDocument,querySelector,querySelectorAll,getOuterHTML,getBoxModel}`, `Runtime.{evaluate,callFunctionOn}`, `Input.{dispatchMouseEvent,dispatchKeyEvent,insertText}`, `Emulation.setDeviceMetricsOverride`, `Accessibility.getFullAXTree`, `Network.{enable,setExtraHTTPHeaders,getCookies}`) returning spec-compliant JSON responses + async lifecycle events (`Page.loadEventFired`, `Runtime.consoleAPICalled`).
2. **`pkg/extract` (`caps: []`):**
   - Semantic chunking (`extract_chunks(doc, max_chars)` preserving heading breadcrumbs), diff-friendly DOM snapshot (`diff_snapshots(prev, cur)`), and enhanced Readability table/code-block fidelity.
3. **`apps/crimson-cli` & `tools/oracle`:**
   - Wire `crimson.cdp.CdpSession` cleanly into `crimson-cli cdp`, add `crimson-cli batch <urls-file> <out-dir>` fast multi-URL fetcher/extractor, and add 10+ rich HTML/CSS/Layout visual regression fixtures in `tests/fixtures/` for `oracle.py diff-chromium`.
4. Add 20+ unit tests across `pkg/cdp` and `pkg/extract`.

## Commit Gate
```sh
blood check --db /tmp/crimson-t12-cdp-extract-oracle
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t12-cdp-extract-oracle
blood lint --db /tmp/crimson-t12-cdp-extract-oracle
```
