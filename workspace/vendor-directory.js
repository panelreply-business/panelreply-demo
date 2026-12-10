(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const MANUFACTURER = 'Manufacturer or product brand';
  const SUPPLIER = 'Supplier';
  const PAGE_SIZE = 24;
  let directory = null;
  let filtered = [];
  let visible = 0;
  let selectedRow = '';
  const make = (tag, label, cls = '') => {
    const e = document.createElement(tag);
    if (label !== undefined) e.textContent = label;
    if (cls) e.className = cls;
    return e;
  };
  const message = value => { $('directory-feedback').textContent = value; };
  const rowElements = () => Array.from(document.querySelectorAll('#panel-parts-body tr'));
  function rowPicker() {
    const select = $('directory-part-row'), old = select.value;
    const tr = rowElements();
    select.replaceChildren();
    const empty = make('option', 'Select a part row');
    empty.value = '';
    select.append(empty);
    tr.forEach((row, index) => {
      const pn = row.querySelector('[data-field="partNumber"]')?.value?.trim() || 'New part';
      const option = make('option', 'Row ' + (index + 1) + ': ' + pn);
      option.value = String(index);
      select.append(option);
    });
    if (old !== '' && Number.isSafeInteger(Number(old)) && Number(old) >= 0 && Number(old) < tr.length) select.value = old;
    selectedRow = select.value;
  }
  function activeRow() {
    const index = Number($('directory-part-row').value);
    if (!$('directory-part-row').value || !Number.isSafeInteger(index) || index < 0) {
      message('Select a part row before using a manufacturer or supplier.');
      return null;
    }
    const row = rowElements()[index];
    const man = row?.querySelector('[data-field="manufacturer"]');
    const notes = row?.querySelector('[data-field="notes"]');
    if (!row || !man || !notes || man.disabled || notes.disabled) {
      message('Open a project and use an editable part row first.');
      return null;
    }
    return { row, man, notes };
  }
  function applyManufacturer(entry) {
    const current = activeRow();
    if (!current) return;
    const { man } = current;
    if (man.value.trim() && man.value.trim() !== entry.name) {
      if (!window.confirm('Replace the existing manufacturer with ' + entry.name + '? This is a draft change only.')) return;
    }
    man.value = entry.name;
    man.dispatchEvent(new Event('input', { bubbles: true }));
    message('Manufacturer ' + entry.name + ' copied to the unsaved draft. Check it against the label, mark the row reviewed, then Save project.');
    man.focus();
  }
  function addSupplierNote(entry) {
    const current = activeRow();
    if (!current) return;
    const { notes } = current;
    const line = 'Supplier reference: ' + entry.name + '. Availability and part number not verified.';
    if (notes.value.includes(line)) {
      message('This supplier is already in the row notes.'); return;
    }
    const next = notes.value ? notes.value + '\n' + line : line;
    if (next.length > 1000) {
      message('Row notes are full. Remove some text before adding a supplier reference.'); return;
    }
    notes.value = next;
    notes.dispatchEvent(new Event('input', { bubbles: true }));
    message('Supplier ' + entry.name + ' added to unsaved row notes. Save the project to keep it.');
    notes.focus();
  }
  function card(entry) {
    const box = make('article', undefined, 'directory-card');
    box.append(make('h3', entry.name));
    box.append(make('p', entry.role + ' · ' + entry.category));
    const actions = make('div', undefined, 'button-row');
    const source = make('a', 'Source reference');
    source.href = entry.sourceUrl;
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    actions.append(source);
    const button = make('button', entry.role === MANUFACTURER ? 'Use as manufacturer' : 'Add supplier to row notes', 'button button-secondary');
    button.type = 'button';
    button.addEventListener('click', () => entry.role === MANUFACTURER ? applyManufacturer(entry) : addSupplierNote(entry));
    actions.append(button);
    box.append(actions);
    return box;
  }
  function draw() {
    const result = $('directory-results'), limit = Math.min(filtered.length, visible);
    result.replaceChildren();
    const fragment = document.createDocumentFragment();
    for (let i = 0; i < limit; i++) fragment.append(card(filtered[i]));
    result.append(fragment);
    const count = directory?.entries?.length || 0;
    $('directory-status').textContent = filtered.length
      ? 'Showing ' + limit + ' of ' + filtered.length + ' matches · ' + count + ' directory entries'
      : 'No matching entries in this reference directory.';
    $('directory-more').hidden = limit >= filtered.length;
  }
  function filter() {
    if (!directory) return;
    const query = $('directory-search').value.normalize('NFKC').trim().toLocaleLowerCase();
    const role = $('directory-role').value, category = $('directory-category').value;
    filtered = directory.entries.filter(entry =>
      (!role || entry.role === role)
      && (!category || entry.category === category)
      && (!query || (entry.name + ' ' + entry.category).normalize('NFKC').toLocaleLowerCase().includes(query))
    );
    visible = PAGE_SIZE;
    message('');
    draw();
  }
  function validate(value) {
    if (!value || value.format !== 'panelreply-us-electrical-vendor-directory'
      || value.version !== 1 || !Array.isArray(value.entries) || value.entries.length !== 315
      || value.counts?.total !== value.entries.length || value.counts?.manufacturers !== 265
      || value.counts?.suppliers !== 50) throw Error('The vendor directory response did not match the saved source.');
    const seen = new Set();
    for (const [i, entry] of value.entries.entries()) {
      if (!entry || entry.id !== i || typeof entry.name !== 'string' || !entry.name
        || ![MANUFACTURER, SUPPLIER].includes(entry.role) || typeof entry.category !== 'string'
        || !entry.category || typeof entry.sourceUrl !== 'string' || !/^https:\/\/[^\s]+$/i.test(entry.sourceUrl)
        || seen.has(entry.name.toLocaleLowerCase())) throw Error('The vendor directory contains invalid entries.');
      seen.add(entry.name.toLocaleLowerCase());
    }
    return value;
  }
  function manufacturerAutocomplete() {
    const d = make('datalist');
    d.id = 'electrical-manufacturer-suggestions';
    for (const entry of directory.entries) {
      if (entry.role !== MANUFACTURER) continue;
      const option = make('option');
      option.value = entry.name;
      d.append(option);
    }
    document.body.append(d);
    bindPartInputs();
  }
  function bindPartInputs() {
    if (!directory) return;
    for (const input of document.querySelectorAll('#panel-parts-body [data-field="manufacturer"]')) {
      if (input.tagName === 'INPUT') input.setAttribute('list', 'electrical-manufacturer-suggestions');
    }
  }
  async function load() {
    try {
      const sessionResponse = await fetch('/api/session', { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json' } });
      if (sessionResponse.status === 401) { location.assign('/login'); return; }
      if (!sessionResponse.ok) throw Error('Owner session could not be confirmed.');
      const session = await sessionResponse.json();
      if (session.product?.id !== 'spreadsheet') throw Error('The vendor directory is available only in Spreadsheet.');
      const res = await fetch('/api/vendor-directory', { credentials: 'same-origin', cache: 'no-store', headers: { Accept: 'application/json', 'X-Workspace-Session': session.csrfToken } });
      if (res.status === 401) { location.assign('/login'); return; }
      if (!res.ok) throw Error('Could not load the saved vendor directory.');
      directory = validate(await res.json());
      const categories = [...new Set(directory.entries.map(entry => entry.category))].sort((a,b)=>a.localeCompare(b));
      for (const category of categories) {
        const option = make('option', category);
        option.value = category;
        $('directory-category').append(option);
      }
      manufacturerAutocomplete();
      filter();
    } catch (error) {
      $('directory-status').textContent = error.message || 'The vendor directory is unavailable.';
      message('Other Spreadsheet features remain available.');
    }
  }
  $('directory-search').addEventListener('input', filter);
  $('directory-role').addEventListener('change', filter);
  $('directory-category').addEventListener('change', filter);
  $('directory-more').addEventListener('click', () => { visible += PAGE_SIZE; draw(); });
  $('directory-part-row').addEventListener('change', () => { selectedRow = $('directory-part-row').value; });
  const parts = $('panel-parts-body');
  new MutationObserver(() => { rowPicker(); bindPartInputs(); }).observe(parts, { childList: true });
  parts.addEventListener('input', event => {
    if (event.target?.dataset?.field === 'partNumber') rowPicker();
  });
  rowPicker();
  load();
})();