'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { renderProductHtml } = require('../workspace/product-ui.cjs');
const ROOT = path.resolve(__dirname, '..');
const read = name => fs.readFileSync(path.join(ROOT, 'workspace', name), 'utf8');

function ids(html) { return [...html.matchAll(/\bid="([^"]+)"/g)].map(match => match[1]); }
function checkUnique(html) {
  const values = ids(html);
  assert.equal(new Set(values).size, values.length, 'Every control keeps a distinct DOM ID');
}
test('SIMPLE.callback | task-first buttons retain guarded navigation, schedule, export, and original forms', () => {
  const html = read('index.html'), client = read('app.js');
  checkUnique(html);
  for (const id of ['quick-preview-link', 'quick-callback-queue', 'nav-inbox', 'nav-schedule',
    'nav-profile', 'preview-link', 'request-search', 'status-filter', 'export-records',
    'inbox-view', 'profile-view', 'schedule-view', 'lead-schedule', 'delete-lead',
    'delete-conversation', 'save-lead', 'sign-out']) assert.match(html, new RegExp('id="' + id + '"'));
  assert.match(html, /id="quick-preview-link" href="\/preview"/);
  assert.match(client, /'quick-preview-link'.*'empty-preview-link'/);
  assert.match(client, /quick-callback-queue'\)\.addEventListener\('click', \(\) => \$\('nav-schedule'\)\.click\(\)\)/);
  assert.match(client, /function guarded\(action\)/);
  assert.match(client, /setView\('schedule'\)/);
  assert.match(client, /exportRecords/);
  const rendered = renderProductHtml(html, { id: 'callback' });
  assert.match(rendered, /data-product-id="callback"/);
  assert.match(rendered, /id="quick-preview-link"/);
  assert.doesNotMatch(rendered, /id="electrical-vendor-directory"/);
});
test('SIMPLE.spreadsheet | top steps link to retained scan, review, export, and supplier controls', () => {
  const html = read('panels.html');
  checkUnique(html);
  assert.match(html, /class="workflow-nav"/);
  for (const destination of ['projects', 'scan', 'parts-title', 'export', 'advanced-tools']) {
    assert.ok(html.includes('href="#' + destination + '"'), destination + ' step link');
    assert.ok(html.includes('id="' + destination + '"'), destination + ' destination');
  }
  const required = ['panel-image','panel-camera','upload-source','panel-parts-body','project-form',
    'project-name','project-notes','save-project','add-ocr-rows','add-part','vendor-catalog',
    'vendor-catalog-import','vendor-match-button','directory-search',
    'directory-more','export-project','export-project-xlsx','delete-project','sign-out'];
  for (const id of required) assert.ok(html.includes('id="' + id + '"'), id);
  const exportAt = html.indexOf('id="export"');
  const advancedAt = html.indexOf('id="advanced-tools"');
  const deleteAt = html.indexOf('id="delete-project"');
  assert.ok(exportAt > 0 && exportAt < advancedAt && advancedAt < deleteAt);
  const optional = /<details id="advanced-tools" class="panel advanced-tools">([\s\S]*?)<\/details>/;
  const match = optional.exec(html);
  assert.ok(match, 'Supplier controls are accessible through a native expandable section');
  assert.match(match[1], /<summary>[\s\S]*Supplier tools/);
  assert.match(match[1], /id="electrical-vendor-directory"/);
  assert.match(match[1], /id="vendor-catalog"/);
  assert.doesNotMatch(match[0].split('>')[0], /\bopen\b/, 'Supplier tools start collapsed');
  const rendered = renderProductHtml(html, { id: 'spreadsheet' });
  assert.match(rendered, /data-product-id="spreadsheet"/);
  assert.match(rendered, /id="advanced-tools"/);
  assert.doesNotMatch(rendered, /href="\/preview"/);
});
test('SIMPLE.spreadsheet | direct links reopen optional tools without losing scanner functionality', () => {
  const client = read('panels.js');
  assert.match(client, /'#advanced-tools', '#vendor-catalog', '#electrical-vendor-directory'/);
  assert.match(client, /\$\('advanced-tools'\)\.open = true/);
  assert.match(client, /uploadSource/);
  assert.match(client, /extractSource\(autoSavedSource, \{ autoFill: true \}\)/);
  assert.match(client, /exportProject\('csv'\)/);
  assert.match(client, /exportProject\('xlsx'\)/);
});
test('SIMPLE.mobile | iPhone layouts retain accessible primary controls and do not hide features', () => {
  const css = read('platform.css');
  assert.match(css, /@media \(max-width: 680px\)/);
  assert.match(css, /body\[data-product-id="callback"\] \.main-nav/);
  assert.match(css, /body\[data-product-id="spreadsheet"\] \.main-nav/);
  assert.match(css, /\.workflow-nav a:focus-visible/);
  assert.match(css, /\.advanced-tools > summary/);
  assert.match(css, /\.inline-help > summary/);
  assert.doesNotMatch(css, /#(?:project-form|lead-schedule|export-project|export-records)\s*\{[^}]*display:\s*none/);
});
