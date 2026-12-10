'use strict';

const { DatabaseSync } = require('node:sqlite');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const intake = require('../src/intake.js');
const { assertPrivateDirectory, assertUnusedPath, existingDatabasePath } = require('./file-safety.cjs');
const panels = require('./panels.cjs');
const { createRetentionReview } = require('./retention.cjs');
const { USAGE_TABLE_SQL, USAGE_INDEX_SQL, USAGE_AUTO_INDEXES, USAGE_SCHEMA_COLUMNS, createUsageLedger } = require('./usage.cjs');
const { LIFECYCLE_TABLE_SQL, LIFECYCLE_INDEX_SQL, LIFECYCLE_AUTO_INDEXES, LIFECYCLE_COLUMNS, createLifecycle, phoneHash } = require('./lifecycle.cjs');
const { TASK_TABLE_SQL, TASK_INDEX_SQL, TASK_AUTO_INDEXES, TASK_COLUMNS, createCallbackTasks } = require('./callback-tasks.cjs');

const { CREDENTIAL_TABLE_SQL, CREDENTIAL_COLUMNS, CREDENTIAL_AUTO_INDEXES, createCredentials } = require('./credentials.cjs');
const { CALENDAR_TABLE_SQL, CALENDAR_COLUMNS, CALENDAR_AUTO_INDEXES, createCalendarStore } = require('./calendar-store.cjs');

const FACT_KEYS = Object.freeze(['services', 'pricing', 'estimates', 'hours', 'serviceArea', 'contact', 'qualifications', 'emergencyAvailability', 'permits', 'warranty', 'financing']);
const STATUSES = Object.freeze(['new', 'needs_review', 'contacted', 'closed']);
const PERMISSIONS = Object.freeze(['requested_callback', 'not_recorded', 'opted_out']);
const LEAD_KEYS = Object.freeze(['customerName', 'phone', 'job', 'zip', 'callbackWindow', 'requestedWorkDate', 'contactPermission', 'conversation']);

class StoreError extends Error {
  constructor(status, code, message, fields) {
    super(message);
    this.status = status;
    this.code = code;
    if (fields) this.fields = fields;
  }
}

const validRequestTime = value => Number.isSafeInteger(value) && value >= 0 && value <= 8640000000000000;
function requestTime(value) {
  if (!validRequestTime(value)) throw new StoreError(503, 'clock_unavailable', 'Check the workspace clock before changing requests or contact restrictions.');
  return value;
}
function assertLeadMutation(record, at, advanceRevision = true) {
  requestTime(at);
  const createdAt = Object.hasOwn(record, 'created_at') ? record.created_at : Date.parse(record.createdAt);
  const updatedAt = Object.hasOwn(record, 'updated_at') ? record.updated_at : Date.parse(record.updatedAt);
  if (!validRequestTime(createdAt) || !validRequestTime(updatedAt) || updatedAt < createdAt) throw new StoreError(409, 'request_metadata_invalid', 'This request requires an operator metadata review before it can change.');
  if (at < updatedAt) throw new StoreError(503, 'clock_unavailable', 'The workspace clock moved backwards. Check it before changing this request.');
  if (advanceRevision && (!Number.isSafeInteger(record.version) || record.version < 1 || record.version >= Number.MAX_SAFE_INTEGER - 1)) throw new StoreError(409, 'version_exhausted', 'This request reached its revision limit. Ask the operator to review it before making more changes.');
}

