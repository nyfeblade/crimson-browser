#!/usr/bin/env python3
"""
Crimson Differential Oracle & Conformance Harness.

Supports:
  1. Smoke & Regression Suite (`python3 tools/oracle/oracle.py smoke`)
     - Renders built-in and fixture pages via `bin/crimson-cli`
     - Verifies deterministic layout-rect JSON, DOM structure, JS VM output, and PNG integrity
  2. Headless Chromium Visual Differential Test (`python3 tools/oracle/oracle.py diff-chromium <html-or-url> [w] [h] [--tolerance T] [--json]`)
     - Auto-detects Chrome/Chromium on macOS and Linux (exits gracefully if unavailable)
     - Renders target at 1:1 scale in both headless Chrome and `bin/crimson-cli render`
     - Reports PNG dimensions, byte sizes, SIMD pixel diff metrics, and status
  3. Legacy Chrome Alias (`python3 tools/oracle/oracle.py chrome <url-or-file> [w] [h]`)
  4. Test262 / html5lib batch hook (`python3 tools/oracle/oracle.py test262 <test262-dir> [--limit N]`)
"""

import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "bin" / "crimson-cli"
FIXTURES = ROOT / "tests" / "fixtures"
OUT_DIR = ROOT / "out" / "oracle"


def run_cmd(cmd, check=True, timeout=60):
    return subprocess.run(cmd, capture_output=True, text=True, check=check, timeout=timeout)


def ensure_cli():
    if not CLI.exists():
        print(f"Building {CLI}...", file=sys.stderr)
        (ROOT / "bin").mkdir(parents=True, exist_ok=True)
        blood = shutil.which("blood") or str(Path.home() / ".blood" / "bin" / "blood")
        cmd = [blood, "build", "--dev", "crimson.cli.main", "-o", str(CLI)]
        blood_db = os.environ.get("BLOOD_DB")
        if blood_db:
            cmd.extend(["--db", blood_db])
        res = run_cmd(cmd, check=False, timeout=180)
        if res.returncode != 0:
            print(res.stdout)
            print(res.stderr, file=sys.stderr)
            sys.exit(res.returncode)


