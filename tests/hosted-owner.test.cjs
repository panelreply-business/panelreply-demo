'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const net = require('node:net');
const crypto = require('node:crypto');
const { once, EventEmitter } = require('node:events');
const { Readable } = require('node:stream');
const { Worker } = require('node:worker_threads');
const { DatabaseSync } = require('node:sqlite');
const { OWNER_MARKER, hostedOwnerConfig, bootstrapHostedOwner, passwordHashAccepted } = require('../hosted-owner-server.cjs');
const { hostedCallbackConfig, startHostedCallback } = require('../hosted-callback-server.cjs');
const { hostedSpreadsheetConfig, startHostedSpreadsheet } = require('../hosted-spreadsheet-server.cjs');
const { callbackConfig } = require('../callback-server.cjs');
const { spreadsheetConfig } = require('../spreadsheet-server.cjs');
const { openProductStore, bindProductDirectory, productCookieName } = require('../workspace/products.cjs');
const { hashPassword, verifyPassword } = require('../workspace/auth.cjs');
const { createWorkspaceApp } = require('../workspace/api.cjs');

const ORIGIN = 'https://owner-test.example.test';
const PASSWORD = 'Synthetic hosted owner password 2026!';
const CHANGED_PASSWORD = 'Changed synthetic owner password 2026!';
const initialHash = hashPassword(PASSWORD);
const changedHash = hashPassword(CHANGED_PASSWORD);
const ROOT = path.resolve(__dirname, '..');
const CLEANUPS = new WeakMap();
const PRODUCTS = [
  { id: 'callback', prefix: 'CALLBACK', config: hostedCallbackConfig, start: startHostedCallback, home: '/', api: '/api/leads', otherApi: '/api/panel-projects' },
  { id: 'spreadsheet', prefix: 'SPREADSHEET', config: hostedSpreadsheetConfig, start: startHostedSpreadsheet, home: '/panels', api: '/api/panel-projects', otherApi: '/api/leads' }
];

