# Crimson Phase 4 — Track 01: ES2025 JavaScript Engine & TC39 Test262

## Worktree & Ownership (STRICT)
- Worktree: `../crimson-t01-js` (branch `swarm/t01-js`)
- Blood DB: ALWAYS pass `--db /tmp/crimson-t01-js` on every `blood` command.
- You OWN ONLY: `pkg/js/**`
- NEVER touch any file outside `pkg/js/**`. Keep `caps: []` and zero `unsafe` / FFI / `SecureMap`.

## Mission: Push Crimson JS Toward >99.5% TC39 Test262 Conformance
Read `AGENTS.md`, `SECURITY.md`, and `pkg/js/src/*`. Build clean, idiomatic, high-speed Blood code (never bloat):
1. **ES2025 Language Core:** Generators (`function*`, `yield`, `yield*`), Iterators (`Symbol.iterator`, custom iterables), `Symbol` registry (`Symbol.for`, well-known symbols), getters/setters (`get`/`set`, `Object.defineProperty`, property descriptors), `Proxy` & `Reflect`, private class `#fields` and class field initializers, `WeakMap`/`WeakSet`, `BigInt`, `ArrayBuffer`/`DataView`/`Uint8Array`/`Int32Array`/`Float64Array` TypedArrays, ES module `import`/`export` syntax parsing.
2. **Performance:** Inline-cache property slots for hot `GET_PROP`/`SET_PROP` ops, fast integer arithmetic path, step-budget & GC stability under heavy recursion/allocations.
3. **Ground-Truth Oracle Loop:**
   - Clone `https://github.com/tc39/test262.git` into `vendor/test262` (if not present).
   - Continuously run `python3 tools/conformance/run_test262.py --filter language/ --limit 1000` to find the top failing buckets, fix root causes systematically, and add regression unit tests in `pkg/js/src/js_tests.blood`.

## Commit Gate (Every Milestone)
```sh
blood check --db /tmp/crimson-t01-js
BLOOD_RT_SCRUB=1 BLOOD_RT_NOCACHE=1 blood test --db /tmp/crimson-t01-js
blood lint --db /tmp/crimson-t01-js   # MUST be 0 findings
```
Commit frequently in clean, logical commits on `swarm/t01-js`.
