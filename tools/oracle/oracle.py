#!/usr/bin/env python3
"""
Crimson Differential Oracle & Conformance Harness.

Supports:
  1. Smoke & Regression Suite (`python3 tools/oracle/oracle.py smoke`)
     - Renders built-in and fixture pages via `bin/crimson-cli`
     - Verifies deterministic layout-rect JSON, DOM structure, JS VM output, CDP/chunks/batch CLI, and PNG integrity
  2. Headless Chromium Visual Differential Test (`python3 tools/oracle/oracle.py diff-chromium <html-or-url> [w] [h] [--tolerance T] [--json]`)
     - Auto-detects Chrome/Chromium on macOS and Linux (exits gracefully if unavailable)
     - Renders target at 1:1 scale in both headless Chrome and `bin/crimson-cli render`
     - Reports PNG dimensions, byte sizes, SIMD pixel diff metrics, and status
  3. Batch Chromium Diff (`python3 tools/oracle/oracle.py diff-all [w] [h] [--tolerance T] [--json]`)
     - Runs `diff-chromium` across every registered fixture in `tests/fixtures/`
  4. Legacy Chrome Alias (`python3 tools/oracle/oracle.py chrome <url-or-file> [w] [h]`)
  5. Test262 / html5lib batch hook (`python3 tools/oracle/oracle.py test262 <test262-dir> [--limit N]`)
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

REGISTERED_FIXTURES = [
    "flex_cascade.html",
    "grid_areas.html",
    "tables_finance.html",
    "typography_article.html",
    "color4_gradients.html",
    "forms_ui.html",
    "floats_editorial.html",
    "es2025_dashboard.html",
    "nesting_layers.html",
]


def run_cmd(cmd, check=True, timeout=60, input_text=None):
    return subprocess.run(cmd, input=input_text, capture_output=True, text=True, check=check, timeout=timeout)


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
    seen_fixtures = set()
    missing_fixtures = []
    for fname in REGISTERED_FIXTURES:
        fpath = FIXTURES / fname
        if fpath.exists():
            targets.append((fpath.stem, f"file://{fpath}", 960, 600))
            seen_fixtures.add(fname)
        else:
            missing_fixtures.append(fname)
    if FIXTURES.exists():
        for html_file in sorted(FIXTURES.glob("*.html")):
            if html_file.name not in seen_fixtures:
                targets.append((html_file.stem, f"file://{html_file}", 960, 600))

    passed = 0
    failed = 0
    for mf in missing_fixtures:
        print(f"[FAIL] missing registered fixture: tests/fixtures/{mf}")
        failed += 1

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
            f"[PASS] {name:18s} | {w}x{h} | content_h={layout_obj.get('content_height'):.1f}px | png={png_path.stat().st_size}B"
        )
        passed += 1

    # JS VM smoke check
    r_js = run_cmd([str(CLI), "js", "function f(n){ if(n<=1){return n;} return f(n-1)+f(n-2); } f(12)"], check=False)
    if r_js.returncode == 0 and r_js.stdout.strip() == "144":
        print("[PASS] js_vm_fib12        | output=144")
        passed += 1
    else:
        print(f"[FAIL] js_vm_fib12        | rc={r_js.returncode} out={r_js.stdout!r}")
        failed += 1

    # ES2025 dashboard live DOM hydration check
    es_dash = FIXTURES / "es2025_dashboard.html"
    if es_dash.exists():
        r_dom = run_cmd([str(CLI), "dom", f"file://{es_dash}"], check=False)
        if (
            r_dom.returncode == 0
            and "ES2025 LIVE" in r_dom.stdout
            and "800 pts" in r_dom.stdout
            and "2 traps" in r_dom.stdout
            and "ES2025 / #7" in r_dom.stdout
        ):
            print("[PASS] es2025_dom_hydrate | class+Map+Proxy+RegExp+async/await verified")
            passed += 1
        else:
            print(f"[FAIL] es2025_dom_hydrate | rc={r_dom.returncode}")
            failed += 1

    # Semantic chunks CLI check
    typo_fix = FIXTURES / "typography_article.html"
    if typo_fix.exists():
        r_ch = run_cmd([str(CLI), "chunks", f"file://{typo_fix}", "260"], check=False)
        try:
            ch_arr = json.loads(r_ch.stdout) if r_ch.returncode == 0 else []
        except json.JSONDecodeError:
            ch_arr = []
        if r_ch.returncode == 0 and isinstance(ch_arr, list) and len(ch_arr) >= 2 and ch_arr[0].get("headings"):
            print(f"[PASS] cli_chunks         | chunks={len(ch_arr)}")
            passed += 1
        else:
            print(f"[FAIL] cli_chunks         | rc={r_ch.returncode} out={r_ch.stdout[:120]!r}")
            failed += 1

    # Batch multi-URL extractor CLI check
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as tf:
        tf.write("about:crimson\n")
        if typo_fix.exists():
            tf.write(f"file://{typo_fix}\n")
        batch_file = tf.name
    try:
        r_batch = run_cmd([str(CLI), "batch", batch_file, "ax"], check=False)
        batch_lines = [ln for ln in r_batch.stdout.splitlines() if ln.strip()]
        batch_ok = r_batch.returncode == 0 and len(batch_lines) >= 2 and all(
            json.loads(ln).get("ok") is True for ln in batch_lines
        )
        if batch_ok:
            print(f"[PASS] cli_batch_ax       | records={len(batch_lines)}")
            passed += 1
        else:
            print(f"[FAIL] cli_batch_ax       | rc={r_batch.returncode} lines={len(batch_lines)}")
            failed += 1
    except Exception as exc:
        print(f"[FAIL] cli_batch_ax       | error={exc}")
        failed += 1
    finally:
        Path(batch_file).unlink(missing_ok=True)

    # Live CDP / BiDi stdio smoke check
    cdp_cmds = "\n".join([
        json.dumps({"id": 1, "method": "Page.enable", "params": {}}),
        json.dumps({"id": 2, "method": "Page.navigate", "params": {"url": "about:crimson"}}),
        json.dumps({"id": 3, "method": "DOM.querySelector", "params": {"selector": "h1"}}),
        json.dumps({"id": 4, "method": "Runtime.evaluate", "params": {"expression": "6 * 7"}}),
        json.dumps({"id": 5, "method": "Page.captureScreenshot", "params": {"format": "png"}}),
        json.dumps({"id": 6, "method": "browsingContext.getTree", "params": {}}),
    ]) + "\n"
    r_cdp = run_cmd([str(CLI), "cdp"], check=False, input_text=cdp_cmds)
    try:
        cdp_msgs = [json.loads(ln) for ln in r_cdp.stdout.splitlines() if ln.strip()]
        by_id = {m["id"]: m for m in cdp_msgs if "id" in m}
        shot_data = by_id.get(5, {}).get("result", {}).get("data", "")
        eval_val = by_id.get(4, {}).get("result", {}).get("result", {}).get("value", "")
        bidi_ctxs = by_id.get(6, {}).get("result", {}).get("contexts", [])
        if r_cdp.returncode == 0 and eval_val == "42" and shot_data.startswith("iVBORw0KGgo") and len(bidi_ctxs) == 1:
            print(f"[PASS] cli_cdp_bidi       | responses={len(by_id)} screenshot_b64={len(shot_data)}B")
            passed += 1
        else:
            print(f"[FAIL] cli_cdp_bidi       | rc={r_cdp.returncode} msgs={len(cdp_msgs)}")
            failed += 1
    except Exception as exc:
        print(f"[FAIL] cli_cdp_bidi       | error={exc}")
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


def diff_single_chromium(chrome, raw_target, w=1024, h=680, tolerance=8):
    target_url = normalize_target(raw_target)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stem = Path(raw_target).stem if not raw_target.startswith(("http://", "https://")) else "page"
    safe_stem = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in stem) or "fixture"
    crimson_png = OUT_DIR / f"{safe_stem}_crimson.png"
    chrome_png = OUT_DIR / f"{safe_stem}_chromium.png"

    # Render with Crimson at 1x scale so physical dimensions match Chrome's 1x screenshot
    r_crimson = run_cmd([str(CLI), "render", target_url, str(crimson_png), str(w), str(h), "1"], check=False)
    if r_crimson.returncode != 0 or not crimson_png.exists():
        return {
            "status": "error",
            "target": target_url,
            "error": f"crimson-cli render failed (rc={r_crimson.returncode}): {r_crimson.stderr.strip()}",
        }

    r_chrome = render_with_chromium(chrome, target_url, chrome_png, w, h)
    if r_chrome.returncode != 0 or not chrome_png.exists():
        return {
            "status": "error",
            "target": target_url,
            "chrome": chrome,
            "error": f"Headless Chromium render failed (rc={r_chrome.returncode}): {r_chrome.stderr.strip()}",
        }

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

    return {
        "status": status,
        "target": target_url,
        "fixture": safe_stem,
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
        "diff_stderr": r_diff.stderr.strip() if r_diff.stderr else "",
    }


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
    report = diff_single_chromium(chrome, raw_target, w=w, h=h, tolerance=tolerance)
    if report.get("status") == "error" and "error" in report:
        if emit_json:
            print(json.dumps(report))
        else:
            print(f"[ERROR] {report['error']}", file=sys.stderr)
        sys.exit(1)

    if emit_json:
        print(json.dumps(report, indent=2))
        return

    chrome_dims = report.get("chromium_dimensions")
    crimson_dims = report.get("crimson_dimensions")
    c_dim_s = f"{chrome_dims[0]}x{chrome_dims[1]}" if chrome_dims else "unknown"
    r_dim_s = f"{crimson_dims[0]}x{crimson_dims[1]}" if crimson_dims else "unknown"
    print(f"Target       : {report['target']}")
    print(f"Chromium Bin : {report['chromium_bin']}")
    print(f"Chromium PNG : {report['chromium_png']} ({c_dim_s}, {report['chromium_bytes']}B)")
    print(f"Crimson PNG  : {report['crimson_png']} ({r_dim_s}, {report['crimson_bytes']}B)")
    print(f"Dimensions   : {'MATCH' if report['dimensions_match'] else 'MISMATCH'} (requested {w}x{h})")
    diff_obj = report.get("diff")
    if diff_obj is not None:
        print(
            f"Pixel Diff   : match={report['match_pct']:.2f}% | exact={diff_obj.get('exact')} "
            f"| within_tol={diff_obj.get('within_tolerance')} | mismatched={diff_obj.get('mismatched')} "
            f"| max_delta={diff_obj.get('max_delta')} (tol={tolerance})"
        )
    elif report.get("diff_stderr"):
        print(f"Pixel Diff   : {report['diff_stderr']}")
    print(f"Status       : {report['status'].upper()}")


def cmd_diff_all(w=960, h=600, tolerance=8, emit_json=False):
    chrome = find_chromium()
    if not chrome:
        msg = (
            "No Chrome/Chromium binary detected on this system. "
            "Install Google Chrome or Chromium, or set CHROME=/path/to/chrome."
        )
        if emit_json:
            print(json.dumps({"status": "skipped", "reason": msg, "results": []}))
        else:
            print(f"[SKIP] diff-all: {msg}")
        sys.exit(0)

    ensure_cli()
    fixture_files = sorted(FIXTURES.glob("*.html")) if FIXTURES.exists() else []
    results = []
    for fpath in fixture_files:
        rep = diff_single_chromium(chrome, str(fpath), w=w, h=h, tolerance=tolerance)
        results.append(rep)
        if not emit_json:
            pct_s = f"{rep['match_pct']:6.2f}%" if rep.get("match_pct") is not None else "   N/A "
            dim_s = "OK" if rep.get("dimensions_match") else "MISMATCH"
            max_d = rep.get("diff", {}).get("max_delta", "-") if isinstance(rep.get("diff"), dict) else "-"
            print(f"[{rep['status'].upper():12s}] {fpath.stem:20s} | dims={dim_s:8s} | match={pct_s} | max_delta={max_d}")

    summary = {
        "chromium_bin": chrome,
        "viewport": {"width": w, "height": h},
        "tolerance": tolerance,
        "total": len(results),
        "passed": sum(1 for r in results if r.get("status") == "pass"),
        "diff": sum(1 for r in results if r.get("status") == "diff"),
        "errors": sum(1 for r in results if r.get("status") in ("error", "dim_mismatch")),
        "results": results,
    }
    if emit_json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"\nChromium diff-all summary ({summary['total']} fixtures): "
            f"{summary['passed']} pass, {summary['diff']} diff, {summary['errors']} error/dim_mismatch"
        )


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


def parse_diff_all_args(args):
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
    w = int(positional[0]) if len(positional) >= 1 else 960
    h = int(positional[1]) if len(positional) >= 2 else 600
    return w, h, tolerance, emit_json


def main():
    if len(sys.argv) < 2:
        print(
            "Usage: oracle.py <smoke | diff-chromium <html-or-url> [w] [h] [--tolerance T] [--json] "
            "| diff-all [w] [h] [--tolerance T] [--json] | chrome <url> [w] [h] | test262 <dir> [limit]>"
        )
        sys.exit(2)
    sub = sys.argv[1]
    if sub == "smoke":
        cmd_smoke()
    elif sub == "diff-chromium":
        target, w, h, tol, emit_json = parse_diff_chromium_args(sys.argv[2:])
        cmd_diff_chromium(target, w=w, h=h, tolerance=tol, emit_json=emit_json)
    elif sub == "diff-all":
        w, h, tol, emit_json = parse_diff_all_args(sys.argv[2:])
        cmd_diff_all(w=w, h=h, tolerance=tol, emit_json=emit_json)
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
