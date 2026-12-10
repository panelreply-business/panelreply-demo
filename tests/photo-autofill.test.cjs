'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { propose } = require('../workspace/photo-autofill.js');

function recognized(changes = {}) {
  return { partNumber: '00123', manufacturer: 'Sample Components', description: '',
    sourceImageId: '11111111-1111-4111-8111-111111111111', ...changes };
}
function catalog(changes = {}, extra = {}) {
  return { total: 1, candidates: [{ partNumber: '00123', manufacturer: 'Sample Components',
    description: 'Synthetic electrical component', sourceType: 'owner-uploaded',
    vendor: 'Synthetic Distributor', match: 'part_and_manufacturer', ...changes }], ...extra };
}
test('photo to row | exact verified identity only suggests catalog fields and remains unsaved and unreviewed', () => {
  const result = propose(recognized(), catalog());
  assert.equal(result.status, 'catalog_suggestion');
  assert.equal(result.row.partNumber, '00123');
  assert.equal(result.row.manufacturer, 'Sample Components');
  assert.equal(result.row.description, 'Synthetic electrical component');
  assert.equal(result.row.quantity, 1);
  assert.equal(result.row.reviewStatus, 'unreviewed');
  assert.match(result.row.notes, /Owner-uploaded catalog suggestion/);
});
test('photo to row | no catalog, unknown part and missing part number preserve OCR fields', () => {
  const input = recognized({ description: 'Description on the actual label' });
  for (const lookup of [null, { total: 0, candidates: [] }]) {
    const result = propose(input, lookup);
    assert.equal(result.row.description, input.description);
    assert.equal(result.row.reviewStatus, 'unreviewed');
    assert.equal(result.row.notes, '');
  }
  assert.equal(propose(recognized({ partNumber: '' }), catalog()).status, 'ocr_only');
});
test('photo to row | explicit manufacturer mismatch never assigns a different brand', () => {
  const result = propose(recognized(), catalog({ manufacturer: 'Other Brand', match: 'part_number_only' }));
  assert.equal(result.status, 'manufacturer_mismatch');
  assert.equal(result.row.manufacturer, 'Sample Components');
  assert.equal(result.row.description, '');
});
test('photo to row | a collision and a truncated result cannot select an arbitrary product', () => {
  const other = catalog().candidates[0];
  const ambiguous = propose(recognized({ manufacturer: '' }), catalog({}, {
    total: 2, candidates: [other, { ...other, manufacturer: 'Different Brand', match: 'part_number_only' }]
  }));
  assert.equal(ambiguous.status, 'ambiguous');
  assert.equal(ambiguous.row.manufacturer, '');
  assert.equal(propose(recognized(), catalog({}, { total: 30, candidates: catalog().candidates })).status, 'ambiguous');
});
test('photo to row | same product from two suppliers is one identity but still unreviewed', () => {
  const first = catalog().candidates[0];
  const choice = propose(recognized({ description: 'Label text should win' }), {
    total: 2, candidates: [first, { ...first, vendor: 'Another Supplier' }]
  });
  assert.equal(choice.status, 'catalog_suggestion');
  assert.equal(choice.row.description, 'Label text should win');
  assert.equal(choice.row.reviewStatus, 'unreviewed');
});
test('photo to row | malformed lookup and OCR data are rejected', () => {
  assert.throws(() => propose(null, catalog()));
  assert.throws(() => propose(recognized(), { total: 1, candidates: 'bad' }));
  assert.throws(() => propose(recognized(), { total: 0, candidates: catalog().candidates }));
});
test('photo to row | camera capture auto-fills while normal image upload keeps manual review', () => {
  const html = fs.readFileSync(path.join(__dirname, '../workspace/panels.html'), 'utf8');
  const script = fs.readFileSync(path.join(__dirname, '../workspace/panels.js'), 'utf8');
  assert.match(html, /id="panel-camera"[^>]*capture="environment"/);
  assert.match(html, /src="\/assets\/photo-autofill.js"/);
  assert.match(script, /autoSavedSource && operation\.autoFillRequested && ocrStatus\.available/);
  assert.match(script, /chooseSource\(\$\('panel-camera'\)\.files, \{ camera: true \}\)/);
  assert.match(script, /chooseSource\(\$\('panel-image'\)\.files\)/);
  assert.match(script, /autoFillRequested: selectedCameraPhoto/);
  assert.match(script, /Source image saved\. Select Extract text or Auto-fill part draft/);
  assert.match(script, /extractSource\(autoSavedSource, \{ autoFill: true \}\)/);
  assert.match(script, /'\/api\/vendor-catalog\/match'/);
  assert.match(script, /Auto-fill part draft/);
  assert.match(script, /reviewStatus: 'unreviewed'/);
  assert.match(script, /OCR unavailable on this host/);
});
