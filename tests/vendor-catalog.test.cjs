'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { importVendor, read, summary, searchCatalog, cleanImport } = require('../workspace/vendor-catalog.cjs');

function fixture(t) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-catalog-'));
  fs.chmodSync(root, 0o700);
  const filename = path.join(root, 'workspace.sqlite');
  fs.writeFileSync(filename, '', { mode: 0o600 });
  const store = { filename };
  const actor = { id: crypto.randomUUID(), businessId: crypto.randomUUID() };
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  return { root, store, actor };
}
function upload(expectedRevision = 0, changes = {}) {
  return { vendor: 'Approved Supplier A', sourceUrl: 'https://supplier.example.test/catalog',
    expectedRevision, products: [
      { partNumber: '00123', manufacturer: 'Fixture Electric', description: 'Synthetic component' },
      { partNumber: 'PN-200', manufacturer: 'Fixture Electric', description: 'Synthetic enclosure' }
    ], ...changes };
}
test('catalog import persists privately per business and preserves leading-zero part numbers', t => {
  const f = fixture(t);
  assert.equal(summary(read(f.store, f.actor)).totalProducts, 0);
  const imported = importVendor(f.store, f.actor, upload());
  assert.equal(imported.revision, 1); assert.equal(imported.totalProducts, 2);
  assert.equal(imported.vendors[0].sourceType, 'owner-uploaded');
  const files = fs.readdirSync(f.root).filter(v => v.startsWith('vendor-catalog-'));
  assert.equal(files.length, 1);
  assert.equal(fs.statSync(path.join(f.root, files[0])).mode & 0o777, 0o600);
  assert.equal(summary(read(f.store, f.actor)).revision, 1);
  const found = searchCatalog(f.store, f.actor, { partNumber: '00123', manufacturer: 'fixture electric' });
  assert.equal(found.total, 1);
  assert.equal(found.candidates[0].partNumber, '00123');
  assert.equal(found.candidates[0].match, 'part_and_manufacturer');
  assert.equal(found.candidates[0].description, 'Synthetic component');
});
test('ambiguous vendor matches remain separate and owner selects rather than silently merging', t => {
  const f = fixture(t);
  importVendor(f.store, f.actor, upload());
  importVendor(f.store, f.actor, { vendor: 'Other Supplier', sourceUrl: '', expectedRevision: 1, products: [
    { partNumber: '00123', manufacturer: 'Other Electric', description: 'Different item' }
  ] });
  const result = searchCatalog(f.store, f.actor, { partNumber: '00123', manufacturer: 'Fixture Electric' });
  assert.equal(result.total, 2);
  assert.equal(result.candidates[0].manufacturer, 'Fixture Electric');
  assert.equal(result.candidates[0].match, 'part_and_manufacturer');
  assert.equal(result.candidates[1].match, 'part_number_only');
});
test('unknown products stay unknown and vendor data is not generated', t => {
  const f = fixture(t);
  importVendor(f.store, f.actor, upload());
  const outcome = searchCatalog(f.store, f.actor, { partNumber: 'NOT-IN-CATALOG', manufacturer: '' });
  assert.equal(outcome.total, 0); assert.deepEqual(outcome.candidates, []);
  assert.match(outcome.guidance, /No matching catalog part/);
});
test('catalogs are isolated by business even with the same storage root', t => {
  const f = fixture(t);
  importVendor(f.store, f.actor, upload());
  const other = { id: crypto.randomUUID(), businessId: crypto.randomUUID() };
  assert.equal(summary(read(f.store, other)).totalProducts, 0);
  assert.equal(searchCatalog(f.store, other, { partNumber: '00123', manufacturer: '' }).total, 0);
});
test('invalid, duplicate, stale and untrusted imports do not replace earlier catalog bytes', t => {
  const f = fixture(t);
  importVendor(f.store, f.actor, upload());
  const original = fs.readFileSync(path.join(f.root, fs.readdirSync(f.root).find(v => v.startsWith('vendor-catalog-'))));
  const cases = [
    upload(0), upload(1, { sourceUrl: 'http://example.test' }),
    upload(1, { products: [upload().products[0], upload().products[0]] }),
    upload(1, { products: [{ partNumber: '', manufacturer: 'ACME', description: '' }] }),
    upload(1, { products: [] }),
    upload(1, { vendor: 'Bad\nVendor' })
  ];
  for (const input of cases) assert.throws(() => importVendor(f.store, f.actor, input));
  assert.deepEqual(fs.readFileSync(path.join(f.root, fs.readdirSync(f.root).find(v => v.startsWith('vendor-catalog-')))), original);
  assert.equal(summary(read(f.store, f.actor)).revision, 1);
});
test('exact product record schema prevents extra fields and guessed values', () => {
  assert.throws(() => cleanImport(upload(0, {
    products: [{ partNumber: 'ABC', manufacturer: 'Fixture Electric', description: '', guessedPrice: 42 }]
  })));
  assert.throws(() => cleanImport(upload(0, { extraField: true })));
});
