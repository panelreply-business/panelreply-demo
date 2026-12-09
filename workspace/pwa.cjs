'use strict';

// The selected server entrypoint, never a request field or header, chooses the
// app identity. Each PWA uses its own Render origin and private product store.
const APPS = Object.freeze({
  callback: Object.freeze({
    id: '/panelreply-callback',
    name: 'PanelReply Callback',
    short_name: 'PR Callback',
    description: 'Private electrical contractor customer intake and callback management.',
    start_url: '/',
    icon: 'callback'
  }),
  spreadsheet: Object.freeze({
    id: '/panelreply-spreadsheet',
    name: 'PanelReply Spreadsheets',
    short_name: 'PR Sheets',
    description: 'Private electrical part label scanning, review and spreadsheet export.',
    start_url: '/panels',
    icon: 'spreadsheet'
  })
});
const COLORS = Object.freeze({ background_color: '#08121f', theme_color: '#08121f' });
const ICON_SIZES = Object.freeze([180, 192, 512]);

function appInfo(productId) {
  if (typeof productId !== 'string' || !Object.hasOwn(APPS, productId)) throw new Error('A separate product is required for installable apps.');
  return APPS[productId];
}
function manifest(productId) {
  const app = appInfo(productId);
  return {
    id: app.id,
    name: app.name,
    short_name: app.short_name,
    description: app.description,
    lang: 'en-US',
    dir: 'ltr',
    start_url: app.start_url,
    scope: '/',
    display: 'standalone',
    orientation: 'any',
    ...COLORS,
    prefer_related_applications: false,
    icons: [192, 512].map(size => ({ src: '/app-icon-' + size + '.png', type: 'image/png', sizes: size + 'x' + size, purpose: 'any' }))
  };
}
function iconFile(productId, size) {
  const app = appInfo(productId);
  if (!ICON_SIZES.includes(size)) throw new Error('Unsupported application icon size.');
  return 'design-preview/pwa-' + app.icon + '-' + size + '.png';
}
module.exports = { appInfo, manifest, iconFile, ICON_SIZES };
