'use strict';
// Run with Playwright/Chromium installed: node tests/browser_field_quality.cjs
const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('playwright');

const source = 'Synthetic quality acceptance';
const make = (id, date, valid, total, coverage, lowPixels, lowCoverage, median) => ({
  scene_id: id, date, source, valid_pixels: valid, field_pixels: total,
  coverage, median_ndvi: median,
  status: median === null ? 'insufficient_data' : 'usable',
  quality: {
    minimum_valid_pixels: 30, minimum_coverage: .7,
    below_minimum_pixels: lowPixels, below_minimum_coverage: lowCoverage,
  }
});
const observations = [
  make('JUST-BELOW', '2026-01-01', 2102, 3003, .7, false, true, null),
  make('EXACT-CUTOFF', '2026-01-02', 35, 50, .7, false, false, .5),
  make('SMALL-FIELD', '2026-01-03', 28, 28, 1, true, false, null),
];
const assets = {
  '/': ['index.html', 'text/html'],
  '/app.js': ['app.js', 'text/javascript'],
  '/style.css': ['style.css', 'text/css'],
};

async function checkQuality(readAsset) {
  const server = http.createServer((req, res) => {
    if (req.method === 'POST' && req.url === '/api/analyze') {
      req.resume();
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      return res.end(JSON.stringify({
        observations, study_kind: 'public-example', usable_dates: 1, target_usable_dates: 3
      }));
    }
    const asset = assets[req.url];
    if (!asset) {
      res.statusCode = 404;
      return res.end();
    }
    res.setHeader('Content-Type', asset[1] + '; charset=utf-8');
    res.end(readAsset(asset[0]));
  });
  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', resolve);
  });
  let browser;
  try {
    const origin = 'http://127.0.0.1:' + server.address().port;
    browser = await chromium.launch(process.env.CHROMIUM_BIN
      ? { executablePath: process.env.CHROMIUM_BIN } : {});
    const page = await browser.newPage({ viewport: { width: 320, height: 800 } });
    const external = [];
    const pageErrors = [];
    page.on('pageerror', e => pageErrors.push(e.message));
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    await page.goto(origin);
    await page.locator('button[type=submit]').click();
    const rows = page.locator('#observations li');
    await rows.nth(2).waitFor();
    assert.equal(await rows.count(), 3);
    assert.equal(await page.locator('html').getAttribute('lang'), 'ar');
    assert.equal(await page.locator('html').getAttribute('dir'), 'rtl');
    const actualDir = await rows.nth(0).evaluate(el => getComputedStyle(el).direction);
    assert.equal(actualDir, 'rtl');
    assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    const num = new Intl.NumberFormat('ar-YE', { maximumFractionDigits: 3 });
    const checks = [
      ['أقل من ' + num.format(70) + '٪ صالح', num.format(2102) + ' من ' + num.format(3003), 0],
      [num.format(70) + '٪ صالح', num.format(35) + ' من ' + num.format(50), 1],
      [num.format(100) + '٪ صالح', num.format(28) + ' من ' + num.format(28), 0]
    ];
    for (const [i, [coverage, counts, meters]] of checks.entries()) {
      const row = rows.nth(i);
      const label = await row.locator('p').nth(1).innerText();
      assert.equal(label, 'داخل المنطقة: ' + coverage + ' (' + counts + ' بكسل)');
      assert.equal(await row.locator('meter').count(), meters);
      if (!meters) assert.match(await row.innerText(), /البيانات غير كافية/);
      if (i === 2) assert((await row.innerText()).includes('الحد الأدنى ' + num.format(30) + ' بكسل صالح'));
      console.log(label);
    }
    assert.deepEqual(external, []);
    assert.deepEqual(pageErrors, []);
  } finally {
    if (browser) await browser.close();
    await new Promise(resolve => server.close(resolve));
  }
}

module.exports = checkQuality;
if (require.main === module) {
  checkQuality(name => fs.readFileSync(path.join(__dirname, '..', 'web', name))).catch(err => {
    console.error(err);
    process.exitCode = 1;
  });
}
