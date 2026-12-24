# colours that do not come straight from the projection
SIDE0 = 440; EARX = 207; NECKROW = 1120; FRONTY = .066; HAIRGAIN = 1.25; STREAK = .3; FURCOL = None; HAIRSAT = 1.25; METALPARTS = ()
YELLOW = tile(big, 1625 * Z, 545 * Z, 1665 * Z, 580 * Z)
def p_lining(m):
    s, n = QS[m], QN[m]; a = np.abs(QC[m][:, 0] - (BOX["lin"][0] + BOX["lin"][2]) / 2) / ((BOX["lin"][2] - BOX["lin"][0]) / 2); r = EROW + (EZ - s[:, 2]) * S; f_ = pick(big, (CX + S * s[:, 0]) * Z, r * Z); k = np.clip((a - .40) / .06, 0, 1)[:, None]; return tpick(YELLOW, m) * .95 * (1 - k) + f_ * k
def dark(c): return lambda m: np.tile(np.array(c, np.float32), (m.sum(), 1))
PAINT = dict(collar=lambda m: tpick(YELLOW, m), lining=p_lining, band=dark((26, 24, 24)), goggles=lambda m: pick(bodyb, (CX + S * QS[m][:, 0]) * Z, (EROW + (EZ - QS[m][:, 2]) * S) * Z), strap=dark((52, 46, 44)))
METAL = lambda c, lum: lum * 0
def SKINMASK(h, mh):
    """front and side picture keep their own hairline; below the jaw only skin counts, so loose hair does not land on the neck"""
    a = h.astype(int); l = a.mean(2); sk = (a[..., 2] - a[..., 0] > 26) & (l > 62) & (mh > 0); o = np.zeros(mh.shape, np.uint8); o[:790, :900] = mh[:790, :900]; o[790:1240, :900] = sk[790:1240, :900]; o[:, 905:1815] = 0; o[:760, 905:1470] = mh[:760, 905:1470]; o[760:1100, 905:1490] = sk[760:1100, 905:1490]; o[:1100, 1820:] = sk[:1100, 1820:]; k = np.zeros_like(o); k[790:900, 340:560] = 1; k[760:900, 1000:1200] = 1; return cv2.morphologyEx(np.where((k > 0) & (mh > 0), 1, o).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3)))
def HAIRMASK(h, mh):
    a = h.astype(int); l = cv2.GaussianBlur(h, (0, 0), 2).mean(2); s = ((l < 92) & (a[..., 2] - a[..., 0] < 42) & (mh > 0)).astype(np.uint8); cv2.fillPoly(s, [np.array([(262, 480), (330, 400), (560, 400), (632, 480), (640, 760), (450, 960), (262, 760)])], 0); s[900:, :1480] = 0; s[900:, 1815:] = 0; cv2.fillPoly(s, [np.array([(960, 420), (1120, 440), (1225, 560), (1290, 660), (1340, 560), (1430, 560), (1440, 700), (1490, 1000), (960, 1000)])], 0); return cv2.morphologyEx(s, cv2.MORPH_OPEN, np.ones((5, 5)))
def fix_jacket(s, r):
    """the open V: only skin and shirt, never the edge of the collar"""
    w = Vedge(r) + np.interp(r, [340, 365, 385, 405, 418], [20, 6, 5, 2, 1]); on = (np.abs(s[:, 0]) * S < np.where(s[:, 1] < -.050, 99, 42)) & (s[:, 1] < np.where(r < 345, .0, -.03)) & (np.abs(s[:, 0]) * S < w) & (r < 416); lim = np.interp(r, [318, 345, 357, 370, 385, 400], [32, 30, 27, 18, 11, 5]); s[:, 0] = np.where(on, s[:, 0] * lim / np.maximum(w, 1), s[:, 0]); r = np.where(on & (r > 403), 403 - (r - 403) * .3, r); r = np.where(on & (r < 306), 306 + (306 - r) * .5, r); return s, r
def fix_boot(s, r): return s, np.maximum(r, 1376)
def fix_leg(s, r): return s, np.minimum(r, 1302)
def fix_shorts(s, r): return s, np.minimum(r, 891)
def fix_sleeve(s, r): s[:, 0] = np.maximum(s[:, 0], np.interp(r, [340, 400, 440, 560], [104, 122, 127, 118]) / S); return s, r
FIXPOS = dict(jacket=fix_jacket, sleeve=fix_sleeve, boot=fix_boot, leg=fix_leg, shorts=fix_shorts)
def chest(m, c):
    """bare skin above the shirt: from the sharper head picture, so neck and chest match"""
    s, n = QS[m], QN[m]; r = EROW + (EZ - s[:, 2]) * S; k = (np.abs(s[:, 0]) * S < np.where(s[:, 1] < -.050, 99, 42)) & (np.abs(s[:, 0]) * S < Vedge(r) + np.interp(r, [340, 365], [CHESTW, 10])) & (s[:, 1] < np.where(r < 345, .0, -.03)); a = k * np.clip((CHESTR - r) / 14, 0, 1); q = pick(SK, HX + HS * s[:, 0] * .8, np.minimum(HROW + (EZ - s[:, 2]) * HS, CHESTH)); c = c * (1 - a[:, None]) + q * a[:, None]; return UNDERCOLLAR(s, r, k, c)
CHESTW, CHESTR, CHESTH = 20, 372, 1190
def UNDERCOLLAR(s, r, k, c): q = (~k) & (r < 352) & (np.abs(s[:, 0]) * S < 70) & ((s[:, 1] < .01) | (r < 325)); q |= (~k) & (r < 334) & (np.abs(s[:, 0]) * S < 92); y_, x_ = np.nonzero(q)[0], None; c[y_] = YELLOW[(r[y_] * Z).astype(int) % YELLOW.shape[0], (np.abs(s[y_, 0]) * S * Z).astype(int) % YELLOW.shape[1]]; return c
POST = dict(jacket=chest)
