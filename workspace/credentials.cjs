'use strict';
const crypto = require('node:crypto');
const KINDS = Object.freeze(['license', 'insurance']);
const MAX_EVIDENCE_BYTES = 2 * 1024 * 1024, DAY = 86400000;
const CREDENTIAL_TABLE_SQL = Object.freeze({
  credentials: "CREATE TABLE credentials (business_id TEXT NOT NULL REFERENCES businesses(id), kind TEXT NOT NULL, version INTEGER NOT NULL, details_json TEXT NOT NULL, status TEXT NOT NULL, evidence_name TEXT NOT NULL, evidence_mime TEXT NOT NULL, evidence BLOB NOT NULL, review_json TEXT, updated_at INTEGER NOT NULL, PRIMARY KEY(business_id, kind)) STRICT",
  credential_history: "CREATE TABLE credential_history (id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id), kind TEXT NOT NULL, version INTEGER NOT NULL, action TEXT NOT NULL, details_json TEXT NOT NULL, created_at INTEGER NOT NULL) STRICT"
});
const CREDENTIAL_COLUMNS = Object.freeze({
  credentials: ['business_id', 'kind', 'version', 'details_json', 'status', 'evidence_name', 'evidence_mime', 'evidence', 'review_json', 'updated_at'],
  credential_history: ['id', 'business_id', 'kind', 'version', 'action', 'details_json', 'created_at']
});
const CREDENTIAL_AUTO_INDEXES = ['sqlite_autoindex_credentials_1', 'sqlite_autoindex_credential_history_1'];
class CredentialError extends Error { constructor(message, status = 400, code = 'invalid_credential') { super(message); this.status = status; this.code = code; } }
function fail(message, status = 400, code = 'invalid_credential') { throw new CredentialError(message, status, code); }
function text(value, label, max = 200, required = true) {
  if (typeof value !== 'string' || value.length > max || !value.isWellFormed() || /[\u0000-\u001f\u007f]/.test(value) || (required && !value.trim())) fail('Check ' + label + '.');
  return value.trim();
}
function shape(value, keys) {
  if (!value || typeof value !== 'object' || Array.isArray(value) || Object.keys(value).length !== keys.length || keys.some(key => !Object.hasOwn(value, key))) fail('The credential has missing or unsupported fields.');
}
function day(value, label, required = true) {
  if (!required && value === '') return '';
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value) || !Number.isFinite(Date.parse(value)) || new Date(value).toISOString().slice(0, 10) !== value) fail('Use a valid date for ' + label + '.');
  return value;
}
function url(value) {
  if (value === '') return '';
  text(value, 'public registry link', 500); let parsed;
  try { parsed = new URL(value); } catch (_) { fail('Use an HTTPS registry link.'); }
  if (parsed.protocol !== 'https:' || parsed.username || parsed.password || parsed.hash) fail('Use an HTTPS registry link without credentials or a fragment.');
  return parsed.href;
}
function validateDetails(kind, input) {
  if (!KINDS.includes(kind)) fail('Choose license or insurance.');
  shape(input, ['holder', 'number', 'issuer', 'jurisdiction', 'scope', 'expiresOn']);
  return { holder: text(input.holder, 'named business / holder'), number: text(input.number, 'license / policy number', 100),
    issuer: text(input.issuer, 'issuer / insurer'), jurisdiction: text(input.jurisdiction, 'jurisdiction'),
    scope: text(input.scope, 'work scope / insurance coverage', 500), expiresOn: day(input.expiresOn, 'expiry', kind === 'insurance') };
}
function validateEvidence(input) {
  shape(input, ['name', 'mime', 'dataBase64']);
  const name = text(input.name, 'evidence filename', 120);
  if (/[\/\\]/.test(name)) fail('Use a filename without a path.');
  if (typeof input.dataBase64 !== 'string' || input.dataBase64.length > Math.ceil(MAX_EVIDENCE_BYTES / 3) * 4 || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(input.dataBase64)) fail('Choose a PDF, PNG or JPEG up to 2 MB.');
  const bytes = Buffer.from(input.dataBase64, 'base64');
  if (bytes.length < 8 || bytes.length > MAX_EVIDENCE_BYTES || bytes.toString('base64') !== input.dataBase64) fail('Choose a PDF, PNG or JPEG up to 2 MB.');
  const valid = input.mime === 'application/pdf' ? bytes.subarray(0, 5).toString() === '%PDF-'
    : input.mime === 'image/png' ? bytes.subarray(0, 8).equals(Buffer.from('89504e470d0a1a0a', 'hex'))
      : input.mime === 'image/jpeg' && bytes[0] === 255 && bytes[1] === 216 && bytes[2] === 255;
  if (!valid) fail('The evidence type does not match a PDF, PNG or JPEG.');
  return { name, mime: input.mime, bytes };
}
function timestamp(value) {
  if (!Number.isSafeInteger(value) || value < 0 || value > 8640000000000000) fail('The clock could not be confirmed.', 503, 'clock_unavailable');
  return value;
}
function validateReview(input, at) {
  shape(input, ['decision', 'reviewer', 'checkedOn', 'recheckOn', 'source', 'publicSourceUrl', 'note', 'holderMatched', 'scopeConfirmed']);
  if (!['verified', 'rejected', 'revoked'].includes(input.decision)) fail('Choose verified, rejected or revoked.');
  const review = { decision: input.decision, reviewer: text(input.reviewer, 'reviewer', 120), checkedOn: day(input.checkedOn, 'checked date'),
    recheckOn: day(input.recheckOn, 'next check', input.decision === 'verified'), source: text(input.source, 'independent source', 500),
    publicSourceUrl: url(input.publicSourceUrl), note: text(input.note, 'review note', 1000),
    holderMatched: input.holderMatched, scopeConfirmed: input.scopeConfirmed };
  if (typeof review.holderMatched !== 'boolean' || typeof review.scopeConfirmed !== 'boolean') fail('Record the holder and scope checks.');
  const today = new Date(at).toISOString().slice(0, 10);
  if (review.checkedOn > today || Date.parse(today) - Date.parse(review.checkedOn) > 7 * DAY) fail('Record a check performed within the last seven days.');
  if (review.decision === 'verified' && (!review.holderMatched || !review.scopeConfirmed || review.recheckOn <= today || Date.parse(review.recheckOn) > Date.parse(review.checkedOn) + 90 * DAY)) fail('Verification requires matching holder and scope, and a next check within 90 days.');
  return review;
}
function createCredentials({ db, tx, now, getActor, enabled = true }) {
  function ready() { if (!enabled) fail('Start the current workspace before using credential checks.', 409, 'upgrade_required'); }
  function row(businessId, kind) { return db.prepare('SELECT * FROM credentials WHERE business_id=? AND kind=?').get(businessId, kind); }
  function businessName(businessId) {
    const business = db.prepare('SELECT name FROM businesses WHERE id=?').get(businessId);
    if (!business) fail('The business was not found.', 404, 'not_found');
    return business.name;
  }
  function status(record, at, name) {
    if (record.status !== 'verified') return record.status;
    const review = JSON.parse(record.review_json), details = JSON.parse(record.details_json);
    if (at < record.updated_at || review.businessName !== name) return 'needs_review';
    const today = new Date(at).toISOString().slice(0, 10);
    if (details.expiresOn && details.expiresOn < today) return 'expired';
    if (review.recheckOn <= today) return 'needs_review';
    return 'verified';
  }
  function materialize(record, at, name, summary = false) {
    if (!record) return null;
    const details = JSON.parse(record.details_json), review = record.review_json ? JSON.parse(record.review_json) : null;
    const effective = status(record, at, name);
    if (summary) return { kind: record.kind, status: effective,
      ...(effective === 'verified' ? { holder: details.holder, issuer: details.issuer, jurisdiction: details.jurisdiction,
        scope: details.scope, expiresOn: details.expiresOn, checkedOn: review.checkedOn, recheckOn: review.recheckOn,
        verifiedBy: 'PanelReply', ...(record.kind === 'license' ? { number: details.number, publicSourceUrl: review.publicSourceUrl } : {}) } : {}) };
    return { kind: record.kind, version: record.version, status: effective, details, updatedAt: new Date(record.updated_at).toISOString(),
      evidence: { name: record.evidence_name, mime: record.evidence_mime, bytes: record.evidence.length },
      review: review ? { decision: review.decision, checkedOn: review.checkedOn, recheckOn: review.recheckOn } : null };
  }
  function history(businessId, kind, version, action, details, at) {
    db.prepare('INSERT INTO credential_history VALUES (?,?,?,?,?,?,?)').run(crypto.randomUUID(), businessId, kind, version, action, JSON.stringify(details), at);
  }
  function revision(record, expected, at) {
    if (!Number.isSafeInteger(expected) || expected < 0 || expected >= Number.MAX_SAFE_INTEGER - 1 || (record?.version || 0) !== expected) fail('This credential changed. Reload its saved details before submitting again.', 409, 'version_conflict');
    if (record && at < record.updated_at) fail('The clock moved backwards.', 503, 'clock_unavailable');
    return expected + 1;
  }
  return {
    list(actor, summary = false) {
      ready(); getActor(actor); const at = timestamp(now()), name = businessName(actor.businessId);
      return { credentials: KINDS.map(kind => materialize(row(actor.businessId, kind), at, name, summary) || { kind, version: 0, status: 'not_submitted' }), asOf: new Date(at).toISOString() };
    },
    submit(actor, kind, input) {
      ready(); getActor(actor); shape(input, ['version', 'details', 'evidence']);
      const details = validateDetails(kind, input.details), evidence = validateEvidence(input.evidence);
      return tx(() => {
        const at = timestamp(now()), prior = row(actor.businessId, kind), version = revision(prior, input.version, at);
        db.prepare('INSERT INTO credentials VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT(business_id,kind) DO UPDATE SET version=excluded.version,details_json=excluded.details_json,status=excluded.status,evidence_name=excluded.evidence_name,evidence_mime=excluded.evidence_mime,evidence=excluded.evidence,review_json=NULL,updated_at=excluded.updated_at')
          .run(actor.businessId, kind, version, JSON.stringify(details), 'pending', evidence.name, evidence.mime, evidence.bytes, null, at);
        history(actor.businessId, kind, version, 'submitted', { actorId: actor.id, details, evidenceSha256: crypto.createHash('sha256').update(evidence.bytes).digest('hex') }, at);
        return materialize(row(actor.businessId, kind), at, businessName(actor.businessId));
      });
    },
    evidence(actor, kind) {
      ready(); getActor(actor); const record = row(actor.businessId, kind);
      if (!record) fail('No evidence was found.', 404, 'not_found');
      return { bytes: Buffer.from(record.evidence), mime: record.evidence_mime };
    },
    // Operator-only entrypoint: never exposed through an owner HTTP route.
    review(businessId, kind, expectedVersion, input) {
      ready();
      return tx(() => {
        const at = timestamp(now()), record = row(businessId, kind);
        if (!record) fail('No submitted credential was found.', 404, 'not_found');
        const version = revision(record, expectedVersion, at), review = validateReview(input, at);
        const details = JSON.parse(record.details_json);
        if (review.decision === 'verified' && details.expiresOn && details.expiresOn < new Date(at).toISOString().slice(0, 10)) fail('An expired credential cannot be verified.');
        review.businessName = businessName(businessId);
        db.prepare('UPDATE credentials SET status=?,review_json=?,version=?,updated_at=? WHERE business_id=? AND kind=?')
          .run(review.decision, JSON.stringify(review), version, at, businessId, kind);
        history(businessId, kind, version, review.decision, { ...review, details, evidenceSha256: crypto.createHash('sha256').update(record.evidence).digest('hex') }, at);
        return materialize(row(businessId, kind), at, review.businessName);
      });
    }
  };
}
function validateCredentialDatabase(db) {
  for (const record of db.prepare('SELECT * FROM credentials').iterate()) {
    validateDetails(record.kind, JSON.parse(record.details_json)); timestamp(record.updated_at);
    validateEvidence({ name: record.evidence_name, mime: record.evidence_mime, dataBase64: Buffer.from(record.evidence).toString('base64') });
    if (!Number.isSafeInteger(record.version) || record.version < 1 || !['pending', 'verified', 'rejected', 'revoked', 'needs_review'].includes(record.status)) fail('Invalid credential record.');
    if (record.review_json) {
      const { businessName, ...review } = JSON.parse(record.review_json);
      text(businessName, 'reviewed business'); validateReview(review, record.updated_at);
      if (record.status !== 'needs_review' && record.status !== review.decision) fail('Invalid credential decision.');
    } else if (record.status !== 'pending') fail('A credential decision needs a review.');
  }
  for (const record of db.prepare('SELECT * FROM credential_history').iterate()) {
    if (!KINDS.includes(record.kind) || !Number.isSafeInteger(record.version) || record.version < 1 || !['submitted', 'verified', 'rejected', 'revoked'].includes(record.action)) fail('Invalid credential history.');
    timestamp(record.created_at); const details = JSON.parse(record.details_json);
    if (!details || typeof details !== 'object' || Array.isArray(details)) fail('Invalid credential history.');
  }
}
module.exports = { CredentialError, KINDS, MAX_EVIDENCE_BYTES, CREDENTIAL_TABLE_SQL, CREDENTIAL_COLUMNS, CREDENTIAL_AUTO_INDEXES,
  createCredentials, validateDetails, validateEvidence, validateReview, validateCredentialDatabase };
