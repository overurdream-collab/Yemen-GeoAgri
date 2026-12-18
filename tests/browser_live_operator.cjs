const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const origin=process.env.GEOAGRI_TEST_ORIGIN || 'http://127.0.0.1:18098';
assert.match(origin, /^http:\/\/(?:localhost|127\.0\.0\.1):[0-9]+$/);
(async()=>{
const browser=await chromium.launch(process.env.CHROMIUM_BIN?{executablePath:process.env.CHROMIUM_BIN}:{});
try{
const page=await browser.newPage({viewport:{width:320,height:812}});
const external=[];page.on('request',r=>{if(new URL(r.url()).origin!==origin)external.push(r.url());});
await page.goto(origin);
await page.selectOption('#mode','public-example');
await page.fill('#start','2026-12-05'); await page.fill('#end','2026-12-10');
const [response]=await Promise.all([page.waitForResponse('**/api/analyze',{timeout:180000}),page.locator('button[type=submit]').click()]);
const answer=await response.json();console.log(JSON.stringify({http:response.status(),request:response.request().postDataJSON(),answer}));
assert(response.ok());assert.equal(answer.study_kind,'public-example');
const known = {
  'S2C_T38PMC_20261205T074131_L2A': .2227390180878553,
  'S2B_T38PMC_20261210T074051_L2A': .22758212488902044,
};
const o=answer.observations.find(o=>o.status==='usable' && Object.hasOwn(known,o.scene_id));
assert(o && o.status==='usable' && o.valid_pixels===1077 && o.field_pixels===1077);
assert(Math.abs(o.median_ndvi-known[o.scene_id])<1e-8);
await page.getByText(o.scene_id,{exact:false}).waitFor();
const row=page.locator('#observations li').filter({hasText:o.scene_id});
assert.equal(await row.locator('meter').count(),1);
assert.match(await row.innerText(),/Contains modified Copernicus Sentinel data 2026/);
assert.match(await page.locator('#status').innerText(),/وليست تجربة على مزرعة/);
assert.equal(await page.locator('html').getAttribute('dir'),'rtl');
assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),320);
assert.deepEqual(external,[]);
console.log(JSON.stringify({viewport:320,rtl:true,external_browser_requests:0,result:await row.innerText()}));
}finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
