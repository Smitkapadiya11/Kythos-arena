import { chromium } from 'playwright-core';
const [,, keys='KeyD', out='/tmp/s/t'] = process.argv;
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox'] });
const page = await (await browser.newContext({ viewport: { width: 640, height: 400 } })).newPage();
await page.addInitScript(()=>{localStorage.setItem('ss_mode','ffa');localStorage.setItem('ss_map','frostbyte');localStorage.setItem('ss_howto','1');localStorage.setItem('ss_gfx','low');});
await page.goto('http://localhost:4173'); await page.waitForSelector('#ld-go:not(.hidden)', { timeout: 90000 }); await page.click('#ld-go', { force: true }); await page.waitForTimeout(600); await page.click('#play-bots'); await page.waitForTimeout(5000);
await page.mouse.move(320,150);
for (const k of keys.split('+')) await page.keyboard.down(k);
await page.waitForTimeout(1200);
await page.mouse.down();
for (let i=0;i<4;i++){ await page.screenshot({path:`${out}${i}.png`}); }
await page.mouse.up();
for (let i=4;i<12;i++){ await page.screenshot({path:`${out}${i}.png`}); }
await browser.close();
