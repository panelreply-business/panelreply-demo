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
const { manifest } = require('../workspace/pwa.cjs');
const ORIGIN = 'https://owner-test.example.test';
const PASSWORD = 'Synthetic separate PWA owner password 2026!';

function pngDimensions(buffer) {
  assert.deepEqual([...buffer.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.equal(buffer.subarray(12, 16).toString(), 'IHDR');
  return [buffer.readUInt32BE(16), buffer.readUInt32BE(20), buffer[24], buffer[25]];
}

async function fixture(t, product) {
  const base = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-pwa-'));
  const store = openProductStore({ product, dataDir: path.join(base, product) });
  const owner = store.createBusinessOwner({
    businessName: 'Synthetic PWA Test', username: product + '-owner@example.test', passwordHash: await hashPassword(PASSWORD)
  });
  const app = createWorkspaceApp({ store, origin: ORIGIN, product, runtimeMode: 'owner-test' });
  t.after(() => { app.close(); store.close(); fs.rmSync(base, { recursive: true, force: true }); });
  return { app, owner };
}

async function request(app, url, method = 'GET', headers = {}) {
  const req = Readable.from([]); req.method = method; req.url = url;
  req.headers = { host: 'owner-test.example.test', ...headers };
  req.socket = { remoteAddress: '127.0.0.1' };
  const res = new EventEmitter();
  res.writableEnded = false; res.destroyed = false;
  res.writeHead = (status, h) => { res.status = status; res.headers = h; };
  res.end = value => { res.body = value === undefined ? Buffer.alloc(0) : Buffer.isBuffer(value) ? value : Buffer.from(String(value)); res.writableEnded = true; };
  await app.handler(req, res);
  return { status: res.status, headers: res.headers, body: res.body };
}

for (const product of ['callback', 'spreadsheet']) {
  test('PWA.' + product + '.hosted-http | unauthenticated install assets never expose owner records', async t => {
    const f = await fixture(t, product);
    const data = await request(f.app, '/api/session');
    assert.equal(data.status, 401);
    const page = await request(f.app, product === 'callback' ? '/' : '/panels');
    assert.equal(page.status, 303);
    assert.equal(page.headers.Location, '/login');
    const loginPage = await request(f.app, '/login');
    assert.equal(loginPage.status, 200);
    assert.match(loginPage.headers['Content-Security-Policy'], /manifest-src 'self'/);
    assert.match(loginPage.headers['Content-Security-Policy'], /worker-src 'self'/);
    const manifestResponse = await request(f.app, '/app.webmanifest');
    assert.equal(manifestResponse.status, 200);
    assert.match(manifestResponse.headers['Content-Type'], /^application\/manifest\+json/);
    assert.equal(manifestResponse.headers['Cache-Control'], 'no-store');
    assert.equal(manifestResponse.headers['Content-Length'], manifestResponse.body.length);
    assert.deepEqual(JSON.parse(manifestResponse.body.toString()), manifest(product));
    assert.equal((await request(f.app, '/app.webmanifest', 'HEAD')).body.length, 0);
    for (const [route, size] of [['/app-icon-192.png', 192], ['/app-icon-512.png', 512], ['/apple-touch-icon.png', 180]]) {
      const response = await request(f.app, route);
      assert.equal(response.status, 200, route);
      assert.equal(response.headers['Content-Type'], 'image/png');
      assert.deepEqual(pngDimensions(response.body), [size, size, 1, 3]);
      assert.equal(response.headers['Cache-Control'], 'no-store');
    }
    const sw = await request(f.app, '/service-worker.js');
    assert.equal(sw.status, 200);
    assert.match(sw.headers['Content-Type'], /application\/javascript/);
    assert.match(sw.body.toString(), /event\.respondWith\(fetch\(event\.request\)\)/);
    assert.equal((await request(f.app, '/assets/pwa-install.js')).status, 200);
    const otherPage = product === 'callback' ? '/panels' : '/preview';
    assert.equal((await request(f.app, otherPage)).status, 404);
  });
}