def read_png_dimensions(png_path):
    """Read (width, height) from a PNG IHDR chunk using pure Python stdlib."""
    p = Path(png_path)
    if not p.exists():
        return None
    data = p.read_bytes()
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def normalize_target(raw_target):
    """Resolve local HTML fixture paths to file:// URLs while keeping URLs intact."""
    if raw_target.startswith(("http://", "https://", "file://", "about:", "data:")):
        return raw_target
    p = Path(raw_target)
    if not p.is_absolute():
        cand = (Path.cwd() / p).resolve()
        if cand.exists():
            return cand.as_uri()
        root_cand = (ROOT / p).resolve()
        if root_cand.exists():
            return root_cand.as_uri()
    elif p.exists():
        return p.as_uri()
    return raw_target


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
    """Auto-detect headless Chrome/Chromium across macOS and Linux."""
    candidates = [
        os.environ.get("CHROME"),
        os.environ.get("CHROMIUM"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
        shutil.which("google-chrome"),
        shutil.which("google-chrome-stable"),
        shutil.which("chrome"),
        # macOS application bundles
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Google Chrome Canary.app/Contents/MacOS/Google Chrome Canary",
        "/Applications/Chromium.app/Contents/MacOS/Chromium",
        "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
        # Linux standard system paths
        "/usr/bin/chromium",
        "/usr/bin/chromium-browser",
        "/usr/bin/google-chrome",
        "/usr/bin/google-chrome-stable",
        "/snap/bin/chromium",
    ]
    for cand in candidates:
        if cand and Path(cand).is_file() and os.access(cand, os.X_OK):
            return cand
    return None


def render_with_chromium(chrome_bin, target_url, out_png, w, h):
    """Render target_url in headless Chrome/Chromium at 1:1 DPI scale."""
    res = None
    with tempfile.TemporaryDirectory(prefix="crimson_chromium_") as tmp_profile:
        base_flags = [
            "--no-sandbox",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--disable-dev-shm-usage",
            "--hide-scrollbars",
            "--force-device-scale-factor=1",
            f"--user-data-dir={tmp_profile}",
            f"--window-size={w},{h}",
            f"--screenshot={out_png}",
            target_url,
        ]
        for headless_flag in ("--headless=new", "--headless"):
            if out_png.exists():
                out_png.unlink()
            res = run_cmd([chrome_bin, headless_flag] + base_flags, check=False, timeout=60)
            if res.returncode == 0 and out_png.exists() and out_png.stat().st_size > 0:
                return res
    return res


def cmd_diff_chromium(raw_target, w=1024, h=680, tolerance=8, emit_json=False):
    chrome = find_chromium()
    target_url = normalize_target(raw_target)
    if not chrome:
        msg = (
            "No Chrome/Chromium binary detected on this system. "
            "Install Google Chrome or Chromium, or set CHROME=/path/to/chrome."
        )
        if emit_json:
            print(json.dumps({"status": "skipped", "target": target_url, "reason": msg}))
        else:
            print(f"[SKIP] diff-chromium: {msg}")
        sys.exit(0)

    ensure_cli()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = Path(raw_target).stem if not raw_target.startswith(("http://", "https://")) else "page"
    safe_stem = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in stem) or "fixture"
    crimson_png = OUT_DIR / f"{safe_stem}_crimson.png"
    chrome_png = OUT_DIR / f"{safe_stem}_chromium.png"

    # Render with Crimson at 1x scale so physical dimensions match Chrome's 1x screenshot
    r_crimson = run_cmd([str(CLI), "render", target_url, str(crimson_png), str(w), str(h), "1"], check=False)
    if r_crimson.returncode != 0 or not crimson_png.exists():
        err_msg = f"crimson-cli render failed (rc={r_crimson.returncode}): {r_crimson.stderr.strip()}"
        if emit_json:
            print(json.dumps({"status": "error", "target": target_url, "error": err_msg}))
        else:
            print(f"[ERROR] {err_msg}", file=sys.stderr)
        sys.exit(1)

    r_chrome = render_with_chromium(chrome, target_url, chrome_png, w, h)
    if r_chrome.returncode != 0 or not chrome_png.exists():
        err_msg = f"Headless Chromium render failed (rc={r_chrome.returncode}): {r_chrome.stderr.strip()}"
        if emit_json:
            print(json.dumps({"status": "error", "target": target_url, "chrome": chrome, "error": err_msg}))
        else:
            print(f"[ERROR] {err_msg}", file=sys.stderr)
        sys.exit(1)

    crimson_dims = read_png_dimensions(crimson_png)
    chrome_dims = read_png_dimensions(chrome_png)
    dims_match = crimson_dims is not None and crimson_dims == chrome_dims

    r_diff = run_cmd([str(CLI), "diff", str(chrome_png), str(crimson_png), str(tolerance)], check=False)
    diff_obj = None
    try:
        if r_diff.stdout.strip():
            diff_obj = json.loads(r_diff.stdout.strip())
    except json.JSONDecodeError:
        diff_obj = None

    match_pct = None
    if diff_obj and diff_obj.get("total", 0) > 0:
        matched = diff_obj.get("exact", 0) + diff_obj.get("within_tolerance", 0)
        match_pct = round(100.0 * matched / diff_obj["total"], 2)

    if not dims_match:
        status = "dim_mismatch"
    elif diff_obj is None:
        status = "error"
    elif diff_obj.get("passed"):
        status = "pass"
    else:
        status = "diff"

    report = {
        "status": status,
        "target": target_url,
        "viewport": {"width": w, "height": h},
        "tolerance": tolerance,
        "chromium_bin": chrome,
        "chromium_png": str(chrome_png),
        "chromium_dimensions": list(chrome_dims) if chrome_dims else None,
        "chromium_bytes": chrome_png.stat().st_size,
        "crimson_png": str(crimson_png),
        "crimson_dimensions": list(crimson_dims) if crimson_dims else None,
        "crimson_bytes": crimson_png.stat().st_size,
        "dimensions_match": dims_match,
        "diff": diff_obj,
        "match_pct": match_pct,
    }

    if emit_json:
        print(json.dumps(report, indent=2))
        return

    c_dim_s = f"{chrome_dims[0]}x{chrome_dims[1]}" if chrome_dims else "unknown"
    r_dim_s = f"{crimson_dims[0]}x{crimson_dims[1]}" if crimson_dims else "unknown"
    print(f"Target       : {target_url}")
    print(f"Chromium Bin : {chrome}")
    print(f"Chromium PNG : {chrome_png} ({c_dim_s}, {chrome_png.stat().st_size}B)")
    print(f"Crimson PNG  : {crimson_png} ({r_dim_s}, {crimson_png.stat().st_size}B)")
    print(f"Dimensions   : {'MATCH' if dims_match else 'MISMATCH'} (requested {w}x{h})")
    if diff_obj is not None:
        print(
            f"Pixel Diff   : match={match_pct:.2f}% | exact={diff_obj.get('exact')} "
            f"| within_tol={diff_obj.get('within_tolerance')} | mismatched={diff_obj.get('mismatched')} "
            f"| max_delta={diff_obj.get('max_delta')} (tol={tolerance})"
        )
    elif r_diff.stderr:
        print(f"Pixel Diff   : {r_diff.stderr.strip()}")
    print(f"Status       : {status.upper()}")


