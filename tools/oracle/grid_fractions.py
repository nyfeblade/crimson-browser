"""Compare flexible CSS grid tracks to a local headless Chromium, offline."""

import argparse
import itertools
import json
import subprocess
import tempfile
from pathlib import Path

from oracle import CLI, find_chromium


def cases(axis):
    size = 'width' if axis == 'columns' else 'height'
    for length, gap in itertools.product((160, 300, 480), (0, 8)):
        for tracks, first, second in [
            ('1fr 2fr', '', ''), ('1fr 2fr', 'min-size:180px', ''),
            ('1fr 2fr', 'size:175px;max-size:138px', ''),
            ('2fr 1fr', '', 'min-size:180px'),
            ('1fr 1fr', 'min-size:165px', 'min-size:150px'),
            ('1fr 1fr', 'min-size:143px;padding:8px;border:2px solid;margin:6px', ''),
            ('1fr 1fr', 'box-sizing:border-box;min-size:143px;padding:8px;border:2px solid;margin:6px', ''),
            ('minmax(180px,1fr) 2fr', '', ''), ('0.25fr 0.25fr', '', ''),
            ('minmax(90px,0.25fr) 0.5fr', '', ''), ('0fr 1fr', 'min-size:40px', ''),
            ('minmax(165px,1fr) minmax(90px,1fr) 1fr', '', ''),
            ('48px 1fr 2fr', '', 'min-size:121px'), ('auto 1fr 2fr', 'size:40px', 'min-size:119px'),
            ('25% 1fr 1fr', '', 'min-size:120px'), ('repeat(3,1fr)', 'min-size:153px', ''),
        ]:
            yield grid(axis, size, length, gap, tracks, first, second, '')
        for floor, style in itertools.product(
            ('1fr', 'minmax(auto,1fr)', 'minmax(0,1fr)', 'minmax(min-content,1fr)'),
            ('', 'min-size:0', 'min-size:112px', 'overflow:hidden', 'overflow:clip', 'overflow:auto')
        ):
            nested = f'<div style="{size}:186px"></div>'
            yield grid(axis, size, length, gap, floor + ' 2fr', style, '', nested)


def grid(axis, size, length, gap, tracks, first, second, nested):
    rule = f'display:grid;{size}:{length}px;gap:{gap}px;grid-template-{axis}:{tracks}'
    # Test templates contain either two or three tracks with no whitespace inside minmax().
    extra = '<div></div>' if len(tracks.split()) == 3 or tracks.startswith('repeat') else ''
    first = first.replace('size:', size + ':')
    second = second.replace('size:', size + ':')
    return (f'<main style="{rule}"><div style="{first}">'
            f'{nested}</div><div style="{second}"></div>{extra}</main>')


def reference(browser, folder, pages):
    # Read all reference rectangles in one process. Keep the probe out of the CLI input.
    probe = folder / 'probe.html'
    probe.write_text('<!doctype html><body style="margin:0">' + ''.join(pages) + """
<script>
document.body.textContent = JSON.stringify(Array.from(document.querySelectorAll('main'), grid => {
  const {x, y} = grid.getBoundingClientRect();
  return Array.from(grid.children, child => {
    const r = child.getBoundingClientRect();
    return [r.x - x, r.width, r.y - y, r.height];
  });
}));
</script>""", encoding='utf-8')
    dump = subprocess.check_output([browser, '--headless', '--disable-background-networking',
                                    f'--user-data-dir={folder / "profile"}', '--window-size=480,360',
                                    '--dump-dom', probe.as_uri()], text=True, timeout=30)
    return json.loads(dump.split('<body', 1)[1].split('>', 1)[1].split('</body>', 1)[0])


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
        for axis, pos, size, start in [('columns', 'x', 'w', 0), ('rows', 'y', 'h', 2)]:
            pages = list(cases(axis))
            expected = reference(browser, folder, pages)
            assert len(expected) == len(pages)
            for markup, rects in zip(pages, expected):
                html = '<!doctype html><body style="margin:0">' + markup
                page.write_text(html, encoding='utf-8')
                tree = subprocess.check_output([args.cli, 'layout', page, '480', '360'], timeout=10)
                box = json.loads(tree)['root']['children'][0]
                actual = [[b[pos] - box[pos], b[size]] for b in box['children']]
                wanted = [r[start:start+2] for r in rects]
                ok = len(actual) == len(wanted) and all(
                    abs(a - b) < 0.05 for u, v in zip(actual, wanted) for a, b in zip(u, v)
                )
                results.append(dict(axis=axis, html=html, actual=actual, expected=wanted, match=ok))
            print(axis, sum(r['match'] for r in results if r['axis'] == axis), '/', len(pages))
    if args.out:
        args.out.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    for result in results:
        if not result['match']:
            print('First difference', result)
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
