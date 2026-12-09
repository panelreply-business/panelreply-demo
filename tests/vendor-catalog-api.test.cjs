'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const crypto = require('node:crypto');
const { Readable } = require('node:stream');
const { EventEmitter } = require('node:events');
const { openProductStore } = require('../workspace/products.cjs');
const { hashPassword } = require('../workspace/auth.cjs');
const { createWorkspaceApp } = require('../workspace/api.cjs');
const ORIGIN = 'https://owner-test.example.test';
const PASSWORD = 'Synthetic vendor catalog password 2026!';
const ITEM = { vendor: 'Fictional Supplier', sourceUrl: 'https://example.test/catalog', expectedRevision: 0,
  products: [{ partNumber: '00123', manufacturer: 'Fixture Electric', description: 'Synthetic item only' }] };

async function fixture(t, product = 'spreadsheet') {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-vendor-api-'));
  const dataDir = path.join(root, product);
  const store = openProductStore({ product, dataDir });
  const owner = store.createBusinessOwner({ businessName: 'Fixture Business', username: 'synthetic@example.test',
    passwordHash: await hashPassword(PASSWORD) });
  const app = createWorkspaceApp({ store, origin: ORIGIN, product });
  t.after(() => { app.close(); store.close(); fs.rmSync(root, { recursive: true, force: true }); });
  return { app, store, owner, product };
}
async function call(app, { url = '/api/vendor-catalog', method = 'GET', input, headers = {} } = {}) {
  const req = Readable.from(input === undefined ? [] : [JSON.stringify(input)]);
  req.method = method; req.url = url; req.socket = { remoteAddress: '127.0.0.1' };
  req.headers = { host: new URL(ORIGIN).host, origin: ORIGIN, 'content-type': 'application/json', ...headers };
  const res = new EventEmitter(); res.writableEnded = false; res.destroyed = false;
  res.writeHead = (status, values) => { res.status = status; res.headers = values; };
  res.end = value => { res.bytes = value === undefined ? Buffer.alloc(0) : Buffer.isBuffer(value) ? value : Buffer.from(String(value)); res.writableEnded = true; };
  await app.handler(req, res);
  const text = res.bytes.toString('utf8');
  return { status: res.status, headers: res.headers, bytes: res.bytes, body: text && res.headers?.['Content-Type']?.startsWith('application/json') ? JSON.parse(text) : text };
}
async function signed(f) {
  const result = await call(f.app, { url: '/api/login', method: 'POST', input: { username: f.owner.username, password: PASSWORD } });
  assert.equal(result.status, 200, JSON.stringify(result.body));
  return { cookie: result.headers['Set-Cookie'].split(';')[0], 'x-csrf-token': result.body.csrfToken };
}
test('vendor API imports only authenticated owner data and returns exact part candidates', async t => {
  const f = await fixture(t); const headers = await signed(f);
  assert.equal((await call(f.app)).status, 401);
  const before = await call(f.app, { headers }); assert.equal(before.status, 200);
  assert.equal(before.body.totalProducts, 0);
  const added = await call(f.app, { headers, method: 'POST', url: '/api/vendor-catalog/import', input: ITEM });
  assert.equal(added.status, 200, JSON.stringify(added.body));
  assert.equal(added.body.revision, 1);
  assert.equal((await call(f.app, { headers })).body.totalProducts, 1);
  const matched = await call(f.app, { headers, method: 'POST', url: '/api/vendor-catalog/match',
    input: { partNumber: '00123', manufacturer: 'Fixture Electric' } });
  assert.equal(matched.status, 200);
  assert.equal(matched.body.candidates[0].partNumber, '00123');
  assert.equal(matched.body.candidates[0].match, 'part_and_manufacturer');
  assert.equal(matched.body.candidates[0].sourceType, 'owner-uploaded');
  const file = fs.readdirSync(path.dirname(f.store.filename)).find(n => n.startsWith('vendor-catalog-'));
  assert.ok(file); assert.equal(fs.statSync(path.join(path.dirname(f.store.filename), file)).mode & 0o777, 0o600);
});
test('wrong origins, bad CSRF, stale catalog revisions and unknown parts leave data unchanged', async t => {
  const f = await fixture(t); const headers = await signed(f);
  assert.equal((await call(f.app, { headers: { ...headers, origin: 'https://evil.example.test' },
    url: '/api/vendor-catalog/import', method: 'POST', input: ITEM })).status, 403);
  assert.equal((await call(f.app, { headers: { ...headers, 'x-csrf-token': 'wrong' },
    url: '/api/vendor-catalog/import', method: 'POST', input: ITEM })).status, 403);
  assert.equal((await call(f.app, { headers, url: '/api/vendor-catalog/import', method: 'POST', input: ITEM })).status, 200);
  assert.equal((await call(f.app, { headers, url: '/api/vendor-catalog/import', method: 'POST', input: ITEM })).status, 409);
  const found = await call(f.app, { headers, url: '/api/vendor-catalog/match', method: 'POST',
    input: { partNumber: 'ABSENT', manufacturer: '' } });
  assert.equal(found.status, 200); assert.equal(found.body.total, 0);
  assert.equal((await call(f.app, { headers })).body.revision, 1);
});
test('callback product denies catalog routes before accepting a body', async t => {
  const f = await fixture(t, 'callback'); const headers = await signed(f);
  for (const [url, method] of [['/api/vendor-catalog', 'GET'], ['/api/vendor-catalog/import', 'POST'],
    ['/api/vendor-catalog/match', 'POST'], ['/assets/vendor-catalog-client.js', 'GET']]) {
    const result = await call(f.app, { url, method, headers, input: ITEM });
    assert.equal(result.status, 404, url);
  }
});
