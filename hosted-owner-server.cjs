'use strict';

// Hosting is an explicit fixed-entrypoint choice. The existing local programs
// keep their loopback configuration. No request header selects an origin,
// product, data directory, owner or external provider.
const fs = require('node:fs');
const path = require('node:path');
const { isIP } = require('node:net');
const { DatabaseSync } = require('node:sqlite');
const { validateOrigin } = require('./workspace/api.cjs');
const { separatedProduct, MARKER, bindProductDirectory, readProductBinding, openProductStore } = require('./workspace/products.cjs');
const { assertPrivateDirectory, assertPrivateRegularFile } = require('./workspace/file-safety.cjs');
const { startConfiguredWorkspace } = require('./workspace-server.cjs');

const OWNER_MARKER = 'owner-test-binding.json';
const OWNER_USERNAME = 'dom';
const BUSINESS_NAME = 'Dom owner test';

function hostnameAccepted(value) {
  return typeof value === 'string' && value.length <= 253 && !isIP(value)
    && value !== 'localhost' && !value.endsWith('.localhost')
    && value.split('.').length >= 2
    && value.split('.').every(label => /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(label));
}

function hostedOwnerConfig(productId, env = process.env) {
  const product = separatedProduct(productId);
  const rawPort = env.PORT === undefined ? '10000' : env.PORT;
  if (typeof rawPort !== 'string' || !/^\d+$/.test(rawPort) || Number(rawPort) < 1 || Number(rawPort) > 65535) {
    throw new Error('PORT must be a number from 1 to 65535.');
  }
  let origin = env.PANELREPLY_OWNER_TEST_ORIGIN;
  if (origin === undefined) {
    if (!hostnameAccepted(env.RENDER_EXTERNAL_HOSTNAME)) throw new Error('Set an exact HTTPS PANELREPLY_OWNER_TEST_ORIGIN or a valid RENDER_EXTERNAL_HOSTNAME.');
    origin = 'https://' + env.RENDER_EXTERNAL_HOSTNAME;
  }
  const parsed = validateOrigin(origin);
  if (parsed.protocol !== 'https:' || parsed.port || !hostnameAccepted(parsed.hostname)) {
    throw new Error('Hosted owner testing requires one exact HTTPS origin on its configured hostname.');
  }
  const dataDir = env[product.envPrefix + '_DATA_DIR'];
  if (typeof dataDir !== 'string' || !dataDir || dataDir.includes('\0') || !path.isAbsolute(dataDir)) {
    throw new Error('Set an absolute, owner-only ' + product.envPrefix + '_DATA_DIR before starting.');
  }
  return Object.freeze({ product: product.id, port: Number(rawPort), origin, host: '0.0.0.0', dataDir: path.resolve(dataDir), runtimeMode: 'owner-test' });
}

function passwordHashAccepted(value) {
  if (typeof value !== 'string' || !/^scrypt\$32768\$8\$3\$[A-Za-z0-9_-]{22}\$[A-Za-z0-9_-]{86}$/.test(value)) return false;
  const parts = value.split('$');
  return [4, 5].every(index => Buffer.from(parts[index], 'base64url').toString('base64url') === parts[index]);
}

function ownerBinding(product) {
  return { format: 'panelreply-owner-test-binding', version: 1, product, username: OWNER_USERNAME };
}

function readOwnerBinding(dataDir, product) {
  const filename = assertPrivateRegularFile(path.join(dataDir, OWNER_MARKER));
  if (fs.statSync(filename).size > 1024) throw new Error('The owner-test binding is invalid. Existing data was preserved.');
  let value;
  try { value = JSON.parse(fs.readFileSync(filename, 'utf8')); }
  catch (_) { throw new Error('The owner-test binding is invalid. Existing data was preserved.'); }
  const expected = ownerBinding(product);
  if (!value || typeof value !== 'object' || Array.isArray(value)
    || Object.keys(value).length !== Object.keys(expected).length
    || Object.keys(expected).some(key => value[key] !== expected[key])) {
    throw new Error('The data directory is not bound to this owner test. Existing data was preserved.');
  }
}

function writeOwnerBinding(dataDir, product) {
  let descriptor;
  try {
    descriptor = fs.openSync(path.join(dataDir, OWNER_MARKER), 'wx', 0o600);
    fs.writeFileSync(descriptor, JSON.stringify(ownerBinding(product)) + '\n');
    fs.fsyncSync(descriptor);
  } catch (error) {
    if (error.code !== 'EEXIST') throw error;
  } finally { if (descriptor !== undefined) fs.closeSync(descriptor); }
  readOwnerBinding(dataDir, product);
}