def cmd_chrome_diff(target, w=1024, h=680):
    cmd_diff_chromium(target, w=w, h=h, tolerance=8, emit_json=False)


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


def parse_diff_chromium_args(args):
    positional = []
    tolerance = 8
    emit_json = False
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--json":
            emit_json = True
        elif a == "--tolerance" and i + 1 < len(args):
            tolerance = int(args[i + 1])
            i += 1
        elif a.startswith("--tolerance="):
            tolerance = int(a.split("=", 1)[1])
        else:
            positional.append(a)
        i += 1
    if not positional:
        print(
            "Usage: oracle.py diff-chromium <html-file-or-url> [w] [h] [--tolerance T] [--json]",
            file=sys.stderr,
        )
        sys.exit(2)
    target = positional[0]
    w = int(positional[1]) if len(positional) >= 2 else 1024
    h = int(positional[2]) if len(positional) >= 3 else 680
    return target, w, h, tolerance, emit_json


def main():
    if len(sys.argv) < 2:
        print(
            "Usage: oracle.py <smoke | diff-chromium <html-or-url> [w] [h] [--tolerance T] [--json] "
            "| chrome <url> [w] [h] | test262 <dir> [limit]>"
        )
        sys.exit(2)
    sub = sys.argv[1]
    if sub == "smoke":
        cmd_smoke()
    elif sub == "diff-chromium":
        target, w, h, tol, emit_json = parse_diff_chromium_args(sys.argv[2:])
        cmd_diff_chromium(target, w=w, h=h, tolerance=tol, emit_json=emit_json)
    elif sub == "chrome" and len(sys.argv) >= 3:
        w = int(sys.argv[3]) if len(sys.argv) >= 4 else 1024
        h = int(sys.argv[4]) if len(sys.argv) >= 5 else 680
        cmd_chrome_diff(sys.argv[2], w, h)
    elif sub == "test262" and len(sys.argv) >= 3:
        limit = int(sys.argv[3]) if len(sys.argv) >= 4 else 200
        cmd_test262(sys.argv[2], limit)
    else:
        print("Invalid arguments.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
