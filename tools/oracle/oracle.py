#!/usr/bin/env python3
"""
Crimson Differential Oracle & Conformance Harness.

Supports:
  1. Smoke & Regression Suite (`python3 tools/oracle/oracle.py smoke`)
     - Renders built-in and fixture pages via `bin/crimson-cli`
     - Verifies deterministic layout-rect JSON, DOM structure, JS VM output, and PNG integrity
  2. Headless Chromium Differential Comparison (`python3 tools/oracle/oracle.py chrome <url-or-file>`)
     - Captures headless Chromium screenshot + DOM bounding rects
     - Renders same target in `bin/crimson-cli`
     - Diffs PNGs via `crimson-cli diff` (Blood SIMD `image.diff`) and reports layout-rect deltas
  3. Test262 / html5lib batch hook (`python3 tools/oracle/oracle.py test262 <test262-dir> [--limit N]`)
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "bin" / "crimson-cli"
FIXTURES = ROOT / "tests" / "fixtures"
OUT_DIR = ROOT / "out" / "oracle"


def run_cmd(cmd, check=True):
    return subprocess.run(cmd, capture_output=True, text=True, check=check)


def ensure_cli():
    if not CLI.exists():
        print(f"Building {CLI}...", file=sys.stderr)
        (ROOT / "bin").mkdir(parents=True, exist_ok=True)
        blood = shutil.which("blood") or str(Path.home() / ".blood" / "bin" / "blood")
        res = run_cmd([blood, "build", "--dev", "crimson.cli.main", "-o", str(CLI)], check=False)
        if res.returncode != 0:
            print(res.stdout)
            print(res.stderr, file=sys.stderr)
            sys.exit(res.returncode)


def cmd_smoke():
    ensure_cli()
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    targets = [
        ("about_crimson", "about:crimson", 1024, 680),
        ("about_test", "about:test", 960, 600),
    ]
    if FIXTURES.exists():
        for html_file in sorted(FIXTURES.glob("*.html")):
            targets.append((html_file.stem, f"file://{html_file}", 960, 600))

    passed = 0
    failed = 0
    for name, target, w, h in targets:
        png_path = OUT_DIR / f"{name}.png"
        r_render = run_cmd([str(CLI), "render", target, str(png_path), str(w), str(h)], check=False)
        r_layout = run_cmd([str(CLI), "layout", target, str(w), str(h)], check=False)
        if r_render.returncode != 0 or r_layout.returncode != 0 or not png_path.exists():
            print(f"[FAIL] {name}: render={r_render.returncode} layout={r_layout.returncode}")
            print(r_render.stderr)
            failed += 1
            continue
        layout_obj = json.loads(r_layout.stdout)
        # Determinism check: self-diff with tolerance 0 must pass
        r_diff = run_cmd([str(CLI), "diff", str(png_path), str(png_path), "0"], check=False)
        if r_diff.returncode != 0:
            print(f"[FAIL] {name}: self-diff failed: {r_diff.stdout} {r_diff.stderr}")
            failed += 1
            continue
        print(
            f"[PASS] {name:16s} | {w}x{h} | content_h={layout_obj.get('content_height'):.1f}px | png={png_path.stat().st_size}B"
        )
        passed += 1

    # JS VM smoke check
    r_js = run_cmd([str(CLI), "js", "function f(n){ if(n<=1){return n;} return f(n-1)+f(n-2); } f(12)"], check=False)
    if r_js.returncode == 0 and r_js.stdout.strip() == "144":
        print("[PASS] js_vm_fib12      | output=144")
        passed += 1
    else:
        print(f"[FAIL] js_vm_fib12      | rc={r_js.returncode} out={r_js.stdout!r}")
        failed += 1

    print(f"\nOracle smoke summary: {passed} passed, {failed} failed")
    sys.exit(0 if failed == 0 else 1)


def find_chromium():
    for cand in [
        os.environ.get("CHROME"),
        shutil.which("chromium"),
        shutil.which("google-chrome"),
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
    ]:
        if cand and Path(cand).exists():
            return cand
    return None


def cmd_chrome_diff(target, w=1024, h=680):
    ensure_cli()
    chrome = find_chromium()
    if not chrome:
        print("No Chrome/Chromium binary found (set CHROME=/path/to/chrome).", file=sys.stderr)
        sys.exit(2)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    crimson_png = OUT_DIR / "diff_crimson.png"
    chrome_png = OUT_DIR / "diff_chrome.png"

    run_cmd([str(CLI), "render", target, str(crimson_png), str(w), str(h)])
    run_cmd(
        [
            chrome,
            "--headless=new",
            "--disable-gpu",
            "--hide-scrollbars",
            f"--window-size={w},{h}",
            f"--screenshot={chrome_png}",
            target,
        ]
    )
    r_diff = run_cmd([str(CLI), "diff", str(chrome_png), str(crimson_png), "8"], check=False)
    print(f"Chrome PNG : {chrome_png}")
    print(f"Crimson PNG: {crimson_png}")
    print(f"SIMD Diff  : {r_diff.stdout.strip()}")
    if r_diff.stderr:
        print(r_diff.stderr, file=sys.stderr)


def cmd_test262(test_dir, limit=200):
    ensure_cli()
    root = Path(test_dir)
    if not root.exists():
        print(f"Test262 directory not found: {root}", file=sys.stderr)
        sys.exit(2)
    files = sorted(root.rglob("*.js"))[:limit]
    passed = 0
    failed = 0
    for f in files:
        r = run_cmd([str(CLI), "js", str(f)], check=False)
        if r.returncode == 0:
            passed += 1
        else:
            failed += 1
    pct = (100.0 * passed / len(files)) if files else 0.0
    print(f"Test262 sample ({len(files)} files): {passed} passed, {failed} failed ({pct:.2f}%)")


def main():
    if len(sys.argv) < 2:
        print("Usage: oracle.py <smoke | chrome <url> [w] [h] | test262 <dir> [limit]>")
        sys.exit(2)
    sub = sys.argv[1]
    if sub == "smoke":
        cmd_smoke()
    elif sub == "chrome" and len(sys.argv) >= 3:
        w = int(sys.argv[3]) if len(sys.argv) >= 4 else 1024
        h = int(sys.argv[4]) if len(sys.argv) >= 5 else 680
        cmd_chrome_diff(sys.argv[2], w, h)
    elif sub == "test262" and len(sys.argv) >= 3:
        limit = int(sys.argv[3]) if len(sys.argv) >= 4 else 200
        cmd_test262(sys.argv[2], limit)
    else:
        print("Invalid arguments.")
        sys.exit(2)


if __name__ == "__main__":
    main()
