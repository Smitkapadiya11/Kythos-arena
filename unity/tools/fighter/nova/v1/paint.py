# colours that do not come straight from the projection
SIDE0 = 455; EARX = 9999; NECKROW = 1110; FRONTY = .068; HAIRGAIN = 1.08; STREAK = .35; FURCOL = (170, 16); HAIRSAT = 1.55; METALPARTS = ("jacket", "sleeve", "leg", "hood")
FLEECE, PURPLE = tile(big, 252 * Z, 302 * Z, 284 * Z, 334 * Z), tile(big, 1630 * Z, 440 * Z, 1770 * Z, 540 * Z)
def p_lining(m):
    s, n = QS[m], QN[m]; a = np.abs(QC[m][:, 0] - (BOX["lin"][0] + BOX["lin"][2]) / 2) / ((BOX["lin"][2] - BOX["lin"][0]) / 2); r = EROW + (EZ - s[:, 2]) * S; f_ = pick(big, (CX + S * s[:, 0]) * Z, r * Z); k = np.clip((a - .56) / .08, 0, 1)[:, None]; return tpick(FLEECE, m) * (1 - k) + f_ * k
def p_fur(m):
    x0, y0, x1, y1 = BOX["fur"]; q = QC[m]; u, v = (q[:, 0] - x0) / (x1 - x0), (q[:, 1] - y0) / (y1 - y0); u = np.abs((u * 2) % 2 - 1); v = np.abs((v * 2) % 2 - 1); return pick(big, (1580 + u * 240) * Z, (272 + v * 34) * Z)
PAINT = dict(collar=lambda m: tpick(PURPLE, m) * .92, lining=p_lining, fur=p_fur, hairin=lambda m: np.tile(np.array([30, 18, 22], np.float32), (m.sum(), 1)), goggles=lambda m: pick(bodyb, (CX + S * QS[m][:, 0]) * Z, (EROW + (EZ - QS[m][:, 2]) * S) * Z))
def METAL(c, lum): q = np.clip((c[..., 2] - c[..., 0] - 12) / 30, 0, 1) * np.clip((lum - 90) / 40, 0, 1); sat = c.max(2) - c.min(2); return np.maximum(q, .6 * np.clip((22 - sat) / 10, 0, 1) * np.clip((lum - 85) / 30, 0, 1) * np.clip((225 - lum) / 15, 0, 1))
def SKINMASK(h, mh):
    a = h.astype(int); l = a.mean(2); s = ((a[..., 2] - a[..., 0] > 22) & (l > 70) & (mh > 0)).astype(np.uint8); s = cv2.morphologyEx(s, cv2.MORPH_OPEN, np.ones((5, 5))); keep = np.zeros_like(s); cv2.fillPoly(keep, [np.array([(300, 480), (610, 480), (640, 545), (632, 640), (600, 800), (540, 870), (370, 870), (300, 780), (268, 640), (285, 540)])], 1); cv2.fillPoly(keep, [np.array([(1066, 500), (1190, 500), (1190, 620), (1140, 800), (1100, 860), (1090, 830), (1075, 790), (1062, 740), (1024, 690), (1072, 600)])], 1); return np.where(keep > 0, 1, s).astype(np.uint8) & (mh > 0).astype(np.uint8)
def HAIRMASK(h, mh): a = h.astype(int); l = cv2.GaussianBlur(h, (0, 0), 2).mean(2); s = ((l < 95) & (a[..., 2] - a[..., 0] < 8) & (mh > 0)).astype(np.uint8); s[935:] = 0; return cv2.morphologyEx(s, cv2.MORPH_OPEN, np.ones((5, 5)))

def fix_jacket(s, r):
    """the open V: only skin and shirt, never the edge of the collar"""
    w = Vedge(r) + np.interp(r, [340, 385, 405, 418], [48, 11, 2, 0]); on = (s[:, 1] < np.where(r < 350, .005, -.03)) & (np.abs(s[:, 0]) * S < w) & (r < 420); lim = np.interp(r, [318, 345, 357, 370, 385, 400], [28, 24, 19, 14, 7, 3]); s[:, 0] = np.where(on, s[:, 0] * lim / np.maximum(w, 1), s[:, 0]); r = np.where(on & (r > 398), 398 - (r - 398) * .3, r); return s, r
def fix_boot(s, r): return s, np.maximum(r, 1313)
def fix_leg(s, r): return s, np.minimum(r, 1268)
def fix_sleeve(s, r): s[:, 0] = np.maximum(s[:, 0], np.interp(r, [340, 400, 440, 560], [112, 128, 133, 128]) / S); return s, r
FIXPOS = dict(jacket=fix_jacket, sleeve=fix_sleeve, boot=fix_boot, leg=fix_leg)
def chest(m, c):
    """bare skin above the shirt: from the sharper head picture, so neck and chest match"""
    s, n = QS[m], QN[m]; r = EROW + (EZ - s[:, 2]) * S; k = (np.abs(s[:, 0]) * S < Vedge(r) + np.interp(r, [340, 365], [CHESTW, 10])) & (s[:, 1] < np.where(r < 345, .0, -.03)); a = k * np.clip((CHESTR - r) / 14, 0, 1); q = pick(SK, HX + HS * s[:, 0] * .8, np.minimum(HROW + (EZ - s[:, 2]) * HS, CHESTH)); c = c * (1 - a[:, None]) + q * a[:, None]; return UNDERCOLLAR(s, r, k, c)
CHESTW, CHESTR, CHESTH = 48, 352, 1130
UNDERCOLLAR = lambda s, r, k, c: c
POST = dict(jacket=chest)
