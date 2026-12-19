#!/usr/bin/env node
// Offline gate for two named, fixed PUBLIC educational evidence files.
// Run: node tests/recent_public_evidence.cjs
// No external connections; never point this gate at a private field.
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const dir = path.join(__dirname, '../docs/evidence');
const notes = fs.readFileSync(path.join(dir, 'YEMEN_RECENT_OBSERVATIONS_DEC19_AR.md'), 'utf8');
const raw = JSON.parse(fs.readFileSync(path.join(dir, 'YEMEN_RECENT_COMMON_PIXELS_DEC19.json'), 'utf8'));

function audit(notes, paired) {
  assert.ok(notes.includes('عينة') || notes.includes('رصد يمني عام'));
  const rows = [...notes.matchAll(/^\|\s*(\d{4}-\d{2}-\d{2})\s*\|\s*\x60(S2[ABC]_T38PMC_(\d{8})T\d{6}_L2A)\x60\s*\|\s*(-?\d+\.\d+)\s*\|$/gm)];
  assert.equal(rows.length, 2, 'Expected exactly two public scene rows');
  for (const [, date, , stamp, median] of rows) {
    assert.equal(date.replaceAll('-', ''), stamp, 'Scene acquisition date mismatch');
    assert.ok(Number.isFinite(Number(median)) && Math.abs(Number(median)) <= 1);
  }
  assert.ok(rows[0][1] < rows[1][1], 'Scene dates must be distinct and ascending');
  assert.deepEqual(Object.keys(paired).sort(), [
    'common_pixels', 'current_scene', 'field_pixels', 'median_pixel_delta_ndvi',
    'previous_scene', 'status',
  ], 'Unexpected paired-evidence schema');
  assert.equal(paired.previous_scene, rows[0][2]);
  assert.equal(paired.current_scene, rows[1][2]);
  assert.equal(paired.status, 'comparable');
  const coverage = notes.match(/([٠-٩٬]+)\s*\/\s*([٠-٩٬]+)\s*بكسل/);
  assert.ok(coverage, 'Coverage missing in independent scene note');
  const number = s => Number(s.replaceAll('٬', '').replace(/[٠-٩]/g, d => String(d.charCodeAt(0)-0x660)));
  const valid = number(coverage[1]);
  const total = number(coverage[2]);
  assert.ok(Number.isSafeInteger(total) && total > 0 && total <= 1_000_000);
  assert.ok(Number.isSafeInteger(valid) && valid >= 30 && valid <= total);
  assert.equal(paired.field_pixels, total);
  assert.ok(Number.isSafeInteger(paired.common_pixels) && paired.common_pixels >= 30);
  assert.ok(paired.common_pixels <= valid);
  assert.ok(paired.common_pixels * 10 >= total * 7, 'Paired coverage below 70%');
  const pairedDelta = paired.median_pixel_delta_ndvi;
  assert.ok(Number.isFinite(pairedDelta) && Math.abs(pairedDelta) <= 2);
  const differenceOfMedians = Number(rows[1][4]) - Number(rows[0][4]);
  // This particular known pair demonstrably distinguishes the two quantities.
  assert.ok(Math.abs(pairedDelta - differenceOfMedians) > .001, 'Paired delta replaced by subtraction of scene medians');
  return {sceneCount: rows.length, total, common: paired.common_pixels, pairedDelta, differenceOfMedians};
}

const summary = audit(notes, raw);
const mutate = [
  [notes.replace('2026-12-15 |', '2026-12-16 |'), raw],
  [notes, {...raw, previous_scene: raw.current_scene, current_scene: raw.previous_scene}],
  [notes, {...raw, common_pixels: 28}],
  [notes, {...raw, common_pixels: 1000, field_pixels: 1500}],
  [notes, {...raw, median_pixel_delta_ndvi: summary.differenceOfMedians}],
  [notes, {...raw, field_id: 'synthetic-private-marker'}],
  [notes, {...raw, common_pixels: summary.total + 1}],
  [notes, {...raw, common_pixels: Math.ceil(summary.total * .7) - 1}],
  [notes, {...raw, median_pixel_delta_ndvi: NaN}],
];
for (const [notes, data] of mutate) assert.throws(() => audit(notes, data));
console.log(JSON.stringify({...summary, negativeChecks: mutate.length, scope: 'fixed-public-archive-only'}));
