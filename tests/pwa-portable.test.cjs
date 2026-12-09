'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { appInfo, manifest, iconFile } = require('../workspace/pwa.cjs');
const { productDefinition, allowsProductRoute } = require('../workspace/products.cjs');
const { renderProductHtml } = require('../workspace/product-ui.cjs');
const ROOT = path.resolve(__dirname, '..');
const PWA_ROUTES = ['/app.webmanifest', '/service-worker.js', '/app-icon-192.png', '/app-icon-512.png', '/apple-touch-icon.png', '/assets/pwa-install.js'];

function pngDimensions(buffer) {
  assert.deepEqual([...buffer.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.equal(buffer.subarray(12, 16).toString(), 'IHDR');
  return [buffer.readUInt32BE(16), buffer.readUInt32BE(20), buffer[24], buffer[25]];
}

for (const product of ['callback', 'spreadsheet']) {
  test('PWA.' + product + '.manifest | independent install identity and online-only entrypoint', () => {
    const value = manifest(product), app = appInfo(product);
    assert.equal(value.id, app.id);
    assert.equal(value.name, app.name);
    assert.equal(value.short_name, app.short_name);
    assert.equal(value.start_url, productDefinition(product).homePath);
    assert.equal(value.scope, '/');
    assert.equal(value.display, 'standalone');
    assert.equal(value.background_color, '#08121f');
    assert.equal(value.theme_color, '#08121f');
    assert.equal(value.prefer_related_applications, false);
    assert.deepEqual(value.icons.map(i => i.sizes), ['192x192', '512x512']);
    assert.ok(value.icons.every(i => i.type === 'image/png' && i.purpose === 'any'));
    assert.equal(Object.hasOwn(value, 'related_applications'), false);
  });
  test('PWA.' + product + '.icons | binary 180, 192, and 512 pixel image files are valid and distinct', () => {
    for (const size of [180, 192, 512]) {
      const buffer = fs.readFileSync(path.join(ROOT, iconFile(product, size)));
      assert.deepEqual(pngDimensions(buffer), [size, size, 1, 3]);
      assert.ok(buffer.length > 2000 && buffer.length < 50000);
    }
    const other = product === 'callback' ? 'spreadsheet' : 'callback';
    assert.notEqual(
      crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT, iconFile(product, 192)))).digest('hex'),
      crypto.createHash('sha256').update(fs.readFileSync(path.join(ROOT, iconFile(other, 192)))).digest('hex')
    );
  });
  test('PWA.' + product + '.template | every product page uses the same manifest and has install help on login', () => {
    const pages = product === 'callback' ? ['login', 'index', 'preview'] : ['login', 'panels'];
    for (const page of pages) {
      const html = fs.readFileSync(path.join(ROOT, 'workspace', page + '.html'), 'utf8');
      const result = renderProductHtml(html, { id: product });
      assert.match(result, /rel="manifest" href="\/app.webmanifest"/);
      assert.match(result, /rel="apple-touch-icon" sizes="180x180" href="\/apple-touch-icon.png"/);
      assert.match(result, /src="\/assets\/pwa-install.js"/);
      assert.match(result, new RegExp('name="apple-mobile-web-app-title" content="' + appInfo(product).name + '"'));
      assert.match(result, new RegExp('data-product-id="' + product + '"'));
      if (page === 'login') {
        assert.match(result, /id="pwa-install-help"/);
        assert.match(result, /id="pwa-install-button"/);
      } else assert.doesNotMatch(result, /id="pwa-install-button"/);
    }
    const html = fs.readFileSync(path.join(ROOT, 'workspace/login.html'), 'utf8');
    assert.equal(renderProductHtml(html), html, 'Legacy combined template must remain unchanged');
  });
  test('PWA.' + product + '.routes | install files are public but never make private data public', () => {
    for (const route of PWA_ROUTES) {
      assert.equal(allowsProductRoute(product, route, 'GET'), true, route);
      assert.equal(allowsProductRoute(product, route, 'HEAD'), true, route);
      assert.equal(allowsProductRoute(product, route, 'POST'), false, route);
    }
    const otherPage = product === 'callback' ? '/panels' : '/preview';
    assert.equal(allowsProductRoute(product, otherPage, 'GET'), false);
  });
}

test('PWA.webworker | network-only, no document/record/offline cache and no background syncing', () => {
  const sw = fs.readFileSync(path.join(ROOT, 'workspace/pwa-service-worker.js'), 'utf8');
  const ui = fs.readFileSync(path.join(ROOT, 'workspace/pwa-install.js'), 'utf8');
  assert.match(sw, /event\.respondWith\(fetch\(event\.request\)\)/);
  assert.match(sw, /event\.request\.mode === 'navigate'/);
  assert.doesNotMatch(sw, /\bcaches\.(?:open|match|keys|delete)\s*\(/);
  assert.doesNotMatch(sw, /\bindexedDB\s*\./);
  assert.doesNotMatch(sw, /backgroundsync|periodicsync|pushManager/ig);
  assert.match(ui, /beforeinstallprompt/);
  assert.match(ui, /Add to Home Screen/);
  assert.match(ui, /updateViaCache: 'none'/);
});

test('PWA.security | same-origin only manifest and worker CSP permissions are explicit', () => {
  const api = fs.readFileSync(path.join(ROOT, 'workspace/api.cjs'), 'utf8');
  assert.match(api, /worker-src 'self'; manifest-src 'self'/);
  assert.doesNotMatch(api, /manifest-src \*|worker-src \*/);
});

test('PWA.combined | no installable identity is emitted by the historical integration harness', async t => {
  const source = fs.readFileSync(path.join(ROOT, 'workspace/login.html'), 'utf8');
  assert.doesNotMatch(renderProductHtml(source, { id: 'combined' }), /app.webmanifest/);
});
