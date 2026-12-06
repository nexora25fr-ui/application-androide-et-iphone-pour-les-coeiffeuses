// Fabrique la vidéo MP4 (H.264, 1080 × 1920, 30 images/s) à partir de montage.html, image par image.
// Usage : node rendre.cjs <dossier des captures> <fichier.mp4> [apercu <dossier>]
const { chromium } = require('playwright');
const { spawn } = require('child_process');
const path = require('path');
const [CAP, SORTIE, MODE, DOSSIER] = process.argv.slice(2);
const FPS = 30, DUREE = 40;
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1080, height: 1920 } });
  p.on('pageerror', (e) => console.log('erreur montage :', e.message));
  await p.goto('file://' + path.join(__dirname, 'montage.html') + '?captures=' + encodeURI('file://' + path.resolve(CAP)));
  await p.evaluate(() => window.pret);
  if (MODE === 'apercu') {
    for (const t of [1.5, 5, 7.9, 11, 15, 17.6, 21, 25.5, 27.5, 31.8, 34, 38]) {
      await p.evaluate((t) => window.rendre(t), t);
      await p.screenshot({ path: path.join(DOSSIER, `t${String(t).replace('.', '_')}.jpg`), type: 'jpeg', quality: 80 });
    }
    await b.close(); console.log('aperçus faits'); return;
  }
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-shortest',
    '-c:v', 'libx264', '-preset', 'slow', '-crf', '21', '-pix_fmt', 'yuv420p', '-profile:v', 'high', '-level', '4.1',
    '-c:a', 'aac', '-b:a', '64k', '-movflags', '+faststart', SORTIE], { stdio: ['pipe', 'inherit', 'inherit'] });
  const N = FPS * DUREE;
  for (let i = 0; i < N; i++) {
    await p.evaluate((t) => window.rendre(t), i / FPS);
    const img = await p.screenshot({ type: 'jpeg', quality: 93 });
    if (!ff.stdin.write(img)) await new Promise((r) => ff.stdin.once('drain', r));
    if (i % 150 === 0) console.log(`image ${i}/${N}`);
  }
  ff.stdin.end();
  await new Promise((r, j) => ff.on('close', (c) => (c ? j(new Error('ffmpeg ' + c)) : r())));
  await b.close(); console.log('vidéo :', SORTIE);
})().catch((e) => { console.error('ÉCHEC', e.message); process.exit(1); });
