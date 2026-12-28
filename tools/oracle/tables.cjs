// Offline CSS table geometry comparison. Requires playwright-core and a release CLI.
// CHROME=/path/to/chrome node tools/oracle/tables.cjs results.json
const {chromium} = require('playwright-core')
const {execFileSync} = require('node:child_process')
const {createHash} = require('node:crypto')
const {pathToFileURL} = require('node:url')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const cli = process.env.CRIMSON_CLI || path.resolve(__dirname, '../../bin/crimson-cli')
const cases = []
const block = (w,h=12) => '<div style="width:'+w+'px;height:'+h+'px"></div>'
const row = (a,b,c) => '<tr><td>'+a+'</td><td>'+b+'</td><td>'+c+'</td></tr>'
const three = row(block(100),block(55),block(81))
function add(name,style,body=three,attributes='',rules='td{padding:0}') {
  const html = '<!doctype html><style>body{margin:0}table{'+style+'}'+rules+'</style>' +
    '<table '+attributes+'>'+body+'</table>'
  cases.push({name, html})
}
for (const w of ['auto','100%','110px','400px']) {
  const base='width:'+w+';'
  add('natural '+w,base+'border-spacing:0')
  add('collapsed '+w,base+'border-collapse:collapse')
  add('two gaps '+w,base+'border-spacing:3px 7px',three+three)
  add('padding '+w,base+'border-spacing:0',three,'','td{padding:3px 7px}')
  add('declared '+w,base+'border-spacing:0',three,'','td{padding:0}td:first-child{width:30px}')
  add('percentage '+w,base+'border-spacing:0',three,'','td{padding:0}td:first-child{width:50%}')
  add('fixed '+w,base+'border-spacing:0;table-layout:fixed',row('','','')+three)
  add('first row '+w,base+'border-spacing:0;table-layout:fixed',
    '<tr><td style="width:35px"></td><td></td><td></td></tr>'+three)
  add('column span '+w,base+'border-spacing:0;table-layout:fixed',
    '<colgroup><col span="2" style="width:20%"><col></colgroup>'+three)
}
add('defaults','',three,'','')
add('attribute spacing','',three+three,'cellspacing="6"')
add('cascade','border-spacing:3px 6px',three,'cellspacing="8" cellpadding="12"')
add('zero override','border-spacing:0;gap:13px',three,'cellspacing="8"')
add('column width','border-spacing:0','<colgroup><col width="155"><col span="2"></colgroup>'+three)
add('caption minimum','width:120px;border-spacing:0','<caption>'+block(288)+'</caption>'+three)
add('minimum width','border-spacing:0;min-width:360px')
add('maximum width','border-spacing:0;max-width:80px')
add('colspan minimum','width:160px;border-spacing:0','<tr><td colspan="2">'+block(204)+'</td><td></td></tr>'+three)
add('equal span','width:100%;border-spacing:4px','<tr><td colspan="2">'+block(204)+'</td><td></td></tr>'+row(block(30),block(30),block(35)))
add('rowspan','border-spacing:5px 3px','<tr><td rowspan="2">'+block(60)+'</td><td>'+block(20)+'</td></tr><tr><td>'+block(40)+'</td></tr>')
add('nested','border-spacing:0',row('<table style="border-spacing:0">'+three+'</table>',block(10),block(12)))
add('center','margin:auto;border-spacing:0;width:90px')
add('separate borders','border-spacing:5px 4px',three,'','td{padding:0;border:2px solid}')
add('empty column','border-spacing:0;width:100%',row('',block(50),block(60)))
add('forced break','border-spacing:0;width:100%',row(block(10),block(20),block(30))+'<tr><td colspan="3">'+block(200)+'</td></tr>')
add('late change','border-spacing:0',three+'<script>document.querySelector("td").style.width="160px"</script>')
add('replaced','border-spacing:0',row('<img width="95" height="18" style="display:block">',block(72),block(52)))
add('cell alignment','border-spacing:2px 4px',row(block(20),block(34,40),block(50)),
  '','td{padding:0}td:last-child{vertical-align:bottom}')
