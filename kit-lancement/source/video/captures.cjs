// Captures d'écran de l'application pour la vidéo publicitaire (données de démonstration).
// Usage : node captures.cjs <dossier de sortie> <dossier bin du Python du serveur (uvicorn)>
// Lance un serveur local sur une base jetable, crée un salon, un vendeur et une cliente,
// puis photographie chaque écran à 3× (téléphone de 390 × 844).
const { chromium } = require('playwright');
const { spawn, execFileSync } = require('child_process');
const fs = require('fs');
const path = require('path');

const RACINE = path.resolve(__dirname, '../../..'), OUT = process.argv[2], BIN = process.argv[3];
const PORT = 8830, API = `http://127.0.0.1:${PORT}`, URL = `${API}/?api=${API}`, BASE = path.join(OUT, 'video.db');
for (const f of [BASE]) try { fs.unlinkSync(f); } catch (e) {}
const env = { ...process.env, DATABASE_URL: 'sqlite:///' + BASE, NEXORA_ADMIN_TOKEN: 'video', CINETPAY_APIKEY: 'video', CINETPAY_SITE_ID: 'video' };
delete env.PAIEMENT_DEMO;
const srv = spawn(path.join(BIN, 'uvicorn'), ['app.main:app', '--port', String(PORT)], { cwd: path.join(RACINE, 'serveur'), env, stdio: 'ignore' });
const w = (ms) => new Promise((r) => setTimeout(r, ms));
const appel = async (methode, u, corps, jeton) => {
  const r = await fetch(API + u, { method: methode, headers: { 'Content-Type': 'application/json', ...(jeton ? { Authorization: 'Bearer ' + jeton } : {}) }, body: corps ? JSON.stringify(corps) : undefined });
  if (!r.ok) throw new Error(u + ' ' + r.status + ' ' + (await r.text()));
  return r.json();
};
const compte = (role, nom, tel, quartier) => appel('POST', '/api/comptes/inscription', { role, nom, telephone: tel, mot_de_passe: 'video123', pays: 'BJ', ville: 'Cotonou', quartier });

