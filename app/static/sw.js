const CACHE = 'friday-v3';
const ASSETS = ['/static/icon-192.png', '/static/icon-512.png', '/static/icon-180.png', '/static/manifest.json'];
self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET') return;
  const url = new URL(e.request.url);
  if (url.pathname.startsWith('/api/')) return;
  if (url.pathname.startsWith('/static/') && (url.pathname.endsWith('.png') || url.pathname.endsWith('.json'))) {
    e.respondWith(caches.match(e.request).then(r => r || fetch(e.request).then(resp => {
      const cp = resp.clone();
      caches.open(CACHE).then(c => c.put(e.request, cp));
      return resp;
    })));
    return;
  }
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request).then(r => r || new Response('غير متصل', {status: 503}))));
});
