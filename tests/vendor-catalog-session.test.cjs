'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const source = fs.readFileSync(path.join(__dirname, '..', 'workspace', 'vendor-catalog-client.js'), 'utf8');

function sessionHarness({ loginValid = true, catalogValid = true } = {}) {
  const nodes = new Map(), calls = [], redirects = [];
  let created = 0;
  function element(id) {
    if (!nodes.has(id)) {
      nodes.set(id, {
        value: '', textContent: '', disabled: false, hidden: false, children: [],
        addEventListener() {},
        replaceChildren(...items) { this.children = items; },
        append(...items) { this.children.push(...items); }
      });
    }
    return nodes.get(id);
  }
  const document = {
    getElementById: element,
    querySelectorAll: () => [],
    createElement: tag => element('created-' + tag + '-' + (++created))
  };
  class MutationObserver { observe() {} }
  const fetch = async (url, options) => {
    calls.push({ url, headers: { ...options.headers }, credentials: options.credentials });
    const headers = options.headers;
    if (url === '/api/session') {
      // The real API returns session_changed when a pinned token is empty.
      const badPin = Object.hasOwn(headers, 'X-Workspace-Session');
      const ok = loginValid && !badPin;
      return { ok, status: ok ? 200 : 401,
        json: async () => ok ? { csrfToken: 'test-session-token', product: { id: 'spreadsheet' } }
          : { error: { code: badPin ? 'session_changed' : 'unauthorized' } } };
    }
    if (url === '/api/vendor-catalog') {
      const ok = catalogValid && headers['X-Workspace-Session'] === 'test-session-token';
      return { ok, status: ok ? 200 : 401,
        json: async () => ok ? { revision: 0, totalProducts: 0, vendors: [] } : { error: { code: 'session_changed' } } };
    }
    throw Error('Unexpected request: ' + url);
  };
  const location = { replace(value) { redirects.push(value); } };
  vm.runInNewContext(source, { document, MutationObserver, fetch, location }, { timeout: 2000 });
  return { nodes, calls, redirects };
}
async function settle() { for (let i = 0; i < 20; i++) await Promise.resolve(); }

test('CATALOG.iPhoneLogin | a valid fresh login never sends an empty session pin or redirects', async () => {
  const h = sessionHarness();
  await settle();
  assert.deepEqual(h.calls.map(c => c.url), ['/api/session', '/api/vendor-catalog']);
  assert.equal(Object.hasOwn(h.calls[0].headers, 'X-Workspace-Session'), false);
  assert.equal(h.calls[0].credentials, 'same-origin');
  assert.equal(h.calls[1].headers['X-Workspace-Session'], 'test-session-token');
  assert.deepEqual(h.redirects, []);
  assert.match(h.nodes.get('vendor-catalog-status').textContent, /No catalogs uploaded/);
});

test('CATALOG.expiredLogin | an actual unauthenticated session still redirects to login', async () => {
  const h = sessionHarness({ loginValid: false });
  await settle();
  assert.deepEqual(h.calls.map(c => c.url), ['/api/session']);
  assert.deepEqual(h.redirects, ['/login']);
  assert.equal(Object.hasOwn(h.calls[0].headers, 'X-Workspace-Session'), false);
});

test('CATALOG.changedSession | a later catalog read uses the verified session pin and rejects mismatch', async () => {
  const h = sessionHarness({ catalogValid: false });
  await settle();
  assert.deepEqual(h.calls.map(c => c.url), ['/api/session', '/api/vendor-catalog']);
  assert.equal(h.calls[1].headers['X-Workspace-Session'], 'test-session-token');
  assert.deepEqual(h.redirects, ['/login']);
});
