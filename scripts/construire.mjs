// Construit www/index.html (application autonome : PWA et applis Android/iOS)
// à partir de app/carnet-salon.html (la version publiée sur Claude).
// Usage : npm run build   (ou : node scripts/construire.mjs)
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const racine = join(dirname(fileURLToPath(import.meta.url)), '..');
let page = readFileSync(join(racine, 'app/carnet-salon.html'), 'utf8');

// Pays, devises et moyens de paiement : recopiés depuis donnees/pays.json (source unique,
// aussi lue par le serveur) dans app/carnet-salon.html, entre les repères /*PAYS*/ et /*FIN PAYS*/.
const pays = JSON.stringify(JSON.parse(readFileSync(join(racine, 'donnees/pays.json'), 'utf8')));
const avecPays = page.replace(/\/\*PAYS\*\/[\s\S]*?\/\*FIN PAYS\*\//, () => `/*PAYS*/${pays}/*FIN PAYS*/`);
if (!avecPays.includes('/*PAYS*/')) throw new Error('Repères /*PAYS*/ introuvables dans app/carnet-salon.html');
if (avecPays !== page) {
  page = avecPays;
  writeFileSync(join(racine, 'app/carnet-salon.html'), page);
  console.log('app/carnet-salon.html : liste des pays mise à jour.');
}

// Polices : on remplace Google Fonts par les fichiers embarqués (hors ligne).
const avant = page.length;
page = page.replace(/<link rel="preconnect"[^>]*>\n?/g, '')
           .replace(/<link href="https:\/\/fonts\.googleapis\.com[^>]*>\n?/, '<link rel="stylesheet" href="fonts/fonts.css">\n');
if (page.length === avant) throw new Error('Lien Google Fonts introuvable dans app/carnet-salon.html');

// Adresse du serveur Réseau (Render) : config.json, ou la variable CARNET_API pour un essai.
const api = (process.env.CARNET_API || JSON.parse(readFileSync(join(racine, 'config.json'), 'utf8')).api || '').replace(/\/$/, '');
if (api && !/^https:\/\/[a-z0-9.-]+$/i.test(api) && !/^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(api)) throw new Error('Adresse de serveur invalide : ' + api);

const version = createHash('sha1').update(page + api).digest('hex').slice(0, 10);

// En-tête commun. Sur le site web, deux applications installables vivent dans deux espaces séparés,
// pour que Chrome les installe comme deux applications distinctes :
//   www/app/   : NEXORA Coiffure (salons, vendeurs, clientes)
//   www/admin/ : NEXORA Admin (la même page, ouverte uniquement sur l'administration)
// www/index.html reste l'application complète pour l'appli Android/iPhone et le fichier ouvert sur le PC ;
// sur le site, il renvoie vers app/.
const entete = ({ titre, description, couleur, base, icones, admin = false, manifeste = true, aiguillage = false }) => `<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">${aiguillage ? `
<script>if (!window.Capacitor && /^https?:$/.test(location.protocol) && location.hostname !== 'localhost') location.replace('app/' + location.search + location.hash);</script>` : ''}
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="description" content="${description}">
<meta name="theme-color" content="${couleur}">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="${titre}">${manifeste ? `
<link rel="manifest" href="manifest.webmanifest">` : ''}
<link rel="icon" type="image/png" href="${icones}favicon.png">
<link rel="apple-touch-icon" href="${icones}apple-touch-icon.png">
<style>:root{padding-top:env(safe-area-inset-top,0px)}body{margin:0}[hidden]{display:none!important}</style>
<script>window.CARNET_API = ${JSON.stringify(api)};${admin ? 'window.NEXORA_ADMIN = true;' : ''}</script>
<script>
/* Hors ligne : service worker, seulement sur un site web (pas dans l'appli native ni en fichier local). */
if ('serviceWorker' in navigator && location.protocol === 'https:' && !window.Capacitor) {
  addEventListener('load', () => navigator.serviceWorker.register('${base}sw.js?v=${version}', { scope: '${base || './'}' }).catch(() => {}));
}
</script>
</head>
<body>
`;
const DESC = 'Salons de coiffure, maquilleuses, vendeurs de mèches et clientes : rendez-vous, carnet, caisse, mèches et produits.';
const sousDossier = (p) => { // la page vue depuis un sous-dossier (app/, admin/)
  const r = p.replace('href="fonts/fonts.css"', 'href="../fonts/fonts.css"').replace(/href="legal\//g, 'href="../legal/');
  if (!r.includes('href="../fonts/fonts.css"')) throw new Error('Page en sous-dossier : polices introuvables');
  return r;
};
const ecrire = (chemin, html) => { mkdirSync(dirname(join(racine, chemin)), { recursive: true }); writeFileSync(join(racine, chemin), html); };

ecrire('www/index.html', entete({ titre: 'NEXORA Coiffure', couleur: '#5a1846', base: '', icones: 'icons/', manifeste: false, aiguillage: true, description: DESC })
  + page.trim() + '\n</body>\n</html>\n');
console.log(`www/index.html construit (version ${version}).`);

ecrire('www/app/index.html', entete({ titre: 'NEXORA Coiffure', couleur: '#5a1846', base: '../', icones: '../icons/', description: DESC })
  + sousDossier(page).trim() + '\n</body>\n</html>\n');
const man = JSON.parse(readFileSync(join(racine, 'www/manifest.webmanifest'), 'utf8'));
ecrire('www/app/manifest.webmanifest', JSON.stringify({ id: '/app/', ...man, start_url: './', scope: './',
  icons: man.icons.map((i) => ({ ...i, src: '../' + i.src })) }, null, 2) + '\n');
console.log('www/app/ construit (NEXORA Coiffure installable).');

const pageAdmin = sousDossier(page).replace('<title>NEXORA Coiffure</title>', '<title>NEXORA Admin</title>');
if (!pageAdmin.includes('<title>NEXORA Admin</title>')) throw new Error('Page admin : titre introuvable');
ecrire('www/admin/index.html', entete({ titre: 'NEXORA Admin', couleur: '#1d1118', base: '../', icones: 'icons/', admin: true,
  description: 'Administration du réseau NEXORA Coiffure : boutiques, revenus, versements, litiges.' })
  + pageAdmin.trim() + '\n</body>\n</html>\n');
console.log('www/admin/index.html construit (NEXORA Admin).');
