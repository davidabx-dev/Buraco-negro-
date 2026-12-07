// Renderiza os quadros do vídeo: i = indice, indice + N, ... (vários processos em paralelo dividem o trabalho)
// uso: node tools/render.js <index.html absoluto> <pasta> <indice> <N> <quadros> <largura> <altura> <amostras>
const { chromium } = require('playwright');
const fs = require('fs');
const path = require('path');
(async () => {
  const [file, outDir, worker, N, total, W, H, samples] = process.argv.slice(2);
  const timeline = JSON.parse(fs.readFileSync(path.join(__dirname, 'timeline.json'), 'utf8'));
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 640, height: 360 } });
  page.on('pageerror', e => console.log('PAGEERROR', e.message));
  await page.goto('file://' + file);
  await page.waitForFunction(() => window.BH, null, { timeout: 60000 });
  await page.evaluate(() => { window.BH.stop(); window.BH.setSettings({ pal: 'esmeralda', dop: 0.4, thick: 0.045, dens: 1, speed: 1, expo: 1, bloom: 0.9, stars: 0.7, neb: 0.2 }); });
  for (let i = +worker; i < +total; i += +N) {
    const f = path.join(outDir, 'f_' + String(i).padStart(4, '0') + '.png');
    if (fs.existsSync(f)) continue;
    const t0 = Date.now();
    const url = await page.evaluate(({ i, W, H, samples, timeline }) => window.BH.renderFrame({
      w: W, h: H, t: i / 30, samples, shutter: 0.5, fps: 30, timeline,
      q: { steps: 420, stepK: 0.06, volK: 0.045 } }), { i, W: +W, H: +H, samples: +samples, timeline });
    fs.writeFileSync(f + '.tmp', Buffer.from(url.split(',')[1], 'base64'));
    fs.renameSync(f + '.tmp', f);
    console.log('quadro', i, ((Date.now() - t0) / 1000).toFixed(1) + 's');
  }
  await browser.close();
})();
