'use strict';
// Online-only private test. This worker deliberately has no caches, offline
// storage, push, background sync, or cross-product data handling.
self.addEventListener('install', () => { self.skipWaiting(); });
self.addEventListener('activate', event => { event.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', event => {
  // A navigation still gets a fresh, authorized server response. POSTs,
  // all APIs and static assets continue directly to the network.
  if (event.request.method === 'GET' && event.request.mode === 'navigate'
      && new URL(event.request.url).origin === self.location.origin) {
    event.respondWith(fetch(event.request));
  }
});
