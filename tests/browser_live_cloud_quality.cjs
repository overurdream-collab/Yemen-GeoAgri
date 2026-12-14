'use strict';
// Opt-in; start app.py locally and allow it to read the public satellite catalog.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');

(async () => {
  const origin = process.env.GEOAGRI_TEST_ORIGIN || 'http://127.0.0.1:8080';
  assert.match(origin, /^http:\/\/127\.0\.0\.1:\d+$/);
  const browser = await chromium.launch(process.env.CHROMIUM_BIN
    ? { executablePath: process.env.CHROMIUM_BIN } : {});
  try {
    const page = await browser.newPage({ viewport: { width: 320, height: 800 } });
    const external = [];
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      external.push(route.request().url());
      return route.abort();
    });
    await page.goto(origin);
    const cases = [
      ['2026-11-10', 'S2B_T38PMC_20261110T073820_L2A', 0, false],
      ['2026-08-02', 'S2B_T38PMC_20260802T074356_L2A', 1077, true],
    ];
    for (const [date, scene, valid, usable] of cases) {
      await page.locator('#start').fill(date);
      await page.locator('#end').fill(date);
      const analyzed = page.waitForResponse(r => r.url() === origin + '/api/analyze', { timeout: 90000 });
      await page.locator('button[type=submit]').click();
      const response = await analyzed;
      assert.equal(response.status(), 200);
      const json = await response.json();
      assert.equal(json.study_kind, 'public-example');
      assert.equal(json.observations.length, 1);
      const [observation] = json.observations;
      assert.equal(observation.scene_id, scene);
      assert.equal(observation.valid_pixels, valid);
      assert.equal(observation.field_pixels, 1077);
      assert.equal(observation.status, usable ? 'usable' : 'insufficient_data');
      const row = page.locator('#observations li');
      await row.waitFor();
      assert.equal(await row.locator('meter').count(), usable ? 1 : 0);
      assert.match(await row.innerText(), usable ? /وسيط NDVI/ : /البيانات غير كافية/);
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      console.log(date, scene, valid, usable ? 'shown' : 'withheld');
    }
    assert.deepEqual(external, []);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
