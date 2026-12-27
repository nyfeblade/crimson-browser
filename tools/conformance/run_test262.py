#!/usr/bin/env python3
"""
Crimson TC39 Test262 Conformance Runner.

Usage:
  python3 tools/conformance/run_test262.py --self-check
  python3 tools/conformance/run_test262.py --suite vendor/test262 --filter language/expressions --limit 500 --jobs 8
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "bin" / "crimson-cli"

SELF_CHECK_CASES = [
    ("class_extends_super", "class A{constructor(x){this.x=x} f(){return this.x}} class B extends A{constructor(x){super(x*2)} f(){return super.f()+1}} new B(10).f()", "21"),
    ("async_await_promise", "(async () => { const a = await Promise.resolve(19); const b = await Promise.resolve(23); console.log(a + b); })();", "42"),
    ("destructuring_spread", "const {a, b: [c, ...rest]} = {a: 1, b: [2, 3, 4]}; a + c + rest.length", "5"),
    ("optional_nullish", "const o = {a: null}; (o?.a?.b ?? 'ok') + ':' + (o?.missing?.() ?? 7)", "ok:7"),
    ("map_set_iter", "const m = new Map([['k', 10]]); m.set('k', m.get('k') + 5); const s = new Set([1,1,2,3]); m.get('k') + s.size", "18"),
    ("regexp_capture_replace", "'foo-123-bar'.replace(/([a-z]+)-(\\d+)/g, '$2:$1')", "123:foo-bar"),
    ("for_in_proto", "const p = {a: 1}; const c = Object.create(p); c.b = 2; const ks = []; for (let k in c) ks.push(k); ks.join(',')", "b,a"),
    ("closures_gc", "const fns = []; for (let i = 0; i < 20; i++) fns.push(() => i * i); fns[9]()", "81"),
    ("error_subclass", "class HttpErr extends Error { constructor(code, m){ super(m); this.code = code; } } const e = new HttpErr(404, 'nope'); (e instanceof Error) && (e instanceof HttpErr) && e.code === 404", "true"),
    ("promise_all", "Promise.all([Promise.resolve(2), Promise.resolve(5)]).then(a => console.log(a.join('+')));", "2+5"),
]


def parse_frontmatter(src: str) -> dict:
    m = re.search(r"/\*---(.*?)---\*/", src, re.S)
    meta = {"negative": None, "includes": [], "flags": []}
    if not m:
        return meta
    block = m.group(1)
    if re.search(r"^\s*negative\s*:", block, re.M):
        nm = re.search(r"type\s*:\s*([A-Za-z0-9_]+)", block)
        meta["negative"] = nm.group(1) if nm else "Error"
    inc = re.search(r"includes\s*:\s*\[([^\]]+)\]", block)
    if inc:
        meta["includes"] = [x.strip().strip("'\"") for x in inc.group(1).split(",") if x.strip()]
    fl = re.search(r"flags\s*:\s*\[([^\]]+)\]", block)
    if fl:
        meta["flags"] = [x.strip().strip("'\"") for x in fl.group(1).split(",") if x.strip()]
    return meta


def run_js_source(code: str, timeout_s: float = 5.0) -> tuple[int, str, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tf:
        tf.write(code)
        tf_path = tf.name
    try:
        p = subprocess.run([str(CLI), "js", tf_path], capture_output=True, text=True, timeout=timeout_s)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return 124, "", "TIMEOUT"
    finally:
        try:
            os.unlink(tf_path)
        except OSError:
            pass


def run_test262_file(path: Path, harness_dir: Path, timeout_s: float) -> tuple[str, str, str]:
    rel = str(path)
    try:
        src = path.read_text(encoding="utf-8", errors="replace")
    except OSError as e:
        return "skip", rel, str(e)
    meta = parse_frontmatter(src)
    flags = set(meta["flags"])
    if "module" in flags:
        return "skip", rel, "module flag"

    prelude_parts = []
    if "raw" not in flags:
        for h in ["assert.js", "sta.js"] + meta["includes"]:
            hp = harness_dir / h
            if hp.exists():
                prelude_parts.append(hp.read_text(encoding="utf-8", errors="replace"))
    if "onlyStrict" in flags:
        prelude_parts.insert(0, '"use strict";')
    full_code = "\n".join(prelude_parts) + "\n" + src

    rc, out, err = run_js_source(full_code, timeout_s=timeout_s)
    failed = (rc != 0) or ("JS Error:" in out) or ("Error:" in err)
    if meta["negative"]:
        return ("pass" if failed else "fail"), rel, (out or err)[:120]
    return ("pass" if not failed else "fail"), rel, (out or err)[:120]


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson TC39 Test262 runner")
    ap.add_argument("--suite", default=str(ROOT / "vendor" / "test262"), help="Path to tc39/test262 checkout")
    ap.add_argument("--filter", default="", help="Substring filter on test paths (e.g. language/expressions)")
    ap.add_argument("--limit", type=int, default=0, help="Max tests to run (0 = all)")
    ap.add_argument("--jobs", type=int, default=max(2, (os.cpu_count() or 4)), help="Parallel workers")
    ap.add_argument("--timeout", type=float, default=4.0, help="Per-test timeout seconds")
    ap.add_argument("--self-check", action="store_true", help="Run built-in ES2023 sanity vectors")
    ap.add_argument("--json-out", default="", help="Optional path to save JSON report")
    args = ap.parse_args()

    if not CLI.exists():
        print(f"Missing {CLI}. Build with: blood build apps/crimson-cli --release -o bin/crimson-cli", file=sys.stderr)
        return 2

    if args.self_check:
        passed = 0
        for name, code, expected in SELF_CHECK_CASES:
            rc, out, err = run_js_source(code)
            lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
            ok = (rc == 0) and (out == expected or expected in lines)
            status = "PASS" if ok else "FAIL"
            print(f"[{status}] {name:24s} -> {lines!r} (expected {expected!r})")
            if ok:
                passed += 1
        print(f"\nTest262 self-check: {passed}/{len(SELF_CHECK_CASES)} passed")
        return 0 if passed == len(SELF_CHECK_CASES) else 1

    suite_dir = Path(args.suite)
    test_dir = suite_dir / "test"
    harness_dir = suite_dir / "harness"
    if not test_dir.exists():
        print(f"Test262 suite not found at {suite_dir}.")
        print("Clone it with:\n  git clone --depth 1 https://github.com/tc39/test262.git vendor/test262")
        return 2

    files = sorted(p for p in test_dir.rglob("*.js") if "_FIXTURE" not in p.name)
    if args.filter:
        files = [p for p in files if args.filter in str(p)]
    if args.limit > 0:
        files = files[: args.limit]

    t0 = time.time()
    counts = Counter()
    fail_buckets = Counter()
    samples = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as ex:
        futs = [ex.submit(run_test262_file, p, harness_dir, args.timeout) for p in files]
        for fut in concurrent.futures.as_completed(futs):
            status, rel, detail = fut.result()
            counts[status] += 1
            if status == "fail":
                short_rel = str(Path(rel).relative_to(test_dir))
                bucket = "/".join(short_rel.split("/")[:2])
                fail_buckets[bucket] += 1
                if len(samples) < 15:
                    samples.append((short_rel, detail))

    dt = time.time() - t0
    executed = counts["pass"] + counts["fail"]
    pct = (100.0 * counts["pass"] / executed) if executed else 0.0
    print(f"Crimson Test262 Report ({dt:.1f}s, {args.jobs} workers)")
    print(f"  Passed : {counts['pass']} / {executed} ({pct:.2f}%) | Skipped: {counts['skip']}")
    if fail_buckets:
        print("  Top failing buckets:")
        for b, c in fail_buckets.most_common(10):
            print(f"    - {b:36s}: {c} failures")
    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps({
            "passed": counts["pass"],
            "failed": counts["fail"],
            "skipped": counts["skip"],
            "pass_pct": round(pct, 2),
            "elapsed_s": round(dt, 2),
            "top_failures": fail_buckets.most_common(15),
        }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
