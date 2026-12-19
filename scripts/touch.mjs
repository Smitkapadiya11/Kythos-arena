import { chromium } from 'playwright-core';
const browser = await chromium.launch({ executablePath: '/usr/bin/google-chrome', args: ['--use-angle=swiftshader','--enable-unsafe-swiftshader','--no-sandbox'] });
const ctx = await browser.newContext({ viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
const page = await ctx.newPage();
const errs=[]; page.on('pageerror', e => errs.push(e.message));
await page.addInitScript(()=>{localStorage.setItem('ss_mode','ffa');localStorage.setItem('ss_map','neon');localStorage.setItem('ss_diff','easy');});
await page.goto(process.argv[2]);
await page.tap('#play-bots');
await page.waitForTimeout(2200);
const touch = (type, id, x, y) => page.evaluate(([type,id,x,y]) => {
  const c=document.getElementById('view'); const t=new Touch({identifier:id,target:c,clientX:x,clientY:y});
  c.dispatchEvent(new TouchEvent(type,{changedTouches:[t],touches:type==='touchend'?[]:[t],bubbles:true,cancelable:true}));
},[type,id,x,y]);
const ammo = () => page.evaluate(()=>document.querySelectorAll('#ammo i.on').length);
console.log('ammo before', await ammo());
// drag-aim and release
await touch('touchstart',2,650,250); await touch('touchmove',2,700,200); await page.waitForTimeout(400); await page.screenshot({path:'/tmp/touch-aim.png'}); await touch('touchend',2,700,200);
await page.waitForTimeout(80);
console.log('ammo after drag throw', await ammo());
// quick tap auto-aim
await touch('touchstart',3,650,250); await page.waitForTimeout(60); await touch('touchend',3,650,250);
await page.waitForTimeout(120);
console.log('ammo after tap', await ammo());
// move stick
await touch('touchstart',1,150,250); await touch('touchmove',1,200,250); await page.waitForTimeout(800); await touch('touchend',1,200,250);
await page.screenshot({path:'/tmp/touch.png'});
console.log('errors', errs);
await browser.close();
