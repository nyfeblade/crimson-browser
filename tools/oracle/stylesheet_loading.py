"""Compare desktop renderer processes using a local, simulated stylesheet broker.

No sockets or native windows. Delay is per request, with up to six independent
timers per group. This isolates the renderer protocol, not live HTTP performance.
"""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import statistics
import struct
import subprocess
import threading
import time


def send(child, kind, body, **fields):
    header = json.dumps(dict(kind=kind, size=len(body), **fields)).encode()
    child.stdin.write(struct.pack('<I', len(header)) + header + body)
    child.stdin.flush()


def receive(child):
    length, = struct.unpack('<I', child.stdout.read(4))
    if not 0 < length <= 256 * 1024:
        raise ValueError('Invalid control message')
    return json.loads(child.stdout.read(length))


def sheet(index, delay):
    if delay:
        time.sleep(delay / 1000)
    return f'body{{background:rgb({index + 1},45,67)}}'.encode()


def capture(binary, pool, count, delay):
    urls = [f'https://fixture.invalid/{i}.css' for i in range(count)]
    links = ''.join(f'<link rel="stylesheet" href="{url}">' for url in urls)
    html = f'<!doctype html><title>Test</title>{links}<body>Checking the cascade'.encode()
    env = dict(os.environ, BLOOD_RT_SCRUB='1', BLOOD_RT_NOCACHE='1')
    start = time.perf_counter_ns()
    with subprocess.Popen([binary, '--renderer-worker'], stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, env=env) as child:
        timer = threading.Timer(20, child.kill)
        timer.start()
        try:
            send(child, 'open', html, url='https://fixture.invalid/', mime='text/html',
                 status=200, width=400, height=260)
            groups = []
            index = 0
            while True:
                msg = receive(child)
                if msg['kind'] == 'frame':
                    break
                if msg['kind'] not in ('get', 'stylesheets') or msg['size']:
                    raise ValueError('Unexpected resource packet')
                batch = [msg['url']] if msg['kind'] == 'get' else msg['stylesheets']
                if not 1 <= len(batch) <= 6 or batch != urls[index:index + len(batch)]:
                    raise ValueError('Request order or bound changed')
                groups.append(len(batch))
                pending = [pool.submit(sheet, index + i, delay) for i in range(len(batch))]
                for url, result in zip(batch, pending):
                    send(child, 'resource', result.result(), url=url, status=200,
                         headers=[dict(name='content-type', value='text/css')])
                index += len(batch)
            if index != count or msg['size'] != 400 * 260 * 4:
                raise ValueError('Missing requests or unexpected viewport')
            pixels = child.stdout.read(msg['size'])
            ms = (time.perf_counter_ns() - start) / 1e6
            if len(pixels) != msg['size'] or pixels[-4:] != bytes([count, 45, 67, 255]):
                raise ValueError('Last stylesheet did not win')
            return dict(ms=ms, groups=groups, frame=hashlib.sha256(pixels).hexdigest())
        finally:
            timer.cancel()
            child.terminate()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--sheets', type=int, default=12)
    parser.add_argument('--pairs', type=int, default=20)
    parser.add_argument('--delay-ms', type=int, default=10)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    if not 1 <= args.sheets <= 128 or args.pairs < 1 or not 0 < args.delay_ms <= 100:
        parser.error('Use 1–128 stylesheets, at least one pair and 1–100 ms of delay')
    bins = [p.resolve() for p in (args.before, args.after)]
    report = dict(sheets=args.sheets, sha256=[hashlib.sha256(p.read_bytes()).hexdigest() for p in bins], runs=[])
    with ThreadPoolExecutor(max_workers=6) as pool:
        for delay in [0, args.delay_ms]:
            pairs = []
            for i in range(args.pairs + 1):
                row = [None, None]
                for j in (i % 2, 1 - i % 2):
                    row[j] = capture(bins[j], pool, args.sheets, delay)
                for item in row:
                    if item['frame'] != report.setdefault('frame', item['frame']):
                        raise ValueError('Frame pixels changed')
                if i:
                    pairs.append(row)
            medians = [statistics.median(row[j]['ms'] for row in pairs) for j in range(2)]
            percent = statistics.median(100 * (b['ms'] / a['ms'] - 1) for a, b in pairs)
            print(f'{delay} ms per sheet, {args.pairs} pairs: {medians[0]:.2f} → {medians[1]:.2f} ms, {percent:+.2f}%')
            report['runs'].append(dict(delayMs=delay, medianMs=medians, pairedMedianPercent=percent, pairs=pairs))
    args.out.write_text(json.dumps(report, indent=2) + '\n')


if __name__ == '__main__':
    main()
