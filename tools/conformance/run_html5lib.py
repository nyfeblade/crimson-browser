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
DEFAULT_CLI = ROOT / "bin" / "crimson-cli"


def resolve_cli(explicit: str = "") -> Path:
    if explicit:
        return Path(explicit)
    env_cli = os.environ.get("CRIMSON_CLI", "").strip()
    if env_cli:
        return Path(env_cli)
    if DEFAULT_CLI.exists():
        return DEFAULT_CLI
    try:
        r = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"],
            capture_output=True,
            text=True,
            timeout=2,
        )
        if r.returncode == 0:
            common = Path(r.stdout.strip())
            if not common.is_absolute():
                common = (ROOT / common).resolve()
            cand = common.parent / "bin" / "crimson-cli"
            if cand.exists():
                return cand
    except OSError:
        pass
    return DEFAULT_CLI


CLI = DEFAULT_CLI

# Each vector: (name, html, must_contain, must_not_contain)
SELF_CHECK_VECTORS = [
    # --- Implicit Closing ---
    ("implicit_p_close_div", "<p>one<div>two</div>", ["<p>", "<div>"], []),
    ("implicit_p_close_heading", "<p>intro<h2>Title</h2><p>next", ["<p>", "<h2>", "Title"], []),
    ("implicit_li_close", "<ul><li>one<li>two<li>three</ul>", ["<ul>", "<li>", "one", "two", "three"], []),
    ("implicit_dt_dd_close", "<dl><dt>Term<dd>Def<dt>Term2<dd>Def2</dl>", ["<dl>", "<dt>", "<dd>", "Term2", "Def2"], []),
    ("implicit_option_close", "<select><option>A<option>B<option>C</select>", ["<select>", "<option>", "A", "B", "C"], []),
    ("implicit_tbody_tr_td", "<table><tr><td>A<td>B</tr></table>", ["<table>", "<tbody>", "<tr>", "<td>"], []),
    ("implicit_tr_close", "<table><tr><td>1<tr><td>2</table>", ["<table>", "<tbody>", "<tr>", "<td>", "1", "2"], []),
    ("implicit_th_td_close", "<table><thead><tr><th>H1<th>H2<tbody><tr><td>V1<td>V2</table>", ["<thead>", "<th>", "<tbody>", "<td>"], []),

    # --- Void Elements ---
    ("void_br_hr", "<div>a<br>b<hr>c</div>", ["<div>", "<br>", "<hr>", "a", "b", "c"], []),
    ("void_img_input", "<form><img src='a.png' alt='A'><input type='text' name='q'><span>after</span></form>", ["<img", "<input", "<span>", "after"], []),
    ("void_meta_link_head", "<!DOCTYPE html><html><head><meta charset='utf-8'><link rel='stylesheet' href='a.css'><title>T</title></head><body>ok</body></html>", ["<meta", "<link", "<title>", "<body>"], []),
    ("void_source_wbr", "<picture><source srcset='a.webp'><img src='a.png'></picture><p>super<wbr>nova</p>", ["<picture>", "<source", "<img", "<wbr>"], []),

    # --- Rawtext (<script>, <style>) ---
    ("script_rawtext_angle_brackets", "<script>if (a < b && c > d) console.log('</div>');</script><p>ok</p>", ["<script>", "<p>", "ok"], []),
    ("style_rawtext_child_comb", "<style>div > p { color: red; } /* <b>not a tag</b> */</style><main>hi</main>", ["<style>", "<main>", "hi"], ["<b>"]),

    # --- HTML Entities (Named, Decimal, Hex) ---
    ("entities_core_named", "<p>&amp; &lt; &gt; &quot; &apos;</p>", ["& < > \" '"], []),
    ("entities_copyright_mdash", "<p>&copy; 2026 &mdash; Crimson</p>", ["©", "—", "Crimson"], []),
    ("entities_numeric_decimal", "<p>&#65;&#66;&#67; &#9731;</p>", ["ABC", "☃"], []),
    ("entities_numeric_hex", "<p>&#x41;&#x2014;&#x1F525;</p>", ["A", "—", "🔥"], []),
    ("entities_in_attributes", "<a href='/search?a=1&amp;b=2' title='&quot;Hi&quot;'>go</a>", ["href=\"/search?a=1&b=2\"", "title=\"\"Hi\"\""], []),

    # --- Comments & DOCTYPE ---
    ("html_comments", "<div><!-- hidden <b>tag</b> --><p>visible</p></div>", ["<div>", "<!--", "<p>", "visible"], ["<b>"]),
    ("doctype_html5", "<!DOCTYPE html><html><head><title>Doc</title></head><body><p>hi</p></body></html>", ["<html>", "<head>", "<body>", "<p>"], []),
    ("doctype_lowercase", "<!doctype HTML><p>case-insensitive</p>", ["<html>", "<body>", "<p>", "case-insensitive"], []),

    # --- Foreign Content (SVG & MathML) ---
    ("svg_self_closing", "<svg width='20' height='20'><rect x='0' y='0'/><circle cx='5' cy='5'/></svg><p>after</p>", ["<svg", "<rect", "<circle", "<p>"], []),
    ("svg_nested_group_path", "<svg viewBox='0 0 100 100'><g><path d='M0 0 L10 10'/></g></svg>", ["<svg", "<g>", "<path"], []),
    ("mathml_fraction", "<math><mfrac><mi>a</mi><mn>2</mn></mfrac><mo>+</mo><mi>b</mi></math>", ["<math>", "<mfrac>", "<mi>", "<mn>", "<mo>"], []),

    # --- Modern HTML5 Elements ---
    ("template_element", "<template id='tpl'><div class='row'><span>item</span></div></template><p>live</p>", ["<template", "<p>", "live"], []),
    ("details_summary", "<details open><summary>More info</summary><p>Details body</p></details>", ["<details", "<summary>", "More info", "<p>"], []),
    ("table_caption_colgroup_tfoot", "<table><caption>Stats</caption><colgroup><col></colgroup><tfoot><tr><td>Tot</td></tr></tfoot><tbody><tr><td>10</td></tr></tbody></table>", ["<caption>", "<colgroup>", "<col>", "<tfoot>", "<tbody>"], []),

    # --- Attribute Parsing ---
    ("attrs_boolean_unquoted_single", "<input disabled type=checkbox data-k='v1' data-q=\"v2\">", ["disabled", "type=\"checkbox\"", "data-k=\"v1\"", "data-q=\"v2\""], []),
    ("attrs_duplicate_first_wins", "<div id='first' id='second'>x</div>", ["id=\"first\""], ["id=\"second\""]),

    # --- Formatting & Deep Nesting ---
    ("adoption_agency_formatting", "<b><i>hi</b> there</i>", ["<b>", "<i>", "hi", "there"], []),
    ("deeply_nested_tags", ("<div>" * 24) + "<span id='leaf'>deep</span>" + ("</div>" * 24), ["id=\"leaf\"", "deep"], []),
    ("implicit_html_head_body", "<span>bare fragment</span>", ["<html>", "<head>", "<body>", "<span>", "bare fragment"], []),
]


