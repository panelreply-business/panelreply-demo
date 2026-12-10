(() => {
  'use strict';
  const root = document.getElementById('credential-forms'), message = document.getElementById('credentials-error');
  let csrf = '', locked = true, dirty = false, refreshSummary = () => {};
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  async function api(path, options = {}) {
    const headers = { Accept: 'application/json', ...(csrf ? { 'X-Workspace-Session': csrf } : {}) };
    if (options.body) Object.assign(headers, { 'Content-Type': 'application/json', 'X-CSRF-Token': csrf });
    const response = await fetch(path, { ...options, headers, credentials: 'same-origin', cache: 'no-store', body: options.body ? JSON.stringify(options.body) : undefined });
    if (response.status === 401) { locked = true; dirty = false; root.replaceChildren(); window.location.replace('/login'); throw new Error('Sign in again.'); }
    const data = await response.json();
    if (!response.ok) throw Object.assign(new Error(data?.error?.message || 'The request could not be confirmed.'), { status: response.status });
    return data;
  }
  function form(record) {
    const kind = record.kind, title = kind === 'license' ? 'Electrical license' : 'Insurance';
    const node = el('form', undefined, 'panel fact-card'), fieldset = el('fieldset', undefined, 'plain-fieldset');
    fieldset.append(el('legend', title));
    const fields = {}, config = [
      ['holder', 'Named business or license holder', 200],
      ['number', kind === 'license' ? 'License number' : 'Policy number (private)', 100],
      ['issuer', kind === 'license' ? 'Issuing authority' : 'Insurance company', 200],
      ['jurisdiction', 'Country and state / province / local authority', 200],
      ['scope', kind === 'license' ? 'License classification and permitted work' : 'Coverage type and limits', 500],
      ['expiresOn', kind === 'license' ? 'Expiry date (leave blank if none is listed)' : 'Policy expiry date', 10]
    ];
    for (const [key, label, max] of config) {
      const wrapper = el('div', undefined, 'form-field'), input = el(key === 'scope' ? 'textarea' : 'input');
      input.id = kind + '-' + key; input.name = key; input.maxLength = max; input.required = key !== 'expiresOn' || kind === 'insurance';
      if (key === 'expiresOn') input.type = 'date';
      input.value = record.details?.[key] || '';
      const labelNode = el('label', label); labelNode.htmlFor = input.id; wrapper.append(labelNode, input); fieldset.append(wrapper); fields[key] = input;
    }
    const upload = el('input'); upload.id = kind + '-evidence'; upload.type = 'file'; upload.accept = '.pdf,.png,.jpg,.jpeg'; upload.required = true;
    const uploadLabel = el('label', 'Evidence document (PDF, PNG or JPEG; maximum 2 MB)'); uploadLabel.htmlFor = upload.id;
    const uploadWrapper = el('div', undefined, 'form-field'); uploadWrapper.append(uploadLabel, upload); fieldset.append(uploadWrapper);
    if (record.evidence) {
      const link = el('a', 'Download currently submitted evidence'); link.href = '/api/credentials/' + kind + '/evidence'; link.download = '';
      fieldset.append(link, el('p', 'Attach the complete evidence again when replacing a submission.', 'muted small-text'));
    }
    const status = el('p', '', 'form-status'); status.setAttribute('role', 'status'); status.id = kind + '-submission-status';
    const button = el('button', 'Submit for manual review', 'button button-primary'); button.type = 'submit';
    const reload = el('button', 'Reload saved details', 'button button-secondary'); reload.type = 'button'; reload.hidden = true;
    fieldset.append(button, status, reload); node.append(fieldset);
    node.addEventListener('input', () => { dirty = true; });
    reload.addEventListener('click', () => { if (window.confirm('Discard your unsaved credential edits and load the saved details?')) { dirty = false; window.location.reload(); } });
    node.addEventListener('submit', async event => {
      event.preventDefault(); if (locked || !node.reportValidity()) return;
      const file = upload.files?.[0];
      if (!file || file.size < 8 || file.size > 2 * 1024 * 1024) { status.textContent = 'Choose a PDF, PNG or JPEG up to 2 MB.'; return; }
      locked = true; fieldset.disabled = true; status.textContent = 'Submitting evidence…'; message.hidden = true;
      try {
        const bytes = new Uint8Array(await file.arrayBuffer()); let binary = '';
        for (let offset = 0; offset < bytes.length; offset += 16384) binary += String.fromCharCode(...bytes.subarray(offset, offset + 16384));
        const details = Object.fromEntries(Object.entries(fields).map(([key, input]) => [key, input.value]));
        const saved = await api('/api/credentials/' + kind, { method: 'POST', body: { version: record.version, details,
          evidence: { name: file.name, mime: file.type, dataBase64: btoa(binary) } } });
        if (saved.kind !== kind || saved.status !== 'pending' || saved.version !== record.version + 1) throw new Error('The submission could not be confirmed.');
        record.version = saved.version; upload.value = ''; dirty = [...root.querySelectorAll('form')].some(other => other !== node && other.dataset.dirty === 'true');
        node.dataset.dirty = 'false'; status.textContent = 'Submitted. Pending manual review — no verification has been awarded.'; refreshSummary();
      } catch (error) {
        status.textContent = error.message + ' Your entries are still here.';
        // Do not repeat an uncertain save using a possibly stale revision.
        if (!error.status || error.status === 409 || error.status >= 500) { button.disabled = true; reload.hidden = false; }
      } finally { locked = false; fieldset.disabled = false; }
    });
    node.addEventListener('input', () => { node.dataset.dirty = 'true'; });
    return node;
  }
  async function initialize() {
    try {
      const session = await api('/api/session');
      if (!session?.user || typeof session.csrfToken !== 'string' || (document.body.dataset.productId && session.product?.id !== document.body.dataset.productId)) throw new Error('The signed-in program could not be confirmed.');
      csrf = session.csrfToken;
      const data = await api('/api/credentials');
      if (!Array.isArray(data.credentials) || data.credentials.length !== 2 || data.credentials.some((r, i) => r.kind !== ['license', 'insurance'][i] || !Number.isSafeInteger(r.version))) throw new Error('Credential details could not be confirmed.');
      root.replaceChildren(...data.credentials.map(form)); locked = false;
      refreshSummary = window.CredentialSummary.start(document.getElementById('credential-summary'), () => api('/api/credentials/summary'));
    } catch (error) { message.textContent = error.message; message.hidden = false; }
  }
  window.addEventListener('beforeunload', event => { if (dirty) { event.preventDefault(); event.returnValue = ''; } });
  initialize();
})();
