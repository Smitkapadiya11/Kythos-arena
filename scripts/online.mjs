import { chromium } from 'playwright-core';
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox'] });
const mk = async (name, robot) => {
  const ctx = await browser.newContext({ viewport: { width: 1000, height: 600 } });
  const p = await ctx.newPage(); const errs=[]; p.on('pageerror', e=>errs.push(e.message)); p.errs=errs;
  await p.addInitScript(([n,r])=>{localStorage.setItem('ss_mode','tdm');localStorage.setItem('ss_name',n);localStorage.setItem('ss_robot',r);},[name,robot]);
  await p.goto('http://localhost:4173/?server=ws://localhost:8787');
  await p.click('#play-online');
  return p;
};
const a = await mk('Alpha','tanko'); const b = await mk('Bravo','glimmer');
await a.waitForTimeout(2500);
await a.mouse.move(700,300); await a.keyboard.down('KeyW'); await a.mouse.down(); await a.waitForTimeout(500); await a.mouse.up(); await a.keyboard.up('KeyW');
await a.waitForTimeout(2500);
await a.screenshot({path:'/tmp/online-a.png'});
await b.keyboard.down('Tab'); await b.waitForTimeout(300); await b.screenshot({path:'/tmp/online-b.png'});
console.log('a errs', a.errs, 'b errs', b.errs);
await browser.close();
