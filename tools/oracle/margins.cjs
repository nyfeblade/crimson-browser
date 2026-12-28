// Compare intermediate block geometry before rasterization. Offline, local fixtures only.
// CHROME=/path/to/chrome node tools/oracle/margins.cjs output.json [baseline.json]
const fs = require('node:fs')
const path = require('node:path')
const os = require('node:os')
const { chromium } = require('playwright-core')
const { execFileSync } = require('node:child_process')
const { pathToFileURL } = require('node:url')
const { createHash } = require('node:crypto')
const cli = process.env.CRIMSON_CLI || path.resolve(__dirname, '../../bin/crimson-cli')
const hash = data => createHash('sha256').update(data).digest('hex')
const cases = []
function add(name, css, inner, parent = '', body = 'margin:0;padding:3px') {
  const html = '<!doctype html><style>body{' + body + '}header{height:8px;margin-bottom:13px}' +
    'main{margin:10px 0 14px;' + parent + '}footer{height:12px;margin-top:12px}' +
    'section{margin:16px 0 21px}div{height:18px;margin:24px 0 26px}' + css +
    '</style><header></header><main>' + inner + '</main><footer></footer>'
  cases.push({name,html})
}
const child = '<div></div>'
const nested = '<section>' + child + '</section>'
for (const [a,b] of [[24,26],[4,8],[-4,-8],[24,-5],[-9,24],[0,0]]) {
  const css = 'div{margin:'+a+'px 0 '+b+'px}'
  for (const [kind,inner] of Object.entries({one:child, nested, siblings:child+child, mixed:nested+child})) {
    for (const [label,rule] of Object.entries({
      normal:'', border:'border-top:2px solid', padding:'padding-bottom:4px',
      fixed:'height:100px', hidden:'overflow:hidden', root:'display:flow-root',
      relative:'position:relative', minimum:'min-height:30px',
    })) add([kind,label,a,b].join('/'),css,inner,rule)
  }
}
for (const [name,rule] of Object.entries({
  flex:'display:flex;flex-direction:column', grid:'display:grid', clip:'overflow:clip',
  inset:'border-bottom:1px solid;padding-top:2px', zero:'height:0',
  padded:'padding:1px', scroll:'overflow:auto', reset:'display:flow-root;display:block'
})) add(name,'',nested,rule)
for (const h of ['auto','0px']) {
  for (const mb of [-19,0,32]) {
    const empty='<aside></aside>'
    const css='aside{height:'+h+';margin:30px 0 '+mb+'px}'
    for (const [key,inner] of Object.entries({empty,first:empty+child,mid:child+empty+child,last:child+empty,deep:'<section>'+empty+'</section>'})) {
      add(key+'/'+h+'/'+mb,css,inner)
    }
  }
}
add('negative group','section{margin:-9px 0 -11px}div{margin:2px 0 25px}',nested+child)
add('outside marker','ul{padding-left:24px;margin:0 0 14px}li{margin-bottom:4px;height:24px}','<ul><li>A</li><li>B</li></ul>')
add('space','',' \n  '+nested+'\n ')
add('line before','main{font:16px/20px sans-serif}','Line'+nested)
add('line after','main{font:16px/20px sans-serif}',nested+'Line')
add('absolute','aside{position:absolute;top:4px;left:0;width:20px;height:10px}','<aside></aside>'+nested)
add('fixed child','aside{position:fixed;top:5px;left:0;width:20px;height:10px}',nested+'<aside></aside>')
add('clear','aside{float:left;width:12px;height:72px}div{clear:both;margin-top:0}','<aside></aside>'+child)
for (const body of ['margin:0','margin:8px','margin:12px 0 6px','margin:0;border:1px solid']) {
  add('body/'+body,'header{margin-top:28px}footer{margin-bottom:20px}',nested,'',body)
}
function flatten(box,out=[]) {
  out.push([box.tag,box.x,box.y,box.w,box.h])
  for(const child of box.children) flatten(child,out)
  return out
}
async function run() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(),'crimson-margins-'))
  const browser = await chromium.launch({executablePath:process.env.CHROME,args:['--hide-scrollbars']})
  const rows = []
  try {
    const page = await browser.newPage({viewport:{width:400,height:260},offline:true})
    const file = path.join(dir,'flow.html')
    for (const {name,html} of cases) {
      fs.writeFileSync(file,html)
      await page.goto(pathToFileURL(file).href)
      const expected = await page.evaluate(() => [document.body,...document.body.querySelectorAll('*')].map(el => {
        const {x,y,width,height}=el.getBoundingClientRect()
        return [el.localName,x,y,width,height]
      }))
      const actual = flatten(JSON.parse(execFileSync(cli,['layout',file,'400','260'],{timeout:10000})).root)
      // Older trees append positioned children. Compare the unique aside
      // in DOM order regardless of when its out-of-flow geometry was resolved.
      if (name==='absolute' && actual[5]?.[0]==='aside') actual.splice(3,0,actual.splice(5,1)[0])
      if (actual.length!==expected.length || actual.some((b,i)=>b[0]!==expected[i][0])) throw Error('Box order '+name)
      const first = actual.findIndex((b,i)=>b.slice(1).some((x,k)=>!Number.isFinite(x)||Math.abs(x-expected[i][k+1])>0.05))
      rows.push({name,hash:hash(html),actual,expected,first})
    }
    const report={browser:browser.version(),binary:hash(fs.readFileSync(cli)),rows}
    fs.writeFileSync(process.argv[2],JSON.stringify(report)+'\n')
    console.log(rows.filter(r=>r.first<0).length,'/',rows.length,'layouts')
    if (process.argv[3]) {
      const old=JSON.parse(fs.readFileSync(process.argv[3]))
      if (old.browser!==report.browser || rows.length!==old.rows.length ||
        rows.some((r,i)=>r.hash!==old.rows[i].hash || JSON.stringify(r.expected)!==JSON.stringify(old.rows[i].expected)))
        throw Error('Reference changed')
      const lost=rows.filter((r,i)=>r.first>=0 && old.rows[i].first<0)
      if (lost.length) throw Error('Regressions '+lost.map(r=>r.name))
    }
  } finally {
    await browser.close()
    fs.rmSync(dir,{recursive:true,force:true})
  }
}
run().catch(error=>{console.error(error);process.exitCode=1})
