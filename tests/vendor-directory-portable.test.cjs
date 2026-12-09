'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const directory = require('../workspace/us-electrical-vendors.json');
const { allowsProductRoute } = require('../workspace/products.cjs');

test('VENDOR_DIRECTORY.source | all 315 source entries retain their documented roles and links', () => {
  assert.equal(directory.format, 'panelreply-us-electrical-vendor-directory');
  assert.equal(directory.version, 1);
  assert.equal(directory.counts.total, 315);
  assert.equal(directory.counts.manufacturers, 265);
  assert.equal(directory.counts.suppliers, 50);
  assert.equal(directory.entries.length, 315);
  assert.equal(directory.scope.includes('No product SKUs'), true);
  const names = new Set(), roles = new Map(), categories = new Set();
  for (const [index, vendor] of directory.entries.entries()) {
    assert.deepEqual(Object.keys(vendor), ['id', 'name', 'role', 'category', 'sourceUrl']);
    assert.equal(vendor.id, index);
    assert.equal(typeof vendor.name, 'string');
    assert.ok(vendor.name.length > 0 && vendor.name.length <= 120);
    assert.ok(!names.has(vendor.name.toLocaleLowerCase()));
    names.add(vendor.name.toLocaleLowerCase());
    assert.ok(['Manufacturer or product brand', 'Supplier'].includes(vendor.role));
    assert.equal(typeof vendor.category, 'string');
    assert.ok(vendor.category.length > 0);
    assert.match(vendor.sourceUrl, /^https:\/\/[^\s]+$/);
    assert.equal(Object.hasOwn(vendor, 'partNumber'), false);
    assert.equal(Object.hasOwn(vendor, 'products'), false);
    categories.add(vendor.category);
    roles.set(vendor.role, (roles.get(vendor.role) || 0) + 1);
  }
  assert.equal(categories.size, 21);
  assert.equal(roles.get('Manufacturer or product brand'), 265);
  assert.equal(roles.get('Supplier'), 50);
  for (const name of ['Southwire', 'Graybar', 'Klein Tools', 'The Home Depot']) {
    assert.ok(directory.entries.some(vendor => vendor.name === name), name);
  }
});

test('VENDOR_DIRECTORY.routes | directory API and client are available only to Spreadsheet', () => {
  for (const route of ['/api/vendor-directory', '/assets/vendor-directory.js']) {
    assert.equal(allowsProductRoute('spreadsheet', route, 'GET'), true, route);
    assert.equal(allowsProductRoute('callback', route, 'GET'), false, route);
    assert.equal(allowsProductRoute('callback', route, 'POST'), false, route);
    assert.equal(allowsProductRoute('spreadsheet', route, 'POST'), false, route);
  }
});

test('VENDOR_DIRECTORY.UI | searchable vendor entries connect to editable Spreadsheet rows', () => {
  const html = fs.readFileSync(path.join(__dirname, '../workspace/panels.html'), 'utf8');
  const client = fs.readFileSync(path.join(__dirname, '../workspace/vendor-directory.js'), 'utf8');
  for (const id of ['electrical-vendor-directory', 'directory-search', 'directory-role',
    'directory-category', 'directory-part-row', 'directory-results', 'directory-more',
    'directory-status', 'directory-feedback']) {
    assert.ok(html.includes('id="' + id + '"'), id);
  }
  assert.ok(html.includes('src="/assets/vendor-directory.js"'));
  assert.ok(client.includes("entry.role === MANUFACTURER ? applyManufacturer(entry) : addSupplierNote(entry)"));
  assert.ok(client.includes("man.dispatchEvent(new Event('input', { bubbles: true }))"));
  assert.ok(client.includes("notes.dispatchEvent(new Event('input', { bubbles: true }))"));
  assert.ok(client.includes('manufacturerAutocomplete()'));
  assert.equal(client.includes('.innerHTML'), false);
});
