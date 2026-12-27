#!/usr/bin/env python3
"""
Crimson WPT & Visual Differential Conformance Runner.

Usage:
  python3 tools/conformance/run_wpt.py --self-check
  python3 tools/conformance/run_wpt.py [--chromium] [--tolerance 12] [--json-out out.json]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parents[2]
ORACLE = ROOT / "tools" / "oracle" / "oracle.py"
FIXTURES = ROOT / "tests" / "fixtures"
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


def run_layout(cli_path: Path, html: str, vp_w: int = 800, vp_h: int = 600) -> dict:
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as tf:
        tf.write(html)
        p = tf.name
    try:
        res = subprocess.run(
            [str(cli_path), "layout", p, str(vp_w), str(vp_h)],
            capture_output=True,
            text=True,
            timeout=5,
        )
        if res.returncode != 0:
            raise RuntimeError(f"crimson-cli layout failed (rc={res.returncode}): {res.stderr.strip()}")
        return json.loads(res.stdout)
    finally:
        try:
            os.unlink(p)
        except OSError:
            pass


def all_boxes(node: dict) -> list[dict]:
    out = [node]
    for ch in node.get("children", []):
        out.extend(all_boxes(ch))
    return out


def by_tag(tree: dict, tag: str) -> list[dict]:
    return [b for b in all_boxes(tree["root"]) if b.get("tag") == tag]


def approx(a: float, b: float, eps: float = 1.5) -> bool:
    return abs(a - b) <= eps


def page(body: str, css: str = "") -> str:
    return (
        "<!DOCTYPE html><html><head><style>"
        "html,body{margin:0;padding:0;}" + css +
        "</style></head><body>" + body + "</body></html>"
    )


def build_wpt_cases() -> list[tuple[str, str, int, int, Callable[[dict], tuple[bool, str]]]]:
    cases: list[tuple[str, str, int, int, Callable[[dict], tuple[bool, str]]]] = []

    def add(name: str, html: str, check: Callable[[dict], tuple[bool, str]], w: int = 800, h: int = 600) -> None:
        cases.append((name, html, w, h, check))

    # 1. Block stacking
    add(
        "block_vertical_stacking",
        page("<section style='width:200px;height:40px;'></section><article style='width:300px;height:60px;'></article>"),
        lambda t: (
            approx(by_tag(t, "section")[0]["y"], 0)
            and approx(by_tag(t, "article")[0]["y"], 40)
            and approx(by_tag(t, "article")[0]["w"], 300)
            and approx(by_tag(t, "article")[0]["h"], 60),
            f"sec={by_tag(t, 'section')[0]} art={by_tag(t, 'article')[0]}",
        ),
    )

    # 2. box-sizing: border-box vs content-box
    add(
        "box_sizing_border_vs_content",
        page(
            "<section style='box-sizing:content-box;width:100px;height:40px;padding:10px;border:5px solid #000;'></section>"
            "<article style='box-sizing:border-box;width:100px;height:40px;padding:10px;border:5px solid #000;'></article>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 130)
            and approx(by_tag(t, "section")[0]["h"], 70)
            and approx(by_tag(t, "article")[0]["w"], 100)
            and approx(by_tag(t, "article")[0]["h"], 40),
            f"cb={by_tag(t, 'section')[0]['w']}x{by_tag(t, 'section')[0]['h']} bb={by_tag(t, 'article')[0]['w']}x{by_tag(t, 'article')[0]['h']}",
        ),
    )

    # 3. margin: 0 auto horizontal centering
    add(
        "margin_auto_centering",
        page("<section style='width:200px;height:50px;margin:0 auto;'></section>"),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 300)
            and approx(by_tag(t, "section")[0]["w"], 200),
            f"x={by_tag(t, 'section')[0]['x']} w={by_tag(t, 'section')[0]['w']}",
        ),
    )

    # 4. Vertical margin collapsing (adjacent siblings)
    add(
        "vertical_margin_collapse",
        page(
            "<section style='height:30px;margin-bottom:25px;'></section>"
            "<article style='height:30px;margin-top:15px;'></article>"
        ),
        lambda t: (
            approx(by_tag(t, "article")[0]["y"], 55),
            f"article.y={by_tag(t, 'article')[0]['y']} (expected 55)",
        ),
    )

    # 5. display: none excluded & zero space
    add(
        "display_none_excluded",
        page(
            "<section style='height:30px;'></section>"
            "<aside style='display:none;height:100px;'></aside>"
            "<article style='height:30px;'></article>"
        ),
        lambda t: (
            len(by_tag(t, "aside")) == 0 and approx(by_tag(t, "article")[0]["y"], 30),
            f"asides={len(by_tag(t, 'aside'))} art.y={by_tag(t, 'article')[0]['y']}",
        ),
    )

    # 6. min-width / max-width clamping
    add(
        "min_max_width_clamp",
        page(
            "<section style='width:50px;min-width:120px;height:20px;'></section>"
            "<article style='width:500px;max-width:240px;height:20px;'></article>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 120)
            and approx(by_tag(t, "article")[0]["w"], 240),
            f"sec.w={by_tag(t, 'section')[0]['w']} art.w={by_tag(t, 'article')[0]['w']}",
        ),
    )

    # 7. Flexbox row
    add(
        "flex_row_horizontal",
        page(
            "<div style='display:flex;width:400px;'>"
            "<section style='width:100px;height:40px;'></section>"
            "<article style='width:120px;height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 0)
            and approx(by_tag(t, "article")[0]["x"], 100)
            and approx(by_tag(t, "section")[0]["y"], by_tag(t, "article")[0]["y"]),
            f"sec.x={by_tag(t, 'section')[0]['x']} art.x={by_tag(t, 'article')[0]['x']}",
        ),
    )

    # 8. Flexbox column
    add(
        "flex_column_vertical",
        page(
            "<div style='display:flex;flex-direction:column;width:300px;'>"
            "<section style='height:45px;'></section>"
            "<article style='height:55px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["y"], 0)
            and approx(by_tag(t, "article")[0]["y"], 45)
            and approx(by_tag(t, "section")[0]["x"], by_tag(t, "article")[0]["x"]),
            f"sec.y={by_tag(t, 'section')[0]['y']} art.y={by_tag(t, 'article')[0]['y']}",
        ),
    )

    # 9. Flexbox flex-grow ratios (1 : 3)
    add(
        "flex_grow_proportional",
        page(
            "<div style='display:flex;width:400px;'>"
            "<section style='flex-grow:1;height:40px;'></section>"
            "<article style='flex-grow:3;height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 100)
            and approx(by_tag(t, "article")[0]["w"], 300)
            and approx(by_tag(t, "article")[0]["x"], 100),
            f"w1={by_tag(t, 'section')[0]['w']} w2={by_tag(t, 'article')[0]['w']}",
        ),
    )

    # 10. Flexbox flex-shrink
    add(
        "flex_shrink_overflow",
        page(
            "<div style='display:flex;width:300px;'>"
            "<section style='width:200px;flex-shrink:1;height:40px;'></section>"
            "<article style='width:200px;flex-shrink:1;height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 150)
            and approx(by_tag(t, "article")[0]["w"], 150),
            f"w1={by_tag(t, 'section')[0]['w']} w2={by_tag(t, 'article')[0]['w']}",
        ),
    )

    # 11. Flexbox flex-wrap
    add(
        "flex_wrap_multiline",
        page(
            "<div style='display:flex;flex-wrap:wrap;width:250px;'>"
            "<section style='width:150px;height:40px;'></section>"
            "<article style='width:150px;height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["y"], 0)
            and approx(by_tag(t, "article")[0]["y"], 40)
            and approx(by_tag(t, "article")[0]["x"], 0),
            f"sec={by_tag(t, 'section')[0]} art={by_tag(t, 'article')[0]}",
        ),
    )

    # 12. Flexbox justify-content: space-between
    add(
        "flex_justify_space_between",
        page(
            "<div style='display:flex;justify-content:space-between;width:500px;'>"
            "<section style='width:100px;height:30px;'></section>"
            "<article style='width:100px;height:30px;'></article>"
            "<aside style='width:100px;height:30px;'></aside>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 0)
            and approx(by_tag(t, "article")[0]["x"], 200)
            and approx(by_tag(t, "aside")[0]["x"], 400),
            f"xs={[by_tag(t, tag)[0]['x'] for tag in ('section', 'article', 'aside')]}",
        ),
    )

    # 13. Flexbox justify-content: center & align-items: center
    add(
        "flex_justify_and_align_center",
        page(
            "<div style='display:flex;justify-content:center;align-items:center;width:400px;'>"
            "<aside style='width:100px;height:120px;'></aside>"
            "<section style='width:100px;height:40px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "aside")[0]["x"], 100)
            and approx(by_tag(t, "section")[0]["x"], 200)
            and approx(by_tag(t, "section")[0]["y"], 40),
            f"aside=({by_tag(t, 'aside')[0]['x']},{by_tag(t, 'aside')[0]['y']}) sec=({by_tag(t, 'section')[0]['x']},{by_tag(t, 'section')[0]['y']})",
        ),
    )

    # 14. Flexbox gap
    add(
        "flex_gap_spacing",
        page(
            "<div style='display:flex;gap:20px;width:400px;'>"
            "<section style='width:80px;height:30px;'></section>"
            "<article style='width:80px;height:30px;'></article>"
            "<aside style='width:80px;height:30px;'></aside>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 0)
            and approx(by_tag(t, "article")[0]["x"], 100)
            and approx(by_tag(t, "aside")[0]["x"], 200),
            f"xs={[by_tag(t, tag)[0]['x'] for tag in ('section', 'article', 'aside')]}",
        ),
    )

    # 15. Flexbox order
    add(
        "flex_order_reordering",
        page(
            "<div style='display:flex;width:300px;'>"
            "<section style='order:2;width:100px;height:30px;'></section>"
            "<article style='order:1;width:100px;height:30px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "article")[0]["x"], 0)
            and approx(by_tag(t, "section")[0]["x"], 100),
            f"art.x={by_tag(t, 'article')[0]['x']} sec.x={by_tag(t, 'section')[0]['x']}",
        ),
    )

    # 16. CSS Grid px + fr columns
    add(
        "grid_px_and_fr_tracks",
        page(
            "<div style='display:grid;grid-template-columns:100px 1fr 2fr;width:400px;'>"
            "<section style='height:40px;'></section>"
            "<article style='height:40px;'></article>"
            "<aside style='height:40px;'></aside>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 100)
            and approx(by_tag(t, "article")[0]["w"], 100)
            and approx(by_tag(t, "aside")[0]["w"], 200)
            and approx(by_tag(t, "aside")[0]["x"], 200),
            f"ws={[by_tag(t, tag)[0]['w'] for tag in ('section', 'article', 'aside')]}",
        ),
    )

    # 17. CSS Grid repeat() + gap
    add(
        "grid_repeat_and_gap",
        page(
            "<div style='display:grid;grid-template-columns:repeat(3, 1fr);gap:20px;width:340px;'>"
            "<section style='height:30px;'></section>"
            "<article style='height:30px;'></article>"
            "<aside style='height:30px;'></aside>"
            "<nav style='height:30px;'></nav>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 100)
            and approx(by_tag(t, "article")[0]["x"], 120)
            and approx(by_tag(t, "aside")[0]["x"], 240)
            and approx(by_tag(t, "nav")[0]["y"], 50),
            f"sec.w={by_tag(t, 'section')[0]['w']} art.x={by_tag(t, 'article')[0]['x']} nav.y={by_tag(t, 'nav')[0]['y']}",
        ),
    )

    # 18. CSS Grid minmax()
    add(
        "grid_minmax_tracks",
        page(
            "<div style='display:grid;grid-template-columns:minmax(150px, 1fr) 1fr;width:400px;'>"
            "<section style='height:40px;'></section>"
            "<article style='height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            by_tag(t, "section")[0]["w"] >= 149.0
            and approx(by_tag(t, "section")[0]["w"] + by_tag(t, "article")[0]["w"], 400),
            f"w1={by_tag(t, 'section')[0]['w']} w2={by_tag(t, 'article')[0]['w']}",
        ),
    )

    # 19. CSS Grid grid-template-areas
    add(
        "grid_template_areas",
        page(
            "<div class='g'>"
            "<header style='grid-area:hd;height:40px;'></header>"
            "<aside style='grid-area:sb;height:80px;'></aside>"
            "<main style='grid-area:mn;height:80px;'></main>"
            "</div>",
            css=".g{display:grid;width:400px;grid-template-columns:100px 1fr;grid-template-areas:'hd hd' 'sb mn';}",
        ),
        lambda t: (
            approx(by_tag(t, "header")[0]["w"], 400)
            and approx(by_tag(t, "aside")[0]["x"], 0)
            and approx(by_tag(t, "aside")[0]["w"], 100)
            and approx(by_tag(t, "main")[0]["x"], 100)
            and approx(by_tag(t, "main")[0]["w"], 300)
            and approx(by_tag(t, "main")[0]["y"], 40),
            f"hd={by_tag(t, 'header')[0]} sb={by_tag(t, 'aside')[0]} mn={by_tag(t, 'main')[0]}",
        ),
    )

    # 20. CSS Grid grid-column: span 2
    add(
        "grid_column_span",
        page(
            "<div style='display:grid;grid-template-columns:repeat(3, 100px);width:300px;'>"
            "<section style='grid-column:span 2;height:40px;'></section>"
            "<article style='height:40px;'></article>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 200)
            and approx(by_tag(t, "article")[0]["x"], 200)
            and approx(by_tag(t, "article")[0]["w"], 100),
            f"sec.w={by_tag(t, 'section')[0]['w']} art.x={by_tag(t, 'article')[0]['x']}",
        ),
    )

    # 21. position: relative offset preserves sibling flow
    add(
        "position_relative_offset",
        page(
            "<section style='position:relative;top:15px;left:25px;width:100px;height:40px;'></section>"
            "<article style='width:100px;height:40px;'></article>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 25)
            and approx(by_tag(t, "section")[0]["y"], 15)
            and approx(by_tag(t, "article")[0]["y"], 40),
            f"sec=({by_tag(t, 'section')[0]['x']},{by_tag(t, 'section')[0]['y']}) art.y={by_tag(t, 'article')[0]['y']}",
        ),
    )

    # 22. position: absolute inside positioned containing block (top/left)
    add(
        "position_absolute_top_left",
        page(
            "<div style='position:relative;margin-top:50px;margin-left:40px;width:300px;height:200px;'>"
            "<section style='position:absolute;top:12px;left:18px;width:60px;height:30px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 58)
            and approx(by_tag(t, "section")[0]["y"], 62),
            f"sec=({by_tag(t, 'section')[0]['x']},{by_tag(t, 'section')[0]['y']})",
        ),
    )

    # 23. position: absolute right/bottom anchoring
    add(
        "position_absolute_right_bottom",
        page(
            "<div style='position:relative;width:300px;height:200px;'>"
            "<section style='position:absolute;right:10px;bottom:20px;width:50px;height:40px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 240)
            and approx(by_tag(t, "section")[0]["y"], 140),
            f"sec=({by_tag(t, 'section')[0]['x']},{by_tag(t, 'section')[0]['y']})",
        ),
    )

    # 24. Floats left/right + clear: both
    add(
        "floats_and_clear_both",
        page(
            "<div style='width:400px;'>"
            "<section style='float:left;width:120px;height:60px;'></section>"
            "<aside style='float:right;width:100px;height:80px;'></aside>"
            "<footer style='clear:both;height:30px;'></footer>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 0)
            and approx(by_tag(t, "aside")[0]["x"], 300)
            and by_tag(t, "footer")[0]["y"] >= 79.0,
            f"sec.x={by_tag(t, 'section')[0]['x']} aside.x={by_tag(t, 'aside')[0]['x']} footer.y={by_tag(t, 'footer')[0]['y']}",
        ),
    )

    # 25. HTML Table basic columns & rows
    add(
        "table_basic_grid",
        page(
            "<table style='width:300px;border-collapse:collapse;'>"
            "<tr><td style='width:100px;height:30px;'>A</td><td style='width:200px;height:30px;'>B</td></tr>"
            "<tr><td style='height:40px;'>C</td><td style='height:40px;'>D</td></tr>"
            "</table>"
        ),
        lambda t: (
            len(by_tag(t, "td")) == 4
            and by_tag(t, "td")[1]["x"] > by_tag(t, "td")[0]["x"]
            and by_tag(t, "td")[2]["y"] > by_tag(t, "td")[0]["y"]
            and approx(by_tag(t, "td")[0]["x"], by_tag(t, "td")[2]["x"]),
            f"tds={[(c['x'], c['y'], c['w'], c['h']) for c in by_tag(t, 'td')]}",
        ),
    )

    # 26. HTML Table colspan
    add(
        "table_colspan",
        page(
            "<table style='width:300px;border-collapse:collapse;'>"
            "<tr><td colspan='2' style='height:30px;'>Span</td></tr>"
            "<tr><td style='width:150px;height:30px;'>L</td><td style='width:150px;height:30px;'>R</td></tr>"
            "</table>"
        ),
        lambda t: (
            len(by_tag(t, "td")) == 3
            and by_tag(t, "td")[0]["w"] >= by_tag(t, "td")[1]["w"] + by_tag(t, "td")[2]["w"] - 2.0,
            f"tds={[c['w'] for c in by_tag(t, 'td')]}",
        ),
    )

    # 27. HTML Table rowspan
    add(
        "table_rowspan",
        page(
            "<table style='width:200px;border-collapse:collapse;'>"
            "<tr><td rowspan='2' style='width:100px;'>Tall</td><td style='width:100px;height:30px;'>R1</td></tr>"
            "<tr><td style='width:100px;height:30px;'>R2</td></tr>"
            "</table>"
        ),
        lambda t: (
            len(by_tag(t, "td")) == 3
            and by_tag(t, "td")[0]["h"] >= by_tag(t, "td")[1]["h"] + by_tag(t, "td")[2]["h"] - 2.0
            and by_tag(t, "td")[2]["x"] > by_tag(t, "td")[0]["x"],
            f"tds={[(c['x'], c['y'], c['h']) for c in by_tag(t, 'td')]}",
        ),
    )

    # 28. calc() width expression
    add(
        "css_calc_width",
        page("<section style='width:calc(50% - 40px);height:30px;'></section>"),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 360),
            f"w={by_tag(t, 'section')[0]['w']} (expected 360)",
        ),
    )

    # 29. clamp() width expression
    add(
        "css_clamp_width",
        page(
            "<section style='width:clamp(120px, 50%, 250px);height:30px;'></section>"
            "<article style='width:clamp(120px, 5%, 250px);height:30px;'></article>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 250)
            and approx(by_tag(t, "article")[0]["w"], 120),
            f"sec.w={by_tag(t, 'section')[0]['w']} art.w={by_tag(t, 'article')[0]['w']}",
        ),
    )

    # 30. aspect-ratio width -> auto height
    add(
        "css_aspect_ratio",
        page("<section style='width:200px;aspect-ratio:2/1;'></section>"),
        lambda t: (
            approx(by_tag(t, "section")[0]["w"], 200)
            and approx(by_tag(t, "section")[0]["h"], 100),
            f"size={by_tag(t, 'section')[0]['w']}x{by_tag(t, 'section')[0]['h']}",
        ),
    )

    # 31. @media viewport breakpoint (narrow viewport)
    media_html = page(
        "<section style='height:30px;'></section>",
        css="section{width:150px;} @media (min-width: 600px){section{width:500px;}}",
    )
    add(
        "media_query_narrow_viewport",
        media_html,
        lambda t: (approx(by_tag(t, "section")[0]["w"], 150), f"w={by_tag(t, 'section')[0]['w']}"),
        w=400,
        h=600,
    )

    # 32. @media viewport breakpoint (wide viewport)
    add(
        "media_query_wide_viewport",
        media_html,
        lambda t: (approx(by_tag(t, "section")[0]["w"], 500), f"w={by_tag(t, 'section')[0]['w']}"),
        w=900,
        h=600,
    )

    # 33. Flexbox align-items: flex-end
    add(
        "flex_align_items_end",
        page(
            "<div style='display:flex;align-items:flex-end;width:300px;'>"
            "<aside style='width:100px;height:120px;'></aside>"
            "<section style='width:80px;height:40px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["y"], 80),
            f"sec.y={by_tag(t, 'section')[0]['y']} (expected 80)",
        ),
    )

    # 34. Flexbox justify-content: flex-end
    add(
        "flex_justify_content_end",
        page(
            "<div style='display:flex;justify-content:flex-end;width:400px;'>"
            "<section style='width:120px;height:30px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 280),
            f"sec.x={by_tag(t, 'section')[0]['x']} (expected 280)",
        ),
    )

    # 35. Nested padding + percentage child width
    add(
        "nested_padding_percent_width",
        page(
            "<div style='width:400px;padding:20px;box-sizing:border-box;'>"
            "<section style='width:50%;height:30px;'></section>"
            "</div>"
        ),
        lambda t: (
            approx(by_tag(t, "section")[0]["x"], 20)
            and approx(by_tag(t, "section")[0]["y"], 20)
            and approx(by_tag(t, "section")[0]["w"], 180),
            f"sec={by_tag(t, 'section')[0]}",
        ),
    )

    return cases


def main() -> int:
    ap = argparse.ArgumentParser(description="Crimson WPT/visual fixture runner")
    ap.add_argument("--cli", default="", help="Path to crimson-cli binary")
    ap.add_argument("--self-check", action="store_true", help="Run built-in CSS/Layout WPT geometry checks")
    ap.add_argument("--chromium", action="store_true", help="Also diff each fixture against real headless Chrome")
    ap.add_argument("--tolerance", type=int, default=12)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    if args.self_check:
        cli_path = resolve_cli(args.cli)
        if not cli_path.exists():
            print(f"Missing {cli_path}", file=sys.stderr)
            return 2
        cases = build_wpt_cases()
        passed = 0
        failures = []
        for name, html, vp_w, vp_h, check in cases:
            try:
                tree = run_layout(cli_path, html, vp_w, vp_h)
                ok, detail = check(tree)
            except Exception as exc:  # noqa: BLE001
                ok, detail = False, str(exc)
            print(f"[{'PASS' if ok else 'FAIL'}] {name:32s}" + ("" if ok else f" -> {detail}"))
            if ok:
                passed += 1
            else:
                failures.append({"name": name, "detail": detail})
        print(f"\nWPT layout self-check: {passed}/{len(cases)} passed")
        if args.json_out:
            out_p = Path(args.json_out)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps({
                "suite": "wpt-layout-self-check",
                "passed": passed,
                "total": len(cases),
                "failures": failures,
            }, indent=2))
        return 0 if passed == len(cases) else 1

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
