// Service worker de NEXORA Coiffure : l'application s'ouvre même sans réseau.
// La version (paramètre ?v= posé par scripts/construire.mjs) change à chaque construction,
// ce qui remplace l'ancien cache.
const VERSION = 'carnet-' + (new URL(self.location).searchParams.get('v') || 'dev');
const COQUILLE = ['./', './index.html', './manifest.webmanifest', './fonts/fonts.css',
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
    const appli = chemin === racine || chemin === racine + 'index.html';
    e.respondWith(fetch(req).then((res) => {
      if (appli && res.ok) { const copie = res.clone(); caches.open(VERSION).then((c) => c.put('./index.html', copie)); }
      return res;
    }).catch(() => caches.match(appli ? './index.html' : req).then((m) => m || caches.match('./index.html'))));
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
