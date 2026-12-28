// Offline layout and raster check. Use the same installed fonts in both engines.
// CHROME=/path/to/chrome node tools/oracle/text_baselines.cjs results.json
const { chromium } = require('playwright-core')
const { execFileSync } = require('node:child_process')
const { createHash } = require('node:crypto')
const fs = require('node:fs')
const { pathToFileURL } = require('node:url')
const os = require('node:os')
const path = require('node:path')
// --families also exercises the host's generic families, ordered lists
// and style selection. Keep the original named-face checks as a subset.
const expanded = process.argv.includes('--families')
const output = process.argv.slice(2).find(arg => arg !== '--families')
const cli = process.env.CRIMSON_CLI || path.resolve(__dirname, '../../bin/crimson-cli')
const sizes = [10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 24, 28, 32]
const viewport = { width: 190, height: 572 }

// A capital H has flat feet. Measure its last dark row independently of
// the transparent marker so a correct layout cannot hide a paint offset.
async function inkBottom(page, png, scale) {
  return page.evaluate(async ({ png, scale }) => {
    const image = new Image()
    image.src = 'data:image/png;base64,' + png
    await image.decode()
    const canvas = document.createElement('canvas')
    canvas.width = image.width
    canvas.height = image.height
    if (canvas.width !== innerWidth * scale || canvas.height !== innerHeight * scale) {
      throw new Error('Unexpected raster size')
    }
    const ctx = canvas.getContext('2d')
    ctx.drawImage(image, 0, 0)
    const pixels = ctx.getImageData(0, 0, canvas.width, canvas.height).data
    const bottom = Array(canvas.height / (52 * scale)).fill(null)
    for (let y = 0; y < canvas.height; y++) {
      for (let x = 0; x < canvas.width; x++) {
        if (pixels[(y * canvas.width + x) * 4] < 128) {
          bottom[Math.floor(y / (52 * scale))] = y + 1
          break
        }
      }
    }
    if (bottom.includes(null)) throw new Error('Missing text')
    return bottom
  }, { png: png.toString('base64'), scale })
}

async function measure(pages, file, family, size, style) {
  // An empty inline-block aligns its bottom edge with the line baseline.
  // Fixed row heights keep a failure in one row from affecting later rows.
  const heights = ['normal', 18, 19, 20, 21, 24, 25, 28, 30, 31, size + 4.75]
  const markup = '<!doctype html><style>body{margin:0;color:black;background:white}div{height:44px;padding-top:8px;font:' + style + ' ' + size + 'px ' + family +
    '}span{display:inline-block;width:2px;height:2px}</style>' + heights.map(h =>
      '<div style="line-height:' + (h === 'normal' ? h : h + 'px') + '">H<span></span></div>').join('')
  fs.writeFileSync(file, markup)
  const paint = []
  for (const [scale, page] of pages) {
    await page.setContent(markup)
    const image = file + '.png'
    execFileSync(cli, ['render', pathToFileURL(file).href, image, String(viewport.width),
      String(viewport.height), String(scale)], { timeout: 10000 })
    const expected = await inkBottom(page, await page.screenshot(), scale)
    const actual = await inkBottom(page, fs.readFileSync(image), scale)
    fs.unlinkSync(image)
    paint.push({ scale, expected, actual })
  }
  const expected = await pages.get(1).evaluate(() =>
    Array.from(document.querySelectorAll('span'), s => s.getBoundingClientRect().bottom))
  const layout = JSON.parse(execFileSync(cli, ['layout', file, String(viewport.width), String(viewport.height)],
    { encoding: 'utf8', timeout: 10000 }))
  if (expected.length !== heights.length || layout.root.children.length !== heights.length) {
    throw new Error('Missing line boxes for ' + family + ' ' + size)
  }
  return heights.map((height, i) => {
    const box = layout.root.children[i].children[0]
    if (box?.tag !== 'span' || box.h !== 2) throw new Error('Missing baseline marker')
    const bottom = box.y + box.h
    const ink = paint.map(p => ({ scale: p.scale, expected: p.expected[i], actual: p.actual[i] }))
    return { family, style, size, height, expected: expected[i], actual: bottom, match: bottom === expected[i], ink }
  })
}

async function main() {
  const browser = await chromium.launch({ executablePath: process.env.CHROME })
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'crimson-lines-'))
  try {
    const pages = new Map()
    for (const scale of [1, 2]) {
      pages.set(scale, await browser.newPage({ viewport, offline: true, deviceScaleFactor: scale }))
    }
    const rows = []
    const families = ['Arial', 'Times New Roman']
    if (expanded) families.push('sans-serif', 'serif', 'monospace', 'Helvetica, Arial', 'Arial, monospace')
    for (const family of families) {
      for (const style of expanded ? ['normal', 'bold', 'italic', 'bold italic'] : ['normal']) {
        for (const size of sizes) rows.push(...await measure(pages, path.join(dir, 'lines.html'), family, size, style))
      }
    }
    const matched = rows.filter(r => r.match).length
    const binary = createHash('sha256').update(fs.readFileSync(cli)).digest('hex')
    const ink = rows.flatMap(row => row.ink)
    const painted = ink.filter(p => p.expected === p.actual).length
    const report = { painted, rasterTotal: ink.length, browser: browser.version(), binary, platform: process.platform, matched, total: rows.length, rows }
    if (output) fs.writeFileSync(output, JSON.stringify(report, null, 2) + '\n')
    console.log(matched + '/' + rows.length + ' baseline markers matched Chromium ' + report.browser)
    console.log(painted + '/' + ink.length + ' ink positions matched at 1× and 2×')
    if (matched !== rows.length || painted !== ink.length) process.exitCode = 1
  } finally {
    await browser.close()
    fs.rmSync(dir, { recursive: true, force: true })
  }
}

main().catch(error => {
  console.error(error)
  process.exitCode = 1
})
