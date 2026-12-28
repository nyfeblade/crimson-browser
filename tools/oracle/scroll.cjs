// Offline viewport comparisons. Requires playwright-core and CHROME.
// Usage: node tools/oracle/scroll.cjs output-dir [baseline-report.json] [--fixtures | --pan]
const fs = require('node:fs')
const { pathToFileURL } = require('node:url')
const { createHash } = require('node:crypto')
const digest = bytes => createHash('sha256').update(bytes).digest('hex')
const fixtures = process.argv.includes('--fixtures')
const pan = process.argv.includes('--pan')
if (fixtures && pan) throw Error('Choose one suite')
const baseline = process.argv.slice(3).find(arg => !arg.startsWith('--'))
const path = require('node:path')
const { spawnSync } = require('node:child_process')
const { chromium } = require('playwright-core')
const cli = process.env.CRIMSON_CLI || path.resolve(__dirname, '../../bin/crimson-cli')
const out = path.resolve(process.argv[2])
const tolerance = 8
const depths = [0, 140, 360, 720, 1100]
const bars = '<div class="a"></div><div class="b"></div>'
const panel = '<div class="panel">' + bars + '</div>'
const group = '<section><div class="pin"></div>' + panel.repeat(3) + '</section>'
const cases = {
  flow: ['', panel.repeat(8)],
  flex: ['.panel{display:flex;gap:12px;align-items:center}.a,.b{flex:1}', panel.repeat(8)],
  grid: ['.panel{display:grid;grid-template-columns:1fr 2fr;gap:12px}', panel.repeat(8)],
  sticky: ['.pin{position:sticky;top:6px;z-index:1}', group.repeat(3)],
  fixed: ['.pin{position:fixed;top:4px;left:8px;z-index:1}', '<div class="pin"></div>' + panel.repeat(8)],
  pinned: ['.pin{position:sticky;top:0}', group.repeat(3)],
  relative: ['.a{position:relative;top:40px}', panel.repeat(8)],
  backdrop: ['body{background:linear-gradient(135deg,#123456,#789abc) fixed}.panel{background:transparent}', panel.repeat(8)],
  portrait: ['.panel{background-image:linear-gradient(135deg,#123456,#789abc);background-attachment:fixed}', panel.repeat(8)],
  clipped: ['.panel{height:160px;overflow:hidden}.b{height:180px}', panel.repeat(11)],
  translated: ['.b{transform:translateY(32px)}', panel.repeat(8)],
  responsive: ['@media(max-width:400px){.a{height:145px}.panel{padding-left:24px}}', panel.repeat(8)],
  canvas: ['body{background:linear-gradient(117deg,#224466,#f47831) 0 0/93px 65px}.panel{background:transparent}', panel.repeat(8)],
  layers: ['.panel{position:relative}.b{position:absolute;top:42px;left:23px;width:50%}', panel.repeat(8)],
}
// The same sources must exercise real overflow and constrained content.
// Include an overshoot so an incorrect scroll extent cannot hide at x=0.
const wide = '<main><div class="a"></div><div class="b"></div></main>'
const pin = '<div class="pin"></div>'
const canvas = '<canvas width="960" height="384"></canvas><script>' +
  'const c = document.querySelector("canvas").getContext("2d");c.fillStyle="#c0383c";c.fillRect(480,0,480,384)</script>'
