// Confere a sombra desenhada pelo próprio shader (modo debug 5) contra a teoria.
// uso: node tools/validar_shader.js [caminho/do/index.html]
// Precisa de Playwright com Chromium. Roda na CPU (SwiftShader): leva alguns minutos.
const { chromium } = require('playwright');
const path = require('path');
const file = path.resolve(process.argv[2] || path.join(__dirname, '..', 'index.html'));

const deg = x => x * 180 / Math.PI;
const cam = (dist, tanF) => ({ dist, incl: 90, azim: 0, yaw: 0, pitch: 0, roll: 0, fov: 2 * deg(Math.atan(tanF)) });
const QUAL = { offline: undefined, media: { steps: 260, stepK: 0.075, volK: 0.06 }, baixa: { steps: 170, stepK: 0.1, volK: 0.08 } };

// 1) Schwarzschild (a = 0), câmera estática em r = 30 M: sen(α) = (3√3 / r)·√(1 − 2/r)
const r1 = 30, t1 = 0.2, al1 = Math.asin(3 * Math.sqrt(3) / r1 * Math.sqrt(1 - 2 / r1));
const p1 = Math.tan(al1) / t1 * 450;
// 2) Kerr a = 0,99, câmera no equador em r = 1000 M: as bordas horizontais da sombra ficam em
//    |ξ| das órbitas circulares de fótons, prógrada e retrógrada (Bardeen 1973).
const a = 0.99, r2 = 1000, t2 = 0.004375;
const xi = r => -(r ** 3 - 3 * r * r + a * a * r + a * a) / (a * (r - 1));
const rpro = 2 * (1 + Math.cos(2 / 3 * Math.acos(-a))), rret = 2 * (1 + Math.cos(2 / 3 * Math.acos(a)));
const px2 = b => Math.tan(Math.asin(b * Math.sqrt(1 - 2 / r2) / r2)) / t2 * 350;
const p2 = [px2(Math.abs(xi(rpro))), px2(Math.abs(xi(rret)))];

const tests = [
  { nome: 'a=0    r=30   offline', w: 900, h: 900, spin: 0, cam: cam(r1, t1), pred: [p1, p1] },
  { nome: 'a=0    r=30   media  ', w: 900, h: 900, spin: 0, cam: cam(r1, t1), pred: [p1, p1], q: 'media' },
  { nome: 'a=0.99 r=1000 offline', w: 1400, h: 700, spin: a, cam: cam(r2, t2), pred: p2 },
  { nome: 'a=0.99 r=1000 media  ', w: 1400, h: 700, spin: a, cam: cam(r2, t2), pred: p2, q: 'media' },
  { nome: 'a=0.99 r=40   offline', w: 1400, h: 700, spin: a, cam: cam(40, 0.2), ref: true },
  { nome: 'a=0.99 r=40   media  ', w: 1400, h: 700, spin: a, cam: cam(40, 0.2), q: 'media', cmp: true },
  { nome: 'a=0.99 r=40   baixa  ', w: 1400, h: 700, spin: a, cam: cam(40, 0.2), q: 'baixa', cmp: true },
];

(async () => {
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const page = await browser.newPage({ viewport: { width: 800, height: 600 } });
  page.on('pageerror', e => console.log('ERRO NA PÁGINA:', e.message));
  await page.goto('file://' + file);
  await page.waitForFunction(() => window.BH, null, { timeout: 60000 });
  await page.evaluate(() => { window.BH.stop(); window.BH.setSettings({ bloom: 0, dens: 0, stars: 0, neb: 0 }); window.BH.setDebug(5); });
  let ref = null;
  for (const t of tests) {
    const m = await page.evaluate(async t => {
      const url = window.BH.renderFrame({ w: t.w, h: t.h, t: 0, samples: 4, shutter: 0, camera: () => t.cam, spin: t.spin, q: t.q });
      const img = new Image(); img.src = url; await img.decode();
      const c = document.createElement('canvas'); c.width = t.w; c.height = t.h;
      const x = c.getContext('2d'); x.drawImage(img, 0, 0);
      const all = x.getImageData(0, 0, t.w, t.h).data;
      let red = 0; for (let i = 0; i < all.length; i += 4) if (all[i] > 76 && all[i + 1] < 38) red++;
      const res = [];
      for (const y of [t.h / 2 - 1, t.h / 2]) {
        const d = x.getImageData(0, y, t.w, 1).data, g = [];
        for (let i = 0; i < t.w; i++) g.push(d[i * 4 + 1] / 255);
        const br = g.filter(v => v > 0.3).sort((p, q) => p - q), wl = br[br.length >> 1];
        const v = g.map(z => Math.min(z / wl, 1)), c0 = t.w / 2;
        let L = 0, R = 0;
        for (let i = c0; i > 0; i--) if (v[i - 1] >= 0.5 && v[i] < 0.5) { L = (i - 0.5) + (v[i - 1] - 0.5) / (v[i - 1] - v[i]); break; }
        for (let i = c0; i < t.w - 1; i++) if (v[i] < 0.5 && v[i + 1] >= 0.5) { R = (i + 0.5) + (0.5 - v[i]) / (v[i + 1] - v[i]); break; }
        res.push([c0 - L, R - c0]);
      }
      return { L: (res[0][0] + res[1][0]) / 2, R: (res[0][1] + res[1][1]) / 2, red };
    }, { ...t, q: t.q ? QUAL[t.q] : undefined });
    const e = [m.L, m.R].sort((p, q) => p - q);
    let line = `${t.nome}: bordas ${e[0].toFixed(2)} / ${e[1].toFixed(2)} px`;
    if (t.pred) line += ` | teoria ${t.pred[0].toFixed(2)} / ${t.pred[1].toFixed(2)} px | erro ${((e[0] / t.pred[0] - 1) * 100).toFixed(2)}% / ${((e[1] / t.pred[1] - 1) * 100).toFixed(2)}%`;
    if (t.ref) ref = e;
    if (t.cmp && ref) line += ` | diferença para offline ${(e[0] - ref[0]).toFixed(2)} / ${(e[1] - ref[1]).toFixed(2)} px`;
    line += ` | raios sem terminar: ${m.red}`;
    console.log(line);
  }
  await browser.close();
})();
