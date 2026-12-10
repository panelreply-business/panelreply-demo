'use strict';
const test = require('node:test'), assert = require('node:assert/strict');
const { DatabaseSync } = require('node:sqlite');
const { createCredentials, validateCredentialDatabase, validateEvidence } = require('../workspace/credentials.cjs');
const { SCHEMAS, assertWorkspaceSchema } = require('../workspace/store.cjs');
const START = Date.parse('2026-12-09T12:00:00Z');
const owner = { id: 'owner-a', businessId: 'business-a' }, other = { id: 'owner-b', businessId: 'business-b' };
function details(kind = 'license') { return { holder: 'Fixture Electric', number: kind === 'license' ? 'EL-123' : 'PRIVATE-POLICY-456',
  issuer: 'Fixture Authority', jurisdiction: 'Fixture state', scope: 'Electrical work', expiresOn: '2027-01-31' }; }
const evidence = () => ({ name: 'proof.pdf', mime: 'application/pdf', dataBase64: Buffer.from('%PDF-1.7\nSynthetic evidence only\n%%EOF').toString('base64') });
const input = (kind = 'license', version = 0) => ({ version, details: details(kind), evidence: evidence() });
const review = (overrides = {}) => ({ decision: 'verified', reviewer: 'Fixture reviewer', checkedOn: '2026-12-09', recheckOn: '2027-01-09',
  source: 'Called issuer at independently obtained contact', publicSourceUrl: 'https://registry.example.test/EL-123',
  note: 'Holder, current status and scope checked.', holderMatched: true, scopeConfirmed: true, ...overrides });
