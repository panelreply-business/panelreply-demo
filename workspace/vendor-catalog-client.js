(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  let csrf = '', catalog = { revision: 0, totalProducts: 0, vendors: [] }, busy = false;
  function note(id, value) { $(id).textContent = value; }
  function make(tag, text) { const el = document.createElement(tag); if (text !== undefined) el.textContent = text; return el; }
  async function api(url, method = 'GET', body) {
    const headers = { Accept: 'application/json' };
    // The first session lookup has no token yet. An empty session pin is
    // rejected as a different session and must not redirect a valid login.
    if (csrf) headers['X-Workspace-Session'] = csrf;
    if (method !== 'GET') headers['X-CSRF-Token'] = csrf;
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const res = await fetch(url, { method, headers, credentials: 'same-origin', cache: 'no-store',
      body: body === undefined ? undefined : JSON.stringify(body) });
    if (res.status === 401) { location.replace('/login'); throw Error('Sign in again.'); }
    const value = await res.json().catch(() => null);
    if (!res.ok || !value) throw Error(value?.error?.message || 'The catalog request failed.');
    return value;
  }
  function controls() {
    $('vendor-catalog-import').disabled = busy || !csrf;
    $('vendor-match-button').disabled = busy || !csrf || !catalog.totalProducts || !$('vendor-match-row').value;
    for (const id of ['vendor-catalog-name', 'vendor-catalog-source', 'vendor-catalog-file', 'vendor-match-row']) $(id).disabled = busy || !csrf;
  }
  function rows() { return [...document.querySelectorAll('#panel-parts-body tr')]; }
  function refreshRows() {
    const select = $('vendor-match-row'), previous = select.value;
    select.replaceChildren();
    const blank = make('option', 'Select a part row'); blank.value = ''; select.append(blank);
    rows().forEach((row, index) => {
      const pn = row.querySelector('[data-field="partNumber"]')?.value || '(no PN)';
      const option = make('option', 'Row ' + (index + 1) + ' · ' + pn);
      option.value = String(index);
      select.append(option);
    });
    if (previous && Number(previous) < rows().length) select.value = previous;
    controls();
  }
  function render() {
    note('vendor-catalog-status', catalog.totalProducts
      ? catalog.vendors.length + ' vendors · ' + catalog.totalProducts + ' owner-uploaded products'
      : 'No catalogs uploaded. No global vendor database is connected.');
    $('vendor-catalog-list').replaceChildren();
    for (const vendor of catalog.vendors) {
      $('vendor-catalog-list').append(make('li', vendor.name + ' · ' + vendor.count + ' products · ' + vendor.importedAt.slice(0, 10)));
    }
    controls();
  }
  function readCsv(text) {
    const table = [], row = []; let field = '', quote = false, closed = false;
    text = text.replace(/^\uFEFF/, '');
    for (let i = 0; i < text.length; i++) {
      const c = text[i];
      if (quote) {
        if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else { quote = false; closed = true; } }
        else field += c;
      } else if (c === '"' && field === '' && !closed) quote = true;
      else if (c === ',' || c === '\n' || c === '\r') {
        row.push(field); field = ''; closed = false;
        if (c !== ',') {
          if (row.some(value => value.trim())) table.push([...row]);
          row.length = 0;
          if (c === '\r' && text[i + 1] === '\n') i++;
        }
      } else {
        if (closed && c !== ' ') throw Error('The CSV has invalid quoting.');
        field += c;
      }
      if (table.length > 1501) throw Error('Upload a maximum of 1,500 records per file.');
    }
    if (quote) throw Error('An open CSV quote was not closed.');
    row.push(field);
    if (row.some(value => value.trim())) table.push([...row]);
    if (table.length < 2) throw Error('The CSV needs headers and at least one product.');
    const columns = table.shift().map(item => item.toLowerCase().replace(/[^a-z0-9]/g, ''));
    const pick = (...names) => columns.findIndex(item => names.includes(item));
    const pn = pick('pn', 'partnumber', 'mpn'), man = pick('man', 'mfr', 'manufacturer'), des = pick('des', 'description');
    if ([pn, man, des].some(index => index < 0)) throw Error('CSV headers must include PN, MAN, DES or their full names.');
    return table.map(fields => ({ partNumber: (fields[pn] || '').trim(), manufacturer: (fields[man] || '').trim(), description: (fields[des] || '').trim() }));
  }
  function readJson(text) {
    const value = JSON.parse(text);
    const records = Array.isArray(value) ? value : value?.products;
    if (!Array.isArray(records)) throw Error('JSON must contain a products array.');
    return records.map(p => ({
      partNumber: String(p?.partNumber ?? p?.PN ?? p?.['Part Number'] ?? '').trim(),
      manufacturer: String(p?.manufacturer ?? p?.MAN ?? p?.Manufacturer ?? '').trim(),
      description: String(p?.description ?? p?.DES ?? p?.Description ?? '').trim()
    }));
  }
  async function importProducts() {
    const file = $('vendor-catalog-file').files?.[0];
    if (busy || !csrf) return;
    if (!file || !file.size || file.size > 1500000) {
      note('vendor-catalog-feedback', 'Choose a nonempty CSV or JSON file under 1.5 MB.'); return;
    }
    busy = true; controls(); note('vendor-catalog-feedback', 'Importing owner-uploaded products…');
    try {
      const contents = await file.text();
      const products = /\.csv$/i.test(file.name) ? readCsv(contents)
        : /\.json$/i.test(file.name) ? readJson(contents) : null;
      if (!products) throw Error('Choose a .csv or .json file.');
      const next = await api('/api/vendor-catalog/import', 'POST', {
        vendor: $('vendor-catalog-name').value, sourceUrl: $('vendor-catalog-source').value,
        expectedRevision: catalog.revision, products
      });
      catalog = next;
      render();
      $('vendor-match-results').replaceChildren();
      note('vendor-catalog-feedback', 'Imported ' + products.length + ' records. Match a row to review suggestions.');
    } catch (e) { note('vendor-catalog-feedback', e.message || 'Import failed. Reload before retrying.'); }
    finally { busy = false; controls(); }
  }
  async function match() {
    if (!csrf || busy) return;
    const index = Number($('vendor-match-row').value), tr = rows()[index];
    const pnInput = tr?.querySelector('[data-field="partNumber"]');
    const manInput = tr?.querySelector('[data-field="manufacturer"]');
    const pn = pnInput?.value || '', manufacturer = manInput?.value || '';
    if (!tr || !pn.trim()) { note('vendor-match-message', 'Choose a row with a part number.'); return; }
    busy = true; controls();
    note('vendor-match-message', 'Looking up exact catalog part numbers…');
    $('vendor-match-results').replaceChildren();
    try {
      const outcome = await api('/api/vendor-catalog/match', 'POST', { partNumber: pn, manufacturer });
      if (!tr.isConnected || pnInput.value !== pn || manInput.value !== manufacturer) throw Error('The row changed during lookup. Search again.');
      note('vendor-match-message', outcome.total ? outcome.total + ' catalog match(es). Review each before applying.' : outcome.guidance);
      for (const candidate of outcome.candidates) {
        const card = make('div'); card.className = 'notice';
        card.append(make('strong', candidate.manufacturer + ' · ' + candidate.partNumber),
          make('p', candidate.description || 'No description available.'),
          make('p', 'Owner-uploaded source: ' + candidate.vendor + ' · ' + candidate.match));
        const button = make('button', 'Apply to this draft');
        button.type = 'button'; button.className = 'button button-secondary';
        button.addEventListener('click', () => {
          if (busy || !tr.isConnected || pnInput.value !== pn || manInput.value !== manufacturer) {
            note('vendor-match-message', 'The row has changed. Run the match again.'); return;
          }
          const description = tr.querySelector('[data-field="description"]');
          const review = tr.querySelector('[data-field="reviewStatus"]');
          const notes = tr.querySelector('[data-field="notes"]');
          manInput.value = candidate.manufacturer;
          description.value = candidate.description;
          review.value = 'unreviewed';
          if (!notes.value) notes.value = 'Owner-uploaded catalog suggestion: ' + candidate.vendor + ' (unverified)';
          for (const control of [manInput, description, review, notes]) {
            control.dispatchEvent(new Event('input', { bubbles: true }));
            control.dispatchEvent(new Event('change', { bubbles: true }));
          }
          note('vendor-match-message', 'Suggestion placed in the unsaved draft. Check against the original label, then Save project.');
        });
        card.append(button);
        $('vendor-match-results').append(card);
      }
    } catch (e) { note('vendor-match-message', e.message || 'Matching failed.'); }
    finally { busy = false; controls(); }
  }
  $('vendor-catalog-import').addEventListener('click', importProducts);
  $('vendor-match-button').addEventListener('click', match);
  $('vendor-match-row').addEventListener('change', controls);
  new MutationObserver(refreshRows).observe($('panel-parts-body'), { childList: true });
  async function start() {
    try {
      const session = await api('/api/session');
      if (session.product?.id && session.product.id !== 'spreadsheet') throw Error('Vendor catalogs are only for Spreadsheet.');
      csrf = session.csrfToken;
      catalog = await api('/api/vendor-catalog');
      render(); refreshRows();
    } catch (e) { note('vendor-catalog-status', e.message || 'Catalog unavailable.'); }
  }
  start();
})();