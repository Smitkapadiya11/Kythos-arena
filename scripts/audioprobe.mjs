import { chromium } from 'playwright-core';
const [,, url, modeMap='tdm,frostbyte', secs='25'] = process.argv;
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox','--autoplay-policy=no-user-gesture-required'] });
const ctx = await browser.newContext({ viewport: { width: 1280, height: 720 } });
const page = await ctx.newPage();
const logs = [];
page.on('console', m => logs.push(m.type()+': '+m.text()));
page.on('pageerror', e => logs.push('PAGEERROR: '+e.message+' '+(e.stack||'').split('\n').slice(0,3).join(' | ')));
const [mode,map]=modeMap.split(',');
await page.addInitScript(([mode,map])=>{
  localStorage.setItem('ss_mode',mode);localStorage.setItem('ss_map',map);localStorage.setItem('ss_howto','1');
  const orig = AudioContext.prototype.createDynamicsCompressor;
  AudioContext.prototype.createDynamicsCompressor = function(){ const c = orig.call(this); const a = this.createAnalyser(); a.fftSize=2048; c.connect(a); window.__an=a; window.__ac=this; window.__comp=c; return c; };
  window.__rms = () => { const a=window.__an; if(!a) return -1; const b=new Float32Array(a.fftSize); a.getFloatTimeDomainData(b); let s=0,nan=0; for(const v of b){ if(!isFinite(v)) nan++; else s+=v*v; } return { rms: Math.sqrt(s/b.length), nan, state: window.__ac.state, red: window.__comp.reduction }; };
  // frame timing
  window.__ft=[]; let last=performance.now(); const f=()=>{ const n=performance.now(); window.__ft.push(n-last); last=n; requestAnimationFrame(f); }; requestAnimationFrame(f);
},[mode,map]);
await page.goto(url); await page.waitForSelector('#ld-go:not(.hidden)', { timeout: 90000 }); await page.click('#ld-go', { force: true }); await page.waitForTimeout(600);
await page.waitForTimeout(1500);
await page.click('#play-bots');
for (let i=0;i<Number(secs);i++){
  if (i===6) { await page.mouse.move(900,300); await page.keyboard.down('KeyW'); }
  if (i>6 && i%2===0) { await page.mouse.down(); await page.waitForTimeout(300); await page.mouse.up(); }
  await page.waitForTimeout(1000);
  const r = await page.evaluate(()=>window.__rms());
  const ft = await page.evaluate(()=>{ const a=window.__ft.splice(0); a.sort((x,y)=>x-y); return a.length? [a.length, a[a.length>>1].toFixed(1), a[Math.floor(a.length*0.95)].toFixed(1)] : []; });
  console.log(i, JSON.stringify(r), 'frames', ft.join(' '));
}
console.log(logs.slice(0,40).join('\n'));
await browser.close();
