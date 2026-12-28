"""Compare the standalone Blood shaper with hb-shape using local TrueType fonts.

python3 tools/oracle/shaping.py --out result.json /path/to/Font.ttf [...]
Run again with the same fonts and --baseline result.json to reject lost matches.
Only needs blood and hb-shape in PATH. No browser or network requests.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = {
    "Latin": ["Crimson", "Hello, world!", "AVA", "To Wa Yo", "office", "fluff", "affinity",
              "fi fl ff ffi ffl", "café", "cafe\u0301", "a\u0308b", "Ångström", "résumé",
              "coöperate", "1/2", "2026", "AVATAR", "e\u0301", "a\u0323\u0301", "V.A."],
    "Greek": ["Αθήνα", "Ελληνικά", "κόσμος"],
    "Cyrillic": ["Москва", "Привет", "Україна"],
    "Hebrew": ["שלום", "אבגד", "שָׁלוֹם"],
    "Arabic": ["سلام", "مرحبا", "العربية", "لا", "كيفية", "تجربة", "مُحَمَّد"],
}


def build(directory):
    # Keep the probe, its I/O and its build store outside the main workspace.
    shutil.copyfile(ROOT / "package.lock", directory / "package.lock")
    for name in ("pkg", "apps"):
        shutil.copytree(ROOT / name, directory / name)
    workspace = (ROOT / "workspace.blood").read_text()
    (directory / "workspace.blood").write_text(
        workspace.replace("members: [", 'members: [\n        "probe",', 1))
    probe = directory / "probe"
    (probe / "src").mkdir(parents=True)
    shutil.copyfile(Path(__file__).with_name("shape_probe.blood"), probe / "src/main.blood")
    (probe / "package.blood").write_text("""Package {
    name: "crimson.probe"
    version: "0.1.0"
    src: "src"
    entry: "crimson.probe.main"
    deps: [
        Dep { name: "crimson.core" }
        Dep { name: "crimson.font" }
        Dep { name: "crimson.shaper" }
    ]
}
""")
    binary = directory / "shape"
    subprocess.run(["blood", "build", "crimson.probe.main", "--release", "-o", binary],
                   cwd=directory, check=True, timeout=180)
    return binary


def reference(font, text):
    raw = subprocess.check_output(["hb-shape", font, "--no-glyph-names", "--utf8-clusters",
                                   "--output-format=json", text], timeout=10)
    glyphs = []
    x = 0
    for glyph in json.loads(raw):
        glyphs.append([glyph["g"], glyph["cl"], glyph["ax"], x + glyph["dx"], glyph["dy"]])
        x += glyph["ax"]
    return glyphs


def sample(binary, font):
    rows = []
    for script, phrases in SAMPLES.items():
        for text in phrases:
            expected = reference(font, text)
            rows.append(dict(font=font.name, script=script, text=text, expected=expected))
    lines = subprocess.check_output([binary, font, *[row["text"] for row in rows]],
                                    text=True, timeout=30).splitlines()
    if len(lines) != len(rows):
        raise ValueError("Probe returned an incomplete set of runs")
    for row, line in zip(rows, lines):
        actual = [[float(n) for n in token.split(",")] for token in line.split()]
        covered = bool(row["expected"]) and all(g[0] for g in row["expected"])
        row.update(actual=actual, match=(actual == row["expected"]) if covered else None)
    return rows


def verify(old, report):
    if any(old[key] != report[key] for key in ("version", "fonts")):
        raise ValueError("Reference version or fonts changed")
    def inputs(data):
        return [(r["font"], r["script"], r["text"], r["expected"]) for r in data["rows"]]
    if inputs(old) != inputs(report):
        raise ValueError("Samples or HarfBuzz output changed")
    for prev, now in zip(old["rows"], report["rows"]):
        if prev["match"] and not now["match"]:
            raise ValueError(f'Lost match for {now["font"]} {now["text"]!r}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--baseline", type=Path)
    parser.add_argument("fonts", nargs="+", type=Path)
    args = parser.parse_args()
    fonts = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in args.fonts}
    if len(fonts) != len(args.fonts):
        parser.error("Use distinct font filenames")
    previous = json.loads(args.baseline.read_text()) if args.baseline else None
    version = subprocess.check_output(["hb-shape", "--version"], text=True).splitlines()[0]
    with TemporaryDirectory(prefix="crimson-shaping-") as tmp:
        binary = build(Path(tmp))
        rows = [row for f in args.fonts for row in sample(binary, f.resolve())]
    report = dict(version=version, fonts=fonts, rows=rows)
    covered = [r for r in rows if r["match"] is not None]
    print(sum(r["match"] for r in covered), "/", len(covered), "exact,",
          len(rows) - len(covered), "excluded for missing reference glyphs")
    if not covered:
        raise ValueError("No comparable samples")
    if previous:
        verify(previous, report)
    args.out.write_text(json.dumps(report, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