function accountState(store) {
  // The store has already verified the private path and exact supported
  // schema. A read transaction keeps account counts and identity consistent.
  const database = new DatabaseSync(assertPrivateRegularFile(store.filename), {
    readOnly: true, enableForeignKeyConstraints: true, enableDoubleQuotedStringLiterals: false, allowExtension: false
  });
  try {
    database.exec('BEGIN');
    const users = database.prepare('SELECT count(*) AS n FROM users').get().n;
    const businesses = database.prepare('SELECT count(*) AS n FROM businesses').get().n;
    const owner = database.prepare('SELECT u.id, u.username, u.business_id, u.password_hash FROM users u JOIN businesses b ON b.id = u.business_id WHERE u.username = ?').get(OWNER_USERNAME) || null;
    database.exec('COMMIT');
    return { users, businesses, owner };
  } finally { database.close(); }
}

function bootstrapHostedOwner(config, env = process.env) {
  const product = separatedProduct(config.product);
  const providedHash = env.PANELREPLY_OWNER_PASSWORD_HASH;
  if (providedHash !== undefined && !passwordHashAccepted(providedHash)) {
    throw new Error('PANELREPLY_OWNER_PASSWORD_HASH must be generated by the workspace password hasher.');
  }
  let exists;
  try { fs.lstatSync(config.dataDir); exists = true; }
  catch (error) { if (error.code !== 'ENOENT') throw error; exists = false; }
  // Do not create a directory, binding or database without initial credentials.
  if (!exists && !providedHash) throw new Error('Initial owner testing requires PANELREPLY_OWNER_PASSWORD_HASH.');
  const dataDir = assertPrivateDirectory(config.dataDir, { create: !exists });
  let contents = fs.readdirSync(dataDir);
  if (!contents.includes(OWNER_MARKER)) {
    if (!providedHash) throw new Error('Initial owner testing requires PANELREPLY_OWNER_PASSWORD_HASH.');
    // A crash after the product marker but before this marker is resumable.
    // An existing database or any other contents may never be adopted.
    if (contents.length && !(contents.length === 1 && contents[0] === MARKER
      && readProductBinding(dataDir)?.product === product.id)) {
      throw new Error('Owner testing requires a fresh data directory. Existing data was preserved.');
    }
    bindProductDirectory(dataDir, product.id);
    writeOwnerBinding(dataDir, product.id);
  }
  readOwnerBinding(dataDir, product.id);
  if (readProductBinding(dataDir)?.product !== product.id) throw new Error('The owner-test product binding does not match.');
  contents = fs.readdirSync(dataDir);
  if (!contents.includes('workspace.sqlite') && !providedHash) throw new Error('Initial owner testing requires PANELREPLY_OWNER_PASSWORD_HASH.');
  const store = openProductStore({ product: product.id, dataDir });
  try {
    let state = accountState(store);
    let created = false;
    if (state.users === 0 && state.businesses === 0) {
      if (!providedHash) throw new Error('Initial owner testing requires PANELREPLY_OWNER_PASSWORD_HASH.');
      try {
        store.createBusinessOwner({ businessName: BUSINESS_NAME, username: OWNER_USERNAME, passwordHash: providedHash, requireEmpty: true });
        created = true;
      } catch (error) {
        // A competing authorized startup can win the transaction. Re-read its
        // complete state, but never reset its password or create another user.
        if (error.code !== 'owner_store_not_empty') throw error;
      }
      state = accountState(store);
    }
    if (state.users !== 1 || state.businesses !== 1 || !state.owner
      || !passwordHashAccepted(state.owner.password_hash)) {
      throw new Error('Owner testing requires exactly one enabled dom owner and one business. Existing accounts and credentials were preserved.');
    }
    return { product: product.id, username: OWNER_USERNAME, created };
  } finally { store.close(); }
}

function startHostedOwner(product, env = process.env) {
  const config = hostedOwnerConfig(product, env);
  bootstrapHostedOwner(config, env);
  // Required isolation can make extraction unavailable on an unsupported host.
  // It must never fall back to a worker with weaker access restrictions.
  return startConfiguredWorkspace(config, { ocrIsolation: 'required' });
}

module.exports = { OWNER_MARKER, OWNER_USERNAME, hostedOwnerConfig, passwordHashAccepted, bootstrapHostedOwner, startHostedOwner };
