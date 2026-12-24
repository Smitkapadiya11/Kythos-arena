// Falling snow on the lodge picture, and a snowball wherever you tap it.
const cv = document.querySelector('.lodge canvas');
const cx = cv.getContext('2d');
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
let w = 0, h = 0, last = 0, seen = true, running = false;
let flakes = [], balls = [], splats = [];

function size() {
  const d = Math.min(devicePixelRatio || 1, 2);
  w = cv.clientWidth; h = cv.clientHeight;
  cv.width = w * d; cv.height = h * d;
  cx.setTransform(d, 0, 0, d, 0, 0);
  const n = still ? 0 : Math.min(110, Math.round(w * h / 9000));
  flakes = Array.from({ length: n }, () => ({ x: Math.random() * w, y: Math.random() * h, r: .7 + Math.random() * 2.2, s: 18 + Math.random() * 40, p: Math.random() * 6.3 }));
  if (still) draw(0);
}

// Each splat is painted once: a packed middle, crumbs thrown outwards, and a cold shadow underneath.
function splat(x, y) {
  const c = document.createElement('canvas'), g = c.getContext('2d');
  c.width = c.height = 320;
  const crumbs = Array.from({ length: 190 }, () => {
    const a = Math.random() * 6.3, far = Math.pow(Math.random(), 2.1) * 140;
    return [160 + Math.cos(a) * far, 160 + Math.sin(a) * far, Math.max(1, (1 - far / 150) * 17 * (.45 + Math.random() * .55))];
  });
  for (const [colour, dy] of [['rgba(120,150,170,.5)', 4], ['#eaf1f5', 1], ['#fff', -2]]) {
    g.fillStyle = colour;
    for (const [px, py, r] of crumbs) { g.beginPath(); g.arc(px, py + dy, dy < 0 ? r * .72 : r, 0, 6.3); g.fill(); }
  }
  splats.push({ x, y, c, age: 0 });
  if (splats.length > 14) splats.shift();
}

function dot(x, y, r) { cx.beginPath(); cx.arc(x, y, r, 0, 6.3); cx.fill(); }

function draw(dt) {
  cx.clearRect(0, 0, w, h);
  cx.fillStyle = 'rgba(255,255,255,.8)';
  for (const f of flakes) {
    f.y += f.s * dt; f.p += dt; f.x += Math.sin(f.p) * 10 * dt;
    if (f.y > h + 4) { f.y = -4; f.x = Math.random() * w; }
    dot(f.x, f.y, f.r);
  }
  for (const s of splats) {
    s.age += dt;
    cx.globalAlpha = Math.max(0, 1 - Math.max(0, s.age - 3) / 4);
    cx.drawImage(s.c, s.x - 80, s.y - 80 + Math.max(0, s.age - 1) * 7, 160, 160);
    cx.globalAlpha = 1;
  }
  if (!still) splats = splats.filter((s) => s.age < 7);
  cx.fillStyle = '#fff';
  for (const b of balls) {
    b.t += dt / .34;
    const k = Math.min(b.t, 1);
    dot(b.x0 + (b.x - b.x0) * k, b.y0 + (b.y - b.y0) * k - Math.sin(k * Math.PI) * 90, 34 - 20 * k);
    if (b.t >= 1) splat(b.x, b.y);
  }
  balls = balls.filter((b) => b.t < 1);
}

function frame(now) {
  if (!seen || document.hidden) { running = false; return; }
  draw(Math.min((now - last) / 1000, .05));
  last = now;
  requestAnimationFrame(frame);
}
function start() { if (!running && !still && seen && !document.hidden) { running = true; last = performance.now(); requestAnimationFrame(frame); } }

cv.addEventListener('click', (e) => {
  const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
  if (still) { splat(x, y); draw(0); } else balls.push({ x, y, x0: w * .5, y0: h + 40, t: 0 });
});
new IntersectionObserver(([e]) => { seen = e.isIntersecting; start(); }).observe(cv);
document.addEventListener('visibilitychange', start);
addEventListener('resize', size);
size(); start();
