"""Grades the staged photo and lays the logo and company name on the Android start picture:  title.py <photo> <Game folder>"""
import sys, numpy as np; from PIL import Image, ImageFilter, ImageDraw, ImageFont
src, G = sys.argv[1:3]; W, H = 2048, 1024; im = Image.open(src).convert('RGB').resize((W, H), Image.LANCZOS); a = np.asarray(im, np.float32) / 255
hi = np.clip(a - .62, 0, 1); glow = sum(np.asarray(Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255 for r in (8, 26, 70)); a = 1 - (1 - a) * (1 - np.clip(glow * np.array((.62, .50, .38)), 0, .8))
l = a.mean(2, keepdims=True); a = l + (a - l) * 1.10; a = a + (l - .5) * .06 + np.array((.022, .006, -.012)) * (1 - l)
rng = np.random.default_rng(3); near = Image.new('L', (W, H)); d = ImageDraw.Draw(near)
for x, y, r in ((120, 180, 34), (1890, 760, 44), (300, 930, 26), (1480, 90, 20), (1960, 240, 24), (40, 640, 22), (980, 985, 30), (640, 60, 14)): d.ellipse((x - r, y - r, x + r, y + r), fill=150)
near = np.asarray(near.filter(ImageFilter.GaussianBlur(7)), np.float32)[..., None] / 255; a = a * (1 - near * .75) + np.array((.93, .95, 1)) * near * .75     # flakes close to the lens
y, x = np.mgrid[-1:1:H * 1j, -1:1:W * 1j]; a *= (1 - .34 * np.clip((x * x * .8 + y * y) - .35, 0, 1.2))[..., None]; a += rng.normal(0, .010, (H, W, 1))
im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)); im.save(G + '/UI/Resources/ui/title.jpg', quality=90)
lo = Image.open(G + '/UI/Resources/ui/logo.png').convert('RGBA'); w = 580; lo = lo.resize((w, lo.height * w // lo.width), Image.LANCZOS); im.paste(lo, ((W - w) // 2, 80), lo)
d = ImageDraw.Draw(im); f = ImageFont.truetype(G + '/Fonts/Resources/PatuaOne.ttf', 42); t = 'KAPADIYA TECH LABS'; w = d.textlength(t, font=f)
sh = Image.new('L', (W, H)); ImageDraw.Draw(sh).text(((W - w) / 2, 890), t, font=f, fill=255); sh = sh.filter(ImageFilter.GaussianBlur(9)).point(lambda v: min(255, v * 2)); im.paste((6, 14, 24), mask=sh); ImageDraw.Draw(im).text(((W - w) / 2, 890), t, font=f, fill=(255, 244, 222)); im.save(G + '/UI/start.jpg', quality=90)
