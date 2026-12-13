// The static build replaces these values with the revision and validated local files.
const REVISION = '__GATEWAY_REVISION__';
const PRECACHE_FILES = __GATEWAY_PRECACHE__;

const scope = new URL(self.registration.scope);
const CACHE_PREFIX = `moip-gateway:${scope.pathname}:`;
const CACHE_NAME = CACHE_PREFIX + REVISION;
const precacheURLs = PRECACHE_FILES.map(file => new URL(file, scope).href);
const precache = new Set(precacheURLs);

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(precacheURLs.map(url => new Request(url, { cache: 'reload' })));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const oldCaches = (await caches.keys()).filter(name =>
      (name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME) ||
      (scope.pathname === '/' && name === 'moip-gateway-v4')
    );
    await Promise.all(oldCaches.map(name => caches.delete(name)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || request.headers.has('range') ||
      url.origin !== scope.origin || !url.pathname.startsWith(scope.pathname)) {
    return;
  }

  // Opening parameters change page behavior, but the HTML is identical.
  if (request.mode === 'navigate') url.search = '';
  const index = url.pathname.endsWith('/') ? new URL('index.html', url).href : url.href;
  const key = precache.has(index) ? index : url.href;
  if (!precache.has(key) && request.mode !== 'navigate') return;

  event.respondWith(networkFirst(request, key));
});

async function networkFirst(request, key) {
  let response;
  try {
    response = await fetch(request);
    if (response.status < 500 || !precache.has(key)) return response;
  } catch {
    // On a network failure only the active release's local files are eligible.
  }

  if (precache.has(key)) {
    const cached = await caches.match(key, { cacheName: CACHE_NAME });
    if (cached) {
      if (new URL(key).pathname.startsWith('/api/v1/')) {
        const headers = new Headers(cached.headers);
        headers.set('X-MOIP-Cache', 'precache');
        return new Response(cached.body, {status:cached.status, statusText:cached.statusText, headers});
      }
      return cached;
    }
  }
  return response || new Response('오프라인 상태입니다. 연결을 확인한 뒤 다시 시도해 주세요.', {
    status: 503,
    headers: { 'Content-Type': 'text/plain; charset=utf-8' }
  });
}
