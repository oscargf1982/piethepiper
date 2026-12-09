/* Service worker de Pay the Piper (instalación como app en Android).
   - index.html: primero la red (así las actualizaciones llegan en cuanto hay conexión);
     si no hay red, la copia guardada.
   - assets/...?v=hash: se guardan la primera vez que se usan y no se vuelven a pedir
     (el hash cambia cuando la imagen cambia, así que nunca quedan viejas).
   - resto de archivos (interfaz, iconos, fuentes): copia guardada al instante y
     actualización en segundo plano.
   - música (audio/): pasa directa a la red; el navegador la pide por trozos y
     guardarla aquí daría problemas al reproducir.
   Para forzar que todos los móviles limpien la caché, sube el número de VERSION. */
const VERSION = 'ptp-v2';
const SHELL = ['./', './index.html', './manifest.json', './icons/icon-192.png', './icons/icon-512.png'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(VERSION).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', e => {
  e.waitUntil(
    caches.keys()
      .then(keys => Promise.all(keys.filter(k => k !== VERSION).map(k => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

async function networkFirst(req) {
  const c = await caches.open(VERSION);
  try {
    // Petición nueva y sencilla (no la de navegación tal cual): evita fallos en algunos Android.
    const res = await fetch(new Request(req.url, { cache: 'no-cache', credentials: 'same-origin' }));
    if (res.ok && res.type === 'basic' && !res.redirected) { c.put('./index.html', res.clone()); return res; }
    return fetch(req);
  } catch (err) {
    const hit = (await c.match('./index.html')) || (await c.match('./'));
    return hit || fetch(req);
  }
}

async function cacheFirst(req) {
  const c = await caches.open(VERSION);
  const hit = await c.match(req);
  if (hit) return hit;
  const res = await fetch(req);
  if (res.ok) c.put(req, res.clone());
  return res;
}

async function staleWhileRevalidate(req) {
  const c = await caches.open(VERSION);
  const hit = await c.match(req);
  const net = fetch(req).then(res => {
    if (res.ok || res.type === 'opaque') c.put(req, res.clone());
    return res;
  }).catch(() => hit || Response.error());
  return hit || net;
}

self.addEventListener('fetch', e => {
  const req = e.request;
  if (req.method !== 'GET' || req.headers.has('range')) return;
  const url = new URL(req.url);
  const sameOrigin = url.origin === self.location.origin;
  if (req.mode === 'navigate') { e.respondWith(networkFirst(req)); return; }
  if (sameOrigin) {
    if (/\/audio\//.test(url.pathname) || /\.(mp3|ogg|wav|m4a)$/i.test(url.pathname)) return;
    if (/\/assets\//.test(url.pathname) && url.searchParams.has('v')) { e.respondWith(cacheFirst(req)); return; }
    e.respondWith(staleWhileRevalidate(req));
    return;
  }
  if (/fonts\.(googleapis|gstatic)\.com$/.test(url.hostname)) e.respondWith(staleWhileRevalidate(req));
});
