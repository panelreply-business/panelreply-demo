'use strict';

// Product catalog data belongs to its owner and is NEVER assumed to be
// manufacturer-verified. This module does not fetch or scrape any vendor.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { StoreError } = require('./store.cjs');
const { assertPrivateDirectory, assertPrivateRegularFile } = require('./file-safety.cjs');

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
const FORMAT = 'panelreply-owner-vendor-catalog';
const MAX_VENDORS = 40;
const MAX_PRODUCTS_PER_UPLOAD = 1500;
const MAX_PRODUCTS = 25000;
const MAX_FILE_BYTES = 12 * 1024 * 1024;

function invalid(message, status = 400, code = 'invalid_catalog') {
  throw new StoreError(status, code, message);
}
function keys(value, allowed) {
  return value && typeof value === 'object' && !Array.isArray(value)
    && Object.keys(value).every(key => allowed.includes(key));
}
function string(value, max, required = true) {
  return typeof value === 'string' && value.length <= max
    && value.isWellFormed() && !/[\u0000-\u001f\u007f]/u.test(value)
    && (!required || value.trim().length > 0);
}
function normalized(value) {
  return String(value || '').normalize('NFKC').trim().replace(/\s+/g, ' ').toUpperCase();
}
function catalogFile(store, actor) {
  if (!store || typeof store.filename !== 'string' || !path.isAbsolute(store.filename)
    || !actor || !UUID.test(actor.businessId)) invalid('A private business catalog is required.', 401);
  const directory = assertPrivateDirectory(path.dirname(store.filename));
  assertPrivateRegularFile(store.filename);
  return path.join(directory, 'vendor-catalog-' + actor.businessId + '.json');
}
function blank(businessId) {
  return { format: FORMAT, version: 1, businessId, revision: 0, vendors: [] };
}
function read(store, actor) {
  const filename = catalogFile(store, actor);
  let present = false;
  try { fs.lstatSync(filename); present = true; }
  catch (error) { if (error.code !== 'ENOENT') throw error; }
  if (!present) return blank(actor.businessId);
  assertPrivateRegularFile(filename);
  if (fs.statSync(filename).size > MAX_FILE_BYTES) invalid('The stored catalog exceeds its size limit.', 409, 'catalog_invalid');
  let document;
  try { document = JSON.parse(fs.readFileSync(filename, 'utf8')); }
  catch (_) { invalid('The saved vendor catalog could not be read.', 409, 'catalog_invalid'); }
  if (!keys(document, ['format', 'version', 'businessId', 'revision', 'vendors'])
    || document.format !== FORMAT || document.version !== 1 || document.businessId !== actor.businessId
    || !Number.isSafeInteger(document.revision) || document.revision < 0
    || !Array.isArray(document.vendors) || document.vendors.length > MAX_VENDORS) {
    invalid('The saved vendor catalog is invalid. It has not been changed.', 409, 'catalog_invalid');
  }
  return document;
}
function product(value) {
  if (!keys(value, ['partNumber', 'manufacturer', 'description'])
    || !string(value?.partNumber, 128) || !string(value?.manufacturer, 120)
    || !string(value?.description, 1000, false)
    || !normalized(value.partNumber) || !normalized(value.manufacturer)) {
    invalid('Each product needs a part number, manufacturer and description.');
  }
  return {
    partNumber: value.partNumber.trim(),
    manufacturer: value.manufacturer.trim(),
    description: value.description.trim()
  };
}
function cleanImport(input) {
  if (!keys(input, ['vendor', 'sourceUrl', 'expectedRevision', 'products'])
    || !string(input.vendor, 120)
    || typeof input.sourceUrl !== 'string' || input.sourceUrl.length > 1024
    || !Number.isSafeInteger(input.expectedRevision) || input.expectedRevision < 0
    || !Array.isArray(input.products) || !input.products.length || input.products.length > MAX_PRODUCTS_PER_UPLOAD) {
    invalid('Choose one vendor and 1–1,500 catalog products with the expected revision.');
  }
  if (input.sourceUrl && (!/^https:\/\//.test(input.sourceUrl) || /\s/.test(input.sourceUrl))) {
    invalid('Catalog source links must use HTTPS.');
  }
  const seen = new Set(), records = [];
  for (const value of input.products) {
    const p = product(value), key = normalized(p.manufacturer) + '\0' + normalized(p.partNumber);
    if (seen.has(key)) invalid('The same manufacturer and part number appear more than once in this upload.');
    seen.add(key);
    records.push(p);
  }
  return { vendor: input.vendor.trim(), sourceUrl: input.sourceUrl, expectedRevision: input.expectedRevision, products: records };
}
function write(filename, data) {
  const directory = path.dirname(filename);
  const contents = Buffer.from(JSON.stringify(data), 'utf8');
  if (contents.length > MAX_FILE_BYTES) invalid('The combined catalog exceeds its storage limit.', 413, 'catalog_limit');
  const temporary = path.join(directory, '.vendor-catalog-' + crypto.randomUUID() + '.tmp');
  let fd;
  try {
    fd = fs.openSync(temporary, 'wx', 0o600);
    fs.writeFileSync(fd, contents);
    fs.fsyncSync(fd);
    fs.closeSync(fd); fd = undefined;
    try { assertPrivateRegularFile(filename); }
    catch (error) { if (fs.existsSync(filename)) throw error; }
    fs.renameSync(temporary, filename);
    const parent = fs.openSync(directory, fs.constants.O_RDONLY | fs.constants.O_DIRECTORY | fs.constants.O_NOFOLLOW);
    try { fs.fsyncSync(parent); } finally { fs.closeSync(parent); }
  } finally {
    if (fd !== undefined) fs.closeSync(fd);
    if (fs.existsSync(temporary)) fs.unlinkSync(temporary);
  }
}
function importVendor(store, actor, input) {
  const upload = cleanImport(input), old = read(store, actor);
  if (old.revision !== upload.expectedRevision) invalid('The catalog changed. Reload it before importing.', 409, 'catalog_conflict');
  const vendors = old.vendors.filter(item => normalized(item.name) !== normalized(upload.vendor));
  if (vendors.length >= MAX_VENDORS) invalid('The vendor catalog limit has been reached.', 413, 'catalog_limit');
  vendors.push({
    name: upload.vendor,
    sourceUrl: upload.sourceUrl,
    sourceType: 'owner-uploaded',
    importedAt: new Date().toISOString(),
    products: upload.products
  });
  if (vendors.reduce((n, item) => n + item.products.length, 0) > MAX_PRODUCTS) {
    invalid('The product catalog limit has been reached.', 413, 'catalog_limit');
  }
  const next = { ...old, revision: old.revision + 1, vendors };
  write(catalogFile(store, actor), next);
  return summary(next);
}
function summary(value) {
  return {
    revision: value.revision,
    totalProducts: value.vendors.reduce((n, v) => n + v.products.length, 0),
    vendors: value.vendors.map(v => ({
      name: v.name, sourceUrl: v.sourceUrl, sourceType: v.sourceType,
      importedAt: v.importedAt, count: v.products.length
    }))
  };
}
function searchCatalog(store, actor, input) {
  if (!keys(input, ['partNumber', 'manufacturer'])
    || !string(input.partNumber, 128) || !string(input.manufacturer || '', 120, false)) {
    invalid('Enter the part number and optional manufacturer.');
  }
  const pn = normalized(input.partNumber), manufacturer = normalized(input.manufacturer || '');
  if (!pn) invalid('Enter a part number.');
  const value = read(store, actor), found = [];
  for (const vendor of value.vendors) for (const item of vendor.products) {
    if (normalized(item.partNumber) !== pn) continue;
    found.push({
      ...item,
      vendor: vendor.name,
      sourceUrl: vendor.sourceUrl,
      sourceType: 'owner-uploaded',
      match: manufacturer && normalized(item.manufacturer) === manufacturer
        ? 'part_and_manufacturer' : 'part_number_only'
    });
  }
  found.sort((a, b) => (b.match === 'part_and_manufacturer') - (a.match === 'part_and_manufacturer')
    || a.manufacturer.localeCompare(b.manufacturer) || a.vendor.localeCompare(b.vendor));
  return { revision: value.revision, candidates: found.slice(0, 30), total: found.length,
    guidance: found.length ? 'Review the source label before applying any suggestion. Catalog entries were uploaded by the owner and are not independently verified.'
      : 'No matching catalog part was found. Leave unknown fields blank or enter values from the source label.' };
}

module.exports = { importVendor, read, summary, searchCatalog, normalized, cleanImport, FORMAT };
