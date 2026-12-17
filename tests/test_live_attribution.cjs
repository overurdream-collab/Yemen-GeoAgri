'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const nodes = new Map();
function element() {
  return {value: 'public-example', children: [], handlers: {}, querySelector: element,
    addEventListener(event, fn) { this.handlers[event] = fn; },
    append(...args) { this.children.push(...args); },
    replaceChildren() { this.children = []; },
    setAttribute() {}};
}
const document = {
  getElementById(id) {
    if (!nodes.has(id)) nodes.set(id, element());
    return nodes.get(id);
  },
  createElement: element,
};
let reply;
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../web/app.js'), 'utf8'),
  {document, AbortController, fetch: async () => reply});
const observation = (date, datetime, extra) => ({
  date, datetime, source: 'Sentinel-2 L2A / Earth Search', status: 'insufficient_data',
  median_ndvi: null, coverage: .1, valid_pixels: 10, field_pixels: 100, ...extra,
});
async function credits(observations, mode='live', ok=true) {
  reply = {ok, json: async () => ({observations, mode, error: 'failed'})};
  await nodes.get('study').handlers.submit({preventDefault() {}});
  return nodes.get('observations').children.flatMap(row => row.children)
    .filter(node => node.className === 'sentinel-attribution')
    .map(node => [node.textContent, node.lang, node.dir]);
}
(async () => {
  // Real public archive stores observations; pipeline.run adds the live envelope.
  const archive = JSON.parse(fs.readFileSync(path.join(__dirname,
    '../docs/evidence/YEMEN_LIVE_CALIBRATION_RESULTS.json'), 'utf8')).public_example.observations;
  assert.equal(archive.length, 3);
  assert.deepEqual(await credits(archive), Array.from({length: 3}, () =>
    ['Contains modified Copernicus Sentinel data 2026.', 'en', 'ltr']));
  const good = observation('2025-12-31','2026-01-01T00:30:00+01:00');
  assert.deepEqual(await credits([good, observation('2026-01-01','2026-01-01T00:10:00Z')]), [
    ['Contains modified Copernicus Sentinel data 2025.', 'en', 'ltr'],
    ['Contains modified Copernicus Sentinel data 2026.', 'en', 'ltr'],
  ]);
  assert.deepEqual(await credits([
    observation('2026-02-30','2026-02-30T12:00:00Z'),
    observation('2026-01-01','2025-01-01T00:00:00Z'),
    observation('2026-01-01','2026-01-01T00:00:00'),
    observation('2026-01-01','2026-01-01T00:00:00Z',{source:'Synthetic'}),
  ]), []);
  assert.deepEqual(await credits([good],'fixture'), []);
  assert.deepEqual(await credits([]), []);
  assert.deepEqual(await credits([good],'live',false), []);
  console.log('Live Sentinel attribution positive, UTC rollover, malformed, synthetic, empty, and error checks passed.');
})().catch(error => { console.error(error); process.exitCode = 1; });
