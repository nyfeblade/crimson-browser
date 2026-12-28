// Offline paint and click comparison. Only generated documents enter the worker.
// CHROME=/path/to/chrome node tools/oracle/stacking.cjs results.json
const { chromium } = require('playwright-core')
const { spawnSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const binary = process.env.CRIMSON_BROWSER || path.resolve(__dirname, '../../bin/crimson-browser')
const viewport = { width: 400, height: 260 }
const cases = []
function add(group, parent, child, peer, options = {}) {
  const red = '<a id="red" href="/red" style="background:red;' + child + '"></a>'
  const blue = '<a id="blue" href="/blue" style="background:blue;' + peer + '"></a>'
  const wrapper = '<div style="' + parent + '">' + (options.deep ? '<section>' + red + '</section>' : red) + '</div>'
  const html = '<!doctype html><style>body{margin:0}div,a{width:100px;height:100px}' +
    'a{display:block;position:absolute;left:0;top:0}</style><body>' +
    (options.first ? blue + wrapper : wrapper + blue) + '</body>'
  cases.push({ group, html, x: options.x || 48, y: 48 })
}
for (const rule of ['', 'z-index:auto', 'z-index:0', 'z-index:2', 'opacity:.9', 'isolation:isolate', 'transform:translateX(0)']) {
  for (const peer of [0, 1, 3]) add('positioned', 'position:relative;' + rule, 'z-index:2', 'z-index:' + peer)
}
for (const parent of ['position:relative', 'position:absolute', 'position:static', 'position:relative;z-index:0']) {
  for (const child of [-3, -1, 0, 1, 3]) {
    for (const peer of [-2, 0, 1]) {
      for (const first of [false, true]) {
        add('nested', parent, 'z-index:' + child, 'z-index:' + peer, { first, deep: true })
      }
    }
  }
}
for (const rule of ['position:sticky;top:0', 'position:fixed', 'filter:blur(0px)', 'will-change:transform',
                    'clip-path:inset(0)', 'position:static;z-index:1', 'position:relative;z-index:1;z-index:auto']) {
  for (const peer of [0, 1]) add('boundaries', rule, 'z-index:2', 'z-index:' + peer)
}
for (const overflow of ['hidden', 'visible', 'auto']) {
  for (const x of [20, 60]) add('overflow', 'position:relative;width:40px;overflow:' + overflow, 'z-index:2', 'z-index:1', { x })
}

for (const parent of ['position:relative', 'position:static']) {
  for (const child of ['position:fixed', 'position:absolute']) {
    for (const x of [20, 60]) add('containing block', parent + ';width:40px;overflow:hidden', child + ';z-index:2', 'z-index:1', { x })
  }
}
for (const rule of ['backdrop-filter:blur(0px)', 'transform:scale(1)', 'will-change:opacity', 'isolation:auto',
                    'will-change:filter', 'transform:none', 'filter:none', 'opacity:1', 'position:relative;z-index:0;z-index:bogus']) {
  for (const first of [true, false]) add('effects', rule, 'z-index:2', 'z-index:1', { first })
}

function packet(kind, fields, body = Buffer.alloc(0)) {
  const header = Buffer.from(JSON.stringify({ kind, size: body.length, ...viewport, ...fields }))
  const length = Buffer.alloc(4)
  length.writeUInt32LE(header.length)
  return Buffer.concat([length, header, body])
}
function crimson({ html, x, y }) {
  const input = Buffer.concat([
    packet('open', { url: 'https://test.invalid/', mime: 'text/html', status: 200 }, Buffer.from(html)),
    packet('step', { events: [{ kind: 'down', x, y }, { kind: 'up', x, y }] })
  ])
  const run = spawnSync(binary, ['--renderer-worker'], { input, timeout: 10000, maxBuffer: 2 << 20,
    env: { BLOOD_RT_SCRUB: '1', BLOOD_RT_NOCACHE: '1' } })
  if (run.status !== 0) throw Error(String(run.error || run.stderr || run.signal))
  let offset = 0
  function frame() {
    const size = run.stdout.readUInt32LE(offset)
    offset += 4
    const header = JSON.parse(run.stdout.toString('utf8', offset, offset + size))
    if (header.kind !== 'frame') throw Error('Expected renderer frame')
    offset += size
    const pixels = run.stdout.subarray(offset, offset + header.size)
    offset += header.size
    return { header, pixels }
  }
  const { pixels } = frame()
  if (pixels.length !== viewport.width * viewport.height * 4) throw Error('Unexpected pixel count')
  const i = (y * viewport.width + x) * 4
  const url = frame().header.url
  return { rgb: [...pixels.subarray(i, i + 3)], target: url ? new URL(url).pathname : '' }
}

async function reference(page, { html, x, y }) {
  await page.setContent(html)
  const png = await page.screenshot({ clip: { x, y, width: 1, height: 1 } })
  return page.evaluate(async ({ x, y, png }) => {
    const image = new Image()
    image.src = 'data:image/png;base64,' + png
    await image.decode()
    const ctx = document.createElement('canvas').getContext('2d')
    ctx.drawImage(image, 0, 0)
    return { rgb: [...ctx.getImageData(0, 0, 1, 1).data.slice(0, 3)], target: document.elementFromPoint(x, y).getAttribute('href') || '' }
  }, { x, y, png: png.toString('base64') })
}

async function compare() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  const rows = []
  try {
    const page = await browser.newPage({ viewport, offline: true })
    for (const test of cases) {
      const expected = await reference(page, test)
      const actual = crimson(test)
      const paint = expected.rgb.every((c, i) => Math.abs(c - actual.rgb[i]) <= 1)
      const click = actual.target === expected.target
      rows.push({ ...test, expected, actual, paint, click })
    }
    const result = { browser: browser.version(), binary: createHash('sha256').update(fs.readFileSync(binary)).digest('hex'), rows }
    if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify(result, null, 2) + '\n')
    console.log(rows.length, 'paint', rows.filter(r => r.paint).length, 'click', rows.filter(r => r.click).length)
    const failed = rows.find(r => !r.paint || !r.click)
    if (failed) { console.error(failed); process.exitCode = 1 }
  } finally { await browser.close() }
}
compare().catch(err => { console.error(err); process.exitCode = 1 })
