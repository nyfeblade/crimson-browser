"""Check both grid axes offline with one fixed-size item per track and no overflow."""

import argparse
import itertools
import json
import subprocess
import tempfile
from pathlib import Path


def cases(axis):
    fraction = {'start': 0, 'center': 0.5, 'end': 1}
    for count, size, gap, sizing, content, align in itertools.product(
        (1, 2, 3), (96, 157, 278), (0, 7), ('auto', 'fixed', 'mixed'),
        ('default', 'normal', 'stretch', *fraction), fraction
    ):
        if count == 1 and sizing == 'mixed':
            continue
        items = [18 + 6 * i for i in range(count)]
        fixed = count if sizing == 'fixed' else int(sizing == 'mixed')
        tracks = ['44px'] * fixed + ['auto'] * (count - fixed)
        bases = [44] * fixed + items[fixed:]
        spare = size - sum(bases) - (count - 1) * gap
        if spare < 0:
            continue
        extra = spare / (count - fixed) if content not in fraction and fixed < count else 0
        cursor = spare * fraction.get(content, 0)
        expected = []
        for i, (item, base) in enumerate(zip(items, bases)):
            track = base + (extra if i >= fixed else 0)
            expected.append(cursor + (track - item) * fraction[align])
            cursor += track + gap

        template = ' '.join(tracks)
        if axis == 'rows':
            style = f'grid-template-columns:120px;height:{size}px;gap:{gap}px;'
            if fixed:
                style += f'grid-template-rows:{template};'
            prop = 'align'
            children = ''.join(f'<div style="height:{n}px"></div>' for n in items)
        else:
            style = f'grid-template-rows:50px;width:{size}px;gap:{gap}px;grid-template-columns:{template};'
            prop = 'justify'
            children = ''.join(f'<div style="width:{n}px;height:10px"></div>' for n in items)
        if content != 'default':
            style += f'{prop}-content:{content};'
        style += f'{prop}-items:{align}'
        html = f'<!doctype html><body style="margin:0"><main style="display:grid;{style}">{children}</main>'
        yield dict(axis=axis, html=html, expected=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cli', default='bin/crimson-cli')
    parser.add_argument('--out', type=Path, help='Optional JSON including standalone inputs and measurements')
    args = parser.parse_args()
    results = []
    with tempfile.TemporaryDirectory() as tmp:
        page = Path(tmp) / 'grid.html'
        for axis, coord in [('rows', 'y'), ('columns', 'x')]:
            group = list(cases(axis))
            for r in group:
                page.write_text(r['html'], encoding='utf-8')
                tree = subprocess.check_output([args.cli, 'layout', page, '480', '360'], timeout=10)
                grid = json.loads(tree)['root']['children'][0]
                actual = [box[coord] - grid[coord] for box in grid['children']]
                expected = r['expected']
                r['actual'] = actual
                r['pass'] = len(actual) == len(expected) and all(abs(a - b) < 0.05 for a, b in zip(actual, expected))
            print(axis, sum(r['pass'] for r in group), '/', len(group), flush=True)
            results.extend(group)
    if args.out:
        args.out.write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    for result in results:
        if not result['pass']:
            print('First difference', result)
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
