#!/usr/bin/env python3
"""
Crimson Engineering Scorecard — tracks LOC, security invariants, binary sizes, tests, and speed.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BLOOD = os.environ.get("BLOOD_BIN", str(Path.home() / ".blood" / "bin" / "blood"))


def count_loc() -> tuple[int, int, dict[str, int]]:
    per_pkg: dict[str, int] = {}
    total_lines = 0
    total_files = 0
    for base in [ROOT / "pkg", ROOT / "apps"]:
        if not base.exists():
            continue
        for f in sorted(base.rglob("*.blood")):
            if f.name == "package.blood":
                continue
            rel = f.relative_to(ROOT)
            pkg_key = f"{rel.parts[0]}/{rel.parts[1]}"
            lines = sum(1 for _ in f.open("r", encoding="utf-8", errors="replace"))
            per_pkg[pkg_key] = per_pkg.get(pkg_key, 0) + lines
            total_lines += lines
            total_files += 1
    return total_lines, total_files, per_pkg


def audit_security() -> tuple[int, list[str]]:
    unsafe_hits = 0
    cap_violations = []
    for base in [ROOT / "pkg", ROOT / "apps"]:
        for f in base.rglob("*.blood"):
            txt = f.read_text(encoding="utf-8", errors="replace")
            if f.name == "package.blood":
                pkg_dir = f.parent.name
                if base.name == "pkg" and pkg_dir != "net":
                    manifest = re.sub(r"//.*", "", txt)
                    if not re.search(r"^\s*caps:\s*\[\s*\]", manifest, re.MULTILINE) or re.search(
                            r"\ballow_ffi:\s*true|\bsource:\s*[.]Local", manifest):
                        cap_violations.append(str(f.relative_to(ROOT)))
            else:
                for line in txt.splitlines():
                    stripped = line.lstrip()
                    if stripped.startswith("//"):
                        continue
                    if re.search(r'\bunsafe\s*\{|\bunsafe\s+fn\b|extern\s+"C"|\bstd[.]Unsafe\b', stripped):
                        unsafe_hits += 1
    return unsafe_hits, cap_violations


def fmt_mb(p: Path) -> str:
    if not p.exists():
        return "not built"
    return f"{p.stat().st_size / (1024 * 1024):.2f} MB"


def run_conformance_summary(cli_arg: str) -> bool:
    suites = [
        ("Test262", ROOT / "tools" / "conformance" / "run_test262.py"),
        ("html5lib", ROOT / "tools" / "conformance" / "run_html5lib.py"),
        ("WPT Layout", ROOT / "tools" / "conformance" / "run_wpt.py"),
        ("Wasm 1.0", ROOT / "tools" / "conformance" / "run_wasm_spec.py"),
    ]
    print("\nConformance Self-Checks:")
    all_ok = True
    total_passed = 0
    total_cases = 0
    for label, script in suites:
        cmd = [sys.executable, str(script), "--self-check"]
        if cli_arg:
            cmd.extend(["--cli", cli_arg])
        res = subprocess.run(cmd, capture_output=True, text=True)
        m = re.search(r"(\d+)/(\d+)\s+passed", res.stdout)
        if m:
            p, t = int(m.group(1)), int(m.group(2))
            total_passed += p
            total_cases += t
            status = "PASS" if (res.returncode == 0 and p == t) else "FAIL"
            print(f"  [{status}] {label:12s}: {p}/{t} passed")
        else:
            status = "PASS" if res.returncode == 0 else "FAIL"
            print(f"  [{status}] {label:12s}: rc={res.returncode}")
        if res.returncode != 0:
            all_ok = False
    if total_cases:
        print(f"  Total        : {total_passed}/{total_cases} passed ({100.0 * total_passed / total_cases:.1f}%)")
    return all_ok


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson Engineering Scorecard")
    ap.add_argument("--conformance", action="store_true", help="Also run Test262, html5lib, WPT, and Wasm 1.0 self-checks")
    ap.add_argument("--cli", default="", help="Optional path to crimson-cli binary")
    args = ap.parse_args()

    total_loc, total_files, per_pkg = count_loc()
    unsafe_hits, cap_violations = audit_security()

    print("=" * 68)
    print("  CRIMSON BROWSER ENGINE — LIVE ENGINEERING SCORECARD")
    print("=" * 68)
    print(f"Pure Blood LOC      : {total_loc:,} lines across {total_files} files ({len(per_pkg)} packages)")
    print(f"Target (7-day goal) : {total_loc:,} / 1,200,000 ({100.0 * total_loc / 1_200_000:.2f}%)")
    print(f"Static source checks: unsafe={unsafe_hits} | caps:[] violations={len(cap_violations)}")
    if cap_violations:
        print(f"  VIOLATIONS: {cap_violations}")
    print(f"Binary Sizes        : crimson-browser={fmt_mb(ROOT / 'bin/crimson-browser')} | crimson-cli={fmt_mb(ROOT / 'bin/crimson-cli')}")
    print("\nTop packages by LOC:")
    for pkg, loc in sorted(per_pkg.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {pkg:24s} {loc:8,d} LOC")

    cli = Path(args.cli) if args.cli else (ROOT / "bin" / "crimson-cli")
    if cli.exists() and not args.conformance:
        print("\nLive Single-Core Benchmark (about:crimson, 50 iters):")
        b = subprocess.run([str(cli), "bench", "about:crimson", "50"], capture_output=True, text=True)
        for line in b.stdout.splitlines():
            print("  " + line)

    conf_ok = True
    if args.conformance:
        conf_ok = run_conformance_summary(args.cli)

    return 0 if (unsafe_hits == 0 and not cap_violations and conf_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
