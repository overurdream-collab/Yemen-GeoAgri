'use strict';
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

async function main() {
  const browser = await chromium.launch({
    ...process.env.CHROMIUM_BIN && {executablePath:process.env.CHROMIUM_BIN},
    args:['--no-sandbox'],
  });
  try {
    const page = await browser.newPage({viewport:{width:320,height:800}});
    const base = process.env.GEOAGRI_URL || 'http://127.0.0.1:8080';
    const origin = new URL(base).origin;
    page.setDefaultTimeout(5000);
    const external = [];
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url()); return route.abort();
    });
    await page.addInitScript(() => {
      window.requests = [];
      const original = window.fetch;
      window.fetch = (url, options) => {
        if (url !== '/api/analyze') return original(url,options);
        // Deliberately ignore cancellation to simulate a reply already in flight.
        return new Promise(resolve => requests.push({ ...options, resolve }));
      };
      window.deliver = async (i, day, ok = true) => {
        const date = day;
        requests[i].resolve({ok,json:async()=>ok ? {
          observations:[{date,median_ndvi:.2,field_pixels:40,valid_pixels:40,coverage:1,
            source:'fixture',scene_id:'fixture',status:'usable'}],usable_dates:1,
          target_usable_dates:3,study_kind:'public-example',
        } : {error:'old-response-marker'}});
        await new Promise(resolve=>requestAnimationFrame(resolve));
      };
    });
    await page.goto(origin);
    const submit = page.locator('#study button');
    await submit.click();
    await page.waitForFunction(()=>requests.length===1);
    await page.locator('#start').fill('2026-12-07');
    await page.evaluate(()=>deliver(0,'2026-12-01'));
    assert.equal(await page.locator('#observations li').count(),0,
      'old result must not appear under newly selected dates');
    await page.reload();
    await submit.click();
    await page.waitForFunction(()=>requests.length===1);
    await page.locator('#start').fill('2026-12-08');
    assert.equal(await page.evaluate(()=>requests[0].signal?.aborted),true);
    await submit.click();
    await page.waitForFunction(()=>requests.length===2);
    await page.evaluate(()=>deliver(0,'2026-12-01',false));
    assert.equal(await page.locator('#observations li').count(),0);
    assert.equal(await submit.isDisabled(),true);
    assert.equal(await page.getByText('old-response-marker').count(),0);
    await page.evaluate(()=>deliver(1,'2026-12-08'));
    await page.getByText('2026-12-08').waitFor();
    assert.equal(await page.locator('#observations li').count(),1);
    await submit.click();
    await page.waitForFunction(()=>requests.length===3);
    await page.locator('#mode').selectOption('field');
    await page.evaluate(()=>deliver(2,'2026-12-09'));
    assert.equal(await page.locator('#observations li').count(),0);
    assert.equal(await page.locator('#consent').isChecked(),false);
    assert.equal(await submit.isEnabled(),true);
    const outline = {type:'Polygon',coordinates:[[[44.268,15.422],[44.269,15.422],
      [44.269,15.423],[44.268,15.423],[44.268,15.422]]]};
    await page.locator('#file').setInputFiles({name:'example.geojson',
      mimeType:'application/geo+json',buffer:Buffer.from(JSON.stringify(outline))});
    await page.locator('#consent').check();
    await submit.click();
    await page.waitForFunction(()=>requests.length===4);
    await page.locator('#consent').uncheck();
    assert.equal(await page.evaluate(()=>requests[3].signal.aborted),true);
    await page.evaluate(()=>deliver(3,'2026-12-10'));
    assert.equal(await page.locator('#observations li').count(),0);
    await submit.click();
    assert.equal(await page.evaluate(()=>requests.length),4);
    assert.deepEqual(external,[]);
    console.log('PASS: date, mode and consent changes reject late replies at 320px');
  } finally {
    await browser.close();
  }
}
main().catch(error=>{console.error(error);process.exitCode=1;});

