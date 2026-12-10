'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), os = require('node:os'), http = require('node:http');
const { Readable } = require('node:stream');
const { openProductStore } = require('../workspace/products.cjs');
const { openStore, SCHEMAS, SCHEMA_VERSION } = require('../workspace/store.cjs');
const { hashPassword } = require('../workspace/auth.cjs');
const { createWorkspaceApp } = require('../workspace/api.cjs');
const { createEncryptedBackup, restoreEncryptedBackup } = require('../workspace/backup.cjs');
const { DatabaseSync } = require('node:sqlite');
const reviewer = require('../scripts/review-credentials.cjs');
const linux = { skip: process.platform === 'win32' ? 'Private POSIX workspace integration runs on Linux CI.' : false };
const PASSWORD = 'Synthetic test owner 2026!', PHRASE = 'Synthetic backup phrase 2026!';
const proof = Buffer.from('%PDF-1.7\nSynthetic credential\n%%EOF');
function submission(version = 0) { return { version, details: { holder: 'Fixture Electric', number: 'L-123', issuer: 'Fixture Board',
  jurisdiction: 'Fixture state', scope: 'Electrical contracting', expiresOn: '2099-01-01' },
  evidence: { name: 'proof.pdf', mime: 'application/pdf', dataBase64: proof.toString('base64') } }; }
function decision() { const at = new Date(); return { decision: 'verified', reviewer: 'Fixture reviewer',
  checkedOn: at.toISOString().slice(0, 10), recheckOn: new Date(at.getTime() + 30 * 86400000).toISOString().slice(0, 10),
  source: 'Fixture registry checked directly', publicSourceUrl: 'https://example.test/license', note: 'Fixture holder and scope matched.',
  holderMatched: true, scopeConfirmed: true }; }
