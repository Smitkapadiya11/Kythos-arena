import { chromium } from 'playwright-core';
import fs from 'node:fs';
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--autoplay-policy=no-user-gesture-required'] });
const page = await (await browser.newContext({ viewport: { width: 640, height: 360 } })).newPage();
await page.addInitScript(()=>{localStorage.setItem('ss_mode','tdm');localStorage.setItem('ss_map','frostbyte');localStorage.setItem('ss_howto','1');localStorage.setItem('ss_gfx', process?.env?.Q||'low');});
await page.goto('http://localhost:4173'); await page.waitForTimeout(1500);
await page.click('#play-bots'); await page.waitForTimeout(6000);
const cdp = await page.context().newCDPSession(page);
await cdp.send('Profiler.enable'); await cdp.send('Profiler.setSamplingInterval',{interval:200}); await cdp.send('Profiler.start');
await page.keyboard.down('KeyW'); await page.waitForTimeout(8000);
const { profile } = await cdp.send('Profiler.stop');
const self = new Map(); const byId = new Map(profile.nodes.map(n=>[n.id,n]));
const dt = profile.timeDeltas; const counts = new Map();
profile.samples.forEach((id,i)=>counts.set(id,(counts.get(id)||0)+(dt[i]||0)));
for (const [id,t] of counts){ const n=byId.get(id); const k=n.callFrame.functionName+' '+n.callFrame.url.split('/').pop()+':'+n.callFrame.lineNumber; self.set(k,(self.get(k)||0)+t); }
const tot=[...self.values()].reduce((a,b)=>a+b,0);
console.log([...self.entries()].sort((a,b)=>b[1]-a[1]).slice(0,30).map(([k,t])=>(t/tot*100).toFixed(1)+'% '+k).join('\n'));
await browser.close();
