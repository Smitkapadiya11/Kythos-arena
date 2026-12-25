"""An app icon from a close-up photo (poster mode with -icon):  icon.py <photo> <out.png>"""
import sys, numpy as np; from PIL import Image, ImageFilter
src, out = sys.argv[1:3]; W = 1024; im = Image.open(src).convert('RGB'); n = im.width; im = im.crop((int(n * .035), int(n * .25), int(n * .775), int(n * .99))).resize((W, W), Image.LANCZOS); a = np.asarray(im, np.float32) / 255
hi = np.clip(a - .6, 0, 1); glow = sum(np.asarray(Image.fromarray((hi * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255 for r in (6, 18, 46)); a = 1 - (1 - a) * (1 - np.clip(glow * np.array((.5, .40, .28)), 0, .7))
l = a.mean(2, keepdims=True); a = l + (a - l) * 1.18; a = (a - .5) * 1.06 + .5
y, x = np.mgrid[-1:1:W * 1j, -1:1:W * 1j]; a *= (1 - .42 * np.clip(x * x + y * y - .55, 0, 1.2))[..., None]
rng = np.random.default_rng(5); f = Image.new('L', (W, W)); from PIL import ImageDraw; d = ImageDraw.Draw(f)
for i in range(46): r = rng.uniform(3, 11); px, py = rng.uniform(0, W, 2); d.ellipse((px - r, py - r, px + r, py + r), fill=int(rng.uniform(120, 230))) if py < 420 and not (430 < px < 900 and py > 90) else None
f = np.asarray(f.filter(ImageFilter.GaussianBlur(3)), np.float32)[..., None] / 255; a = a * (1 - f) + f
im = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2, 60, 2)); im.save(out)
