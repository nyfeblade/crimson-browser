#!/usr/bin/env python3
"""Offline, deterministic HTML × CSS × JS × viewport differential tests.

Use a fresh output directory. Each case is standalone and contains no remote URLs.
Run with CHROME=/path/to/chromium python3 tools/oracle/combinations.py --out /tmp/run1
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import itertools
import json
from pathlib import Path
import subprocess
import tempfile

from oracle import CLI, find_chromium

ITEMS = '<div class="tile" id="a"></div><div class="tile" id="b"></div>'
MARKUP = {
    "plain": ITEMS,
    "contents": '<section style="display:contents">' + ITEMS + '</section>',
    "text": '<a id="a" class="tile label">Go</a> <span id="b" class="tile label">More</span>',
    "svg": '<svg height="20" viewBox="0 0 120 40"><rect width="120" height="40" fill="#1764cd"/></svg>' + ITEMS,
    "repair": '<p><b><i></b></i>' + ITEMS + '</p>',
}
STYLES = {
    "block": '',
    "flex": '#stage{display:flex;gap:7px;align-items:center;justify-content:space-between}',
    "grid": '#stage{display:grid;grid-template-columns:minmax(0,1fr) 72px;gap:3px;align-items:end}',
    "overlay": '#stage{background:#171820}#b{opacity:.6;mix-blend-mode:overlay;position:absolute;inset:9px auto auto 25px}',
    "responsive": '#stage{--size:calc(var(--gap) * 3);--gap:19px}#a{width:var(--size)}@media(max-width:400px){#stage{--gap:9px}}',
    "clip": '#stage{overflow:hidden;border-radius:14px;clip-path:inset(4px 8px)}#b{transform:translate(14px,-11px)}',
}
SCRIPTS = {
    "static": '',
    "class": "document.getElementById('stage').classList.add('flip')",
    "sequence": "const a=document.getElementById('a');(function(){a.style.width='76px'})(),(function(){a.style.backgroundColor='#5f29af'})()",
    "insert": "const n=document.createElement('div');n.className='tile';n.setAttribute('style','width:42px;background:#008456');document.getElementById('stage').appendChild(n)",
}
VIEWS = {"narrow": (320, 240), "wide": (960, 480)}
AXES = (MARKUP, STYLES, SCRIPTS, VIEWS)
BASE = tuple(next(iter(axis)) for axis in AXES)
COMMON = """
*{box-sizing:border-box}body{margin:0;background:white}
#stage{position:relative;margin:12px;padding:9px;width:calc(100% - 24px);height:132px;background:#e2e9f0}
.tile{width:68px;height:36px;background:#dc1f3a}
#b{background:#116bad}
.label{display:inline-flex;align-items:center;justify-content:center;font:16px Arial;letter-spacing:-1px;color:white}
#stage.flip #b{height:61px;background:#097667}
"""


def pairwise():
    # One row per markup/style pair is the lower bound. Rotate the other
    # factors and check coverage so a future axis change cannot omit pairs.
    scripts, views = list(SCRIPTS), list(VIEWS)
    rows = [(m, s, scripts[(i+j) % len(scripts)], views[(i+j//2) % len(views)])
            for i, m in enumerate(MARKUP) for j, s in enumerate(STYLES)]
    for a, b in itertools.combinations(range(len(AXES)), 2):
        if len({(r[a], r[b]) for r in rows}) != len(AXES[a]) * len(AXES[b]):
            raise ValueError('Incomplete pairwise coverage. Run the full suite.')
    return rows


def document(key):
    markup, style, script, _ = key
    return ('<!doctype html><meta charset="utf-8"><style>' + COMMON + STYLES[style]
            + '</style><main id="stage">' + MARKUP[markup] + '</main><script>'
            + SCRIPTS[script] + '</script>')


def background_cases():
    """Isolate the canvas painting area from the positioning area and color interpolation."""
    cases = {}
    rgb = '#dc1f3a,#164373'
    lab = 'oklch(0.55 0.22 25),oklch(0.52 0.21 290)'

    def add(name, css, body='<div></div>'):
        cases[('bg-' + name,)] = ('<!doctype html><style>body{margin:0}div{height:96px}' + css
                                  + '</style><body>' + body + '</body>')

    for name, bg in [('hex', 'linear-gradient(90deg,#d30925,#6e43d4)'),
                     ('oklch', f'linear-gradient(90deg,{lab})'), ('flat', '#1e1b4b'),
                     ('angled', 'linear-gradient(135deg,#0f172a,#1e1b4b,#4c0519)')]:
        for height in (96, 180):
            add(name + str(height), f'body{{background:{bg}}}div{{height:{height}px}}')
    for tag, repeat, (space, stops) in itertools.product(
            ['body', 'html', 'div'], ['repeat', 'no-repeat', 'repeat-x', 'repeat-y'],
            [('hex', rgb), ('modern', lab)]):
        add(f'{tag}-{repeat}-{space}', tag + '{background-image:linear-gradient(135deg,' + stops
            + ');background-size:80px 48px;background-repeat:' + repeat + ';background-position:50% 50%;}')
    for name, stops in [('mixed', '#e00000,oklch(.70 .15 180)'), ('alpha', 'red,transparent'),
                        ('alpha-modern', 'oklch(.72 .15 110 / .8),oklch(.6 .1 270 / .2)'),
                        ('three', 'red 10%,oklab(.6 -.08 .05) 50%,#e35 90%'),
                        ('explicit', 'in oklab,red,blue'), ('srgb', 'in srgb,' + lab), ('legacy', 'red,blue')]:
        for angle in ['90deg', '180deg', '135deg']:
            sep = ' ' if stops.startswith('in ') else ','
            add(name + angle, 'html{background-color:#123}div{background-image:linear-gradient('
                + angle + sep + stops + ');height:180px}')
    add('empty', 'body{background:linear-gradient(red,blue)}', '')
    add('explicit-height', 'html{height:100%}body{background:linear-gradient(red,blue)}')
    add('body-margin', 'body{margin:8px;background:linear-gradient(red,blue)}')
    add('root-first', 'html{background:#123}body{margin:10px;background:#ff9500}')
    add('root-gradient', 'html{background:linear-gradient(90deg,red,blue)}body{margin:10px;background:#ff9500}')
    add('both', 'html{background:linear-gradient(90deg,' + rgb + ')}body{margin:10px;background:linear-gradient(' + lab + ')}')
    add('alpha-root', 'body{background-color:rgba(0,0,255,.5)}')
    add('repeat-small', 'body{background:linear-gradient(90deg,red,blue) 0 0 / 8px 4px repeat}')
    add('fixed-height', 'body{height:160px;background:linear-gradient(90deg,red,blue)}')
    add('html-image', 'html{background-image:url("data:image/svg+xml,%3Csvg%20xmlns=%22http://www.w3.org/2000/svg%22'
        '%20width=%2216%22%20height=%2216%22%3E%3Crect%20width=%2216%22%20height=%2216%22%20fill=%22red%22/%3E%3C/svg%3E") }')
    return cases


def command(args, allowed=(0,)):
    run = subprocess.run(args, capture_output=True, text=True, timeout=25)
    if run.returncode not in allowed:
        raise RuntimeError(f"{Path(args[0]).name} exited {run.returncode} {run.stderr[-180:]}")
    return run.stdout


def measure(key, out, browser, tolerance, backgrounds):
    width, height = (320, 180) if backgrounds else VIEWS[key[-1]]
    label = '-'.join(key)
    folder = out / label
    folder.mkdir()
    source = folder / 'case.html'
    source.write_text(backgrounds[key] if backgrounds else document(key), encoding='utf-8')
    row = dict(id=label, dimensions=[width, height], htmlBytes=source.stat().st_size)
    try:
        expected, actual = folder / 'chromium.png', folder / 'crimson.png'
        with tempfile.TemporaryDirectory(prefix='crimson-oracle-') as profile:
            command([browser, '--headless', '--disable-gpu', '--no-first-run', '--disable-extensions',
                     '--disable-background-networking', '--host-resolver-rules=MAP * ~NOTFOUND',
                     '--hide-scrollbars', '--force-device-scale-factor=1', '--user-data-dir=' + profile,
                     f'--window-size={width},{height}', '--screenshot=' + str(expected), source.as_uri()])
        command([CLI, 'render', source, actual, str(width), str(height), '1'])
        diff = json.loads(command([CLI, 'diff', expected, actual, str(tolerance)], allowed=(0, 1)))
        if diff['total'] != width * height:
            raise ValueError('Unexpected raster dimensions')
        row.update(diff)
        row['status'] = 'match' if diff['mismatched'] == 0 else 'different'
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.TimeoutExpired) as exc:
        row.update(status='error', error=str(exc)[:300])
    return row


def summarize(rows):
    return {name: sum(r['status'] == name for r in rows) for name in ('match', 'different', 'error')}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', required=True, type=Path)
    parser.add_argument('--jobs', default=2, type=int, choices=range(1, 5))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--pairwise', action='store_true', help='Fast subset covering every pair of settings')
    mode.add_argument('--backgrounds', action='store_true', help='Canvas, repeat and gradient color tests')
    mode.add_argument('--case', help='Replay one case by its report ID')
    parser.add_argument('--tolerance', default=8, type=int)
    parser.add_argument('--baseline', type=Path, help='Fail on any lost match from a previous report')
    parser.add_argument('--strict', action='store_true', help='Fail on any visual difference')
    args = parser.parse_args()
    browser = find_chromium()
    if not browser or not CLI.is_file():
        parser.error('Set CHROME and build bin/crimson-cli first')
    if not 0 <= args.tolerance <= 255:
        parser.error('Tolerance must be between 0 and 255')
    backgrounds = background_cases() if args.backgrounds or (args.case or '').startswith('bg-') else {}
    keys = [k for k in (backgrounds or itertools.product(*AXES)) if not args.case or args.case == '-'.join(k)]
    if not keys:
        parser.error('Unknown case')
    if args.pairwise:
        keys = pairwise()
    version = command([browser, '--version']).strip()
    required = set()
    if args.baseline:
        previous = json.loads(args.baseline.read_text(encoding='utf-8'))
        if (previous['browser'] != version or previous['tolerance'] != args.tolerance
                or {r['id'] for r in previous['cases']} != {'-'.join(k) for k in keys}):
            parser.error('Baseline requires the same browser version, tolerance and case IDs')
        required = {r['id'] for r in previous['cases'] if r['status'] == 'match'}
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    with ThreadPoolExecutor(args.jobs) as pool:
        rows = list(pool.map(lambda k: measure(k, out, browser, args.tolerance, backgrounds), keys))
    by_key = dict(zip(keys, rows))
    for key, row in by_key.items():
        if backgrounds or row['status'] != 'different':
            continue
        # Look up every measured reduction with the same viewport. A smaller
        # mismatch is a triage lead and may have a different underlying cause.
        reduced = itertools.product(*[(v,) if v == b else (v, b) for v, b in zip(key[:3], BASE)], [key[-1]])
        choices = [by_key[k] for k in reduced if k in by_key and by_key[k]['status'] == 'different']
        row['smallestMismatch'] = min(choices, key=lambda r: r['htmlBytes'])['id']
    lost = sorted(required - {r['id'] for r in rows if r['status'] == 'match'})
    report = dict(browser=version, tolerance=args.tolerance, lostMatches=lost,
                  binarySHA256=hashlib.sha256(CLI.read_bytes()).hexdigest(),
                  counts=summarize(rows), total=len(rows), groups={}, cases=rows)
    for i, axis in enumerate(() if backgrounds else AXES):
        for value in axis:
            report['groups'][value] = summarize([r for k, r in by_key.items() if k[i] == value])
    (out / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report['counts']))
    if lost:
        print("Lost matches", *lost)
    return int(bool(lost or report['counts']['error'] or (args.strict and report['counts']['different'])))


if __name__ == '__main__':
    raise SystemExit(main())
