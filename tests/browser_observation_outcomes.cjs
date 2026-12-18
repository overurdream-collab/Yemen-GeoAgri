'use strict';
const assert = require('node:assert/strict');
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

async function main() {
  const assets = {'/':'index.html','/app.js':'app.js','/style.css':'style.css'};
  const clouded = {date:'2026-11-10',field_pixels:1077,valid_pixels:0,coverage:0,
    median_ndvi:null,status:'insufficient_data',source:'fixture',scene_id:'clouded'};
  const cases = [
    ['no_catalog_candidates', [], false, 'لم يرجع فهرس الصور'],
    ['candidates_unreadable', [], true, 'وجدنا صورًا مرشحة',
      {incomplete_raster_extent:1,read_or_validation_unconfirmed:2}],
    ['insufficient_pixels', [clouded], false, 'لذلك حُجب المؤشر'],
  ];
  let current;
  const server = http.createServer((req,res) => {
    if (req.method === 'POST' && req.url === '/api/analyze') {
      req.resume();
      res.setHeader('Content-Type','application/json');
      const [outcome,observations,catalog_has_more,,candidate_failure_counts] = current;
      return res.end(JSON.stringify({outcome,observations,catalog_has_more,candidate_failure_counts,
        usable_dates:0,target_usable_dates:3,study_kind:'public-example'}));
    }
    const file = assets[req.url];
    if (!file) {res.statusCode = 404; return res.end();}
    res.setHeader('Content-Type', ({html:'text/html',js:'text/javascript',css:'text/css'})[file.split('.').at(-1)]+'; charset=utf-8');
    return res.end(fs.readFileSync(path.join(__dirname,'..','web',file)));
  });
  await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
  let browser;
  try {
    const origin = 'http://127.0.0.1:' + server.address().port;
    browser = await chromium.launch(process.env.CHROMIUM_BIN ? {executablePath:process.env.CHROMIUM_BIN} : {});
    const page = await browser.newPage({viewport:{width:320,height:800}});
    const external = [];
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url()); return route.abort();
    });
    for (current of cases) {
      await page.goto(origin);
      await page.locator('button[type=submit]').click();
      await page.getByText(current[3],{exact:false}).waitFor({timeout:5000});
      assert.equal(await page.locator('#observations li').count(),current[1].length);
      assert.equal(await page.locator('#observations meter').count(),0);
      assert.equal(await page.getByText('النتائج عينة محدودة',{exact:false}).count(),Number(current[2]));
      assert.equal(await page.getByText('بلاطات لا تشمل كامل الحدود',{exact:false}).count(), Number(Boolean(current[4])));
      assert.equal(await page.getByText('دون سبب مؤكد',{exact:false}).count(), Number(Boolean(current[4])));
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    }
    assert.deepEqual(external,[]);
    console.log('PASS: three Arabic outcomes at 320px; no NDVI meter or external requests');
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve=>server.close(resolve));
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