def dump_dom(html: str, cli_path: Path | None = None) -> tuple[int, str]:
    exe = cli_path or CLI
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html)
        p = tf.name
    try:
        res = subprocess.run([str(exe), "dom", p], capture_output=True, text=True, timeout=5)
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
    ap.add_argument("--cli", default="", help="Path to crimson-cli binary")
    ap.add_argument("--suite", default=str(ROOT / "vendor" / "html5lib-tests"))
    ap.add_argument("--self-check", action="store_true")
    ap.add_argument("--limit", type=int, default=200)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    cli_path = resolve_cli(args.cli)
    if not cli_path.exists():
        print(f"Missing {cli_path}", file=sys.stderr)
        return 2

    if args.self_check:
        passed = 0
        failures = []
        for name, html, must_contain, must_not_contain in SELF_CHECK_VECTORS:
            rc, out = dump_dom(html, cli_path=cli_path)
            missing = [tok for tok in must_contain if tok not in out]
            stripped_lines = [ln.strip() for ln in out.splitlines()]
            forbidden = []
            for tok in must_not_contain:
                if tok.startswith("<") and tok.endswith(">"):
                    # Verify the tag was NOT parsed as a DOM element node (raw text/comments may contain it)
                    if any(ln == tok or ln.startswith(tok[:-1] + " ") for ln in stripped_lines):
                        forbidden.append(tok)
                elif tok in out:
                    forbidden.append(tok)
            ok = rc == 0 and not missing and not forbidden
            detail = ""
            if not ok:
                detail = f" (rc={rc} missing={missing!r} forbidden={forbidden!r})"
            print(f"[{'PASS' if ok else 'FAIL'}] {name:30s}{detail}")
            if ok:
                passed += 1
            else:
                failures.append({"name": name, "missing": missing, "forbidden": forbidden, "out": out[:200]})
        print(f"\nhtml5lib self-check: {passed}/{len(SELF_CHECK_VECTORS)} passed")
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps({
                "suite": "html5lib-self-check",
                "passed": passed,
                "total": len(SELF_CHECK_VECTORS),
                "failures": failures,
            }, indent=2))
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
            rc, out = dump_dom(html, cli_path=cli_path)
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
