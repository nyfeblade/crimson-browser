#!/usr/bin/env python3
"""
Crimson WPT & Visual Differential Conformance Runner.
Runs tests/fixtures/*.html through crimson-cli render + optional Chromium diff-chromium.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "tools" / "oracle" / "oracle.py"
FIXTURES = ROOT / "tests" / "fixtures"


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson WPT/visual fixture runner")
    ap.add_argument("--chromium", action="store_true", help="Also diff each fixture against real headless Chrome")
    ap.add_argument("--tolerance", type=int, default=12)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    smoke = subprocess.run([sys.executable, str(ORACLE), "smoke"], capture_output=True, text=True)
    print(smoke.stdout.strip())
    if smoke.returncode != 0:
        print(smoke.stderr, file=sys.stderr)
        return smoke.returncode

    results = []
    if args.chromium:
        for html_file in sorted(FIXTURES.glob("*.html")):
            cmd = [sys.executable, str(ORACLE), "diff-chromium", str(html_file), "960", "600", "--tolerance", str(args.tolerance), "--json"]
            r = subprocess.run(cmd, capture_output=True, text=True)
            print(f"[diff-chromium] {html_file.name}: rc={r.returncode} {r.stdout.strip()}")
            results.append({"fixture": html_file.name, "rc": r.returncode, "output": r.stdout.strip()})

    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"smoke_ok": True, "chromium_diffs": results}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
