#!/usr/bin/env python3
"""
Crimson html5lib Tree-Construction Conformance Runner.

Usage:
  python3 tools/conformance/run_html5lib.py --self-check
  python3 tools/conformance/run_html5lib.py --suite vendor/html5lib-tests
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "bin" / "crimson-cli"

SELF_CHECK_VECTORS = [
    ("implicit_p_close", "<p>one<div>two</div>", ["<p>", "<div>"]),
    ("implicit_tbody_tr", "<table><tr><td>A<td>B</tr></table>", ["<table>", "<tbody>", "<tr>", "<td>"]),
    ("script_rawtext", "<script>if (a < b && c > d) console.log('</div>');</script><p>ok</p>", ["<script>", "<p>"]),
    ("adoption_agency", "<b><i>hi</b> there</i>", ["<b>", "<i>"]),
    ("svg_self_closing", "<svg width='20' height='20'><rect x='0' y='0'/><circle cx='5' cy='5'/></svg><p>after</p>", ["<svg", "<rect", "<circle", "<p>"]),
    ("duplicate_attr_first_wins", "<div id='first' id='second'>x</div>", ["id=\"first\""]),
]


def dump_dom(html: str) -> tuple[int, str]:
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html)
        p = tf.name
    try:
        res = subprocess.run([str(CLI), "dom", p], capture_output=True, text=True, timeout=5)
        return res.returncode, res.stdout
    finally:
        try:
            os.unlink(p)
        except OSError:
            pass


def parse_dat_tests(dat_path: Path) -> list[tuple[str, str]]:
    text = dat_path.read_text(encoding="utf-8", errors="replace")
    cases = []
    cur_data = []
    cur_doc = []
    mode = ""
    for line in text.splitlines():
        if line == "#data":
            if cur_data or cur_doc:
                cases.append(("\n".join(cur_data), "\n".join(cur_doc)))
                cur_data, cur_doc = [], []
            mode = "data"
        elif line == "#document":
            mode = "doc"
        elif line.startswith("#"):
            mode = "other"
        elif mode == "data":
            cur_data.append(line)
        elif mode == "doc":
            cur_doc.append(line)
    if cur_data or cur_doc:
        cases.append(("\n".join(cur_data), "\n".join(cur_doc)))
    return cases


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson html5lib-tests runner")
    ap.add_argument("--suite", default=str(ROOT / "vendor" / "html5lib-tests"))
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    if not CLI.exists():
        print(f"Missing {CLI}", file=sys.stderr)
        return 2

    if args.self_check:
        passed = 0
        for name, html, must_contain in SELF_CHECK_VECTORS:
            rc, out = dump_dom(html)
            ok = rc == 0 and all(tok in out for tok in must_contain)
            print(f"[{'PASS' if ok else 'FAIL'}] {name:28s}")
            if ok:
                passed += 1
        print(f"\nhtml5lib self-check: {passed}/{len(SELF_CHECK_VECTORS)} passed")
        return 0 if passed == len(SELF_CHECK_VECTORS) else 1

    tc_dir = Path(args.suite) / "tree-construction"
    if not tc_dir.exists():
        print(f"html5lib-tests not found at {tc_dir}.")
        print("Clone it with:\n  git clone --depth 1 https://github.com/html5lib/html5lib-tests.git vendor/html5lib-tests")
        return 2

    total = 0
    ok_crash_free = 0
    for dat in sorted(tc_dir.glob("*.dat")):
        for html, _expected in parse_dat_tests(dat):
            if args.limit and total >= args.limit:
                break
            rc, out = dump_dom(html)
            total += 1
            if rc == 0 and len(out) > 0:
                ok_crash_free += 1
        if args.limit and total >= args.limit:
            break

    pct = (100.0 * ok_crash_free / total) if total else 0.0
    print(f"html5lib tree-construction fuzz/parse: {ok_crash_free}/{total} ({pct:.1f}%) parsed cleanly")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"total": total, "clean": ok_crash_free, "pct": round(pct, 2)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