async function fixture(t, product = 'callback') {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-credentials-')); fs.chmodSync(dir, 0o700);
  const dataDir = path.join(dir, 'data');
  const store = openProductStore({ product, dataDir });
  const user = store.createBusinessOwner({ businessName: 'Fixture Electric', username: 'fixture', passwordHash: await hashPassword(PASSWORD) });
  const server = http.createServer(); await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const origin = 'http://127.0.0.1:' + server.address().port;
  const app = createWorkspaceApp({ store, product, origin }); server.on('request', app.handler);
  t.after(async () => { app.close(); await new Promise(resolve => server.close(resolve)); store.close(); fs.rmSync(dir, { recursive: true, force: true }); });
  let auth = {};
  async function request(route, body, headers = auth) {
    const r = await fetch(origin + route, { redirect: 'manual', method: body === undefined ? 'GET' : 'POST',
      headers: { origin, 'content-type': 'application/json', ...headers }, body: body === undefined ? undefined : JSON.stringify(body) });
    const raw = await r.text(); let data; try { data = JSON.parse(raw); } catch (_) {}
    return { status: r.status, headers: r.headers, data, raw };
  }
  const signed = await request('/api/login', { username: 'fixture', password: PASSWORD });
  assert.equal(signed.status, 200); auth = { cookie: signed.headers.get('set-cookie').split(';')[0],
    'x-csrf-token': signed.data.csrfToken, 'x-workspace-session': signed.data.csrfToken };
  return { dir, dataDir, store, user, request, auth };
}
test('CREDENTIAL.callback | real HTTP enforces authentication, CSRF, revision checks and operator-only verification', linux, async t => {
  const f = await fixture(t);
  assert.equal((await f.request('/api/credentials', undefined, {})).status, 401);
  assert.equal((await f.request('/api/credentials/license', submission(), { cookie: f.auth.cookie })).status, 403);
  assert.equal((await f.request('/credentials')).status, 200);
  assert.equal((await f.request('/api/credentials/license', { ...submission(), status: 'verified' })).status, 400);
  const saved = await f.request('/api/credentials/license', submission()); assert.equal(saved.status, 200); assert.equal(saved.data.status, 'pending');
  assert.equal((await f.request('/api/credentials/license', submission())).status, 409);
  assert.equal((await f.request('/api/credentials/license/review', decision())).status, 404);
  const result = await reviewer.main(['review', '--data-dir', f.dataDir, '--username', 'fixture', '--kind', 'license', '--version', '1'],
    Readable.from([JSON.stringify(decision())]));
  assert.equal(result.status, 'verified');
  const summary = await f.request('/api/credentials/summary'); assert.equal(summary.data.credentials[0].status, 'verified');
  assert.equal(summary.data.credentials[0].reviewer, undefined);
  const evidence = await f.request('/api/credentials/license/evidence'); assert.equal(evidence.raw, proof.toString());
  assert.match(evidence.headers.get('content-disposition'), /^attachment/);
  assert.equal(evidence.headers.get('content-type'), 'application/octet-stream');
});
test('CREDENTIAL.spreadsheet | credential pages, assets and APIs are absent from the Spreadsheet product', linux, async t => {
  const f = await fixture(t, 'spreadsheet');
  for (const route of ['/credentials', '/api/credentials', '/api/credentials/summary', '/api/credentials/license/evidence', '/assets/credentials.js']) assert.equal((await f.request(route)).status, 404);
  assert.equal((await f.request('/api/credentials/license', submission())).status, 404);
  await assert.rejects(() => reviewer.main(['inspect', '--data-dir', f.dataDir, '--username', 'fixture']), /Callback/);
});
test('CREDENTIAL.callback | encrypted backup preserves private evidence and history; restore requires re-verification', linux, async t => {
  const f = await fixture(t); f.store.submitCredential(f.user, 'license', submission());
  f.store.reviewCredential(f.user.businessId, 'license', 1, decision());
  const archive = path.join(f.dir, 'backup.bin'), target = path.join(f.dir, 'restored');
  await createEncryptedBackup({ dataDir: f.dataDir, outputFile: archive, passphrase: PHRASE, product: 'callback' });
  await restoreEncryptedBackup({ backupFile: archive, dataDir: target, passphrase: PHRASE, product: 'callback' });
  const restored = openProductStore({ product: 'callback', dataDir: target, create: false });
  try { assert.deepEqual(restored.credentialEvidence(f.user, 'license').bytes, proof); assert.equal(restored.listCredentials(f.user, true).credentials[0].status, 'needs_review'); }
  finally { restored.close(); }
  const db = new DatabaseSync(path.join(target, 'workspace.sqlite'));
  try { assert.equal(db.prepare('SELECT count(*) AS n FROM credential_history').get().n, 2); } finally { db.close(); }
});
test('CREDENTIAL.callback | version-4 database migrates without changing saved business answers', linux, t => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'panelreply-credential-migration-')); fs.chmodSync(dir, 0o700);
  const file = path.join(dir, 'workspace.sqlite'); fs.writeFileSync(file, '', { mode: 0o600 });
  const db = new DatabaseSync(file); db.exec([...Object.values(SCHEMAS[4].tables), ...Object.values(SCHEMAS[4].indexes)].join(';') + ';PRAGMA user_version=4');
  const facts = JSON.stringify({ services: { answer: 'Test 1', verified: true } });
  db.prepare('INSERT INTO businesses VALUES (?,?,?,?,?)').run('fixture-business', 'Fixture Electric', 1, facts, Date.now()); db.close();
  try { const store = openStore({ dataDir: dir }); store.close(); const check = new DatabaseSync(file);
    try { assert.equal(check.prepare('PRAGMA user_version').get().user_version, SCHEMA_VERSION); assert.equal(check.prepare('SELECT facts_json FROM businesses').get().facts_json, facts); }
    finally { check.close(); }
  } finally { fs.rmSync(dir, { recursive: true, force: true }); }
});
