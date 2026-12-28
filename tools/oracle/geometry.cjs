// Offline CSSOM View comparison. Each case opens in a fresh renderer.
// CHROME=/path/to/chrome node tools/oracle/geometry.cjs report.json
const { chromium } = require('playwright-core')
const { spawnSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const fs = require('node:fs')
const path = require('node:path')
const binary = process.env.CRIMSON_BROWSER || path.resolve(__dirname, '../../bin/crimson-browser')
const viewport = { width: 400, height: 260 }
const cases = []
function add(name, css, js, body = '<div id="p"><div id="b"></div></div>') {
  const html = '<!doctype html><style>body{margin:0}' + css + '</style><body>' + body +
    '<script>(function(){var p=document.getElementById("p"),b=document.getElementById("b");' +
    js + '})();</script></body>'
  cases.push({ name, html })
}
const box = 'var r=b.getBoundingClientRect();document.title=[r.x,r.y,r.width,r.height,r.right,r.bottom,' +
  'b.clientWidth,b.clientHeight,b.clientLeft,b.clientTop,b.offsetWidth,b.offsetHeight,b.offsetLeft,b.offsetTop].join(",")'
for (const width of [0, 33.5, 81.25, 131]) {
  for (const sizing of ['content-box', 'border-box']) {
    for (const border of [0, 3]) {
      add([sizing, width, border].join(' '), '#p{margin:9px;padding:5px;position:relative;border:2px solid}' +
        '#b{width:' + width + 'px;height:25.5px;padding:4px;border:' + border + 'px solid;box-sizing:' + sizing + '}', box)
    }
  }
}
for (const display of ['block', 'none', 'contents']) {
  add(display, '#b{display:' + display + ';height:10px;width:30px}',
    'var l=b.getClientRects();document.title=[l.length,l.item(0)===null,l.item(1)===null,b.offsetWidth,b.getBoundingClientRect().width].join(",")')
}
for (const overflow of ['visible', 'hidden', 'auto']) {
  add('overflow ' + overflow, '#p{width:121px;height:50px;overflow:' + overflow + '}#b{width:170px;height:90px}',
    'document.title=[p.clientWidth,p.clientHeight,p.scrollWidth,p.scrollHeight].join(",")')
}
add('translate', '#p{position:relative;padding:5px;transform:translateX(7px)}#b{width:50%;height:14px;transform:translateY(3px)}', box)
add('positioned', '#p{position:relative;margin:12px;border:4px solid}#b{position:absolute;left:30px;top:8px;width:70px;height:12px}', box)
add('fixed', '#p{margin:45px}#b{position:fixed;left:5px;top:6px;width:35px;height:42px}', box)
add('detached', '', 'var d=document.createElement("div");document.title=[d.getClientRects().length,d.offsetWidth,d.offsetParent===null].join(",")')
add('append', '', 'var d=document.createElement("div");d.style.width="59px";p.appendChild(d);document.title=String(d.offsetWidth)')
add('remove', '#b{width:30px}', 'var r=b.getBoundingClientRect();b.remove();document.title=[r.width,b.getClientRects().length,b.offsetWidth].join(",")')
add('sheet', '#b{width:45px}', 'var a=b.offsetWidth;document.styleSheets[0].insertRule("#b{width:82px}",2);document.title=[a,b.offsetWidth].join(",")')
add('live style', '#b{width:43px}', 'var a=b.getBoundingClientRect();b.style.width="69px";document.title=[a.width,b.offsetWidth,b.getBoundingClientRect().width].join(",")')
add('class', '.wide{width:98px}', 'var a=b.clientWidth;b.classList.add("wide");document.title=[a,b.offsetWidth].join(",")')
add('wrapped inline', '#p{width:70px;font:16px monospace}', 'document.title=[b.getClientRects().length,b.clientWidth].join(",")',
  '<div id="p"><span id="b">hello hello hello</span></div>')
add('root', '#b{width:650px;height:390px}', 'var e=document.documentElement;document.title=[e.clientWidth,e.clientHeight,e.scrollWidth,e.scrollHeight].join(",")')
add('viewport', '', 'var v=window.visualViewport;document.title=[window.innerWidth,innerHeight,v.width,v.height,v.scale,v.pageLeft,scrollY].join(",")')
add('offset parent identity', '#p{position:relative}', 'document.title=[b.offsetParent===p,b.offsetParent===document.querySelector("#p"),b.offsetParent===b.offsetParent].join(",")')
add('layout feedback', '#p{width:244px}#b{width:25%}', 'var sum=0;for(var j=0;j<32;j++)sum+=b.clientWidth;b.style.width=sum/16+"px";document.title=String(b.offsetWidth)')

function crimson(html) {
  const body = Buffer.from(html)
  const header = Buffer.from(JSON.stringify({ kind: 'open', size: body.length, ...viewport,
    url: 'https://test.invalid/', mime: 'text/html', status: 200 }))
  const length = Buffer.alloc(4)
  length.writeUInt32LE(header.length)
  const run = spawnSync(binary, ['--renderer-worker'], { input: Buffer.concat([length, header, body]),
    timeout: 10000, maxBuffer: 2 << 20, env: { BLOOD_RT_SCRUB: '1', BLOOD_RT_NOCACHE: '1' } })
  if (run.status !== 0) throw Error(String(run.error || run.stderr || run.signal))
  const offset = 4 + run.stdout.readUInt32LE(0)
  const result = JSON.parse(run.stdout.toString('utf8', 4, offset))
  if (result.kind !== 'frame' || run.stdout.length !== offset + result.size) throw Error('Invalid frame')
  return result.title
}

async function compare() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  try {
    const rows = []
    const page = await browser.newPage({ viewport })
    page.on('pageerror', error => { throw error })
    for (const { name, html } of cases) {
      await page.setContent(html)
      const expected = await page.title()
      if (!expected) throw Error('Empty reference for ' + name)
      const actual = crimson(html)
      rows.push({ name, expected, actual, match: actual === expected })
    }
    const binaryHash = createHash('sha256').update(fs.readFileSync(binary)).digest('hex')
    const data = { chrome: browser.version(), binary: binaryHash, rows }
    fs.writeFileSync(process.argv[2], JSON.stringify(data, null, 2) + '\n')
    const misses = rows.filter(r => !r.match)
    console.log('Geometry', rows.length - misses.length, '/', rows.length)
    for (const r of misses) console.log(r.name, r.expected, r.actual)
    if (misses.length) process.exitCode = 1
  } finally {
    await browser.close()
  }
}
compare().catch(error => { console.error(error); process.exitCode = 1 })
