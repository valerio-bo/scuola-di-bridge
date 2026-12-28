/* Uso senza rete: risponde subito dalla copia salvata e intanto la aggiorna. */
const NOME = 'scuola-di-bridge-3';
const FILE = ['./', 'index.html', 'stile.css', 'motore.js', 'contenuti.js', 'livelli.js', 'quiz.js', 'app.js', 'worker.js', 'manifest.webmanifest', 'icona-180.png', 'icona-192.png', 'icona-512.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(NOME).then(c => c.addAll(FILE)).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys()
  .then(k => Promise.all(k.filter(n => n.startsWith('scuola-di-bridge-') && n !== NOME).map(n => caches.delete(n))))
  .then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  if (e.request.method !== 'GET' || new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(caches.open(NOME).then(async c => {
    const copia = await c.match(e.request, { ignoreSearch: true });
    const rete = fetch(e.request).then(r => { if (r.ok) c.put(e.request, r.clone()); return r; });
    if (!copia) return rete;
    e.waitUntil(rete.catch(() => {}));
    return copia;
  }));
});
