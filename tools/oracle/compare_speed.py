"""Compare two local release CLIs with paired, alternating warm rendering runs."""

import argparse
import hashlib
import json
import re
import statistics
import subprocess
import tempfile
from pathlib import Path


def bench(binary, page, iterations):
    report = subprocess.check_output([binary, 'bench', page, str(iterations)], text=True, timeout=60)
    target = next(line for line in report.splitlines() if line.startswith('Target '))
    if isinstance(page, Path):
        if str(page) not in target or f'({page.stat().st_size} bytes)' not in target:
            raise ValueError(f'Expected local file {page}, got {target}')
    elif page not in target:
        raise ValueError(f'Expected {page}, got {target}')
    return [int(re.search(label + r'.*? (\d+) us/op', report)[1])
            for label in ('Parse[+]JS[+]CSS[+]Layout', 'Total End-to-End 1x')]


def measure(binaries, page, iterations, count):
    for binary in binaries:
        bench(binary, page, 3)
    pairs = []
    for i in range(count):
        pair = [None, None]
        for slot in (i % 2, 1 - i % 2):
            pair[slot] = bench(binaries[slot], page, iterations)
        pairs.append(pair)
    result = dict(iterations=iterations, pairs=pairs)
    for k, key in enumerate(('pipelineUs', 'total1xUs')):
        before, after = zip(*[(old[k], new[k]) for old, new in pairs])
        changes = [100 * (new / old - 1) for old, new in zip(before, after)]
        quartiles = statistics.quantiles(changes, n=4, method='inclusive')
        result[key] = dict(beforeMedian=statistics.median(before), afterMedian=statistics.median(after),
                           pairedMedianPercent=round(statistics.median(changes), 2),
                           pairedQuartiles=[round(q, 2) for q in quartiles], fasterPairs=sum(c < 0 for c in changes))
    return result


def standard_cases(root, fixtures):
    grid = root / 'many-grids.html'
    grid.write_text('<!doctype html><style>body{margin:0}main{display:grid;width:780px;height:125px;'
                    'grid-template-columns:48px auto auto auto;grid-template-rows:32px auto auto;gap:3px;'
                    'align-items:end;justify-items:end}div{width:24px;height:18px;background:#dc1f3a}</style>'
                    + ('<main>' + '<div></div>' * 12 + '</main>') * 32, encoding='utf-8')
    return [('32 grids, 384 items', grid, 16), ('about:crimson', 'about:crimson', 24),
            ('Typography article', fixtures / 'typography_article.html', 24),
            ('Financial table', fixtures / 'tables_finance.html', 24)]


def dense_grids(root):
    for name, cell, columns in [
        ('384 fixed items', '<div style="width:140px;height:26px"></div>', '1fr 2fr 2fr 1fr'),
        ('384 text cards', '<div><aside>Card heading</aside>One two three.</div>', 'repeat(4,1fr)'),
    ]:
        page = root / (name.replace(' ', '-') + '.html')
        page.write_text('<!doctype html><style>body{margin:0}main{display:grid;width:780px;'
                        'grid-template-columns:' + columns + ';gap:3px}main>div{padding:2px;background:#ddd}'
                        'aside{min-width:98px}</style>' + ('<main>' + cell * 12 + '</main>') * 32,
                        encoding='utf-8')
        yield name, page, 60


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--pairs', type=int, default=40)
    parser.add_argument('--dense', action='store_true', help='run just the two dense fractional grid workloads')
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    if args.pairs < 2 or args.pairs % 2:
        parser.error('Use a positive even pair count for balanced run order.')
    bins = [args.before.resolve(), args.after.resolve()]
    fixtures = Path(__file__).resolve().parents[2] / 'tests' / 'fixtures'
    data = dict(sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in bins], runs={})
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        cases = dense_grids(root) if args.dense else standard_cases(root, fixtures)
        for name, page, iterations in cases:
            result = measure(bins, page, iterations, args.pairs)
            print(name, result['total1xUs'], flush=True)
            data['runs'][name] = result
    args.out.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
