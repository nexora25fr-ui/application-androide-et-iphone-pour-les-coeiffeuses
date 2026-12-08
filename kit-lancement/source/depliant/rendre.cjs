// Tire le dépliant : PDF imprimeur (303 × 216 mm, fond perdu 3 mm) + aperçus PNG au format fini.
// Usage : node rendre.cjs
const { chromium } = require('playwright');
const path = require('path');
const fs = require('fs');
const SRC = path.join(__dirname, 'depliant.html'), OUT = path.resolve(__dirname, '../../depliant');
fs.mkdirSync(OUT, { recursive: true });
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto('file://' + SRC);
  await p.evaluate(() => document.fonts.ready);
  await p.waitForTimeout(300);
  await p.pdf({ path: path.join(OUT, 'NEXORA-Coiffure-depliant-A4-imprimeur.pdf'), preferCSSPageSize: true, printBackground: true });
  // aperçus : chaque page au format fini 297 × 210 mm (sans le fond perdu), environ 300 dpi
  const mm = 96 / 25.4, k = 3.125;
  const v = await b.newPage({ viewport: { width: Math.round(303 * mm), height: Math.round(216 * mm) }, deviceScaleFactor: k });
  await v.goto('file://' + SRC); await v.evaluate(() => document.fonts.ready); await v.waitForTimeout(300);
  const pages = await v.$$('.page');
  for (let i = 0; i < pages.length; i++) {
    const r = await pages[i].boundingBox();
    await v.screenshot({ fullPage: true, path: path.join(OUT, `apercu-page-${i + 1}-${i ? 'interieur' : 'exterieur'}.png`), clip: { x: r.x + 3 * mm, y: r.y + 3 * mm, width: 297 * mm, height: 210 * mm } });
    // contrôle : texte trop près du bord du papier (moins de 4 mm du format fini)
    const hors = await pages[i].evaluate((pg) => {
      const R = pg.getBoundingClientRect(), mm = 96 / 25.4;
      return [...pg.querySelectorAll('.volet *')].filter((e) => { const b = e.getBoundingClientRect(); return b.width && (b.bottom > R.top + 209 * mm || b.top < R.top + 7 * mm); })
        .map((e) => e.tagName + ':' + (e.textContent || '').trim().slice(0, 30));
    });
    console.log(`page ${i + 1} : éléments trop près du bord :`, hors.length ? hors : 'aucun');
  }
  await b.close();
  console.log('dépliant prêt dans', OUT);
})();