function temporary(t) {
  if (!CLEANUPS.has(t)) {
    const state = { directories: [], beforeRemoval: [] };
    CLEANUPS.set(t, state);
    t.after(async () => {
      for (const close of state.beforeRemoval.reverse()) await close();
      for (const directory of state.directories) fs.rmSync(directory, { recursive: true, force: true });
    });
  }
  const directory = fs.realpathSync(fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-hosted-owner-')));
  CLEANUPS.get(t).directories.push(directory);
  return directory;
}
function beforeRemoval(t, close) { CLEANUPS.get(t).beforeRemoval.push(close); }
function environment(dataDir, product = PRODUCTS[0], overrides = {}) {
  return { PORT: '10000', PANELREPLY_OWNER_TEST_ORIGIN: ORIGIN, [product.prefix + '_DATA_DIR']: dataDir, ...overrides };
}
async function fixture(t, product) {
  const env = environment(path.join(temporary(t), product.id), product, { PANELREPLY_OWNER_PASSWORD_HASH: await initialHash });
  const config = product.config(env);
  const initialized = bootstrapHostedOwner(config, env);
  const store = openProductStore({ product: product.id, dataDir: config.dataDir });
  const app = createWorkspaceApp({ store, origin: config.origin, product: product.id, runtimeMode: 'owner-test' });
  beforeRemoval(t, () => { app.close(); store.close(); });
  return { env, config, initialized, store, app, product };
}
async function request(app, { method = 'GET', url = '/api/session', headers = {}, input } = {}) {
  const req = Readable.from([input === undefined ? '' : JSON.stringify(input)]);
  req.method = method; req.url = url;
  req.headers = { host: new URL(ORIGIN).host, origin: ORIGIN, 'content-type': 'application/json', ...headers };
  req.socket = { remoteAddress: '127.0.0.1' };
  const res = new EventEmitter();
  res.writableEnded = false; res.destroyed = false;
  res.writeHead = (status, responseHeaders) => { res.status = status; res.headers = responseHeaders; };
  res.end = body => { res.text = body === undefined ? '' : Buffer.isBuffer(body) ? body.toString() : body; res.writableEnded = true; };
  await app.handler(req, res);
  return { status: res.status, headers: res.headers, text: res.text,
    body: res.text && res.headers['Content-Type'].startsWith('application/json') ? JSON.parse(res.text) : res.text };
}
async function login(f) {
  const result = await request(f.app, { method: 'POST', url: '/api/login', input: { username: 'dom', password: PASSWORD } });
  assert.equal(result.status, 200, result.text);
  return { result, headers: { cookie: result.headers['Set-Cookie'].split(';')[0], 'x-csrf-token': result.body.csrfToken } };
}

test('HOST.config | hosted product, HTTPS origin and listener stay fixed despite competing environment selectors', t => {
  for (const product of PRODUCTS) {
    const dataDir = path.join(temporary(t), product.id);
    const env = environment(dataDir, product, { WORKSPACE_PRODUCT: 'combined', PRODUCT: 'combined', WORKSPACE_ORIGIN: 'http://attacker.example.test',
      WORKSPACE_DATA_DIR: '/must-not-use', [product.prefix + '_ORIGIN']: 'http://127.0.0.1:10001' });
    assert.deepEqual(product.config(env), { product: product.id, port: 10000, origin: ORIGIN, host: '0.0.0.0', dataDir, runtimeMode: 'owner-test' });
    delete env.PANELREPLY_OWNER_TEST_ORIGIN;
    env.RENDER_EXTERNAL_HOSTNAME = 'synthetic-owner.onrender.com';
    assert.equal(product.config(env).origin, 'https://synthetic-owner.onrender.com');
  }
  assert.throws(() => hostedOwnerConfig('combined', {}), /internal integration harness/);
  assert.throws(() => callbackConfig({ CALLBACK_DATA_DIR: '/synthetic/local', CALLBACK_ORIGIN: ORIGIN }), /loopback/);
  assert.throws(() => spreadsheetConfig({ SPREADSHEET_DATA_DIR: '/synthetic/local', SPREADSHEET_ORIGIN: ORIGIN }), /loopback/);
});

test('HOST.config.reject | absent, ambiguous and non-HTTPS origins fail before storage is touched', t => {
  const dataDir = path.join(temporary(t), 'uncreated');
  const base = environment(dataDir);
  for (const origin of ['', 'http://owner-test.example.test', 'https://owner-test.example.test/', 'https://owner-test.example.test/path',
    'https://owner-test.example.test?next=1', 'https://owner-test.example.test#x', 'https://name:secret@owner-test.example.test',
    'https://owner-test.example.test:8443', 'https://owner-test.example.test:443', 'https://OWNER-TEST.example.test',
    'https://localhost', 'https://127.0.0.1', 'https://[::1]', 'https://sub.localhost', 'https://owner-test.example.test.']) {
    assert.throws(() => hostedCallbackConfig({ ...base, PANELREPLY_OWNER_TEST_ORIGIN: origin }), undefined, origin);
  }
  delete base.PANELREPLY_OWNER_TEST_ORIGIN;
  for (const hostname of [undefined, '', 'https://owner.onrender.com', 'owner.onrender.com:443', 'owner.onrender.com/path', 'owner.onrender.com,attacker.test', 'localhost', '127.0.0.1']) {
    assert.throws(() => hostedCallbackConfig({ ...base, RENDER_EXTERNAL_HOSTNAME: hostname }));
  }
  for (const port of ['0', '65536', '-1', '1.5', '1e3', '', ' 10000 ', 10000]) {
    assert.throws(() => hostedCallbackConfig({ ...environment(dataDir), PORT: port }), /PORT/);
  }
  assert.throws(() => hostedCallbackConfig({ ...environment(dataDir), CALLBACK_DATA_DIR: 'relative' }), /absolute/);
  assert.equal(fs.existsSync(dataDir), false);
});

test('HOST.hash | only canonical current salted password hashes enter bootstrap', async () => {
  const valid = await initialHash;
  assert.equal(passwordHashAccepted(valid), true);
  for (const invalid of [undefined, PASSWORD, 'scrypt$1$8$3$abc$def', valid + '\n', valid.replace('$32768$', '$16384$'), valid + '=']) {
    assert.equal(passwordHashAccepted(invalid), false);
  }
  const parts = valid.split('$');
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_';
  const last = parts[4].at(-1);
  parts[4] = parts[4].slice(0, -1) + alphabet[alphabet.indexOf(last) + 1];
  assert.equal(Buffer.from(parts[4], 'base64url').length, 16);
  assert.equal(passwordHashAccepted(parts.join('$')), false, 'noncanonical trailing bits must not pass');
});

for (const product of PRODUCTS) {
  test(`HOST.bootstrap.${product.id} | a fresh private store receives only the dom owner and bound product`, async t => {
    const f = await fixture(t, product);
    assert.deepEqual(f.initialized, { product: product.id, username: 'dom', created: true });
    assert.equal(fs.statSync(f.config.dataDir).mode & 0o777, 0o700);
    assert.equal(fs.statSync(path.join(f.config.dataDir, OWNER_MARKER)).mode & 0o777, 0o600);
    assert.equal(fs.statSync(f.store.filename).mode & 0o777, 0o600);
    const owner = f.store.findUser('dom');
    assert.equal(await verifyPassword(PASSWORD, owner.password_hash), true);
    assert.equal(f.store.findUser('owner'), null);
    assert.equal(f.store.getProfile(f.store.publicUser(owner)).business.name, 'Dom owner test');
    assert.deepEqual(f.store.listLeads(f.store.publicUser(owner)), []);
    assert.deepEqual(f.store.listPanelProjects(f.store.publicUser(owner)), []);
    assert.equal(fs.readFileSync(path.join(f.config.dataDir, OWNER_MARKER), 'utf8').includes(owner.password_hash), false);
  });

  test(`HOST.restart.${product.id} | restarts retain the owner, data and later password changes without bootstrap resets`, async t => {
    const f = await fixture(t, product);
    const before = f.store.findUser('dom');
    const actor = f.store.publicUser(before);
    const { project } = f.store.createPanelProject(actor, { name: 'Synthetic retained project', notes: '', rows: [] }, crypto.randomUUID());
    f.store.resetOwnerPassword({ username: 'dom', passwordHash: await changedHash });
    const altered = f.store.findUser('dom');
    assert.notEqual(altered.password_hash, before.password_hash);
    assert.deepEqual(bootstrapHostedOwner(f.config, f.env), { product: product.id, username: 'dom', created: false });
    assert.deepEqual(bootstrapHostedOwner(f.config, {}), { product: product.id, username: 'dom', created: false });
    assert.deepEqual(f.store.findUser('dom'), altered);
    assert.equal(await verifyPassword(CHANGED_PASSWORD, altered.password_hash), true);
    assert.equal(await verifyPassword(PASSWORD, altered.password_hash), false);
    assert.equal(f.store.getPanelProject(actor, project.id).name, 'Synthetic retained project');
  });

  test(`HOST.auth.${product.id} | anonymous access, signup, alternate products and forged proxy headers stay closed`, async t => {
    const f = await fixture(t, product);
    assert.equal((await request(f.app, { url: product.home })).status, 303);
    assert.equal((await request(f.app, { url: product.api })).status, 401);
    for (const url of ['/api/signup', '/api/register', '/api/owners', product.otherApi]) {
      assert.equal((await request(f.app, { method: 'POST', url, input: { username: 'new-owner', password: PASSWORD } })).status, 404);
    }
    const forged = await request(f.app, { url: '/health', headers: { host: 'attacker.example.test', 'x-forwarded-host': new URL(ORIGIN).host, 'x-forwarded-proto': 'https' } });
    assert.equal(forged.status, 421);
    assert.equal((await request(f.app, { method: 'POST', url: '/api/login', headers: { origin: 'https://attacker.example.test', 'x-forwarded-host': new URL(ORIGIN).host }, input: { username: 'dom', password: PASSWORD } })).status, 403);
    const health = await request(f.app, { url: '/health' });
    assert.equal(health.body.mode, 'owner-test');
    assert.equal(health.body.product.id, product.id);
    assert.equal(health.body.aiEnabled, false);
    assert.equal(health.body.bookingEnabled, false);
    assert.equal(health.headers['Cache-Control'], 'no-store');
    assert.equal(health.headers['X-Robots-Tag'], 'noindex, nofollow');
    assert.equal(health.text.includes(f.config.dataDir), false);
    assert.equal(health.text.includes(await initialHash), false);
    assert.equal((await request(f.app, { headers: { cookie: productCookieName(product.id, false) + '=' + 'x'.repeat(43) } })).status, 401);
  });

  test(`HOST.session.${product.id} | HTTPS cookies, exact Origin, CSRF and logout remain enforced`, async t => {
    const f = await fixture(t, product);
    const signed = await login(f);
    const cookie = signed.result.headers['Set-Cookie'];
    assert.ok(cookie.startsWith(productCookieName(product.id, true) + '='));
    for (const value of ['; Secure', '; HttpOnly', '; SameSite=Strict', '; Path=/']) assert.ok(cookie.includes(value));
    assert.equal(cookie.includes('Domain='), false);
    assert.equal(signed.result.text.includes('password'), false);
    assert.equal((await request(f.app, { headers: signed.headers })).status, 200);
    assert.equal((await request(f.app, { method: 'POST', url: '/api/logout', headers: { cookie: signed.headers.cookie } })).status, 403);
    assert.equal((await request(f.app, { method: 'POST', url: '/api/logout', headers: { ...signed.headers, origin: ORIGIN + '/' } })).status, 403);
    assert.equal((await request(f.app, { method: 'POST', url: '/api/logout', headers: signed.headers })).status, 204);
    assert.equal((await request(f.app, { headers: signed.headers })).status, 401);
  });
}

test('HOST.bootstrap.credentials | missing or malformed initial credentials cannot create a dataset', async t => {
  const dataDir = path.join(temporary(t), 'uncreated');
  const config = hostedCallbackConfig(environment(dataDir));
  for (const env of [{}, { PANELREPLY_OWNER_PASSWORD_HASH: PASSWORD }, { PANELREPLY_OWNER_PASSWORD_HASH: (await initialHash) + '\n' }]) {
    assert.throws(() => bootstrapHostedOwner(config, env), /PASSWORD_HASH/);
    assert.equal(fs.existsSync(dataDir), false);
  }
  bindProductDirectory(dataDir, 'callback');
  assert.throws(() => bootstrapHostedOwner(config, {}), /PASSWORD_HASH/);
  assert.equal(fs.existsSync(path.join(dataDir, OWNER_MARKER)), false);
  assert.equal(fs.existsSync(path.join(dataDir, 'workspace.sqlite')), false);
  assert.equal(bootstrapHostedOwner(config, { PANELREPLY_OWNER_PASSWORD_HASH: await initialHash }).created, true);
});

test('HOST.bootstrap.adoption | an existing product database is never blessed with a new owner-test binding', async t => {
  const dataDir = path.join(temporary(t), 'existing');
  const store = openProductStore({ product: 'callback', dataDir });
  const owner = store.createBusinessOwner({ businessName: 'Existing synthetic business', username: 'dom', passwordHash: await initialHash });
  store.close();
  const before = fs.readFileSync(path.join(dataDir, 'workspace.sqlite'));
  const replacementHash = await changedHash;
  assert.throws(() => bootstrapHostedOwner(hostedCallbackConfig(environment(dataDir)), { PANELREPLY_OWNER_PASSWORD_HASH: replacementHash }), /fresh data directory/);
  assert.equal(fs.existsSync(path.join(dataDir, OWNER_MARKER)), false);
  assert.deepEqual(fs.readFileSync(path.join(dataDir, 'workspace.sqlite')), before);
  const reopened = openProductStore({ product: 'callback', dataDir });
  try { assert.equal(reopened.findUser('dom').id, owner.id); }
  finally { reopened.close(); }
});

test('HOST.bootstrap.binding | mismatched, partial, linked and permissive owner markers are refused without replacement', async t => {
  for (const defect of ['partial', 'other-product', 'other-owner', 'extra-key', 'over-bound', 'public-mode', 'symlink', 'hardlink']) {
    const dataDir = path.join(temporary(t), defect);
    const env = environment(dataDir, PRODUCTS[0], { PANELREPLY_OWNER_PASSWORD_HASH: await initialHash });
    const config = hostedCallbackConfig(env);
    bootstrapHostedOwner(config, env);
    const marker = path.join(dataDir, OWNER_MARKER), original = fs.readFileSync(marker, 'utf8');
    if (defect === 'partial') fs.writeFileSync(marker, '{');
    if (defect === 'other-product') fs.writeFileSync(marker, original.replace('callback', 'spreadsheet'));
    if (defect === 'other-owner') fs.writeFileSync(marker, original.replace('dom', 'other'));
    if (defect === 'extra-key') fs.writeFileSync(marker, JSON.stringify({ ...JSON.parse(original), extra: true }));
    if (defect === 'over-bound') fs.writeFileSync(marker, ' '.repeat(1025));
    if (defect === 'public-mode') fs.chmodSync(marker, 0o644);
    if (defect === 'symlink') { fs.renameSync(marker, marker + '.original'); fs.symlinkSync(marker + '.original', marker); }
    if (defect === 'hardlink') fs.linkSync(marker, marker + '.linked');
    const before = fs.readFileSync(marker);
    assert.throws(() => bootstrapHostedOwner(config, env), undefined, defect);
    assert.deepEqual(fs.readFileSync(marker), before);
  }
});

test('HOST.bootstrap.owners | other, multiple or disabled owners are preserved and cannot become the hosted owner', async t => {
  for (const defect of ['other', 'multiple', 'disabled']) {
    const dataDir = path.join(temporary(t), defect);
    const env = environment(dataDir, PRODUCTS[0], { PANELREPLY_OWNER_PASSWORD_HASH: await initialHash });
    const config = hostedCallbackConfig(env);
    bootstrapHostedOwner(config, env);
    const database = new DatabaseSync(path.join(dataDir, 'workspace.sqlite'));
    if (defect === 'other') database.prepare("UPDATE users SET username='other-owner'").run();
    if (defect === 'disabled') database.prepare("UPDATE users SET password_hash='disabled:restored'").run();
    database.close();
    if (defect === 'multiple') {
      const store = openProductStore({ product: 'callback', dataDir });
      store.createBusinessOwner({ businessName: 'Another synthetic owner', username: 'other-owner', passwordHash: await changedHash });
      store.close();
    }
    const before = fs.readFileSync(path.join(dataDir, 'workspace.sqlite'));
    assert.throws(() => bootstrapHostedOwner(config, env), /exactly one enabled dom owner/);
    assert.deepEqual(fs.readFileSync(path.join(dataDir, 'workspace.sqlite')), before);
  }
});

test('HOST.bootstrap.data | opposite-product and unsafe storage directories remain rejected', async t => {
  const f = await fixture(t, PRODUCTS[0]);
  const opposite = hostedSpreadsheetConfig(environment(f.config.dataDir, PRODUCTS[1]));
  assert.throws(() => bootstrapHostedOwner(opposite, f.env), /not bound/);
  const unsafe = path.join(temporary(t), 'unsafe');
  fs.mkdirSync(unsafe, { mode: 0o755 });
  const bootstrapHash = await initialHash;
  assert.throws(() => bootstrapHostedOwner(hostedCallbackConfig(environment(unsafe)), { PANELREPLY_OWNER_PASSWORD_HASH: bootstrapHash }), /owner-only/);
  assert.deepEqual(fs.readdirSync(unsafe), []);
});

test('HOST.bootstrap.nonempty | the empty-store transaction refuses unrelated login state without creating an owner', async t => {
  const dataDir = path.join(temporary(t), 'attempts');
  const store = openProductStore({ product: 'callback', dataDir });
  const bootstrapHash = await initialHash;
  try {
    store.consumeLoginAttempt('synthetic-attempt', 5);
    assert.throws(() => store.createBusinessOwner({ businessName: 'Synthetic', username: 'dom', passwordHash: bootstrapHash, requireEmpty: true }), error => error.code === 'owner_store_not_empty');
    assert.equal(store.findUser('dom'), null);
    assert.throws(() => store.createBusinessOwner({ businessName: 'Synthetic', username: 'dom', passwordHash: bootstrapHash, requireEmpty: 'true' }), /boolean/);
  } finally { store.close(); }
});

test('HOST.bootstrap.race | two simultaneous initial-owner transactions create one account and never rotate its password', { timeout: 15000 }, async t => {
  const dataDir = path.join(temporary(t), 'race');
  openProductStore({ product: 'callback', dataDir }).close();
  const barrier = new SharedArrayBuffer(4), gate = new Int32Array(barrier);
  const hashes = [await initialHash, await changedHash];
  const script = `
    const { parentPort, workerData } = require('node:worker_threads');
    const { openProductStore } = require(workerData.root + '/workspace/products.cjs');
    const store = openProductStore({product: 'callback', dataDir: workerData.dataDir});
    const gate = new Int32Array(workerData.barrier);
    parentPort.postMessage({ready:true});
    Atomics.wait(gate, 0, 0, 10000);
    try {
      store.createBusinessOwner({businessName: 'Synthetic race owner', username: 'dom', passwordHash: workerData.hash, requireEmpty: true});
      parentPort.postMessage({created:true});
    } catch (error) { parentPort.postMessage({created:false, code:error.code}); }
    finally { store.close(); }
  `;
  const workers = hashes.map(hash => new Worker(script, { eval: true, workerData: { root: ROOT, dataDir, barrier, hash } }));
  beforeRemoval(t, async () => { await Promise.all(workers.map(worker => worker.terminate())); });
  // Results arrive before the worker's finally closes SQLite. Observe clean exit
  // before independent readback, without changing the concurrent writer barrier.
  const exits = workers.map(worker => new Promise(resolve => worker.once('exit', resolve)));
  const responses = workers.map(worker => new Promise((resolve, reject) => {
    worker.once('error', reject);
    worker.on('message', message => { if (Object.hasOwn(message, 'created')) resolve(message); });
  }));
  await Promise.all(workers.map(worker => once(worker, 'message')));
  Atomics.store(gate, 0, 1); Atomics.notify(gate, 0, workers.length);
  const results = await Promise.all(responses);
  assert.equal(results.filter(value => value.created).length, 1);
  assert.equal(results.find(value => !value.created).code, 'owner_store_not_empty');
  assert.deepEqual(await Promise.all(exits), [0, 0]);
  const database = new DatabaseSync(path.join(dataDir, 'workspace.sqlite'), { readOnly: true });
  try {
    assert.equal(database.prepare('SELECT count(*) AS n FROM users').get().n, 1);
    assert.equal(database.prepare('SELECT count(*) AS n FROM businesses').get().n, 1);
    assert.ok(hashes.includes(database.prepare('SELECT password_hash FROM users').get().password_hash));
  } finally { database.close(); }
});

test('HOST.runtime | hosted startup requires OCR isolation and never initializes callback or provider capabilities for spreadsheets', async t => {
  const ocr = require('../workspace/ocr.cjs');
  const originalOcr = ocr.createOcrService, originalServer = http.createServer;
  const observations = [];
  class FakeServer extends EventEmitter {
    listen(port, host) { observations.push({ port, host }); }
    close(callback) { callback(); }
    closeIdleConnections() {}
    closeAllConnections() {}
  }
  http.createServer = () => new FakeServer();
  ocr.createOcrService = options => {
    observations.push({ isolation: options.isolation, privateDataDir: options.privateDataDir });
    return { recognizeImage() { throw new Error('must not run during startup'); }, getOcrStatus: async () => ({ available: false }), shutdown: async () => {} };
  };
  t.after(() => { ocr.createOcrService = originalOcr; http.createServer = originalServer; });
  for (const product of PRODUCTS) {
    const dataDir = path.join(temporary(t), product.id);
    const running = product.start(environment(dataDir, product, { PANELREPLY_OWNER_PASSWORD_HASH: await initialHash,
      OPENAI_API_KEY: 'synthetic-ignored', WORKSPACE_ASSISTANT_PROVIDER: 'external', OCR_ISOLATION: 'resource-limits' }));
    try { assert.equal(running.config.runtimeMode, 'owner-test'); }
    finally { await running.close(); }
  }
  assert.deepEqual(observations.filter(value => value.host), [{ port: 10000, host: '0.0.0.0' }, { port: 10000, host: '0.0.0.0' }]);
  const native = observations.filter(value => value.isolation);
  assert.equal(native.length, 1);
  assert.equal(native[0].isolation, 'required');
  assert.ok(native[0].privateDataDir.endsWith('/spreadsheet'));
});

test('HOST.runtime.reject | the low-level owner-test starter rejects weakened OCR before creating storage', t => {
  const { startConfiguredWorkspace } = require('../workspace-server.cjs');
  const dataDir = path.join(temporary(t), 'uncreated');
  const config = hostedSpreadsheetConfig(environment(dataDir, PRODUCTS[1]));
  for (const options of [{}, { ocrIsolation: 'resource-limits' }, { ocrIsolation: 'disabled' }]) {
    assert.throws(() => startConfiguredWorkspace(config, options), /isolation/);
    assert.equal(fs.existsSync(dataDir), false);
  }
});

test('HOST.http | the hosted entrypoint serves behind a TLS proxy with exact host and secure sessions over its internal socket', { timeout: 15000 }, async t => {
  const probe = net.createServer(); probe.listen(0, '127.0.0.1'); await once(probe, 'listening');
  const port = probe.address().port; await new Promise(resolve => probe.close(resolve));
  const dataDir = path.join(temporary(t), 'socket');
  const running = startHostedCallback(environment(dataDir, PRODUCTS[0], { PORT: String(port), PANELREPLY_OWNER_PASSWORD_HASH: await initialHash }));
  beforeRemoval(t, () => running.close());
  await once(running.server, 'listening');
  const send = (url, { method = 'GET', body, headers = {} } = {}) => new Promise((resolve, reject) => {
    const req = http.request({ hostname: '127.0.0.1', port, path: url, method,
      headers: { host: new URL(ORIGIN).host, origin: ORIGIN, 'content-type': 'application/json', ...headers } }, res => {
      const chunks = [];
      res.on('data', chunk => chunks.push(chunk));
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, text: Buffer.concat(chunks).toString() }));
      res.on('error', reject);
    });
    req.on('error', reject); req.end(body === undefined ? undefined : JSON.stringify(body));
  });
  assert.equal(JSON.parse((await send('/health')).text).mode, 'owner-test');
  assert.equal((await send('/health', { headers: { host: 'attacker.example.test', 'x-forwarded-host': new URL(ORIGIN).host } })).status, 421);
  assert.equal((await send('/')).status, 303);
  const signed = await send('/api/login', { method: 'POST', body: { username: 'dom', password: PASSWORD } });
  assert.equal(signed.status, 200);
  const cookie = signed.headers['set-cookie'][0];
  assert.match(cookie, /^__Host-PanelReplyCallbackSession=/);
  assert.match(cookie, /; Secure$/);
  const headers = { cookie: cookie.split(';')[0], 'x-csrf-token': JSON.parse(signed.text).csrfToken };
  assert.equal((await send('/api/leads', { headers })).status, 200);
  assert.equal((await send('/api/panel-projects', { headers })).status, 404);
});