add('column percentage','border-spacing:0;width:100%','<col style="width:60%">'+three)
add('group width','border-spacing:0','<colgroup width="130" span="2"></colgroup>'+three)
add('definite fixed','table-layout:fixed;border-spacing:0;width:150px',
    '<colgroup><col width="100"><col width="150"></colgroup>'+three)
add('multiple percentages','border-spacing:0;width:100%',three,'',
  'td{padding:0}td:first-child{width:70%}td:last-child{width:50%}')
add('all percentages','border-spacing:0;width:100%',three,'','td{padding:0;width:20%}')
add('table padding','width:100%;padding:5px 8px;border:2px solid;border-spacing:3px')
add('right','width:90px;margin-left:auto;border-spacing:0')
add('table attribute override','width:auto;border-spacing:0',three,'width="450"')
add('minimum cell','border-spacing:0',three,'','td{padding:0;min-width:120px}')
add('empty fixed','width:400px;table-layout:fixed;border-spacing:0',row('','',''))
add('fixed first span','width:400px;table-layout:fixed;border-spacing:4px',
  '<tr><td style="width:150px" colspan="2"></td><td></td></tr>'+three)
add('nested explicit','border-spacing:0',row('<table style="width:50px;border-spacing:0">'+three+'</table>',block(10),block(12)))
add('span over specified','border-spacing:0;width:100%', '<tr><td style="width:120px">'+block(10)+'</td><td>'+block(20)+'</td><td>'+block(30)+'</td></tr><tr><td colspan="2">'+block(175)+'</td><td></td></tr>')
add('short explicit cell','border-spacing:0',three,'','td{padding:0;height:4px}')
add('sparse span','border-spacing:1px 2px','<tr><td rowspan="3">'+block(50)+'</td><td colspan="4">'+block(125)+'</td></tr><tr><td>'+block(25)+'</td></tr><tr><td colspan="3">'+block(75)+'</td></tr>')
const tags = ['table','tr','td','caption','div','img']
function layout(b,rows) {
  if(tags.includes(b.tag)) rows.push([b.tag,b.x,b.y,b.w,b.h])
  for(const child of b.children) layout(child,rows)
}
async function main() {
  const temp=fs.mkdtempSync(path.join(os.tmpdir(),'crimson-tables-'))
  const browser=await chromium.launch({executablePath:process.env.CHROME,headless:true})
  const report={version:browser.version(),binary:createHash('sha256').update(fs.readFileSync(cli)).digest('hex'),cases:[]}
  try {
    for(const width of [130,270,520]) {
      const page=await browser.newPage({viewport:{width,height:500},offline:true})
      for(const {name,html} of cases) {
        const file=path.join(temp,'page.html')
        fs.writeFileSync(file,html)
        const url=pathToFileURL(file).href
        await page.goto(url)
        const expected=await page.evaluate(tags=>Array.from(document.querySelectorAll(tags.join(',')),e=>{
          const r=e.getBoundingClientRect()
          return [e.localName,r.x,r.y,r.width,r.height]
        }),tags)
        const actual=[]
        layout(JSON.parse(execFileSync(cli,['layout',url,String(width),'500'],{timeout:10000})).root,actual)
        if(!expected.length || actual.length!==expected.length || expected.some((e,i)=>actual[i][0]!==e[0])) throw Error('Box mismatch '+name)
        const delta=Math.max(...expected.flatMap((e,i)=>e.slice(1).map((v,j)=>Math.abs(v-actual[i][j+1]))))
        report.cases.push({name,width,expected,actual,delta,pass:delta<=0.05})
      }
      await page.close()
    }
    fs.writeFileSync(process.argv[2],JSON.stringify(report)+'\n')
    console.log(report.cases.filter(x=>x.pass).length,'/',report.cases.length,'layouts')
  } finally { await browser.close();fs.rmSync(temp,{recursive:true,force:true}) }
}
main().catch(err=>{console.error(err);process.exitCode=1})
