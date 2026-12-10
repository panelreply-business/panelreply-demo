'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { Readable } = require('node:stream');
const { EventEmitter } = require('node:events');
const { openProductStore } = require('../workspace/products.cjs');
const { createWorkspaceApp } = require('../workspace/api.cjs');
const { hashPassword } = require('../workspace/auth.cjs');
const ORIGIN = 'http://127.0.0.1:10001';
const PASSWORD = 'Synthetic vendor directory password 2026!';

async function fixture(t, product) {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-vendors-'));
  const dataDir = path.join(base, product);
  const store = openProductStore({ product, dataDir });
  const owner = store.createBusinessOwner({
    businessName: 'Synthetic Vendor Directory Business', username: product + '-tester@example.test',
    passwordHash: await hashPassword(PASSWORD)
  });
  const app = createWorkspaceApp({ store, origin: ORIGIN, product });
  t.after(() => { app.close(); store.close(); fs.rmSync(base, { recursive: true, force: true }); });
  return { app, owner };
}
async function request(app, { method = 'GET', url = '/api/vendor-directory', input, headers = {} } = {}) {
  const req = Readable.from(input === undefined ? [] : [JSON.stringify(input)]);
  req.method = method; req.url = url;
  req.socket = { remoteAddress: '127.0.0.1' };
  req.headers = { host: new URL(ORIGIN).host, origin: ORIGIN, 'content-type': 'application/json', ...headers };
  const res = new EventEmitter();
  res.writableEnded = false; res.destroyed = false;
  res.writeHead = (status, values) => { res.status = status; res.headers = values; };
  res.end = value => {
    res.bytes = value === undefined ? Buffer.alloc(0) : Buffer.isBuffer(value) ? Buffer.from(value) : Buffer.from(String(value));
    res.writableEnded = true;
  };
  await app.handler(req, res);
  const contents = res.bytes?.toString('utf8') || '';
  return { status: res.status, headers: res.headers,
    body: contents && res.headers?.['Content-Type']?.startsWith('application/json') ? JSON.parse(contents) : contents };
}
async function signIn(f) {
  const login = await request(f.app, { method: 'POST', url: '/api/login',
    input: { username: f.owner.username, password: PASSWORD } });
  assert.equal(login.status, 200, JSON.stringify(login.body));
  return { cookie: login.headers['Set-Cookie'].split(';')[0], 'x-csrf-token': login.body.csrfToken };
}
test('VENDOR_DIRECTORY.api | anonymous requests denied and signed-in Spreadsheet returns all 315', async t => {
  const f = await fixture(t, 'spreadsheet');
  assert.equal((await request(f.app)).status, 401);
  const headers = await signIn(f);
  const result = await request(f.app, { headers });
  assert.equal(result.status, 200);
  assert.equal(result.body.entries.length, 315);
  assert.equal(result.body.counts.manufacturers, 265);
  assert.equal(result.body.counts.suppliers, 50);
  assert.equal(result.headers['Cache-Control'], 'no-store');
  const asset = await request(f.app, { headers, url: '/assets/vendor-directory.js' });
  assert.equal(asset.status, 200);
  assert.equal(asset.headers['Content-Type'], 'application/javascript; charset=utf-8');
});
test('VENDOR_DIRECTORY.api.callback | Callback denies directory and script with or without sign-in', async t => {
  const f = await fixture(t, 'callback');
  assert.equal((await request(f.app)).status, 404);
  const headers = await signIn(f);
  assert.equal((await request(f.app, { headers })).status, 404);
  assert.equal((await request(f.app, { headers, url: '/assets/vendor-directory.js' })).status, 404);
});
