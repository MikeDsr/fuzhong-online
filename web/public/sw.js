// Keeps the game's big files (models, light maps, trees) on the device after the first visit.
// Only URLs with a content hash (?v=..., from manifest.json) are kept: a new bake gives new hashes,
// so a kept file is never out of date. Everything else (the page, scripts, manifest.json) always
// comes from the network as before. Old copies are removed by the page (src/loader.ts pruneCache).
const CACHE = 'fz-assets-v1';

self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== location.origin || !url.searchParams.has('v')) return;
  e.respondWith((async () => {
    const cache = await caches.open(CACHE);
    const hit = await cache.match(req);
    if (hit) return hit;
    const res = await fetch(req);
    // store a copy alongside (not before) handing the file to the page, so the loading bar still moves
    if (res.ok && res.status === 200) e.waitUntil(cache.put(req, res.clone()).catch(() => { /* storage full */ }));
    return res;
  })());
});
