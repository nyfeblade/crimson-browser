#!/usr/bin/env python3
"""Run exact html5lib-format tree and CSS image comparisons against a pinned WPT checkout."""
import argparse
import concurrent.futures
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
REVISION = "66e15b9aa6c1b32b58fcc693237ea83a25262b27"
HTML = "html/syntax/parsing/resources"
CSS = "css/css-flexbox"
FILES = {"blocks": 48, "comments01": 16, "entities01": 75, "entities02": 26, "tables01": 19}
# All numbered align-self tests through 016 which declare a reference image.
REFERENCES = (1, 2, 3, 4, 5, 7, 8, 9, 11, 12, 13, 15, 16)
BASELINE = Path(__file__).with_name("wpt_sample_passes.txt")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--suite", type=Path, default=ROOT / "vendor/wpt")
    parser.add_argument("--cli", type=Path, default=ROOT / "bin/crimson-cli")
    parser.add_argument("--json-out", type=Path)
    parser.add_argument("--record", action="store_true")
    args = parser.parse_args()
    suite, cli = args.suite.resolve(), args.cli.resolve()

    def git(*options):
        return subprocess.check_output(["git", "-C", suite, *options], text=True).strip()

    if git("rev-parse", "HEAD") != REVISION or git("status", "--porcelain", "--", HTML, "css"):
        raise RuntimeError("Expected an unmodified WPT checkout at " + REVISION)

    def run(*options):
        return subprocess.check_output([cli, *options], text=True, timeout=15)

    results = {}
    with tempfile.TemporaryDirectory(prefix="crimson-web-") as work:
        base = Path(work)
        cases = {}
        for name, count in FILES.items():
            src = (suite / HTML / (name + ".dat")).read_text()
            items = re.split(r"(?m)^#data\n", src)[1:]
            if len(items) != count:
                raise ValueError("Unexpected test count for " + name)
            for index, item in enumerate(items):
                source, expected = item.split("\n#errors\n", 1)
                if "#document-fragment\n" in expected or "#script-on\n" in expected:
                    raise ValueError("Unsupported variant")
                path = base / f"{name}-{index}.html"
                path.write_bytes(source.encode())
                cases[f"tree/{name}/{index + 1:03}"] = (path, expected.split("#document\n", 1)[1].rstrip("\n"))

        def tree_result(key):
            path, expected = cases[key]
            actual = run("html-tree", path).rstrip("\n")
            return actual == expected

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            results.update(zip(cases, pool.map(tree_result, cases)))

        def render(src, name):
            png = base / (name + ".png")
            run("render", src.resolve().as_uri(), png, "800", "600", "1")
            if not png.is_file() or not png.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"):
                raise ValueError(f"No PNG for {name}")
            return png

        def compare(a, b):
            p = subprocess.run([cli, "diff", a, b, "0"], text=True, capture_output=True, timeout=15)
            data = json.loads(p.stdout)
            if p.returncode not in (0, 1) or data["total"] != 800 * 600:
                raise ValueError("Unexpected diff result")
            return data["mismatched"]

        blank = base / "blank.html"
        blank.write_text("<!doctype html><body></body>")
        empty_png = render(blank, "blank")
        if compare(empty_png, empty_png):
            raise ValueError("Identical image control failed")
        pixels = {}
        for num in REFERENCES:
            ident = f"align-self-{num:03}"
            path = suite / CSS / (ident + ".html")
            markup = path.read_text()
            match = re.search(r'<link rel="match" href="([^"]+)"', markup)
            if not match:
                raise ValueError("Missing reference for " + ident)
            ref = (path.parent / match.group(1)).resolve()
            if suite not in ref.parents:
                raise ValueError("Reference outside the suite")
            expected = render(ref, ident + "-reference")
            if not compare(expected, empty_png):
                raise ValueError("Reference rendered blank")
            actual = render(path, ident)
            pixels[ident] = compare(actual, expected)
            results["css/" + ident] = pixels[ident] == 0

    passing = sorted(k for k, passed in results.items() if passed)
    known = set(BASELINE.read_text().splitlines()) if BASELINE.is_file() else set()
    if not known and not args.record:
        raise ValueError("Missing pass list")
    lost = sorted(known - set(passing))
    summary = {}
    for group in ("tree", "css"):
        keys = [key for key in results if key.startswith(group + "/")]
        passed = sum(results[key] for key in keys)
        print(f"{group}: {passed}/{len(keys)}")
        summary[group] = dict(passed=passed, total=len(keys))
    if args.json_out:
        args.json_out.parent.mkdir(exist_ok=True, parents=True)
        args.json_out.write_text(json.dumps(dict(revision=REVISION, groups=summary, cases=results,
            mismatchedPixels=pixels, regressions=lost), indent=2) + "\n")
    if lost:
        print("Lost passes", *lost, file=sys.stderr)
        return 1
    if args.record:
        BASELINE.write_text("\n".join(passing) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
