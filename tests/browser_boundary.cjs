// Run with Node and Playwright installed, against the local Python pilot.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const origin = process.env.GEOAGRI_TEST_ORIGIN || 'http://127.0.0.1:8080';
const ring = [[44.100,15.100],[44.110,15.100],[44.110,15.110],[44.100,15.110],[44.100,15.100]];
const hole = [[44.102,15.102],[44.104,15.102],[44.104,15.104],[44.102,15.104],[44.102,15.102]];
const geometry = {type:'Polygon', coordinates:[ring,hole]};
const second = ring.map(([x,y])=>[x + .03,y]);
const multi = {type:'MultiPolygon', coordinates:[[ring,hole],[second]]};
const input = (value) => ({name:'synthetic.geojson', mimeType:'application/geo+json', buffer:Buffer.from(JSON.stringify(value))});
(async () => {
  const browser = await chromium.launch(process.env.CHROMIUM_BIN ? {executablePath:process.env.CHROMIUM_BIN} : {});
  try {
    const page = await browser.newPage({viewport:{width:320,height:800}});
    const posts = [];
    const external = [];
    page.on('request', r => { if (new URL(r.url()).origin !== origin) external.push(r.url()); });
    await page.route('**/api/analyze', async route => {
      posts.push(route.request().postDataJSON());
      await route.fulfill({json:{observations:[]}});
    });
    await page.goto(origin);
    await page.selectOption('#mode', 'field');
    const consent = page.locator('#consent');
    const file = page.locator('#file');
    const preview = page.locator('#boundary-preview');
    const submit = page.locator('button[type=submit]');
    assert(await consent.isDisabled());
    await file.setInputFiles(input({type:'Feature',geometry,properties:{privateLabel:'not needed'}}));
    await preview.waitFor({state:'visible'});
    assert.equal((await page.locator('#boundary-path').getAttribute('d')).match(/M/g).length,2);
    assert(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth));
    await submit.click();
    assert.match(await page.locator('#status').innerText(), /أكّد/);
    assert.equal(posts.length,0);
    await consent.check();
    await file.setInputFiles(input(multi));
    await page.waitForFunction(()=>document.querySelector('#boundary-path').getAttribute('d')?.match(/M/g)?.length === 3);
    assert.equal(await consent.isChecked(),false);
    assert.equal(posts.length,0);
    await consent.check();
    await Promise.all([page.waitForResponse(r=>r.url().endsWith('/api/analyze')),submit.click()]);
    assert.equal(posts.length,1);
    assert.deepEqual(posts[0].geojson,multi);
    assert.equal(posts[0].consent,true);
    await file.setInputFiles(input({type:'Polygon',coordinates:[ring.map(([x,y])=>[y,x])]}));
    await preview.waitFor({state:'hidden'});
    await page.waitForFunction(()=>document.querySelector('#boundary-status').textContent.includes('لا يمكن'));
    assert(await consent.isDisabled());
    assert.equal(posts.length,1);
    const crs = {type:'name',properties:{name:'EPSG:4267'}};
    for (const value of [{...geometry,crs}, {type:'Feature',geometry,crs},
                         {type:'Feature',geometry:{...geometry,crs}}]) {
      await file.setInputFiles(input(value));
      await page.getByText(/RFC 7946/).waitFor();
      assert(await preview.isHidden());
      assert(await consent.isDisabled());
      await submit.click();
      assert.equal(posts.length,1);
    }
    const crossing = [ring[0],ring[2],ring[3],[44.108,15.100],ring[0]];
    await file.setInputFiles(input({type:'Polygon', coordinates:[crossing]}));
    await page.getByText(/تتقاطع بعض أضلاع الحدود/).waitFor({timeout:3000});
    assert(await preview.isHidden());
    assert(await consent.isDisabled());
    await submit.click();
    assert.equal(posts.length,1);
    assert.deepEqual(external,[]);
    console.log('PASS: 320px layout, SVG polygon/hole and multipolygon, no pre-consent request, replacement resets consent, exact approved geometry, invalid axes, no external browser requests');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exitCode=1;});
