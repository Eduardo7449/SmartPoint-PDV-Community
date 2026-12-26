const CACHE_NAME = 'pdv-storefront-v1';
const ASSETS = [
  './',
  './cardapio.html',
  './loja.html',
  './loja-premium.css?v=2.4.8',
  './loja.js?v=25'
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.map((k) => (k !== CACHE_NAME ? caches.delete(k) : undefined)))).then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET') return;

  // Serve dynamic manifest if available
  const url = new URL(request.url);
  if (url.pathname.endsWith('manifest.webmanifest') || url.pathname.endsWith('manifest.json')) {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      const dyn = await cache.match('dynamic-manifest');
      if (dyn) return dyn;
      const net = await fetch(request).catch(() => undefined);
      return net || new Response('{}', { headers: { 'Content-Type': 'application/manifest+json' } });
    })());
    return;
  }

  // Nunca cacheia chamadas da API (evita páginas desatualizadas)
  if (url.origin !== self.location.origin || url.pathname === "/config.js" || request.headers.has("Authorization")) {
    event.respondWith(fetch(request, { cache: 'no-store' }));
    return;
  }

  // Network-first para documentos. Rotas de páginas customizadas não podem
  // ficar presas ao HTML antigo, especialmente dentro do editor visual.
  if (request.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const networkResponse = await fetch(request, { cache: 'no-store' });
        if (!networkResponse.ok) throw new Error(`HTTP ${networkResponse.status}`);
        const path = url.pathname || '/';
        if (path === '/' || path.endsWith('/cardapio.html') || path.endsWith('/loja.html')) {
          const copy = networkResponse.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
        }
        return networkResponse;
      } catch (err) {
        const path = url.pathname || '/';
        const isRootPage = path === '/' || path.endsWith('/index.html');
        const isCardapioPage = path.endsWith('/cardapio.html');
        const cached = await caches.match(request);
        if (cached) return cached;
        const fallback = isRootPage
          ? await caches.match('./') || await caches.match('/')
          : isCardapioPage
            ? await caches.match('./cardapio.html') || await caches.match('./') || await caches.match('/')
            : await caches.match('./loja.html') || await caches.match('./') || await caches.match('/');
        if (fallback) return fallback;
        const fallbackUrl = isRootPage ? './' : isCardapioPage ? './cardapio.html' : './loja.html';
        return fetch(fallbackUrl).catch(() => new Response('Offline', { status: 503 }));
      }
    })());
    return;
  }

  // Cache-first for others
  event.respondWith(
    caches.match(request).then((cached) => cached || fetch(request).then((resp) => {
      const copy = resp.clone();
      caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
      return resp;
    }).catch(() => cached))
  );
});

self.addEventListener('message', (event) => {
  const data = event.data || {};
  if (data.type === 'UPDATE_MANIFEST' && data.manifest) {
    const body = JSON.stringify(data.manifest);
    event.waitUntil(
      caches.open(CACHE_NAME).then((cache) => cache.put('dynamic-manifest', new Response(body, { headers: { 'Content-Type': 'application/manifest+json' } })))
    );
  }
});
