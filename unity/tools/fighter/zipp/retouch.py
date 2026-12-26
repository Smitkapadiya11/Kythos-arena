"""Zipp up close: the lower legs lose the outline left by the sheet, the ponytail loses the face that was projected onto it.  python retouch.py <Fighters folder>   (run once after install.sh)"""
import sys, cv2, numpy as np
F = sys.argv[1] + "/h_zipp_zipp_"; t = cv2.imread(F + "tex.jpg"); n = cv2.imread(F + "nrm.jpg")
x0, x1, y0, y1 = 1024, 1664, 1160, 2048; leg = t[y0:y1, x0:x1].astype(np.float32); g = lambda im, s: cv2.GaussianBlur(im, (0, 0), s, borderType=cv2.BORDER_REPLICATE)
a, b = 1235 - y0, 1400 - y0; grain = leg[a:b] - g(leg[a:b], 9); reps = int(np.ceil(leg.shape[0] / (b - a))) + 1; grain = np.concatenate([grain, grain[::-1]] * reps)[:leg.shape[0]]
soft = leg.copy(); low = np.median(leg[1590 - y0:1960 - y0].reshape(-1, 3), 0); part = leg[1560 - y0:]; dif = np.clip(g(part, 60) - low, -14, 14); soft[1560 - y0:] = low + dif + grain[1560 - y0:]
w = np.clip((np.arange(y0, y1) - 1590) / 90., 0, 1)[:, None, None]; w = w * w * (3 - 2 * w); t[y0:y1, x0:x1] = np.clip(leg * (1 - w) + soft * w, 0, 255); flat = np.float32([255, 128, 128]); n[y0:y1, x0:x1] = n[y0:y1, x0:x1] * (1 - w) + (flat + (n[a + y0:b + y0, x0:x1].mean((0, 1)) - flat) * 0) * w
hx0, hx1, hy0, hy1 = 2640, 3072, 1555, 1765; m = 2862; right = t[hy0:hy1, m:hx1]; k = m - hx0; t[hy0:hy1, hx0:m] = cv2.resize(right[:, ::-1], (k, hy1 - hy0)); nr = n[hy0:hy1, m:hx1]; n[hy0:hy1, hx0:m] = cv2.resize(nr[:, ::-1], (k, hy1 - hy0))
cv2.imwrite(F + "tex.jpg", t, [1, 95]); cv2.imwrite(F + "nrm.jpg", n, [1, 95])
