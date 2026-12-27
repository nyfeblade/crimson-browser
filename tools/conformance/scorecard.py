#!/usr/bin/env python3
"""
Crimson Engineering Scorecard — tracks LOC, security invariants, binary sizes, tests, and speed.
"""
from __future__ import annotations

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
                    if "caps: []" not in txt:
                        cap_violations.append(str(f.relative_to(ROOT)))
            else:
                for line in txt.splitlines():
                    stripped = line.lstrip()
                    if stripped.startswith("//"):
                        continue
                    if re.search(r'\bunsafe\s*\{|\bunsafe\s+fn\b|extern\s+"C"', stripped):
                        unsafe_hits += 1
    return unsafe_hits, cap_violations


def fmt_mb(p: Path) -> str:
    if not p.exists():
        return "not built"
    return f"{p.stat().st_size / (1024 * 1024):.2f} MB"


def main() -> int:
    total_loc, total_files, per_pkg = count_loc()
    unsafe_hits, cap_violations = audit_security()

    print("=" * 68)
    print("  CRIMSON BROWSER ENGINE — LIVE ENGINEERING SCORECARD")
    print("=" * 68)
    print(f"Pure Blood LOC      : {total_loc:,} lines across {total_files} files ({len(per_pkg)} packages)")
    print(f"Target (7-day goal) : {total_loc:,} / 1,200,000 ({100.0 * total_loc / 1_200_000:.2f}%)")
    print(f"Security Audit      : unsafe={unsafe_hits} | caps:[] violations={len(cap_violations)}")
    if cap_violations:
        print(f"  VIOLATIONS: {cap_violations}")
    print(f"Binary Sizes        : crimson-browser={fmt_mb(ROOT / 'bin/crimson-browser')} | crimson-cli={fmt_mb(ROOT / 'bin/crimson-cli')}")
    print("\nTop packages by LOC:")
    for pkg, loc in sorted(per_pkg.items(), key=lambda kv: -kv[1])[:12]:
        print(f"  {pkg:24s} {loc:8,d} LOC")

    cli = ROOT / "bin" / "crimson-cli"
    if cli.exists():
        print("\nLive Single-Core Benchmark (about:crimson, 50 iters):")
        b = subprocess.run([str(cli), "bench", "about:crimson", "50"], capture_output=True, text=True)
        for line in b.stdout.splitlines():
            print("  " + line)

    return 0 if (unsafe_hits == 0 and not cap_violations) else 1


if __name__ == "__main__":
    raise SystemExit(main())