function fixture(t) {
  const db = new DatabaseSync(':memory:'); db.exec('PRAGMA foreign_keys=ON');
  db.exec([...Object.values(SCHEMAS[5].tables), ...Object.values(SCHEMAS[5].indexes)].join(';') + ';PRAGMA user_version=5');
  for (const actor of [owner, other]) {
    db.prepare('INSERT INTO businesses VALUES (?,?,?,?,?)').run(actor.businessId, 'Fixture Electric', 1, '{}', START);
    db.prepare('INSERT INTO users VALUES (?,?,?,?,?)').run(actor.id, actor.businessId, actor.id, 'test-only-hash', START);
  }
  let clock = START;
  const tx = fn => { db.exec('BEGIN IMMEDIATE'); try { const result = fn(); db.exec('COMMIT'); return result; } catch (e) { db.exec('ROLLBACK'); throw e; } };
  const getActor = actor => { if (!actor || !db.prepare('SELECT 1 FROM users WHERE id=? AND business_id=?').get(actor.id, actor.businessId)) throw Error('unauthorized'); };
  const service = createCredentials({ db, tx, now: () => clock, getActor });
  t.after(() => db.close());
  return { db, service, advance: ms => { clock += ms; } };
}
test('CREDENTIAL.callback | schema 5 matches its exact declared schema', t => { const f = fixture(t); assert.equal(assertWorkspaceSchema(f.db), 5); });
test('CREDENTIAL.callback | submission remains pending and does not accept owner verification fields', t => {
  const { service } = fixture(t);
  assert.equal(service.submit(owner, 'license', input()).status, 'pending');
  assert.throws(() => service.submit(owner, 'insurance', { ...input('insurance'), status: 'verified' }), /unsupported/);
  assert.equal(service.list(owner, true).credentials[0].status, 'pending');
  assert.equal(service.list(owner, true).credentials[0].holder, undefined);
});
test('CREDENTIAL.callback | tenants cannot read or submit as another owner', t => {
  const { service } = fixture(t); service.submit(owner, 'license', input());
  assert.equal(service.list(other).credentials[0].status, 'not_submitted');
  assert.throws(() => service.evidence(other, 'license'), /No evidence/);
  assert.throws(() => service.list({ id: owner.id, businessId: other.businessId }), /unauthorized/);
});
test('CREDENTIAL.callback | independent review gives a scoped dated summary without policy numbers, files or private notes', t => {
  const { service, db } = fixture(t);
  service.submit(owner, 'insurance', input('insurance')); service.review(owner.businessId, 'insurance', 1, review());
  const result = service.list(owner, true).credentials[1];
  assert.equal(result.status, 'verified'); assert.equal(result.checkedOn, '2026-12-09'); assert.equal(result.verifiedBy, 'PanelReply');
  assert.ok(!JSON.stringify(result).includes('PRIVATE-POLICY')); assert.equal(result.source, undefined); assert.equal(result.evidence, undefined);
  assert.equal(db.prepare('SELECT count(*) AS n FROM credential_history').get().n, 2);
  validateCredentialDatabase(db);
});
test('CREDENTIAL.callback | edits immediately invalidate old verification and stale reviews cannot approve new evidence', t => {
  const { service, db } = fixture(t); service.submit(owner, 'license', input()); service.review(owner.businessId, 'license', 1, review());
  const replacement = input('license', 2); replacement.details.scope = 'Different scope requiring a new check';
  assert.equal(service.submit(owner, 'license', replacement).status, 'pending');
  assert.throws(() => service.review(owner.businessId, 'license', 1, review()), /changed/);
  assert.equal(service.list(owner, true).credentials[0].status, 'pending');
  const reviewed = JSON.parse(db.prepare("SELECT details_json FROM credential_history WHERE action='verified'").get().details_json);
  assert.equal(reviewed.details.scope, 'Electrical work');
  assert.match(reviewed.evidenceSha256, /^[a-f0-9]{64}$/);
});
test('CREDENTIAL.callback | review and evidence submission races use revisions', t => {
  const { service } = fixture(t); service.submit(owner, 'license', input()); service.review(owner.businessId, 'license', 1, review());
  assert.throws(() => service.submit(owner, 'license', input('license', 1)), /changed/);
  assert.equal(service.list(owner).credentials[0].status, 'verified');
});
for (const [name, change, expected] of [
  ['expired evidence', 54 * 86400000, 'expired'],
  ['overdue recheck', 31 * 86400000, 'needs_review'],
  ['backwards clock', -1000, 'needs_review']
]) test('CREDENTIAL.callback | ' + name + ' removes the verified claim', t => {
  const { service, advance } = fixture(t); service.submit(owner, 'license', input()); service.review(owner.businessId, 'license', 1, review());
  advance(change); const result = service.list(owner, true).credentials[0]; assert.equal(result.status, expected); assert.equal(result.holder, undefined);
});
test('CREDENTIAL.callback | renaming the business requires a new review', t => {
  const { service, db } = fixture(t); service.submit(owner, 'license', input()); service.review(owner.businessId, 'license', 1, review());
  db.prepare('UPDATE businesses SET name=? WHERE id=?').run('Different Electric', owner.businessId);
  assert.equal(service.list(owner, true).credentials[0].status, 'needs_review');
});
test('CREDENTIAL.callback | revocation is immediate and preserved in history', t => {
  const { service, db } = fixture(t); service.submit(owner, 'license', input()); service.review(owner.businessId, 'license', 1, review());
  service.review(owner.businessId, 'license', 2, review({ decision: 'revoked', recheckOn: '', holderMatched: false }));
  assert.equal(service.list(owner, true).credentials[0].status, 'revoked');
  assert.equal(db.prepare('SELECT count(*) AS n FROM credential_history').get().n, 3);
  validateCredentialDatabase(db);
});
for (const [name, changes] of [
  ['future check', { checkedOn: '2026-12-10' }],
  ['missing holder match', { holderMatched: false }],
  ['missing scope check', { scopeConfirmed: false }],
  ['overlong review period', { recheckOn: '2027-12-09' }],
  ['overdue review date', { recheckOn: '2026-12-09' }],
  ['script link', { publicSourceUrl: 'javascript:alert(1)' }],
  ['empty provenance', { source: '' }]
]) test('CREDENTIAL.callback | rejects ' + name + ' without altering pending evidence', t => {
  const { service } = fixture(t); service.submit(owner, 'license', input());
  assert.throws(() => service.review(owner.businessId, 'license', 1, review(changes)));
  assert.equal(service.list(owner).credentials[0].status, 'pending');
});
test('CREDENTIAL.callback | expiry is validated and expired evidence cannot be verified', t => {
  const { service } = fixture(t); const submitted = input();
  submitted.details.expiresOn = '2026-02-30'; assert.throws(() => service.submit(owner, 'license', submitted), /valid date/);
  submitted.details.expiresOn = '2026-12-08'; service.submit(owner, 'license', submitted);
  assert.throws(() => service.review(owner.businessId, 'license', 1, review()), /expired/);
});
test('CREDENTIAL.callback | file content, encoding, size and names are bounded', () => {
  assert.throws(() => validateEvidence({ ...evidence(), name: '../secret.pdf' }));
  assert.throws(() => validateEvidence({ ...evidence(), mime: 'text/html' }));
  assert.throws(() => validateEvidence({ ...evidence(), dataBase64: 'not-a-file' }));
  assert.throws(() => validateEvidence({ ...evidence(), dataBase64: Buffer.alloc(2 * 1024 * 1024 + 1).toString('base64') }));
});
test('CREDENTIAL.callback | corrupted persisted verification cannot pass backup validation', t => {
  const { service, db } = fixture(t); service.submit(owner, 'license', input());
  db.exec("UPDATE credentials SET status='verified'"); assert.throws(() => validateCredentialDatabase(db), /review/);
});
