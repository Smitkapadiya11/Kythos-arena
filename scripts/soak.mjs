import { chromium } from 'playwright-core';
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox'] });
const page = await (await browser.newContext({ viewport: { width: 960, height: 540 } })).newPage();
const logs=[]; page.on('pageerror', e => logs.push('ERR '+e.message)); page.on('console', m => { if (m.type()==='error') logs.push(m.text()); });
await page.addInitScript(()=>{localStorage.setItem('ss_mode','ai');localStorage.setItem('ss_howto','1');localStorage.setItem('ss_gfx','low');});
await page.goto('http://localhost:4173'); await page.waitForTimeout(1500); await page.click('#play-bots'); await page.waitForSelector('#ld-go:not(.hidden)', { timeout: 90000 }); await page.click('#ld-go', { force: true }); await page.waitForTimeout(600);
const cdp = await page.context().newCDPSession(page); await cdp.send('Performance.enable');
for (let i=0;i<8;i++){ await page.waitForTimeout(10000);
  const m = Object.fromEntries((await cdp.send('Performance.getMetrics')).metrics.map(x=>[x.name,x.value]));
  const st = await page.evaluate(()=>[document.getElementById('menu').classList.contains('hidden')?'game':'MENU', document.getElementById('timer')?.textContent, document.getElementById('results')?.classList.contains('hidden')?'':'RESULTS']);
  console.log(i, (m.JSHeapUsedSize/1e6).toFixed(1)+'MB', 'nodes', m.Nodes, st.join(' ')); }
console.log(logs.slice(0,10).join('\n')); await browser.close();
