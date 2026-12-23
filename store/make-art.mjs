// Makes the Play Store feature graphic and framed screenshots.
//   node store/make-art.mjs feature <hero.png> <title.png> <out.png>
//   node store/make-art.mjs shots <folder of 1920x1080 captures> <out folder>
// Captures are matched by the number their file name starts with (1_neon.png, 2_frostbyte.png, ...).
// Needs Playwright with Chromium, and the game's fonts in godot/assets/fonts.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, mkdirSync, statSync } from 'node:fs';
import { join, extname, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');

const CAPTIONS = {
  1: 'Snowball battles, 5 vs 5',
  2: 'Slide across the ice',
  3: 'Mind the lava',
  4: 'Hide in the ruins',
  5: 'Hold the foundry',
  6: 'Six fighters, six special moves',
  7: 'Up to 10 friends on one hotspot',
  8: 'Five winter arenas',
};
const FONTS = join(dirname(fileURLToPath(import.meta.url)), '../godot/assets/fonts');
const data = (f) => `data:${{ '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' }[extname(f)]};base64,${readFileSync(f).toString('base64')}`;
const css = `@font-face{font-family:Disp;src:url(${data(join(FONTS, 'BebasNeue.woff2'))})}
@font-face{font-family:Text;src:url(${data(join(FONTS, 'Rajdhani-Bold.woff2'))})}
*{margin:0;box-sizing:border-box}body{overflow:hidden;background:#0b1322}`;

const feature = (hero, title) => `<style>${css}
.w{position:relative;width:1024px;height:500px;overflow:hidden;background:#0c1a33}
.b{position:absolute;inset:0;background:radial-gradient(60% 90% at 30% 45%,#1d4a78,#0c1a33 85%)}
.h{position:absolute;right:0;top:0;width:446px;height:500px;background:url(${data(hero)}) 0 0/560px;-webkit-mask:linear-gradient(90deg,transparent,#000 26%)}
.t{position:absolute;left:56px;top:176px;width:480px}
.t img{width:100%;display:block;filter:drop-shadow(0 4px 14px #000a)}
.t p{font:34px/1.1 Disp;letter-spacing:.06em;color:#fff;margin-top:22px;text-shadow:0 2px 10px #000c}
</style><div class=w><div class=b></div><div class=h></div><div class=t><img src="${data(title)}"><p>Snowball battles with friends</p></div></div>`;

const shot = (img, caption) => `<style>${css}
.w{position:relative;width:1920px;height:1080px;overflow:hidden;background:#0b1322}
.b{position:absolute;inset:-60px;background:url(${data(img)}) center/cover;filter:blur(40px) brightness(.4)}
h1{position:absolute;left:0;right:0;top:34px;text-align:center;font:400 104px/1 Disp;letter-spacing:.03em;color:#f6d27a;text-shadow:0 4px 18px #000c}
.s{position:absolute;left:160px;top:152px;width:1600px;height:900px;border-radius:22px;border:3px solid #d9ab4e;background:url(${data(img)}) center/cover;box-shadow:0 20px 70px #000b}
</style><div class=w><div class=b></div><h1>${caption}</h1><div class=s></div></div>`;

const [mode, ...a] = process.argv.slice(2);
const jobs = [];
if (mode === 'feature' && a.length === 3) jobs.push([feature(a[0], a[1]), 1024, 500, a[2]]);
else if (mode === 'shots' && a.length === 2) {
  mkdirSync(a[1], { recursive: true });
  for (const f of readdirSync(a[0]).sort()) {
    const n = parseInt(f, 10);
    if (CAPTIONS[n] && /\.(png|jpg)$/.test(f)) jobs.push([shot(join(a[0], f), CAPTIONS[n]), 1920, 1080, join(a[1], f.replace(/\.\w+$/, '.png'))]);
  }
}
if (!jobs.length) { console.error('Nothing to do. See the usage at the top of this file.'); process.exit(1); }
const browser = await chromium.launch();
for (const [html, width, height, out] of jobs) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.setContent(html, { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: out });   // 24-bit PNG without alpha, as Google asks
  await page.close();
  console.log(out, `${width}x${height}`, `${(statSync(out).size / 1e6).toFixed(1)} MB`);
}
await browser.close();
