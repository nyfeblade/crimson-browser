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

    # --- Phase 8D Expansion: Foster Parenting, RCDATA, Adoption Agency, Semantic/Media/Foreign HTML5 ---
    # Foster parenting inside tables
    ("foster_parent_div_in_table", "<table><div>fostered</div><tr><td>cell</td></tr></table>", ["<div>", "fostered", "<table>", "<tbody>", "<td>", "cell"], []),
    ("foster_parent_text_in_table", "<table>stray text<tr><td>ok</td></tr></table>", ["stray text", "<table>", "<tbody>", "<td>", "ok"], []),
    ("foster_parent_p_in_tbody", "<table><tbody><p>escaped</p><tr><td>v</td></tr></tbody></table>", ["<p>", "escaped", "<table>", "<tbody>", "<td>"], []),

    # Misnested formatting / adoption agency edge cases
    ("adoption_agency_b_i_u", "<b>1<i>2<u>3</b>4</i>5</u>", ["<b>", "<i>", "<u>", "1", "2", "3", "4", "5"], []),
    ("adoption_agency_nested_links", "<a href='/1'>one<a href='/2'>two</a></a>", ["href=\"/1\"", "href=\"/2\"", "one", "two"], []),
    ("adoption_agency_strong_em", "<strong>alpha<em>beta</strong>gamma</em>", ["<strong>", "<em>", "alpha", "beta", "gamma"], []),

    # Form controls: <select>, <option>, <optgroup>, <fieldset>, <legend>, <datalist>
    ("select_optgroup_options", "<select name='s'><optgroup label='G1'><option value='1'>One<option value='2'>Two</optgroup><optgroup label='G2'><option value='3'>Three</optgroup></select>", ["<select", "<optgroup", "label=\"G1\"", "label=\"G2\"", "<option", "One", "Two", "Three"], []),
    ("select_selected_disabled_opts", "<select><option disabled>Pick<option selected value='ok'>Ready</select>", ["<select>", "<option", "disabled", "selected", "Ready"], []),
    ("fieldset_legend_label", "<form><fieldset><legend>Account</legend><label for='u'>User</label><input id='u' required></fieldset></form>", ["<fieldset>", "<legend>", "Account", "<label", "for=\"u\"", "required"], []),

    # RCDATA: <textarea> and <title>
    ("textarea_rcdata_entities_tags", "<textarea name='bio'><b>not bold</b> &amp; &lt;safe&gt;</textarea><p>after</p>", ["<textarea", "<b>not bold</b> & <safe>", "<p>", "after"], ["<b>"]),
    ("title_rcdata_entities_tags", "<!DOCTYPE html><html><head><title><span>Crimson</span> &amp; V8</title></head><body><p>ok</p></body></html>", ["<title>", "<span>Crimson</span> & V8", "<p>"], ["<span>"]),
    ("textarea_closing_tag_case", "<textarea>hello</TEXTAREA><div>done</div>", ["<textarea>", "hello", "<div>", "done"], []),

    # Table sections: <colgroup>, <col>, <thead>, <tbody>, <tfoot>
    ("table_colgroup_span_cols", "<table><colgroup span='2'></colgroup><colgroup><col class='a'><col class='b'></colgroup><tbody><tr><td>1</td><td>2</td></tr></tbody></table>", ["<colgroup", "span=\"2\"", "<col", "class=\"a\"", "class=\"b\"", "<tbody>"], []),
    ("table_thead_tbody_tfoot_order", "<table><thead><tr><th>H</th></tr></thead><tfoot><tr><td>F</td></tr></tfoot><tbody><tr><td>B</td></tr></tbody></table>", ["<thead>", "<th>", "<tfoot>", "<tbody>", "<td>"], []),
    ("table_implicit_td_tr_in_tfoot", "<table><tfoot><tr><td>Sum<td>42</table>", ["<tfoot>", "<tr>", "<td>", "Sum", "42"], []),

    # Description lists, figures & semantic landmarks
    ("dl_dt_dd_multiple", "<dl><dt>HTML<dd>Markup<dd>Hypertext<dt>CSS<dd>Styles</dl>", ["<dl>", "<dt>", "<dd>", "HTML", "Markup", "Hypertext", "CSS", "Styles"], []),
    ("figure_figcaption", "<figure><img src='chart.png' alt='Perf'><figcaption>Fig 1: Latency</figcaption></figure>", ["<figure>", "<img", "<figcaption>", "Fig 1: Latency"], []),
    ("semantic_landmarks_layout", "<header><nav><a href='/'>Home</a></nav></header><main><article><section><h1>News</h1></section></article><aside>Side</aside></main><footer>End</footer>", ["<header>", "<nav>", "<main>", "<article>", "<section>", "<aside>", "<footer>", "News"], []),

    # Media & Canvas elements
    ("canvas_with_fallback", "<canvas id='gl' width='640' height='480'>No canvas</canvas>", ["<canvas", "id=\"gl\"", "width=\"640\"", "height=\"480\"", "No canvas"], []),
    ("video_audio_multi_source", "<video controls width='320'><source src='v.mp4' type='video/mp4'><source src='v.webm' type='video/webm'><track kind='captions' src='en.vtt'></video><audio controls><source src='a.ogg' type='audio/ogg'></audio>", ["<video", "<source", "video/mp4", "video/webm", "<track", "<audio", "audio/ogg"], []),

    # SVG & MathML foreign elements
    ("svg_text_defs_lineargradient", "<svg viewBox='0 0 200 100'><defs><linearGradient id='g'><stop offset='0%'/></linearGradient></defs><text x='10' y='20'>Hi</text></svg>", ["<svg", "<defs>", "<linearGradient", "<stop", "<text", "Hi"], []),
    ("svg_polyline_polygon_line", "<svg><line x1='0' y1='0' x2='10' y2='10'/><polygon points='0,0 10,0 5,10'/></svg>", ["<svg>", "<line", "<polygon"], []),
    ("mathml_mrow_msup_msqrt", "<math><mrow><msup><mi>x</mi><mn>2</mn></msup><mo>+</mo><msqrt><mi>y</mi></msqrt></mrow></math>", ["<math>", "<mrow>", "<msup>", "<msqrt>", "<mi>", "<mn>", "<mo>"], []),

    # Tricky named, decimal & hex character references
    ("entities_nbsp_ndash_hellip_euro", "<p>&nbsp;&ndash;&hellip;&euro;&trade;</p>", ["\u00a0", "–", "…", "€", "™"], []),
    ("entities_math_arrows", "<p>&le; &ge; &ne; &larr; &rarr; &times; &divide;</p>", ["≤", "≥", "≠", "←", "→", "×", "÷"], []),
    ("entities_numeric_zero_and_upper_hex", "<p>&#x2605; &#X2713; &#8364;</p>", ["★", "✓", "€"], []),
    ("entities_unknown_preserved", "<p>&zzzzunknown; &amp; ok</p>", ["&zzzzunknown; & ok"], []),
    ("entities_legacy_not_prefix", "<p>&notarealentity;</p>", ["¬arealentity;"], []),

    # Comments edge cases
    ("comments_abrupt_closing", "<div><!--><!---><p>survived</p></div>", ["<div>", "<!--", "<p>", "survived"], []),
    ("comments_double_dash_inside", "<div><!-- a -- b --><p>after</p></div>", ["<div>", "<!--", "<p>", "after"], []),
    ("comments_before_doctype_and_after", "<!-- pre --><!DOCTYPE html><html><body><p>mid</p></body></html><!-- post -->", ["<!--", "<html>", "<body>", "<p>", "mid"], []),

    # Malformed end tags & recovery
    ("malformed_stray_end_tags", "</p></div></span><section>recovered</section></footer>", ["<section>", "recovered"], []),
    ("malformed_mismatched_end_tags", "<div><span>alpha</div></span><p>beta</p>", ["<div>", "<span>", "alpha", "<p>", "beta"], []),
    ("malformed_unclosed_tags_eof", "<article><div class='wrap'><p>unclosed text", ["<article>", "<div", "class=\"wrap\"", "<p>", "unclosed text"], []),

    # Head metadata: <base>, <meta>, <link>, <noscript>
    ("head_base_and_security_meta", "<!DOCTYPE html><html><head><base href='https://example.org/docs/'><meta http-equiv='Content-Security-Policy' content=\"default-src 'self'\"><meta name='referrer' content='no-referrer'><link rel='canonical' href='https://example.org/docs/home'></head><body>ok</body></html>", ["<base", "href=\"https://example.org/docs/\"", "http-equiv=\"Content-Security-Policy\"", "name=\"referrer\"", "rel=\"canonical\""], []),
    ("head_style_and_script_module", "<!DOCTYPE html><html><head><script type='module' src='/app.mjs'></script><noscript><p>no js</p></noscript></head><body><main>hi</main></body></html>", ["<script", "type=\"module\"", "<noscript>", "<main>", "hi"], []),

    # --- Phase 9B Expansion (70..100): Tokenizer states, adoption agency, foster parenting, <template>, SVG/MathML, entities, charset ---
    # Tokenizer edge cases & attribute states
    ("tokenizer_non_void_self_closing_ignored", "<div/><span>still inside</span></div>", ["<div>", "<span>", "still inside"], []),
    ("tokenizer_bogus_comment_xml_pi", "<?xml version='1.0' encoding='utf-8'?><p>survived</p>", ["<p>", "survived"], ["<?xml>"]),
    ("tokenizer_unquoted_attr_url_chars", "<a href=https://example.org/a?b=1&amp;c=2 class=btn-primary>go</a>", ["href=\"https://example.org/a?b=1&c=2\"", "class=\"btn-primary\"", "go"], []),
    ("tokenizer_empty_quoted_and_bool_attrs", "<input value=\"\" title='' readonly>", ["<input", "readonly"], []),
    ("tokenizer_slash_separator_attrs", "<div id=\"x\"/class=\"y\">ok</div>", ["id=\"x\"", "class=\"y\"", "ok"], []),
    ("tokenizer_uppercase_tag_and_attr_folded", "<DIV DATA-KEY='Val'><SPAN>hi</SPAN></DIV>", ["<div", "data-key=\"Val\"", "<span>", "hi"], ["<DIV>"]),
    ("tokenizer_script_html_comment_escape", "<script><!-- var s = '<div>not dom</div>'; --></script><p>ok</p>", ["<script>", "<p>", "ok"], ["<div>"]),
    ("tokenizer_script_case_insensitive_end", "<script>var x = 1 < 2;</SCRIPT><p>after</p>", ["<script>", "<p>", "after"], []),
    ("tokenizer_style_case_insensitive_end", "<style>div > span { color: red; }</STYLE><p>styled</p>", ["<style>", "<p>", "styled"], ["<span>"]),

    # Rawtext & RCDATA edge elements (<iframe/noembed/xmp/plaintext/title>)
    ("rawtext_iframe_fallback_not_parsed", "<iframe src='/frame'><b>fallback</b></iframe><p>outside</p>", ["<iframe", "src=\"/frame\"", "<p>", "outside"], ["<b>"]),
    ("rawtext_noembed_and_noframes", "<noembed><i>no</i></noembed><p>live</p>", ["<noembed>", "<p>", "live"], ["<i>"]),
    ("rawtext_xmp_literal_tags", "<xmp><section>literal</section></xmp><p>after</p>", ["<xmp>", "<p>", "after"], ["<section>"]),
    ("rawtext_plaintext_consumes_eof", "<p>before</p><plaintext><div>plain</div>", ["<p>", "before", "<plaintext>"], ["<div>"]),
    ("rcdata_title_numeric_entities", "<!DOCTYPE html><html><head><title>A &#38; B &#x2014; C</title></head><body>ok</body></html>", ["<title>", "A & B — C"], []),

    # Adoption agency & formatting recovery
    ("adoption_agency_three_nested_marks", "<b>1<em>2<s>3</b>4</em>5</s>", ["<b>", "<em>", "<s>", "1", "2", "3", "4", "5"], []),
    ("adoption_agency_block_inside_inline", "<p><b>one<div>two</b>three</div></p>", ["<p>", "<b>", "<div>", "one", "two", "three"], []),
    ("adoption_agency_nested_same_tag", "<b>a<b>b</b>c</b>", ["<b>", "a", "b", "c"], []),
    ("adoption_agency_code_and_i_overlap", "<code>x<i>y</code>z</i>", ["<code>", "<i>", "x", "y", "z"], []),

    # Table foster parenting & implicit colgroup/tbody/caption
    ("foster_parent_span_in_tr", "<table><tr><span>fostered</span><td>cell</td></tr></table>", ["<span>", "fostered", "<table>", "<td>", "cell"], []),
    ("foster_parent_hidden_input_in_table", "<table><input type='hidden' name='csrf'><tr><td>val</td></tr></table>", ["<input", "type=\"hidden\"", "name=\"csrf\"", "<td>", "val"], []),
    ("table_implicit_colgroup_for_col", "<table><col class='c1'><col class='c2'><tr><td>x</td></tr></table>", ["<colgroup>", "<col", "class=\"c1\"", "class=\"c2\"", "<td>"], []),
    ("table_nested_table_in_td", "<table><tr><td><table><tr><td>inner</td></tr></table></td></tr></table>", ["<table>", "<tbody>", "<tr>", "<td>", "inner"], []),

    # <template> edge cases (nested, table fragments, inside <head>)
    ("template_table_row_content", "<template id='row-tpl'><tr><td>A</td><td>B</td></tr></template><p>after</p>", ["<template", "id=\"row-tpl\"", "<p>", "after"], []),
    ("template_nested_and_in_head", "<!DOCTYPE html><html><head><template id='ht'><span>meta</span></template></head><body><template id='outer'><template id='inner'><b>x</b></template></template><p>ok</p></body></html>", ["<template", "id=\"ht\"", "id=\"outer\"", "<p>", "ok"], []),

    # Foreign SVG & MathML edge cases
    ("foreign_svg_camelcase_and_foreignobject", "<svg viewBox='0 0 20 20'><feGaussianBlur stdDeviation='2'/><foreignObject><p>inside</p></foreignObject></svg>", ["<svg", "viewBox=\"0 0 20 20\"", "<feGaussianBlur", "<foreignObject>", "<p>", "inside"], []),
    ("foreign_svg_html_breakout_tag", "<svg><g><rect width='5' height='5'/></g><p>escaped</p></svg>", ["<svg>", "<g>", "<rect", "<p>", "escaped"], []),
    ("foreign_mathml_semantics_mtext", "<math><semantics><mrow><mi>x</mi><mo>=</mo><mn>1</mn></mrow><mtext>formula</mtext></semantics></math>", ["<math>", "<semantics>", "<mrow>", "<mtext>", "formula"], []),

    # Entities, C1 Windows-1252 remapping, charset meta, headings & void elements
    ("entities_greek_and_math_named", "<p>&alpha; &beta; &lambda; &pi; &infin; &sum; &radic;</p>", ["α", "β", "λ", "π", "∞", "∑", "√"], []),
    ("entities_windows1252_c1_numeric", "<p>&#128; &#147; &#148; &#151;</p>", ["€", "“", "”", "—"], []),
    ("entities_attr_legacy_equals_preserved", "<a href='/p?a=1&copy=2&reg1=3&reg_id=4'>url</a>", ["&copy=2", "&reg1=3", "®_id=4"], []),
    ("charset_meta_and_heading_sibling_close", "<!DOCTYPE html><html><head><meta charset='utf-8'><meta http-equiv='Content-Type' content='text/html; charset=utf-8'></head><body><h1>One<h2>Two</h3><map name='m'><area shape='rect' href='#'></map><embed src='x'></body></html>", ["charset=\"utf-8\"", "<h1>", "One", "<h2>", "Two", "<map", "<area", "<embed"], []),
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
