# Removes the Gemini sparkle: finds how see-through it is from plain shirt areas, then undoes the blend so the real pixels come back.
import sys, glob, os, numpy as np, cv2
raw, out, shot = sys.argv[1:4]; X, Y, H = 2465, 1275, 72
box = (slice(Y - H, Y + H + 1), slice(X - H, X + H + 1)); F = sorted(glob.glob(raw + '/*.png')); I = {os.path.basename(f)[:-4]: cv2.imread(f).astype(np.float32) for f in F}
print({k: v.shape for k, v in I.items() if v.shape != (1530, 2720, 3)})
g = np.abs(np.mgrid[-H:H + 1, -H:H + 1]).astype(np.float32) / 54; near = (g[0] ** .55 + g[1] ** .55 < 1.12).astype(np.uint8)
wide = cv2.dilate(near, np.ones((9, 9), np.uint8))
def back(p): return cv2.inpaint(np.clip(p, 0, 255).astype(np.uint8), wide, 9, cv2.INPAINT_TELEA).astype(np.float32)
A = []
for k in ('tank_head', 'moss_head', 'pike_head', 'zipp_head', 'nova_head'):
    p = I[k][box]; b = cv2.GaussianBlur(back(p), (0, 0), 6); A.append(((p - b) / (255 - b)).mean(2))
a = np.average(A, axis=0, weights=[4, 1, 1, 1, 1]); a = (a + a[::-1] + a[:, ::-1] + a[::-1, ::-1]) / 4; a = (a + a.T) / 2
inner = cv2.erode((cv2.GaussianBlur(a, (0, 0), 1.5) > .12).astype(np.uint8), np.ones((7, 7), np.uint8)) > 0
# strength: the value that leaves the least step between inside and just outside, measured on the plain dark shirt
t = I['tank_head'][box].mean(2); ring = (cv2.dilate(wide, np.ones((13, 13), np.uint8)) - wide) > 0; B = np.median(t[ring]); top = float((np.median(t[inner]) - B) / (255 - B))
a = np.clip(cv2.GaussianBlur(a * wide, (0, 0), 1), 0, 1); a = np.where(inner, top, np.clip(a / np.median(a[inner]) * top, 0, top)); a[a < .012] = 0; a = a.astype(np.float32); print('see-through', round(top, 3))
tiles = []
for k, im in I.items():
    p = im[box]; f = np.clip((p - 255 * a[..., None]) / (1 - a[..., None]), 0, 255)
    e = ((cv2.dilate((a > .02).astype(np.uint8), np.ones((3, 3))) - cv2.erode((a > top * .92).astype(np.uint8), np.ones((3, 3)))) > 0).astype(np.uint8)
    f = cv2.inpaint(f.astype(np.uint8), e, 3, cv2.INPAINT_TELEA); im = im.copy(); im[box] = f; cv2.imwrite(f'{out}/{k}.png', im); tiles.append(np.hstack([p, f]).astype(np.uint8))
while len(tiles) % 5: tiles.append(tiles[0] * 0)
cv2.imwrite(shot, np.vstack([np.hstack(tiles[i:i + 5]) for i in range(0, len(tiles), 5)]))
