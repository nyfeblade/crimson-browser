#!/usr/bin/env python3
"""Pinned synchronous Test262 smoke sample. One default-mode run per file.

Every previously passing path must still pass, even if the aggregate improves.
Only accepts the exact tracked test files and harness at the pinned revision.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from run_test262 import DEFAULT_CLI, ROOT, parse_frontmatter, run_js_source

REVISION = "3bdf15a6e251c469fea90cc613486b84272785a7"
GROUPS = {
    "built-ins/Array/prototype/map": 216,
    "built-ins/Array/prototype/filter": 242,
    "language/expressions/addition": 48,
}
BASELINE = Path(__file__).with_name("test262_sample_passes.txt")


def tracked_cases(suite: Path) -> list[str]:
    def git(*args: str) -> str:
        return subprocess.check_output(["git", "-C", str(suite), *args], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION:
        raise ValueError(f"Expected tc39/test262 commit {REVISION}")
    if git("status", "--porcelain", "--", "harness", *(f"test/{g}" for g in GROUPS)):
        raise ValueError("Test262 sample or harness has local modifications")
    cases = []
    for group, size in GROUPS.items():
        files = git("ls-tree", "-r", "--name-only", "HEAD", f"test/{group}/").splitlines()
        selected = [p[5:] for p in files if p.endswith(".js") and "_FIXTURE" not in p]
        if len(selected) != size:
            raise ValueError(f"{group}: expected {size} cases, got {len(selected)}")
        cases.extend(selected)
    return cases


def collect(suite: Path, cli: Path, jobs: int) -> dict:
    cases = tracked_cases(suite)
    harness = suite / "harness"
    prelude = "\n".join((harness / h).read_text(encoding="utf-8") for h in ("assert.js", "sta.js"))
    controls = (
        (0, "assert.sameValue(2 + 3, 5)"),
        (1, "assert.sameValue(2 + 3, 6)"),
        (1, "assert.throws(TypeError, function () {})"),
        (1, "assert.sameValue([1,2].map(x => x + 1)[0], 999)"),
        (1, "assert.sameValue([1,2].filter(x => true).length, 0)"),
        (0, "assert.notSameValue($262.createRealm().global.Array, Array)"),
        (1, "assert.sameValue($262.createRealm().global.Array, Array)"),
    )
    for expected, check in controls:
        rc, _, _ = run_js_source(f"{prelude}\n{check};", cli_path=cli, test_host=True)
        if rc != expected:
            raise ValueError(f"Test262 harness control failed: {check}")
    rc, value, _ = run_js_source("typeof $262", cli_path=cli)
    if rc or value != "undefined":
        raise ValueError("Test262 host leaked into ordinary script mode")

    def evaluate(rel: str) -> bool:
        source = (suite / "test" / rel).read_text(encoding="utf-8")
        meta = parse_frontmatter(source)
        if meta["negative"] or set(meta["flags"]) - {"noStrict"}:
            raise ValueError(f"Unsupported variant in synchronous sample: {rel}")
        includes = [(harness / h).read_text(encoding="utf-8") for h in meta["includes"]]
        code = "\n".join([prelude, *includes, source])
        rc, _, err = run_js_source(code, timeout_s=5, cli_path=cli, test_host=True)
        if rc not in (0, 1):
            raise ValueError(f"{rel}: abnormal exit {rc} {err[:120]}")
        if rc == 0 and "$262" not in code:
            # All files without a test-host dependency must also pass in
            # ordinary script mode, with no extra globals.
            ordinary, _, _ = run_js_source(code, timeout_s=5, cli_path=cli)
            if ordinary != 0:
                raise ValueError(f"{rel}: passed only with test host")
        return rc == 0

    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool:
        results = dict(zip(cases, pool.map(evaluate, cases)))
    groups = {}
    for group, total in GROUPS.items():
        passed = sum(ok for path, ok in results.items() if path.startswith(group + "/"))
        groups[group] = {"passed": passed, "total": total}
    return {"revision": REVISION, "groups": groups, "total": len(cases),
            "passed": sum(results.values()), "passing": sorted(p for p in cases if results[p])}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=ROOT / "vendor" / "test262")
    parser.add_argument("--cli", type=Path, default=DEFAULT_CLI)
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--record", action="store_true", help="Record additional passes after reviewing results")
    args = parser.parse_args()
    try:
        result = collect(args.suite.resolve(), args.cli.resolve(), args.jobs)
        expected = set(BASELINE.read_text().splitlines())
        if not expected:
            raise ValueError("Missing pass baseline")
        current = set(result["passing"])
        result["regressions"] = sorted(expected - current)
        result["new_passes"] = sorted(current - expected)
        for group, counts in result["groups"].items():
            print(f"{group}: {counts['passed']}/{counts['total']}")
        print(f"Test262 sample: {result['passed']}/{result['total']} (+{len(current-expected)}, -{len(expected-current)})")
        if args.json_out:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(json.dumps(result, indent=2) + "\n")
        if expected - current:
            print("Regressions:", *result["regressions"], sep="\n", file=sys.stderr)
            return 1
        if args.record:
            BASELINE.write_text("\n".join(result["passing"]) + "\n")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
