// Offline consistency check for synchronous text layout. Run with
// node tools/oracle/text_geometry.cjs [report.json] after building the desktop.
const { spawnSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const binary = process.env.CRIMSON_BROWSER || path.resolve(__dirname, '../../bin/crimson-browser')

function packet(kind, data, body = Buffer.alloc(0)) {
  const header = Buffer.from(JSON.stringify({ kind, size: body.length, width: 800, height: 360, ...data }))
  const size = Buffer.alloc(4)
  size.writeUInt32LE(header.length)
  return Buffer.concat([size, header, body])
}

function measure(html) {
  const step = text => packet('step', { events: [{ kind: 'eval', text }] })
  const read = 'document.title=measure();'
  const input = Buffer.concat([
    packet('open', { url: 'https://test.invalid/', mime: 'text/html', status: 200 }, Buffer.from(html)),
    step(read), step('b.style.fontSize="27px";' + read), step(read)
  ])
  const run = spawnSync(binary, ['--renderer-worker'], {
    input, timeout: 10000, maxBuffer: 6 << 20, env: { BLOOD_RT_SCRUB: '1', BLOOD_RT_NOCACHE: '1' }
  })
  if (run.status !== 0) throw Error(String(run.error || run.signal || run.stderr))
  const frames = []
  let pos = 0
  while (pos < run.stdout.length) {
    const end = pos + 4 + run.stdout.readUInt32LE(pos)
    const frame = JSON.parse(run.stdout.toString('utf8', pos + 4, end))
    if (frame.kind !== 'frame' || frame.size !== 800 * 360 * 4) throw Error('Missing renderer frame')
    const values = frame.title.split(',').map(Number)
    if (values.length !== 2 || !values.every(n => Number.isFinite(n) && n > 0)) throw Error('Invalid rectangle')
    frames.push(frame.title)
    pos = end + frame.size
  }
  if (pos !== run.stdout.length || frames.length !== 4 || frames[1] === frames[3]) throw Error('Missing resize')
  return frames
}

const samples = {
  latin: 'Waterfall 11:09', kern: 'AVATAR', mixed: 'Hello <b>strong</b> end',
  arabic: 'العربية', marks: 'cafe\u0301', cjk: '中文標題', span: 'foo <span>bar</span> baz <i>yes</i>'
}
const cases = []
let matched = 0
for (const font of ['Arial', 'Times New Roman', 'monospace']) {
  for (const [group, body] of Object.entries(samples)) {
    const html = '<!doctype html><style>body{margin:0}#b{display:inline-block;font-family:' + font +
      ';font-size:21px;white-space:nowrap}</style><body><div id=b>' + body + '</div><script>' +
      "var b=document.getElementById('b');function measure(){var r=b.getBoundingClientRect();" +
      "return r.width+','+r.height;}document.title=measure();</script>"
    const result = measure(html)
    cases.push({ font, group, html, result })
    for (const i of [0, 2]) {
      if (result[i] === result[i + 1]) matched++
      else console.error(font, group, i ? 'after write' : 'initial', result[i], result[i + 1])
    }
  }
}
const sha = createHash('sha256').update(fs.readFileSync(binary)).digest('hex')
if (process.argv[2]) fs.writeFileSync(process.argv[2], JSON.stringify({ sha, cases }, null, 2))
console.log(matched + '/' + cases.length * 2 + ' synchronous text rectangles agree with committed layout')
if (matched !== cases.length * 2) process.exitCode = 1
