// Makes the Play Store feature graphic and framed screenshots in the game's own Christmas knit.
//   node store/make-art.mjs feature <out.png>
//   node store/make-art.mjs shots <folder of 1920x1080 captures> <out folder>
// Captures are matched by the number their file name starts with (01_fighters.png, 02_frostbyte.png, ...).
// Needs Playwright with Chromium. Fonts and pictures come from the Unity project.
import { createRequire } from 'node:module';
import { readFileSync, readdirSync, mkdirSync, statSync } from 'node:fs';
import { join, extname, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');

// Capture number: [place in the store, caption]
const CAPTIONS = {
  8: [1, 'Hold, aim, let go'],
  1: [2, 'Six fighters, two powers each'],
  7: [3, 'Up to 10 players on one hotspot'],
  3: [4, 'Throw from behind cover'],
  4: [5, 'Fight across the rooftops'],
  6: [6, 'Crouch, pack snow, strike back'],
  2: [7, 'Five snowy arenas'],
  5: [8, 'Play in the evening or at night'],
};
const GAME = join(dirname(fileURLToPath(import.meta.url)), '../unity/SnowFight/Assets/Game');
const UI = join(GAME, 'UI/Resources/ui');
const TYPES = { '.png': 'image/png', '.jpg': 'image/jpeg', '.ttf': 'font/ttf' };
const data = (f) => `data:${TYPES[extname(f)]};base64,${readFileSync(f).toString('base64')}`;
const css = `@font-face{font-family:Slab;src:url(${data(join(GAME, 'Fonts/Resources/PatuaOne.ttf'))})}
*{margin:0;box-sizing:border-box}body{overflow:hidden}`;

const feature = () => `<style>${css}
.w{position:relative;width:1024px;height:500px;overflow:hidden;background:url(${data(join(UI, 'title.jpg'))}) center/cover}
img{position:absolute;left:50%;top:12px;width:308px;transform:translateX(-50%);filter:drop-shadow(0 5px 14px #0009)}
</style><div class=w><img src="${data(join(UI, 'logo.png'))}"></div>`;

const shot = (img, caption) => `<style>${css}
.w{position:relative;width:1920px;height:1080px;overflow:hidden;background:url(${data(join(UI, 'knit.png'))}) 50% 0/341px}
.w:before{content:"";position:absolute;inset:0;background:radial-gradient(90% 90% at 50% 45%,#0000 40%,#1a0205b0)}
.c{position:absolute;left:0;right:0;top:20px;text-align:center}
h1{display:inline-block;font:400 74px/1 Slab;color:#fff3dc;background:#05201b;padding:20px 54px 22px;border-radius:26px;box-shadow:0 10px 30px #0008;outline:4px dashed #ffedc7cc;outline-offset:-12px}
.s{position:absolute;left:168px;top:152px;width:1584px;height:891px;border-radius:26px;border:10px solid #05201b;background:url(${data(img)}) center/cover;box-shadow:0 20px 60px #000a}
.s:after{content:"";position:absolute;inset:-7px;border:3px dashed #ffedc7cc;border-radius:22px}
</style><div class=w><div class=s></div><div class=c><h1>${caption}</h1></div></div>`;

const [mode, ...a] = process.argv.slice(2);
const jobs = [];
if (mode === 'feature' && a.length === 1) jobs.push([feature(), 1024, 500, a[0]]);
else if (mode === 'shots' && a.length === 2) {
  mkdirSync(a[1], { recursive: true });
  for (const f of readdirSync(a[0]).sort()) {
    const found = /^\d+_/.test(f) && /\.(png|jpg)$/.test(f) && CAPTIONS[parseInt(f, 10)];
    if (found) jobs.push([shot(join(a[0], f), found[1]), 1920, 1080, join(a[1], `${found[0]}${f.replace(/^\d+(.*)\.\w+$/, '$1.png')}`)]);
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