function invalid(message, fields) { throw new StoreError(400, 'invalid_input', message, fields); }
function object(value, allowed, required = allowed) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) invalid('Send a JSON object.');
  if (Object.keys(value).some(key => !allowed.includes(key)) || required.some(key => !Object.hasOwn(value, key))) invalid('The request contains missing or unsupported fields.');
  return value;
}
function text(value, name, limit, required = false) {
  // SQLite TEXT cannot preserve an unpaired UTF-16 code unit. Reject it before
  // writing instead of reporting success after replacement with U+FFFD.
  if (typeof value !== 'string' || value.length > limit || !value.isWellFormed() || /[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/.test(value)) invalid('Check the ' + name + ' field.', [name]);
  const result = value.trim();
  if (required && !result) invalid('The ' + name + ' field is required.', [name]);
  return result;
}
function username(value) {
  const result = text(value, 'username', 120, true).toLowerCase();
  if (!/^[a-z0-9][a-z0-9._+@-]{2,119}$/.test(result)) invalid('Use a username with 3–120 letters, numbers or . _ + @ - characters.', ['username']);
  return result;
}
function normalizePhone(value) {
  const input = text(value, 'phone', 40, true);
  if (!/^\+?[\d\s().-]+$/.test(input)) invalid('Enter a US callback number without an extension.', ['phone']);
  let digits = input.replace(/\D/g, '');
  if (digits.length === 11 && digits.startsWith('1')) digits = digits.slice(1);
  if (!/^[2-9]\d{2}[2-9]\d{6}$/.test(digits)) invalid('Enter a valid ten-digit US callback number.', ['phone']);
  if (input.startsWith('+') && !input.startsWith('+1')) invalid('This workspace currently accepts US callback numbers.', ['phone']);
  return '+1' + digits;
}
function conversation(value) {
  if (!Array.isArray(value) || value.length > 60) invalid('Keep the conversation to 60 messages.', ['conversation']);
  let total = 0;
  return value.map(entry => {
    object(entry, ['role', 'text']);
    if (!['customer', 'assistant'].includes(entry.role)) invalid('Unsupported conversation role.', ['conversation']);
    const content = text(entry.text, 'conversation', 2000, true);
    total += content.length;
    if (total > 20000) invalid('Keep the conversation below 20,000 characters.', ['conversation']);
    return { role: entry.role, text: content };
  });
}
function validateLeadInput(input) {
  object(input, LEAD_KEYS);
  const result = {
    customerName: text(input.customerName, 'customerName', 120, true),
    phone: normalizePhone(input.phone),
    job: text(input.job, 'job', 2000, true),
    zip: text(input.zip, 'zip', 5, true),
    callbackWindow: text(input.callbackWindow, 'callbackWindow', 200),
    requestedWorkDate: text(input.requestedWorkDate, 'requestedWorkDate', 200),
    contactPermission: input.contactPermission,
    conversation: conversation(input.conversation)
  };
  if (!/^\d{5}$/.test(result.zip)) invalid('Enter a five-digit job ZIP.', ['zip']);
  if (!/[a-z]/i.test(result.job)) invalid('Describe the electrical work.', ['job']);
  if (!PERMISSIONS.includes(result.contactPermission)) invalid('Select the recorded contact permission.', ['contactPermission']);
  return result;
}
function validateProfileInput(input) {
  object(input, ['version', 'businessName', 'facts']);
  if (!Number.isSafeInteger(input.version) || input.version < 1) invalid('Use the current business profile version.', ['version']);
  object(input.facts, FACT_KEYS);
  const facts = {};
  for (const key of FACT_KEYS) {
    const entry = object(input.facts[key], ['verified', 'answer']);
    if (typeof entry.verified !== 'boolean') invalid('Use a confirmation checkbox for business answers.', ['facts']);
    const answer = text(entry.answer, 'facts', 1000);
    if (entry.verified && !answer) invalid('A confirmed business answer cannot be empty.', ['facts']);
    facts[key] = { verified: entry.verified, answer };
  }
  return { version: input.version, businessName: text(input.businessName, 'businessName', 100, true), facts };
}
function evidence(input) {
  const customerText = [input.job, ...input.conversation.filter(item => item.role === 'customer').map(item => item.text)];
  return { safetyHold: customerText.some(value => intake.isUrgent(value)), optedOut: input.contactPermission === 'opted_out' || customerText.some(value => intake.isOptOut(value)) };
}
function digest(value) { return crypto.createHash('sha256').update(value).digest('hex'); }
function ensurePrivateDirectory(dataDir) {
  const resolved = assertPrivateDirectory(dataDir, { create: true });
  const filename = path.join(resolved, 'workspace.sqlite');
  let present;
  try { fs.lstatSync(filename); present = true; }
  catch (error) { if (error.code !== 'ENOENT') throw error; present = false; }
  if (!present) {
    assertUnusedPath(filename);
    // Sidecars must not pre-exist a missing database. Opening SQLite must never
    // follow a linked WAL/SHM path or adopt an unrelated journal file.
    assertUnusedPath(filename + '-wal');
    assertUnusedPath(filename + '-shm');
    assertUnusedPath(filename + '-journal');
    const fd = fs.openSync(filename, 'wx', 0o600);
    fs.closeSync(fd);
  }
  return existingDatabasePath(resolved);
}

const SCHEMA_COLUMNS = Object.freeze({
  ...CREDENTIAL_COLUMNS,
  ...CALENDAR_COLUMNS,
  ...TASK_COLUMNS,
  ...LIFECYCLE_COLUMNS,
  assistant_usage: USAGE_SCHEMA_COLUMNS,
  businesses: ['id', 'name', 'version', 'facts_json', 'created_at'],
  users: ['id', 'business_id', 'username', 'password_hash', 'created_at'],
  sessions: ['token_hash', 'user_id', 'created_at', 'last_seen', 'expires_at'],
  login_attempts: ['key', 'started_at', 'attempts'],
  leads: ['id', 'business_id', 'idempotency_key', 'request_hash', 'data_json', 'status', 'version', 'created_at', 'updated_at'],
  messages: ['lead_id', 'business_id', 'position', 'role', 'text'],
  audit: ['id', 'business_id', 'lead_id', 'actor_id', 'action', 'version', 'created_at', 'details_json'],
  suppression: ['business_id', 'phone', 'created_at'],
  panel_projects: ['id', 'business_id', 'idempotency_key', 'request_hash', 'name', 'notes', 'rows_json', 'version', 'created_at', 'updated_at'],
  panel_sources: ['id', 'project_id', 'business_id', 'idempotency_key', 'request_hash', 'name', 'mime', 'bytes', 'width', 'height', 'created_at']
});
const TABLE_SQL = Object.freeze({
  "businesses": "CREATE TABLE businesses (id TEXT PRIMARY KEY, name TEXT NOT NULL, version INTEGER NOT NULL, facts_json TEXT NOT NULL, created_at INTEGER NOT NULL) STRICT",
  "users": "CREATE TABLE users (id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id), username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created_at INTEGER NOT NULL) STRICT",
  "sessions": "CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), created_at INTEGER NOT NULL, last_seen INTEGER NOT NULL, expires_at INTEGER NOT NULL) STRICT",
  "login_attempts": "CREATE TABLE login_attempts (key TEXT PRIMARY KEY, started_at INTEGER NOT NULL, attempts INTEGER NOT NULL) STRICT",
  "leads": "CREATE TABLE leads (id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id), idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, data_json TEXT NOT NULL, status TEXT NOT NULL, version INTEGER NOT NULL, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, UNIQUE(business_id, idempotency_key)) STRICT",
  "messages": "CREATE TABLE messages (lead_id TEXT NOT NULL REFERENCES leads(id), business_id TEXT NOT NULL REFERENCES businesses(id), position INTEGER NOT NULL, role TEXT NOT NULL, text TEXT NOT NULL, PRIMARY KEY(lead_id, position)) STRICT",
  "audit": "CREATE TABLE audit (id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id), lead_id TEXT, actor_id TEXT NOT NULL REFERENCES users(id), action TEXT NOT NULL, version INTEGER NOT NULL, created_at INTEGER NOT NULL, details_json TEXT NOT NULL) STRICT",
  "suppression": "CREATE TABLE suppression (business_id TEXT NOT NULL REFERENCES businesses(id), phone TEXT NOT NULL, created_at INTEGER NOT NULL, PRIMARY KEY(business_id, phone)) STRICT"
});
const INDEX_SQL = Object.freeze({
  "leads_business_created": "CREATE INDEX leads_business_created ON leads(business_id, created_at DESC)",
  "audit_business_lead": "CREATE INDEX audit_business_lead ON audit(business_id, lead_id, created_at)"
});
const AUTO_INDEXES = new Set(['sqlite_autoindex_businesses_1', 'sqlite_autoindex_users_1', 'sqlite_autoindex_users_2', 'sqlite_autoindex_sessions_1', 'sqlite_autoindex_login_attempts_1', 'sqlite_autoindex_leads_1', 'sqlite_autoindex_leads_2', 'sqlite_autoindex_messages_1', 'sqlite_autoindex_audit_1', 'sqlite_autoindex_suppression_1']);
const PANEL_TABLE_SQL = Object.freeze({
  panel_projects: 'CREATE TABLE panel_projects (id TEXT PRIMARY KEY, business_id TEXT NOT NULL REFERENCES businesses(id), idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, name TEXT NOT NULL, notes TEXT NOT NULL, rows_json TEXT NOT NULL, version INTEGER NOT NULL, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, UNIQUE(business_id, idempotency_key), UNIQUE(id, business_id)) STRICT',
  panel_sources: 'CREATE TABLE panel_sources (id TEXT PRIMARY KEY, project_id TEXT NOT NULL, business_id TEXT NOT NULL REFERENCES businesses(id), idempotency_key TEXT NOT NULL, request_hash TEXT NOT NULL, name TEXT NOT NULL, mime TEXT NOT NULL, bytes BLOB NOT NULL, width INTEGER NOT NULL, height INTEGER NOT NULL, created_at INTEGER NOT NULL, FOREIGN KEY(project_id, business_id) REFERENCES panel_projects(id, business_id), UNIQUE(project_id, idempotency_key)) STRICT'
});
const PANEL_INDEX_SQL = Object.freeze({
  panel_projects_business_updated: 'CREATE INDEX panel_projects_business_updated ON panel_projects(business_id, updated_at DESC)',
  panel_sources_project: 'CREATE INDEX panel_sources_project ON panel_sources(project_id, business_id, created_at)'
});
const PANEL_AUTO_INDEXES = ['sqlite_autoindex_panel_projects_1', 'sqlite_autoindex_panel_projects_2', 'sqlite_autoindex_panel_projects_3', 'sqlite_autoindex_panel_sources_1', 'sqlite_autoindex_panel_sources_2'];
const SCHEMA_VERSION = 6;
const SCHEMAS = Object.freeze({
  1: Object.freeze({ tables: TABLE_SQL, indexes: INDEX_SQL, autoIndexes: AUTO_INDEXES }),
  2: Object.freeze({ tables: Object.freeze({ ...TABLE_SQL, ...PANEL_TABLE_SQL }), indexes: Object.freeze({ ...INDEX_SQL, ...PANEL_INDEX_SQL }), autoIndexes: new Set([...AUTO_INDEXES, ...PANEL_AUTO_INDEXES]) }),
  3: Object.freeze({ tables: Object.freeze({ ...TABLE_SQL, ...PANEL_TABLE_SQL, ...LIFECYCLE_TABLE_SQL, ...USAGE_TABLE_SQL }), indexes: Object.freeze({ ...INDEX_SQL, ...PANEL_INDEX_SQL, ...LIFECYCLE_INDEX_SQL, ...USAGE_INDEX_SQL }), autoIndexes: new Set([...AUTO_INDEXES, ...PANEL_AUTO_INDEXES, ...LIFECYCLE_AUTO_INDEXES, ...USAGE_AUTO_INDEXES]) }),
  4: Object.freeze({ tables: Object.freeze({ ...TABLE_SQL, ...PANEL_TABLE_SQL, ...LIFECYCLE_TABLE_SQL, ...USAGE_TABLE_SQL, ...TASK_TABLE_SQL }), indexes: Object.freeze({ ...INDEX_SQL, ...PANEL_INDEX_SQL, ...LIFECYCLE_INDEX_SQL, ...USAGE_INDEX_SQL, ...TASK_INDEX_SQL }), autoIndexes: new Set([...AUTO_INDEXES, ...PANEL_AUTO_INDEXES, ...LIFECYCLE_AUTO_INDEXES, ...USAGE_AUTO_INDEXES, ...TASK_AUTO_INDEXES]) }),
  5: Object.freeze({ tables: Object.freeze({ ...TABLE_SQL, ...PANEL_TABLE_SQL, ...LIFECYCLE_TABLE_SQL, ...USAGE_TABLE_SQL, ...TASK_TABLE_SQL, ...CREDENTIAL_TABLE_SQL }), indexes: Object.freeze({ ...INDEX_SQL, ...PANEL_INDEX_SQL, ...LIFECYCLE_INDEX_SQL, ...USAGE_INDEX_SQL, ...TASK_INDEX_SQL }), autoIndexes: new Set([...AUTO_INDEXES, ...PANEL_AUTO_INDEXES, ...LIFECYCLE_AUTO_INDEXES, ...USAGE_AUTO_INDEXES, ...TASK_AUTO_INDEXES, ...CREDENTIAL_AUTO_INDEXES]) }),
  6: Object.freeze({ tables: Object.freeze({ ...TABLE_SQL, ...PANEL_TABLE_SQL, ...LIFECYCLE_TABLE_SQL, ...USAGE_TABLE_SQL, ...TASK_TABLE_SQL, ...CREDENTIAL_TABLE_SQL, ...CALENDAR_TABLE_SQL }), indexes: Object.freeze({ ...INDEX_SQL, ...PANEL_INDEX_SQL, ...LIFECYCLE_INDEX_SQL, ...USAGE_INDEX_SQL, ...TASK_INDEX_SQL }), autoIndexes: new Set([...AUTO_INDEXES, ...PANEL_AUTO_INDEXES, ...LIFECYCLE_AUTO_INDEXES, ...USAGE_AUTO_INDEXES, ...TASK_AUTO_INDEXES, ...CREDENTIAL_AUTO_INDEXES, ...CALENDAR_AUTO_INDEXES]) })
});
function normalizeSchemaSql(sql) { return sql.trim().replace(/\s+/g, ' ').replace(/\s*([(),])\s*/g, '$1').toLowerCase(); }
function assertWorkspaceSchema(db) {
  const fail = (code = 'unsupported_schema') => {
    const message = code === 'invalid_database' ? 'The workspace database integrity check failed.' : 'Use an existing workspace database with a supported schema version (1 through ' + SCHEMA_VERSION + ').';
    throw Object.assign(new Error(message), { code });
  };
  const version = db.prepare('PRAGMA user_version').get().user_version;
  if (!Object.hasOwn(SCHEMAS, version)) fail();
  const { tables, indexes, autoIndexes } = SCHEMAS[version];
  const schema = db.prepare('SELECT type, name, sql FROM sqlite_schema ORDER BY type, name').all();
  if (schema.length !== Object.keys(tables).length + Object.keys(indexes).length + autoIndexes.size) fail();
  const seen = new Set();
  for (const row of schema) {
    if (seen.has(row.name)) fail();
    seen.add(row.name);
    const expected = row.type === 'table' && Object.hasOwn(tables, row.name) ? tables[row.name]
      : row.type === 'index' && Object.hasOwn(indexes, row.name) ? indexes[row.name] : undefined;
    if (expected) {
      if (typeof row.sql !== 'string' || normalizeSchemaSql(row.sql) !== normalizeSchemaSql(expected)) fail();
    } else if (row.type !== 'index' || row.sql !== null || !autoIndexes.has(row.name)) fail();
  }
  try {
    const check = db.prepare('PRAGMA quick_check').all();
    if (check.length !== 1 || check[0].quick_check !== 'ok' || db.prepare('PRAGMA foreign_key_check').all().length) fail('invalid_database');
  } catch (_) { fail('invalid_database'); }
  return version;
}

function openStore({ dataDir, now = Date.now, create = true } = {}) {
  if (typeof create !== 'boolean') throw new Error('The workspace creation option must be a boolean.');
  const filename = create ? ensurePrivateDirectory(dataDir) : existingDatabasePath(dataDir);
  if ((fs.statSync(filename).mode & 0o600) !== 0o600) throw new Error('The workspace database must permit owner read and write access (0600).');
  // SQLite may contend during the first schema read, before the later pragmas.
  // Install the existing bounded wait at connection open; keep schema validation first.
  const db = new DatabaseSync(filename, { enableForeignKeyConstraints: true, enableDoubleQuotedStringLiterals: false, allowExtension: false, timeout: 3000 });
  try {
    const version = db.prepare('PRAGMA user_version').get().user_version;
    const isEmpty = version === 0 && db.prepare('SELECT count(*) AS n FROM sqlite_schema').get().n === 0;
    // Existing databases must exactly match a supported schema before changing
    // pragmas or DDL. Recovery opens never initialize or migrate a database.
    if (!create || !isEmpty) assertWorkspaceSchema(db);
    db.exec('PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON; PRAGMA secure_delete=ON; PRAGMA busy_timeout=3000;');
    if (create) {
      db.exec('PRAGMA journal_mode=WAL;');
      if (isEmpty || version < SCHEMA_VERSION) {
        db.exec('BEGIN IMMEDIATE');
        try {
          // Another startup may have migrated while this connection waited for
          // the writer lock. Check the current schema inside the transaction.
          const lockedVersion = db.prepare('PRAGMA user_version').get().user_version;
          const lockedEmpty = lockedVersion === 0 && db.prepare('SELECT count(*) AS n FROM sqlite_schema').get().n === 0;
          if (!lockedEmpty) assertWorkspaceSchema(db);
          if (lockedEmpty || lockedVersion < SCHEMA_VERSION) {
            const prior = lockedEmpty ? { tables: {}, indexes: {} } : SCHEMAS[lockedVersion];
            const migrationTime = requestTime(now());
            const contactKey = (businessId, hash) => businessId + '\0' + hash;
            const heldContacts = new Set();
            if (Object.hasOwn(prior.tables, 'safety_holds')) {
              for (const row of db.prepare('SELECT business_id,phone_hash FROM safety_holds').iterate()) heldContacts.add(contactKey(row.business_id, row.phone_hash));
            }
            const legacyLeads = lockedEmpty ? [] : db.prepare('SELECT id,business_id,version,data_json,created_at,updated_at FROM leads').all().map(row => {
              const data = JSON.parse(row.data_json);
              const hash = phoneHash(row.business_id, normalizePhone(data.phone));
              if (data.safetyHold === true) heldContacts.add(contactKey(row.business_id, hash));
              return { row, data, hash };
            });
            const affected = legacyLeads.filter(({ row, data, hash }) => !data.safetyHold && heldContacts.has(contactKey(row.business_id, hash)));
            // Preflight every propagated hold before DDL or record changes. An
            // upgrade must not commit a revision or timestamp that later APIs
            // cannot preserve. Unchanged terminal records remain readable.
            for (const { row } of affected) assertLeadMutation(row, migrationTime);
            const tables = Object.entries(SCHEMAS[SCHEMA_VERSION].tables).filter(([name]) => !Object.hasOwn(prior.tables, name)).map(([, sql]) => sql);
            const indexes = Object.entries(SCHEMAS[SCHEMA_VERSION].indexes).filter(([name]) => !Object.hasOwn(prior.indexes, name)).map(([, sql]) => sql);
            db.exec([...tables, ...indexes].join(';\n') + ';');
            // A migration must preserve existing safety holds before deletion
            // becomes available. These digests contain no transcript or name.
            for (const { row, data, hash } of legacyLeads) {
              if (data.safetyHold === true) db.prepare('INSERT OR IGNORE INTO safety_holds VALUES (?,?,?)').run(row.business_id, hash, migrationTime);
            }
            // Older versions held individual records only. Bring another saved
            // request at the same contact point under review as part of this
            // single migration, without changing its customer fields or notes.
            for (const { row, data } of affected) {
              data.safetyHold = true;
              db.prepare("UPDATE leads SET data_json=?,status='needs_review',version=version+1,updated_at=? WHERE id=? AND business_id=?").run(JSON.stringify(data), migrationTime, row.id, row.business_id);
              const actor = db.prepare('SELECT id FROM users WHERE business_id=? ORDER BY rowid LIMIT 1').get(row.business_id);
              if (actor) db.prepare('INSERT INTO audit VALUES (?,?,?,?,?,?,?,?)').run(crypto.randomUUID(), row.business_id, row.id, actor.id, 'safety.held', row.version + 1, migrationTime, JSON.stringify({ source: 'migration', fields: ['safetyHold', 'status'] }));
            }
            db.exec('PRAGMA user_version=' + SCHEMA_VERSION);
          }
          assertWorkspaceSchema(db);
          db.exec('COMMIT');
        } catch (error) { db.exec('ROLLBACK'); throw error; }
      }
    }
    existingDatabasePath(dataDir);
  } catch (error) {
    db.close();
    throw error;
  }
  const tx = fn => {
    db.exec('BEGIN IMMEDIATE');
    try { const result = fn(); db.exec('COMMIT'); return result; }
    catch (error) { db.exec('ROLLBACK'); throw error; }
  };
  const readSnapshot = fn => {
    // Related rows must describe one saved state. A mutation or export may
    // already own a transaction, which this read must leave unchanged.
    if (db.isTransaction) return fn();
    db.exec('BEGIN');
    try { const result = fn(); db.exec('COMMIT'); return result; }
    catch (error) { db.exec('ROLLBACK'); throw error; }
  };
  const iso = value => new Date(value).toISOString();
  const getActor = actor => {
    if (!actor || typeof actor.id !== 'string' || typeof actor.businessId !== 'string') throw new StoreError(401, 'unauthorized', 'Sign in to continue.');
    const found = db.prepare('SELECT id FROM users WHERE id = ? AND business_id = ?').get(actor.id, actor.businessId);
    if (!found) throw new StoreError(401, 'unauthorized', 'Sign in to continue.');
    return actor;
  };
  const addAudit = (actor, leadId, action, version, details = {}, at = now()) => db.prepare('INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?, ?, ?)').run(crypto.randomUUID(), actor.businessId, leadId, actor.id, action, version, at, JSON.stringify(details));
  function publicUser(row) { return row ? { id: row.id, username: row.username, businessId: row.business_id } : null; }
  function suppressed(businessId, phone) { return !!db.prepare('SELECT 1 FROM suppression WHERE business_id = ? AND phone = ?').get(businessId, phone); }
  function addSuppression(actor, phone, source, currentLeadId, at) {
    if (suppressed(actor.businessId, phone)) return false;
    requestTime(at);
    const affected = db.prepare("SELECT id,version,created_at,updated_at FROM leads WHERE business_id = ? AND status = 'new' AND json_extract(data_json, '$.phone') = ? AND id <> ?").all(actor.businessId, phone, currentLeadId);
    for (const row of affected) assertLeadMutation(row, at);
    db.prepare('INSERT INTO suppression VALUES (?, ?, ?)').run(actor.businessId, phone, at);
    for (const row of affected) {
      db.prepare("UPDATE leads SET status = 'needs_review', version = version + 1, updated_at = ? WHERE id = ? AND business_id = ?").run(at, row.id, actor.businessId);
      addAudit(actor, row.id, 'contact.opted_out', row.version + 1, { source, fields: ['status', 'contactPermission'] }, at);
    }
    return true;
  }
  function addSafetyHold(actor, phone, source, currentLeadId, at) {
    if (schemaVersion < 3) return false;
    const affected = db.prepare("SELECT id,version,data_json,created_at,updated_at FROM leads WHERE business_id=? AND json_extract(data_json,'$.phone')=? AND id<>?")
      .all(actor.businessId, phone, currentLeadId).map(row => ({ row, data: JSON.parse(row.data_json) })).filter(item => !item.data.safetyHold);
    if (lifecycle.isSafetyHeld(actor, phone) && !affected.length) return false;
    requestTime(at);
    for (const { row } of affected) assertLeadMutation(row, at);
    const inserted = lifecycle.preserveSafetyHold(actor, phone, at);
    for (const { row, data } of affected) {
      data.safetyHold = true;
      db.prepare("UPDATE leads SET data_json=?,status='needs_review',version=version+1,updated_at=? WHERE id=? AND business_id=?").run(JSON.stringify(data), at, row.id, actor.businessId);
      addAudit(actor, row.id, 'safety.held', row.version + 1, { source, fields: ['safetyHold', 'status'] }, at);
    }
    return inserted;
  }
  function leadContact(actor, data) {
    const optedOut = suppressed(actor.businessId, data.phone);
    return { contactPermission: optedOut ? 'opted_out' : data.contactPermission, optedOut,
      contactAllowed: !optedOut && !data.safetyHold && data.contactPermission === 'requested_callback' };
  }
  function callbackLeadSummary(actor, id) {
    // Internal callback reads authenticate before opening their read snapshot.
    // Keep the tenant predicate here; queue rows need no transcript or audit.
    const row = db.prepare('SELECT id,version,status,data_json FROM leads WHERE id=? AND business_id=?').get(id, actor.businessId);
    if (!row) throw new StoreError(404, 'not_found', 'The request was not found.');
    const data = JSON.parse(row.data_json);
    return { id: row.id, version: row.version, status: row.status, customerName: data.customerName,
      phone: data.phone, safetyHold: data.safetyHold, ...leadContact(actor, data) };
  }
  function materializeLead(row, actor) {
    if (!row) throw new StoreError(404, 'not_found', 'The request was not found.');
    const data = JSON.parse(row.data_json);
    const contact = leadContact(actor, data);
    const transcript = db.prepare('SELECT role, text FROM messages WHERE lead_id = ? AND business_id = ? ORDER BY position').all(row.id, actor.businessId).map(item => ({ role: item.role, text: item.text }));
    const audit = db.prepare('SELECT * FROM audit WHERE business_id = ? AND lead_id = ? ORDER BY created_at, rowid').all(actor.businessId, row.id).map(item => ({ id: item.id, actorId: item.actor_id, action: item.action, version: item.version, createdAt: iso(item.created_at), details: JSON.parse(item.details_json) }));
    return { id: row.id, version: row.version, createdAt: iso(row.created_at), updatedAt: iso(row.updated_at), status: row.status, ...data, ...contact, conversation: transcript, audit };
  }
  function sourceMetadata(row) {
    return { id: row.id, name: row.name, mime: row.mime, bytes: row.byte_count, width: row.width, height: row.height, createdAt: iso(row.created_at) };
  }
  function projectSources(actor, id) {
    return db.prepare('SELECT id,name,mime,length(bytes) AS byte_count,width,height,created_at FROM panel_sources WHERE project_id=? AND business_id=? ORDER BY created_at,rowid').all(id, actor.businessId).map(sourceMetadata);
  }
  function materializeProject(row, actor) {
    if (!row) throw new StoreError(404, 'not_found', 'The panel project was not found.');
    return { id: row.id, name: row.name, notes: row.notes, rows: JSON.parse(row.rows_json), version: row.version, createdAt: iso(row.created_at), updatedAt: iso(row.updated_at), sources: projectSources(actor, row.id) };
  }
  function assertProjectSources(actor, id, rows) {
    const sourceIds = new Set(projectSources(actor, id).map(source => source.id));
    if (rows.some(row => row.sourceImageId !== null && !sourceIds.has(row.sourceImageId))) throw new StoreError(400, 'source_not_found', 'Choose a source image saved in this project.', ['sourceImageId']);
  }
  function projectDataBytes(project) { return Buffer.byteLength(project.name) + Buffer.byteLength(project.notes) + Buffer.byteLength(JSON.stringify(project.rows)); }
  function assertPanelCapacity(extraBytes) {
    const rows = Number(db.prepare('SELECT coalesce(sum(length(CAST(name AS BLOB))+length(CAST(notes AS BLOB))+length(CAST(rows_json AS BLOB))),0) AS n FROM panel_projects').get().n);
    const images = Number(db.prepare('SELECT coalesce(sum(length(bytes)),0) AS n FROM panel_sources').get().n);
    if (rows + images + extraBytes > panels.MAX_PANEL_DATA_BYTES) throw new StoreError(413, 'panel_storage_limit', 'The local panel storage limit was reached. Export and review storage with the operator before adding more data.');
  }
  const store = {
    filename,
    get calendar() { return calendar; },
    listCredentials(actor, summary = false) { return credentials.list(actor, summary); },
    submitCredential(...args) { return credentials.submit(...args); },
    credentialEvidence(...args) { return credentials.evidence(...args); },
    reviewCredential(...args) { return credentials.review(...args); },
    close() { db.close(); },
    createBusinessOwner({ businessName, username: name, passwordHash, requireEmpty = false }) {
      const validName = text(businessName, 'businessName', 100, true);
      const validUsername = username(name);
      if (typeof passwordHash !== 'string' || !passwordHash.startsWith('scrypt$')) throw new Error('A hashed password is required.');
      if (typeof requireEmpty !== 'boolean') throw new Error('The initial-owner option must be a boolean.');
      return tx(() => {
        // Initial hosted-owner creation must stay inside the same writer
        // transaction as insertion. Another startup cannot add a second owner
        // after an earlier empty-store check. Table names are trusted schema
        // constants, never request or environment input.
        if (requireEmpty && Object.keys(SCHEMAS[schemaVersion].tables).some(table =>
          db.prepare('SELECT 1 FROM "' + table + '" LIMIT 1').get())) {
          throw new StoreError(409, 'owner_store_not_empty', 'Initial owner creation requires an empty workspace. Existing accounts and data were preserved.');
        }
        if (db.prepare('SELECT 1 FROM users WHERE username = ?').get(validUsername)) throw new StoreError(409, 'username_exists', 'That username is already configured.');
        const businessId = crypto.randomUUID(), id = crypto.randomUUID();
        const facts = Object.fromEntries(FACT_KEYS.map(key => [key, { verified: false, answer: '' }]));
        db.prepare('INSERT INTO businesses VALUES (?, ?, 1, ?, ?)').run(businessId, validName, JSON.stringify(facts), now());
        db.prepare('INSERT INTO users VALUES (?, ?, ?, ?, ?)').run(id, businessId, validUsername, passwordHash, now());
        return { id, username: validUsername, businessId };
      });
    },
    findUser(name) { return db.prepare('SELECT * FROM users WHERE username = ?').get(name) || null; },
    publicUser,
    resetOwnerPassword(input) {
      object(input, ['username', 'passwordHash']);
      const name = username(input.username);
      if (typeof input.passwordHash !== 'string' || !/^scrypt\$32768\$8\$3\$[A-Za-z0-9_-]{22}\$[A-Za-z0-9_-]{86}$/.test(input.passwordHash)) throw new StoreError(400, 'invalid_password_hash', 'Use a password hash generated by this workspace.');
      return tx(() => {
        const row = db.prepare('SELECT * FROM users WHERE username = ?').get(name);
        if (!row) throw new StoreError(404, 'owner_not_found', 'The local owner was not found. No account was created.');
        db.prepare('UPDATE users SET password_hash = ? WHERE id = ?').run(input.passwordHash, row.id);
        const revokedSessions = Number(db.prepare('DELETE FROM sessions WHERE user_id = ?').run(row.id).changes);
        db.prepare('DELETE FROM login_attempts WHERE key = ?').run('user:' + digest(name));
        addAudit(publicUser(row), null, 'owner.password_reset', 0, { source: 'local_operator', revokedSessions });
        return { reset: true, userId: row.id, businessId: row.business_id, username: row.username, revokedSessions };
      });
    },
    consumeLoginAttempt(key, maximum) {
      const time = now(), window = 15 * 60 * 1000;
      return tx(() => {
        db.prepare('DELETE FROM login_attempts WHERE started_at < ?').run(time - window);
        const row = db.prepare('SELECT * FROM login_attempts WHERE key = ?').get(key);
        if (row && row.attempts >= maximum) return false;
        db.prepare('INSERT INTO login_attempts VALUES (?, ?, 1) ON CONFLICT(key) DO UPDATE SET attempts = attempts + 1').run(key, time);
        return true;
      });
    },
    resetLoginAttempts(key) { db.prepare('DELETE FROM login_attempts WHERE key = ?').run(key); },
    createSession(userId, tokenHash, expectedPasswordHash) {
      return tx(() => {
        const time = now();
        db.prepare('DELETE FROM sessions WHERE expires_at <= ? OR last_seen <= ?').run(time, time - 30 * 60 * 1000);
        if (expectedPasswordHash === undefined) {
          db.prepare('INSERT INTO sessions VALUES (?, ?, ?, ?, ?)').run(tokenHash, userId, time, time, time + 8 * 60 * 60 * 1000);
        } else {
          if (typeof expectedPasswordHash !== 'string') throw new StoreError(401, 'invalid_credentials', 'The username or password was not accepted.');
          const result = db.prepare('INSERT INTO sessions SELECT ?, id, ?, ?, ? FROM users WHERE id = ? AND password_hash = ?').run(tokenHash, time, time, time + 8 * 60 * 60 * 1000, userId, expectedPasswordHash);
          // Password verification awaits scrypt. A reset may commit while that
          // work is in progress, so the captured hash must still match here.
          if (result.changes !== 1) throw new StoreError(401, 'invalid_credentials', 'The username or password was not accepted.');
        }
      });
    },
    session(tokenHash) {
      const row = db.prepare('SELECT s.*, u.id, u.username, u.business_id FROM sessions s JOIN users u ON u.id = s.user_id WHERE s.token_hash = ?').get(tokenHash);
      if (!row) return null;
      const time = now();
      if (!Number.isSafeInteger(time) || time < 0 || time > 8640000000000000) throw new StoreError(503, 'clock_unavailable', 'Check the workspace clock before continuing.');
      if (row.expires_at <= time || row.last_seen <= time - 30 * 60 * 1000) { store.deleteSession(tokenHash); return null; }
      // Preserve the saved activity point during a wall-clock rollback. Neither
      // the absolute expiry nor the stored idle deadline moves backwards.
      const lastSeen = Math.max(time, row.last_seen, row.created_at);
      if (lastSeen > row.last_seen) db.prepare('UPDATE sessions SET last_seen = ? WHERE token_hash = ?').run(lastSeen, tokenHash);
      return publicUser(row);
    },
    deleteSession(tokenHash) { db.prepare('DELETE FROM sessions WHERE token_hash = ?').run(tokenHash); },
    isSuppressed(actor, phone) {
      getActor(actor);
      return suppressed(actor.businessId, normalizePhone(phone));
    },
    suppressPhone(actor, phone) {
      getActor(actor);
      const normalized = normalizePhone(phone);
      return tx(() => {
        const at = now(), inserted = addSuppression(actor, normalized, 'preview', '', at);
        if (inserted) addAudit(actor, null, 'contact.opted_out', 0, { source: 'preview' }, at);
        return true;
      });
    },
    holdPhone(actor, phone) {
      getActor(actor);
      if (schemaVersion < 3) throw new StoreError(409, 'upgrade_required', 'Start the current workspace version before recording a safety hold.');
      const normalized = normalizePhone(phone);
      return tx(() => {
        const at = now(), inserted = addSafetyHold(actor, normalized, 'preview', '', at);
        if (inserted) addAudit(actor, null, 'safety.held', 0, { source: 'preview' }, at);
        return true;
      });
    },
    getProfile(actor) {
      getActor(actor);
      const row = db.prepare('SELECT * FROM businesses WHERE id = ?').get(actor.businessId);
      return { business: { id: row.id, name: row.name }, version: row.version, facts: JSON.parse(row.facts_json) };
    },
    updateProfile(actor, input) {
      getActor(actor); const valid = validateProfileInput(input);
      return tx(() => {
        const current = db.prepare('SELECT version FROM businesses WHERE id = ?').get(actor.businessId);
        if (!current || current.version !== valid.version) throw new StoreError(409, 'version_conflict', 'The business profile changed. Reload it before saving.');
        if (current.version === Number.MAX_SAFE_INTEGER) throw new StoreError(409, 'version_exhausted', 'This business profile reached its revision limit. Export the saved records and ask the operator to review it.');
        const version = current.version + 1;
        const result = db.prepare('UPDATE businesses SET name = ?, facts_json = ?, version = ? WHERE id = ? AND version = ?').run(valid.businessName, JSON.stringify(valid.facts), version, actor.businessId, valid.version);
        if (result.changes !== 1) throw new StoreError(409, 'version_conflict', 'The business profile changed. Reload it before saving.');
        addAudit(actor, null, 'profile.updated', version, { fields: ['businessName', 'facts'] });
        return store.getProfile(actor);
      });
    },
    listLeads(actor) {
      getActor(actor);
      return readSnapshot(() => db.prepare('SELECT * FROM leads WHERE business_id = ? ORDER BY created_at DESC, rowid DESC').all(actor.businessId).map(row => materializeLead(row, actor)));
    },
    exportBusiness(actor) {
      getActor(actor);
      // A deferred read transaction gives profile, requests, transcripts and
      // audit records one consistent snapshot while another connection writes.
      db.exec('BEGIN');
      try {
        const result = { profile: store.getProfile(actor), leads: store.listLeads(actor), callbackTasks: schemaVersion >= 4 ? callbackTasks.export(actor) : [],
          ...(schemaVersion >= 6 && calendar.account(actor).version > 0 ? { calendar: { settings: calendar.summary(actor), bookings: calendar.list(actor) } } : {}) };
        db.exec('COMMIT');
        return result;
      } catch (error) {
        db.exec('ROLLBACK');
        throw error;
      }
    },
    getLead(actor, id) {
      getActor(actor);
      return readSnapshot(() => materializeLead(db.prepare('SELECT * FROM leads WHERE id = ? AND business_id = ?').get(id, actor.businessId), actor));
    },
    createLead(actor, input, idempotencyKey) {
      getActor(actor);
      if (typeof idempotencyKey !== 'string' || !/^[A-Za-z0-9_-]{16,128}$/.test(idempotencyKey)) invalid('A request retry identifier is required.');
      const valid = validateLeadInput(input);
      const requestHash = digest(JSON.stringify(valid));
      return tx(() => {
        lifecycle.assertNotDeleted(actor, 'lead', idempotencyKey);
        const prior = db.prepare('SELECT * FROM leads WHERE business_id = ? AND idempotency_key = ?').get(actor.businessId, idempotencyKey);
        if (prior) {
          if (prior.request_hash !== requestHash) throw new StoreError(409, 'idempotency_conflict', 'This retry identifier belongs to different request details.');
          return { lead: materializeLead(prior, actor), created: false };
        }
        const time = requestTime(now());
        const flags = evidence(valid);
        const { conversation: transcript, ...data } = valid;
        data.notes = ''; data.safetyHold = flags.safetyHold || lifecycle.isSafetyHeld(actor, valid.phone);
        if (data.safetyHold) addSafetyHold(actor, valid.phone, 'lead', '', time);
        if (flags.optedOut) addSuppression(actor, valid.phone, 'lead', '', time);
        const needsReview = data.safetyHold || suppressed(actor.businessId, valid.phone) || valid.contactPermission !== 'requested_callback';
        const id = crypto.randomUUID();
        db.prepare('INSERT INTO leads VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?)').run(id, actor.businessId, idempotencyKey, requestHash, JSON.stringify(data), needsReview ? 'needs_review' : 'new', time, time);
        const statement = db.prepare('INSERT INTO messages VALUES (?, ?, ?, ?, ?)');
        transcript.forEach((item, index) => statement.run(id, actor.businessId, index, item.role, item.text));
        addAudit(actor, id, 'lead.created', 1, { fields: LEAD_KEYS.filter(key => key !== 'conversation'), messageCount: transcript.length }, time);
        if (flags.optedOut) addAudit(actor, id, 'contact.opted_out', 1, {}, time);
        return { lead: store.getLead(actor, id), created: true };
      });
    },
    updateLead(actor, id, input) {
      getActor(actor);
      const allowed = ['version', 'status', 'notes', ...LEAD_KEYS.filter(key => key !== 'conversation')];
      object(input, allowed, ['version', 'status']);
      if (!Number.isSafeInteger(input.version) || input.version < 1) invalid('Use the current request version.', ['version']);
      if (!STATUSES.includes(input.status)) invalid('Select a supported request status.', ['status']);
      return tx(() => {
        const existing = store.getLead(actor, id);
        if (existing.version !== input.version) throw new StoreError(409, 'version_conflict', 'This request changed. Reload it before saving.');
        const time = requestTime(now());
        assertLeadMutation(existing, time);
        const candidate = Object.fromEntries(LEAD_KEYS.map(key => [key, Object.hasOwn(input, key) ? input[key] : existing[key]]));
        const valid = validateLeadInput(candidate);
        const { conversation: transcript, ...data } = valid;
        const flags = evidence(valid);
        data.notes = Object.hasOwn(input, 'notes') ? text(input.notes, 'notes', 2000) : existing.notes;
        data.safetyHold = existing.safetyHold || flags.safetyHold || lifecycle.isSafetyHeld(actor, valid.phone);
        if (data.safetyHold) {
          // Keep both contact points restricted when an already held record is corrected.
          if (existing.safetyHold) addSafetyHold(actor, existing.phone, 'lead', id, time);
          addSafetyHold(actor, valid.phone, 'lead', id, time);
        }
        if (flags.optedOut) addSuppression(actor, valid.phone, 'lead', id, time);
        const optedOut = suppressed(actor.businessId, valid.phone);
        if (data.safetyHold && input.status !== 'needs_review') throw new StoreError(409, 'safety_review_required', 'This request has a safety hold and must remain under review.');
        if (optedOut && ['new', 'contacted'].includes(input.status)) throw new StoreError(409, 'contact_blocked', 'This number is opted out. Keep it under review or close the request.');
        if (valid.contactPermission !== 'requested_callback' && ['new', 'contacted'].includes(input.status)) throw new StoreError(409, 'contact_permission_required', 'Record the callback request before marking it new or contacted.');
        const next = input.version + 1;
        db.prepare('UPDATE leads SET data_json = ?, status = ?, version = ?, updated_at = ? WHERE id = ? AND business_id = ? AND version = ?').run(JSON.stringify(data), input.status, next, time, id, actor.businessId, input.version);
        addAudit(actor, id, 'lead.updated', next, { fields: Object.keys(input).filter(key => key !== 'version') }, time);
        if (flags.optedOut && !existing.optedOut) addAudit(actor, id, 'contact.opted_out', next, {}, time);
        return store.getLead(actor, id);
      });
    },
    listPanelProjects(actor) {
      getActor(actor);
      return db.prepare('SELECT p.*, (SELECT count(*) FROM panel_sources s WHERE s.project_id=p.id AND s.business_id=p.business_id) AS source_count FROM panel_projects p WHERE p.business_id=? ORDER BY p.updated_at DESC,p.rowid DESC').all(actor.businessId).map(row => {
        const rows = JSON.parse(row.rows_json);
        return { id: row.id, name: row.name, version: row.version, createdAt: iso(row.created_at), updatedAt: iso(row.updated_at), rowCount: rows.length, unreviewedCount: rows.filter(item => item.reviewStatus === 'unreviewed').length, sourceCount: row.source_count };
      });
    },
    getPanelProject(actor, id) {
      getActor(actor);
      return readSnapshot(() => materializeProject(db.prepare('SELECT * FROM panel_projects WHERE id=? AND business_id=?').get(id, actor.businessId), actor));
    },
    createPanelProject(actor, input, idempotencyKey) {
      getActor(actor);
      panels.validateIdempotencyKey(idempotencyKey);
      const valid = panels.validateProject(input);
      if (valid.rows.some(row => row.sourceImageId !== null)) throw new StoreError(400, 'source_not_found', 'Save a project before attaching its source images.', ['sourceImageId']);
      const requestHash = digest(JSON.stringify(valid));
      return tx(() => {
        lifecycle.assertNotDeleted(actor, 'panel_project', idempotencyKey);
        const prior = db.prepare('SELECT * FROM panel_projects WHERE business_id=? AND idempotency_key=?').get(actor.businessId, idempotencyKey);
        if (prior) {
          if (prior.request_hash !== requestHash) throw new StoreError(409, 'idempotency_conflict', 'This retry identifier belongs to different panel project details.');
          return { project: materializeProject(prior, actor), created: false };
        }
        if (db.prepare('SELECT count(*) AS n FROM panel_projects WHERE business_id=?').get(actor.businessId).n >= panels.MAX_PROJECTS_PER_BUSINESS) throw new StoreError(409, 'project_limit', 'The local workspace supports up to 200 panel projects per business.');
        assertPanelCapacity(projectDataBytes(valid));
        const id = crypto.randomUUID(), time = panels.writeTime(now());
        db.prepare('INSERT INTO panel_projects VALUES (?,?,?,?,?,?,?,1,?,?)').run(id, actor.businessId, idempotencyKey, requestHash, valid.name, valid.notes, JSON.stringify(valid.rows), time, time);
        addAudit(actor, null, 'panel.created', 1, { projectId: id, rowCount: valid.rows.length }, time);
        return { project: store.getPanelProject(actor, id), created: true };
      });
    },
    updatePanelProject(actor, id, input) {
      getActor(actor);
      const valid = panels.validateProject(input, { update: true });
      return tx(() => {
        const existing = store.getPanelProject(actor, id);
        if (existing.version !== valid.version) throw new StoreError(409, 'version_conflict', 'This panel project changed. Reload it before saving.');
        const version = panels.nextVersion(existing.version), time = panels.writeTime(now(), Date.parse(existing.updatedAt));
        assertProjectSources(actor, id, valid.rows);
        assertPanelCapacity(projectDataBytes(valid) - projectDataBytes(existing));
        db.prepare('UPDATE panel_projects SET name=?,notes=?,rows_json=?,version=?,updated_at=? WHERE id=? AND business_id=? AND version=?').run(valid.name, valid.notes, JSON.stringify(valid.rows), version, time, id, actor.businessId, valid.version);
        addAudit(actor, null, 'panel.updated', version, { projectId: id, fields: ['name', 'notes', 'rows'], rowCount: valid.rows.length }, time);
        return store.getPanelProject(actor, id);
      });
    },
    addPanelSource(actor, id, input, idempotencyKey) {
      getActor(actor);
      panels.validateIdempotencyKey(idempotencyKey);
      // The image inspection runs locally without reading a client path or URL.
      const valid = panels.validateSource(input, require('./ocr.cjs').inspectImage);
      const requestHash = digest(JSON.stringify({ name: valid.name, mime: valid.mime, hash: digest(valid.bytes) }));
      return tx(() => {
        const project = store.getPanelProject(actor, id);
        lifecycle.assertNotDeleted(actor, 'panel_source', idempotencyKey, id);
        const prior = db.prepare('SELECT id,request_hash FROM panel_sources WHERE project_id=? AND business_id=? AND idempotency_key=?').get(id, actor.businessId, idempotencyKey);
        if (prior) {
          if (prior.request_hash !== requestHash) throw new StoreError(409, 'idempotency_conflict', 'This retry identifier belongs to a different source image.');
          return { project, source: project.sources.find(source => source.id === prior.id), created: false };
        }
        if (project.version !== valid.version) throw new StoreError(409, 'version_conflict', 'This panel project changed. Reload it before attaching an image.');
        const version = panels.nextVersion(project.version), time = panels.writeTime(now(), Date.parse(project.updatedAt));
        if (project.sources.length >= panels.MAX_SOURCES) throw new StoreError(409, 'source_limit', 'A panel project supports up to five source images.');
        assertPanelCapacity(valid.bytes.length);
        const sourceId = crypto.randomUUID();
        db.prepare('INSERT INTO panel_sources VALUES (?,?,?,?,?,?,?,?,?,?,?)').run(sourceId, id, actor.businessId, idempotencyKey, requestHash, valid.name, valid.mime, valid.bytes, valid.width, valid.height, time);
        db.prepare('UPDATE panel_projects SET version=?,updated_at=? WHERE id=? AND business_id=? AND version=?').run(version, time, id, actor.businessId, valid.version);
        addAudit(actor, null, 'panel.source_added', version, { projectId: id, sourceId }, time);
        const updated = store.getPanelProject(actor, id);
        return { project: updated, source: updated.sources.find(source => source.id === sourceId), created: true };
      });
    },
    getPanelSource(actor, id, sourceId) {
      getActor(actor);
      const row = db.prepare('SELECT id,name,mime,length(bytes) AS byte_count,bytes,width,height,created_at FROM panel_sources WHERE id=? AND project_id=? AND business_id=?').get(sourceId, id, actor.businessId);
      if (!row) throw new StoreError(404, 'not_found', 'The source image was not found.');
      return { ...sourceMetadata(row), data: Buffer.from(row.bytes) };
    },
    exportPanelProject(actor, id) {
      return panels.exportProjectCsv(store.getPanelProject(actor, id));
    },
    isSafetyHeld(actor, phone) { getActor(actor); return lifecycle.isSafetyHeld(actor, normalizePhone(phone)); },
    deleteLead(...args) { return lifecycle.deleteLead(...args); },
    deleteLeadConversation(...args) { return lifecycle.deleteLeadConversation(...args); },
    deletePanelProject(...args) { return lifecycle.deletePanelProject(...args); },
    deletePanelSource(...args) { return lifecycle.deletePanelSource(...args); },
    reviewRetention(...args) { requireUsageSchema(); return retentionReview(...args); },
    reserveAssistantUsage(...args) { requireUsageSchema(); return usage.reserve(...args); },
    finishAssistantUsage(...args) { requireUsageSchema(); return usage.finish(...args); },
    getAssistantUsage(...args) { requireUsageSchema(); return usage.summary(...args); },
    createCallbackTask(...args) { return callbackTasks.create(...args); },
    updateCallbackTask(...args) { return callbackTasks.update(...args); },
    listCallbackTasks(...args) { return callbackTasks.list(...args); }
  };
  const schemaVersion = db.prepare('PRAGMA user_version').get().user_version;
  function requireUsageSchema() { if (schemaVersion < 3) throw new StoreError(409, 'upgrade_required', 'Start the current workspace version before using assistance.'); }
  const usage = createUsageLedger({ db, tx, now, getActor, StoreError });
  const retentionReview = createRetentionReview({ db, now, getActor, StoreError, callbackTasksEnabled: schemaVersion >= 4 });
  const lifecycle = createLifecycle({ db, tx, now, getActor, store, StoreError, addAudit, assertLeadMutation, enabled: schemaVersion >= 3, callbackTasksEnabled: schemaVersion >= 4 });
  const callbackTasks = createCallbackTasks({ db, tx, now, getActor, store, StoreError, addAudit, readLeadSummary: callbackLeadSummary, enabled: schemaVersion >= 4 });
  const credentials = createCredentials({ db, tx, now, getActor, enabled: schemaVersion >= 5 });
  const calendar = createCalendarStore({ db, tx, now, getActor, enabled: schemaVersion >= 6 });
  return store;
}

module.exports = { openStore, StoreError, FACT_KEYS, STATUSES, PERMISSIONS, LEAD_KEYS, SCHEMA_COLUMNS, SCHEMAS, SCHEMA_VERSION, assertWorkspaceSchema, normalizePhone, validateLeadInput, validateProfileInput, username, object, text, digest };