(async () => {
  for (let i = 0; i < 60; i++) { try { if ((await fetch(API + '/health')).ok) break; } catch (e) {} await w(250); }
  // --- données
  const sa = await compte('salon', 'Salon Belle Tresse', '0161000101', 'Akpakpa');
  const salon = await appel('PUT', '/api/mon-salon', { nom: 'Salon Belle Tresse', description: 'Tresses, tissages, perruques et soins. Accueil du lundi au samedi.', pays: 'BJ', ville: 'Cotonou', quartier: 'Akpakpa', horaires: '8 h – 19 h', acompte_pct: 30,
    prestations: [{ n: 'Knotless braids', p: 15000, d: 360, c: 'tresses' }, { n: 'Tissage', p: 12000, d: 180, c: 'tresses' }, { n: 'Tresses collées', p: 8000, d: 180, c: 'tresses' }, { n: 'Défrisage et soin', p: 6000, d: 90, c: 'soin' }, { n: 'Pose perruque', p: 5000, d: 60, c: 'meches' }] }, sa.jeton);
  const ve = await compte('vendeur', 'Mèches de Dantokpa', '0161000102', 'Dantokpa');
  const bq = await appel('PUT', '/api/ma-boutique', { nom: 'Mèches de Dantokpa', types: ['meches', 'produits'], description: 'Mèches, perruques et produits capillaires, prix de gros.', pays: 'BJ', ville: 'Cotonou', quartier: 'Dantokpa', livraison: true, whatsapp: '+2290161000102', paiement_numero: '+2290161000102', paiement_moyen: 'mtn' }, ve.jeton);
  for (const [nom, categorie, couleur, longueur, prix] of [['Mèches X-pression 1B', 'meches', '1B', '48 pouces', 1500], ['Ultra Braid 1B', 'meches', '1B', '42 pouces', 1200], ['Mèches bouclées crochet', 'meches', '27', '18 pouces', 2500], ['Crème défrisante', 'soins', '', '250 ml', 3500], ['Huile de soin coco', 'soins', '', '100 ml', 2000], ['Perruque lace frontale', 'perruques', 'naturel', '18 pouces', 35000]])
    await appel('POST', '/api/ma-boutique/articles', { nom, categorie, couleur, longueur, prix, marque: '' }, ve.jeton);
  await appel('POST', `/api/admin/boutiques/${bq.id}`, { statut: 'active' }, 'video');
  const cl = await compte('cliente', 'Awa Koné', '0161000103', 'Fidjrossè');
  const demain = new Date(Date.now() + 864e5 + 3600e3).toISOString().slice(0, 10); // demain à Cotonou (UTC+1)
  const dem = await appel('POST', `/api/salons/${salon.id}/demandes`, { date: demain, heure: '10:00', prestation: 'Knotless braids', note: 'Couleur 1B, j’apporte mes mèches' }, cl.jeton);
  const autres = [await compte('salon', 'Salon Grâce', '0161000104', 'Cadjèhoun'), await compte('cliente', 'Fatou Diop', '0161000105', 'Agla')];
  execFileSync(path.join(BIN, 'python'), [path.join(__dirname, 'donnees.py'), BASE, String(bq.id), String(salon.id), String(dem.id), String(sa.compte.id), ...autres.map((a) => String(a.compte.id)), String(cl.compte.id)], { stdio: 'inherit' });

  const b = await chromium.launch({ args: ['--lang=fr-FR'], env: { ...process.env, LANG: 'fr_FR.UTF-8', LANGUAGE: 'fr_FR:fr' } });
  const ctx = async (session, profil) => {
    const c = await b.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, locale: 'fr-FR', timezoneId: 'Africa/Porto-Novo' });
    await c.addInitScript(([s, p]) => { if (s && !sessionStorage.getItem('init')) { localStorage.setItem('carnet-session', s); localStorage.setItem('carnet-profil', p); sessionStorage.setItem('init', '1'); } }, [session ? JSON.stringify(session) : '', profil || '']);
    const p = await c.newPage();
    p.on('pageerror', (e) => console.log('erreur page :', e.message));
    return p;
  };
  const cliche = (p, nom) => p.screenshot({ path: path.join(OUT, nom + '.png') });
  const sansOnglets = async (p, nom) => { // image haute du contenu, sans la barre d'onglets ni le bouton flottant
    const css = await p.addStyleTag({ content: '.tabs,#fab{display:none!important}body{padding-bottom:24px!important}' });
    await p.screenshot({ path: path.join(OUT, nom + '.png'), fullPage: true });
    await css.evaluate((e) => e.remove());
  };
  const onglets = async (p, nom) => { const r = await p.locator('.tabs').boundingBox(); await p.screenshot({ path: path.join(OUT, nom + '.png'), clip: r }); };

  // A. agenda du salon (carnet avec exemples), B. rappels de demain
  let p = await ctx();
  await p.goto(URL); await w(700);
  await p.click('[data-n=profil][data-v=salon]'); await w(400);
  await p.click('[data-act=demo]'); await w(1500);
  await p.click('[data-act=paysok]').catch(() => {}); await w(300);
  await p.click('[data-tab=tarifs]'); await w(400); await p.click('[data-act=settings]'); await w(300);
  await p.fill('#t-n', 'Salon Belle Tresse'); await p.click('#fst [type=submit]'); await w(3200); // la bulle « Salon mis à jour » disparaît
  await p.click('[data-tab=agenda]'); await w(800);
  await p.addStyleTag({ content: '#fab{display:none!important}' });
  await sansOnglets(p, 'a-agenda'); await onglets(p, 'a-onglets');
  await p.click('.remc'); await w(600); await cliche(p, 'b-rappels');
  const wa = await p.locator('dialog a.btn.wa').first().boundingBox();
  fs.writeFileSync(path.join(OUT, 'b-rappels.json'), JSON.stringify({ x: wa.x + wa.width / 2, y: wa.y + wa.height / 2 }));

  // C. la cliente choisit le salon (acompte), D. rendez-vous confirmé, E/F. mèches et commande
  p = await ctx(cl, 'cliente');
  await p.goto(URL); await w(1500);
  await p.click('button.cl[data-n=salon]'); await w(900); await cliche(p, 'c-salon');
  await p.evaluate(() => { const d = document.querySelector('dialog'); d.scrollTop = d.scrollHeight; }); await w(400); await cliche(p, 'c-salon-bas');
  await p.keyboard.press('Escape'); await w(300);
  await p.click('[data-tab=demandes]'); await w(1200); await cliche(p, 'd-rdv');
  await p.click('[data-tab=achats]'); await w(600);
  if (await p.locator('[data-n=vue][data-v=articles]').count()) { await p.click('[data-n=vue][data-v=articles]'); await w(1200); }
  await cliche(p, 'e-meches');
  const cmd = await p.locator('[data-n=commander]').first().boundingBox();
  fs.writeFileSync(path.join(OUT, 'e-meches.json'), JSON.stringify({ x: cmd.x + cmd.width / 2, y: cmd.y + cmd.height / 2 }));
  await p.locator('[data-n=commander]').first().click(); await w(700);
  await p.fill('#co-q', '4'); await p.dispatchEvent('#co-q', 'input'); await w(400); await cliche(p, 'f-commande');

  // G. tableau de bord du vendeur
  p = await ctx(ve, 'vendeur');
  await p.goto(URL); await w(2000);
  await sansOnglets(p, 'g-vendeur'); await onglets(p, 'g-onglets');
  const y = await p.evaluate(() => { const h = [...document.querySelectorAll('.sec h2')].find((e) => e.textContent.includes('Vos chiffres')); return h ? h.getBoundingClientRect().top + scrollY : 0; });
  fs.writeFileSync(path.join(OUT, 'g-vendeur.json'), JSON.stringify({ chiffres: y }));

  await b.close(); srv.kill();
  console.log('captures terminées dans', OUT);
})().catch((e) => { console.error('ÉCHEC', e.message); srv.kill(); process.exit(1); });
