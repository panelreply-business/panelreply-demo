(() => {
  'use strict';
  const labels = { license: 'Electrical license', insurance: 'Insurance' };
  const statuses = { not_submitted: 'Not submitted', pending: 'Pending manual review', verified: 'Checked by PanelReply', rejected: 'Not verified', revoked: 'Verification withdrawn', expired: 'Expired', needs_review: 'Recheck required' };
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text !== undefined) n.textContent = text; if (cls) n.className = cls; return n; };
  function render(root, data) {
    if (!data || !Array.isArray(data.credentials) || data.credentials.length !== 2 ||
        data.credentials.some((r, i) => r.kind !== ['license', 'insurance'][i] || !statuses[r.status])) throw new Error('Incomplete credential status.');
    root.replaceChildren(el('h2', 'License and insurance checks'));
    root.append(el('p', 'These checks describe recorded credentials. Services, prices and other business answers are provided by the contractor.', 'muted small-text'));
    for (const item of data.credentials) {
      const details = el('details'), title = el('summary', (item.status === 'verified' ? '✓ ' : '') + labels[item.kind] + ' · ' + statuses[item.status]);
      details.className = 'credential-summary-item'; details.append(title);
      if (item.status === 'verified') {
        for (const [label, value] of [['Named holder', item.holder], ['Issuer', item.issuer], ['Jurisdiction', item.jurisdiction],
          ['Scope checked', item.scope], ['License number', item.number], ['Checked on', item.checkedOn],
          ['Expires on', item.expiresOn || 'No expiry listed'], ['Next check by', item.recheckOn]]) {
          if (value) details.append(el('p', label + ': ' + value));
        }
        if (item.kind === 'license' && item.publicSourceUrl) {
          const parsed = new URL(item.publicSourceUrl);
          if (parsed.protocol === 'https:' && !parsed.username && !parsed.password) {
            const a = el('a', 'View issuing authority record'); a.href = parsed.href; a.target = '_blank'; a.rel = 'noopener noreferrer'; details.append(a);
          }
        }
        details.append(el('p', 'Checked by PanelReply. This is not a guarantee of workmanship or coverage for a particular job.', 'muted small-text'));
      } else details.append(el('p', 'No current verification is being claimed for this item.'));
      root.append(details);
    }
  }
  function start(root, read) {
    let loading = false, stopped = false;
    async function refresh() {
      if (loading || stopped) return;
      loading = true;
      // Remove the previous claim before a new read; an unavailable check never leaves a stale green badge.
      root.replaceChildren(el('p', 'Checking credential status…'));
      try { render(root, await read()); }
      catch (_) { root.replaceChildren(el('p', 'Credential status could not be confirmed. No verification is shown.')); }
      finally { loading = false; }
    }
    refresh();
    const timer = setInterval(refresh, 60000);
    const focus = () => { if (!document.hidden) refresh(); };
    document.addEventListener('visibilitychange', focus);
    window.addEventListener('pagehide', () => { stopped = true; clearInterval(timer); document.removeEventListener('visibilitychange', focus); }, { once: true });
    return refresh;
  }
  window.CredentialSummary = Object.freeze({ render, start });
})();
