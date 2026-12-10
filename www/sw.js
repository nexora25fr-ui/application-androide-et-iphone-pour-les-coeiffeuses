// Service worker de NEXORA Coiffure : l'application s'ouvre même sans réseau.
// La version (paramètre ?v= posé par scripts/construire.mjs) change à chaque construction,
// ce qui remplace l'ancien cache.
const VERSION = 'carnet-' + (new URL(self.location).searchParams.get('v') || 'dev');
const COQUILLE = ['./app/', './app/index.html', './app/manifest.webmanifest', './manifest.webmanifest', './fonts/fonts.css',
  './icons/icon-192.png', './icons/icon-512.png', './icons/apple-touch-icon.png', './icons/favicon.png'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(VERSION).then((c) => c.addAll(COQUILLE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys()
    .then((cles) => Promise.all(cles.filter((k) => k !== VERSION).map((k) => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET' || new URL(req.url).origin !== self.location.origin) return;
  // Pages : réseau d'abord (pour recevoir les mises à jour), cache si hors ligne.
  // Seule la page de l'application est gardée comme « coquille » : une autre page visitée
  // (pages légales, page de téléchargement) ne doit jamais la remplacer.
  if (req.mode === 'navigate') {
    const racine = new URL('./', self.location).pathname, chemin = new URL(req.url).pathname;
    // pages gardées pour le hors-ligne : l'application (app/) et NEXORA Admin (admin/), chacune à sa place
    const COQ = { [racine]: './index.html', [racine + 'index.html']: './index.html', [racine + 'app/']: './app/index.html',
      [racine + 'app/index.html']: './app/index.html', [racine + 'admin/']: './admin/index.html', [racine + 'admin/index.html']: './admin/index.html' };
    const cle = COQ[chemin];
    e.respondWith(fetch(req).then((res) => {
      if (cle && res.ok) { const copie = res.clone(); caches.open(VERSION).then((c) => c.put(cle, copie)); }
      return res;
    }).catch(() => caches.match(cle || req).then((m) => m || caches.match('./app/index.html'))));
    return;
  }
  // Polices, icônes, manifeste : cache d'abord. Tout le reste (données du serveur /api/…,
  // pages de paiement, photos) passe toujours par le réseau : jamais de chiffres figés.
  const chemin = new URL(req.url).pathname;
  if (!/\/(fonts|icons)\/|\.webmanifest$/.test(chemin)) return;
  e.respondWith(caches.match(req).then((m) => m || fetch(req).then((res) => {
    if (res.ok) { const copie = res.clone(); caches.open(VERSION).then((c) => c.put(req, copie)); }
    return res;
  })));
});
