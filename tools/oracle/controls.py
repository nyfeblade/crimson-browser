"""Compare control and containing flex item geometry to a local Chromium."""

import argparse
import itertools
import json
import subprocess
import tempfile
from pathlib import Path

from grid_fractions import reference
from oracle import CLI, find_chromium


def cases():
    # Standalone controls. Use an unrelated inherited font to expose UA defaults.
    controls = [
        '<input>', '<input size="1">', '<input size="10">', '<input type="checkbox">',
        '<input type="radio">', '<input type="submit">', '<textarea></textarea>',
        '<textarea rows="4" cols="10">one\ntwo</textarea>', '<button></button>',
        '<button>New file</button>', '<select><option>OK</option><option>Launch</option></select>',
    ]
    for tag, css in itertools.product(controls, ('', 'font:16px Arial', 'font:inherit')):
        element = tag.replace('>', f' style="display:block;{css}">', 1)
        yield 'control', f'<main style="padding:2px;font:14px Arial">{element}</main>'

    # The percentage depends on the size of the flex item it contributes to.
    for width, control, sizing, constraint in itertools.product(
        (80, 128, 240, 400), ('<input>', '<textarea></textarea>', '<select><option>More</option></select>'),
        ('border-box', 'content-box'), ('width:100%', 'width:calc(50% + 32px)', 'max-width:100%', 'width:100%;min-width:54px')
    ):
        style = f'display:block;box-sizing:{sizing};border:1px solid;padding:3px 5px;{constraint}'
        inner = control.replace('>', f' style="{style}">', 1)
        yield 'percentage', (f'<main style="display:flex;width:{width}px;gap:8px"><div style="flex-grow:1">'
                             f'{inner}</div><div style="width:48px;flex:none"></div></main>')

    # Formatting whitespace must leave the gap count and wrap opportunities unchanged.
    for width, space, nowrap, gap in itertools.product((100, 144, 240), ('', '\n  '), ('normal', 'nowrap'), (0, 8)):
        style = f'font:14px Arial;white-space:{nowrap};padding:6px 10px;border:1px solid'
        buttons = [f'<button style="{style}">{label}</button>' for label in ('Go', 'Open file')]
        row = space + space.join(buttons) + space
        yield 'buttons', (f'<main style="display:flex;width:{width}px"><div style="display:flex;gap:{gap}px">'
                         f'{row}</div><div style="width:40px;flex:none"></div></main>')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', default=CLI)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    browser = find_chromium()
    if not browser:
        parser.error('Set CHROME to a local Chromium executable')
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        page = folder / 'case.html'
        samples = list(cases())
        expected = reference(browser, folder, [html for _, html in samples])
        if len(expected) != len(samples):
            raise RuntimeError('Missing Chromium results')
        for (group, markup), rects in zip(samples, expected):
            html = '<!doctype html><body style="margin:0">' + markup
            page.write_text(html, encoding='utf-8')
            tree = subprocess.check_output([args.cli, 'layout', page, '480', '360'], timeout=10)
            box = json.loads(tree)['root']['children'][0]
            actual = [[c['x'] - box['x'], c['w'], c['y'] - box['y'], c['h']] for c in box['children']]
            ok = len(actual) == len(rects) and all(
                abs(a - b) < 0.05 for u, v in zip(actual, rects) for a, b in zip(u, v)
            )
            results.append(dict(group=group, html=html, actual=actual, expected=rects, match=ok))
    for group, rows in itertools.groupby(results, key=lambda r: r['group']):
        group_rows = list(rows)
        print(group, sum(r['match'] for r in group_rows), '/', len(group_rows))
    if args.out:
        args.out.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    return int(any(not r['match'] for r in results))


if __name__ == '__main__':
    raise SystemExit(main())