const pans = {
  blocks: ['', wide],
  clipped: ['section{overflow:hidden}', '<section>' + wide + '</section>'],
  anchored: ['.pin{position:fixed;left:11px;top:9px}', pin + wide],
  sticky: ['section{width:560px;height:85px}.pin{position:sticky;left:8px}', '<section>' + pin + '</section>' + wide],
  positioned: ['.a{position:absolute;left:692px;top:104px}', wide],
  intrinsic: ['', canvas],
  responsive: ['canvas{max-width:100%}', canvas],
  columns: ['main{display:flex}.a,.b{flex:none}', wide],
}
function documentFor([css, body]) {
  return '<!doctype html><style>body{margin:0}.panel{height:210px;padding:10px;background:#ddebfc}' +
    '.a{height:74px;background:#23578a}.b{height:89px;background:#67bd88}' +
    '.pin{width:135px;height:27px;background:#bc2441}' +
    (pan ? 'main{width:960px;height:490px;background:#284570}.a{width:368px}.b{width:552px}' +
      'canvas{display:block;background:#23578a}' : '') + css + '</style>' + body
}
function run(args, diff = false) {
  const r = spawnSync(cli, args, { encoding: 'utf8', timeout: 20000 })
  if (r.status !== 0 && !(diff && r.status === 1)) throw Error(r.error || r.stderr || 'CLI failed')
  return r.stdout
}
async function compare() {
  fs.mkdirSync(out)
  const browser = await chromium.launch({executablePath:process.env.CHROME, args:['--hide-scrollbars']})
  const report = {browser: browser.version(), binarySHA256: digest(fs.readFileSync(cli)), tolerance, rows: []}
  const sources = {}
  if (fixtures) {
    const dir = path.resolve(__dirname, '../../tests/fixtures')
    for (const name of fs.readdirSync(dir).sort()) {
      if (name.endsWith('.html')) sources[name.slice(0,-5)] = path.join(dir, name)
    }
  } else {
    for (const [name, parts] of Object.entries(pan ? pans : cases)) {
      sources[name] = path.join(out, name + '.html')
      fs.writeFileSync(sources[name], documentFor(parts))
    }
  }
  try {
    for (const width of [320, 768]) {
      const height = 240
      const page = await browser.newPage({viewport:{width,height}, offline:true, deviceScaleFactor:1})
      for (const [name, source] of Object.entries(sources)) {
        const sourceHash = digest(fs.readFileSync(source))
        await page.goto(pathToFileURL(source).href)
        const end = await page.evaluate(() => document.scrollingElement.scrollHeight - innerHeight)
        const positions = pan ? [[0,0], [125,0], [478,52], [1400,900]] :
          (fixtures ? [...new Set([0, Math.floor(end / 2), end])] : depths).map(y => [0,y])
        for (const [dx, dy] of positions) {
          const id = (pan ? [name,width,dx,dy] : [name,width,dy]).join('-')
          const ref = path.join(out, id + '-chromium.png')
          const actual = path.join(out, id + '-crimson.png')
          const [x,y] = await page.evaluate(([left,top]) => { scrollTo(left,top); return [scrollX,scrollY] }, [dx,dy])
          if (!pan && y !== dy) throw Error('Reference clamped ' + id)
          // scrollY changes before the compositor submits the scrolled frame.
          await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done()))))
          const reference = await page.screenshot({path:ref})
          if (!reference.equals(await page.screenshot()) || !await page.evaluate(([a,b]) => scrollX === a && scrollY === b, [x,y]))
            throw Error('Unstable reference for ' + id)
          const log = run(['render', source, actual, width, height, 1, dy, ...(pan ? [dx] : []), '--content-only'])
          const offset = Number(/scrollY=([\d.]+)/.exec(log)?.[1])
          if (!Number.isFinite(offset)) throw Error('Missing scroll position for ' + id)
          // Older comparison binaries only report vertical offsets.
          const left = Number(/scrollX=([\d.]+)/.exec(log)?.[1] ?? 0)
          const diff = JSON.parse(run(['diff', ref, actual, tolerance], true))
          if (diff.total !== width * height) throw Error('Invalid dimensions for ' + id)
          report.rows.push({id, y, offset, ...(pan ? {x,left} : {}), sourceHash, referenceHash:digest(reference), pixels:diff.mismatched, match:left === x && offset === y && diff.mismatched === 0})
        }
      }
      await page.close()
    }
  } finally { await browser.close() }
  fs.writeFileSync(path.join(out,'report.json'), JSON.stringify(report, null, 2) + '\n')
  if (pan) {
    const rows = report.rows
    console.log('Two-axis matches', rows.filter(r => r.match).length, '/', rows.length,
      'wrong offset', rows.filter(r => r.x !== r.left || r.y !== r.offset).length)
  } else if (fixtures) {
    const away = report.rows.filter(r => r.y > 0)
    console.log('Broader fixtures', report.rows.filter(r => r.match).length, '/', report.rows.length,
      'scrolled', away.length, 'clamped early', away.filter(r => r.offset !== r.y).length)
  } else for (const y of depths) {
    const at = report.rows.filter(row => row.y === y)
    console.log(y, at.filter(r => r.match).length, '/', at.length, at.reduce((sum, r) => sum + r.pixels, 0))
  }
  if (baseline) {
    const old = JSON.parse(fs.readFileSync(baseline, 'utf8'))
    if (old.browser !== report.browser || old.tolerance !== tolerance ||
        old.rows.length !== report.rows.length || old.rows.some((r,i) => r.id !== report.rows[i].id ||
          r.sourceHash !== report.rows[i].sourceHash || r.referenceHash !== report.rows[i].referenceHash))
      throw Error('Incompatible baseline')
    const lost = old.rows.filter((r,i) => r.match && !report.rows[i].match)
    if (lost.length) throw Error('Lost matches ' + lost.map(r => r.id).join(', '))
  }
}
compare().catch(err => {console.error(err); process.exitCode = 1})
