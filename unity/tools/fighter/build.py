"""New fighters from the detailed sheets: real clothing layers + sculpted head, painted by projecting the sheets.
   python build.py <sheets folder> <base npz> <out folder>      metres, Blender axes, fighter faces -Y"""
import sys, os, numpy as np, cv2, warnings; warnings.filterwarnings("ignore")
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
SH, BASE, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
d = np.load(BASE); names = [str(n) for n in d["names"]]; J = dict(zip(names, d["head"])); NB = len(names)
S, EZ = 730., 1.6846; CX, CB, CS, EROW = 522., 2197., 1420., 204.          # body sheet: px per metre, centres, eye row
HS, HX, HB_X, HY, HROW = 2600., 452., 2266., 1155., 590.                    # head sheet
zr = lambda r: EZ - (np.asarray(r, float) - EROW) / S
tab = lambda pts: PchipInterpolator(*np.array(sorted(pts), float).T, extrapolate=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# ---------------------------------------------------------------- pictures
def figure(n):
    im = cv2.imread(f"{SH}/bolt_{n}.png"); s = im.astype(np.float32); sm = cv2.resize(s, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1); A = np.stack([xx**i * yy**j for i in range(5) for j in range(5 - i)], -1).reshape(h * w, -1); m = ((sm.min(2) > 195) & (np.ptp(sm, 2) < 14)).ravel()
    for _ in range(6): c = np.linalg.lstsq(A[m], sm.reshape(-1, 3)[m], rcond=None)[0]; bg = (A @ c).reshape(h, w, 3); m = (np.abs(sm - bg).max(2) < 9).ravel()
    dd = np.abs(s - cv2.resize(bg.astype(np.float32), (im.shape[1], im.shape[0]))).max(2); a = cv2.morphologyEx((dd > 26).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))); a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((3, 3)))
    o = np.zeros_like(a)
    for q in cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if cv2.contourArea(q) > 20000: cv2.drawContours(o, [q], -1, 1, -1)
    if n == "body": o = cv2.bitwise_and(o, a); o[1368:][(np.ptp(s, 2) < 16)[1368:] & (s.min(2) > 150)[1368:]] = 0
    return im, o
def spread(im, m, e):
    """background replaced by the nearest pixel of the figure, so nothing grey ever lands on the model"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)); _, l = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(k); idx = np.zeros(l.max() + 1, int); idx[l[y, x]] = np.arange(len(y)); g = idx[l]; return im[y[g], x[g]]
body, mb = figure("body"); head, mh = figure("head"); hand, mg = figure("hand")
def runs(m, r):
    v = np.flatnonzero(np.diff(np.concatenate([[0], m[int(r)], [0]]))); return [(a, b) for a, b in v.reshape(-1, 2) if b - a > 6]
SB = spread(body, mb, 5); SHD = spread(head, mh, 5); SHN = spread(hand, mg, 5)
Z = 3; big = cv2.resize(SB, None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC)
def paste(cx, hx, row1, x0, x1, side=False):
    """the sharper head picture replaces the chest and collar of the body picture"""
    k = 2475 / S; H, W = int(row1 * Z), int((x1 - x0) * Z); yy, xx = np.mgrid[0:H, 0:W].astype(np.float32); mx = (xx / Z + x0 - cx) * k + hx; my = (yy / Z - EROW) * k + HROW
    a = cv2.remap(SHD, mx, my, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); b = big[:H, int(x0 * Z):int(x0 * Z) + W]
    ga, gb = (cv2.cvtColor(cv2.GaussianBlur(q, (0, 0), 3), cv2.COLOR_BGR2GRAY)[int(320 * Z):int(460 * Z)] for q in (a, b)); M = np.eye(2, 3, dtype=np.float32); ok = 0
    try: ok, M = cv2.findTransformECC(gb, ga, M, cv2.MOTION_AFFINE, (3, 60, 1e-5))
    except cv2.error as e: print("align failed", cx)
    M = M.astype(np.float32); M[:, 2] += np.array([0, 320 * Z]) - M[:, :2] @ np.array([0, 320 * Z]); a = cv2.warpAffine(a, M, (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    w = np.clip((row1 * Z - 40 - yy) / 60, 0, 1) * np.clip(np.minimum(mx - 8, (1300 if not side else 760 + 1030) - mx) / 40, 0, 1) * np.clip((yy - 255 * Z) / 20, 0, 1); print("paste", cx, "match %.3f" % ok); b[:] = (b * (1 - w[..., None]) + a * w[..., None]).astype(np.uint8)
big = np.clip(big.astype(np.float32) * 1.7 - cv2.GaussianBlur(big, (0, 0), 3.2).astype(np.float32) * .7, 0, 255).astype(np.uint8)       # the two pictures show the jacket open by a different amount, so the chest stays with the body picture
VIEWS = dict(BF=big, BS=big, BB=big, HF=SHD, HS=SHD, HB=SHD, G=SHN)

# ---------------------------------------------------------------- atlas and parts
AW, AH = 3072, 2048
BOX = dict(head=(0, 0, 1536, 920), torso=(1536, 0, 3072, 760), hair=(0, 920, 1024, 1480), palm=(0, 1480, 470, 2048), back=(470, 1480, 940, 2048), col=(1536, 760, 2560, 960), lin=(1536, 960, 2560, 1160), leg=(1024, 1160, 1664, 2048), arm=(1664, 1160, 2184, 2048), shirt=(2184, 1160, 2640, 1800), shoe=(2560, 760, 3072, 1160), shoet=(2640, 1160, 3072, 1560), lock=(1024, 920, 1536, 1160))
P = []
def part(n, V, F, U, box, W, view, SP=None, two=False, **k):
    F = np.asarray(F); x0, y0, x1, y1 = np.array(BOX[box]) + [5, 5, -5, -5]; U = np.clip(U, 0, 1) * [x1 - x0, y1 - y0] + [x0, y0]; W = np.asarray(W); W = W / W.sum(1, keepdims=True); P.append(dict(n=n, V=np.asarray(V, float), F=F, U=U, W=W, view=view, S=np.asarray(V if SP is None else SP, float), **k))
def quads(n, m, wrap=False):
    i, j = np.mgrid[0:n - 1, 0:m if wrap else m - 1]; j2 = (j + 1) % m; a, b, c, e = i * m + j, (i + 1) * m + j, (i + 1) * m + j2, i * m + j2; return np.stack([np.stack([a, b, c], -1), np.stack([a, c, e], -1)], 2).reshape(-1, 3)
def bone(**k): w = np.zeros(NB); [w.__setitem__(names.index(b), v) for b, v in k.items()]; return w
suit = cKDTree(d["suit_X"]); 
def near(V, k=10):
    D, i = suit.query(V, k=k); w = 1 / (D + .01) ** 2; return np.einsum("ij,ijk->ik", w / w.sum(1, keepdims=True), d["suit_W"][i])
def sup(t, p): c, s = np.cos(t), np.sin(t); return np.sign(c) * np.abs(c) ** (2 / p), np.sign(s) * np.abs(s) ** (2 / p)
smooth = lambda v, s: cv2.GaussianBlur(np.asarray(v, np.float32).reshape(-1, 1), (1, 0), sigmaX=.01, sigmaY=s, borderType=cv2.BORDER_REPLICATE).ravel().astype(float)

# ---------------------------------------------------------------- jacket, shirt
rows = np.arange(560, 803); hw = []
for r in rows:
    q = [a for a in runs(mb, r) if a[0] < CX < a[1]] if r < 790 else []; hw.append((q[0][1] - q[0][0]) / 2 if q and q[0][1] - q[0][0] < 420 else np.nan)
hw = np.array(hw); g = ~np.isnan(hw); hw = smooth(np.interp(rows, rows[g], hw[g]), 6)
HW = tab([(300, 90), (315, 104), (328, 122), (342, 143), (360, 158), (385, 164), (420, 164), (460, 162), (510, 157)] + [(r, hw[r - 560]) for r in range(565, 800, 26)])
def side(r): q = [a for a in runs(mb, r) if 1240 < a[0] < 1520]; return (min(a for a, _ in q), max(b for _, b in q))
sr = np.arange(330, 800); se = np.array([side(r) for r in sr], float); yf, yb = smooth(se[:, 0], 5), smooth(se[:, 1], 5)
YF = tab([(300, 1352), (325, 1335), (350, 1318), (380, 1306)] + [(r, yf[r - 330]) for r in range(410, 798, 24)]); YB = tab([(300, 1448), (315, 1457)] + [(r, yb[r - 330]) for r in range(335, 798, 24)])
print("chest", HW(450) / S, (YF(450) - CS) / S, (YB(450) - CS) / S, "hem", HW(790) / S, (YF(790) - CS) / S, (YB(790) - CS) / S)
def ringxy(r, grow=0., n=721):
    """closed outline of the torso at a sheet row, starting in the middle of the front, going to the fighter's left (+x)"""
    a, b = (YF(r) - CS) / S, (YB(r) - CS) / S; p = np.interp(r, [320, 420, 800], [2.05, 2.5, 2.7]); t = np.linspace(0, 2 * np.pi, n); s, c = sup(np.pi / 2 - t, p)[::-1][0], sup(np.pi / 2 - t, p)[::-1][1]
    x, y = sup(t - np.pi / 2, p); h = HW(r) / S + grow; dd = (b - a) / 2 + grow; return np.stack([x * h, (a + b) / 2 + y * dd], 1)
Lx = tab([(318, -88), (335, -80), (350, -70), (365, -60), (385, -46), (410, -34), (440, -28), (805, -28)]); Rx = tab([(318, 88), (335, 80), (350, 73), (365, 66), (385, 50), (410, 35), (440, 28), (805, 26)])
def arc(P2, x0, x1, m):
    """part of the ring from the left edge of the opening, round the back, to the right edge"""
    n = len(P2); h = n // 2; i1 = next(i for i in range(h) if P2[i, 0] >= x1); i0 = next(i for i in range(n - 1, h, -1) if P2[i, 0] <= x0); q = P2[i1:i0 + 1].copy(); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); t = np.linspace(0, s[-1], m); return np.stack([np.interp(t, s, q[:, k]) for k in (0, 1)], 1)
jr = np.concatenate([[318, 326, 334, 343, 354, 368], np.linspace(385, 796, 24), [801]]); M = 61; V = []; 
for r in jr: q = arc(ringxy(r, -.004 if r > 800 else 0), Lx(r) / S, Rx(r) / S, M); V.append(np.c_[q, np.full(M, zr(r))])
V = np.array(V); n = len(jr); V0 = V.copy()
# hem band pulled in a little, puffy panels above it
for i, r in enumerate(jr): V[i, :, :2] *= 1 - .022 * np.exp(-((r - 776) / 7) ** 2)
u = np.linspace(0, 1, M); UU = np.stack(np.broadcast_arrays(u[None], ((jr - 318) / (801 - 318))[:, None]), -1)
def jw(X): w = near(X.reshape(-1, 3)); k = np.clip((zr(480) - X.reshape(-1, 3)[:, 2]) / .30, 0, 1)[:, None]; sd = np.clip(X.reshape(-1, 3)[:, 0] / .12, -1, 1)[:, None]; pel = bone(pelvis=.26, spine_01=.42, spine_02=.32) + np.maximum(sd, 0) * bone(thigh_l=.10) + np.maximum(-sd, 0) * bone(thigh_r=.10); return w * (1 - k) + pel * k
part("jacket", V.reshape(-1, 3), quads(n, M), UU.reshape(-1, 2), "torso", jw(V), "body", side=0)
# folded-in edges: opening and hem get a visible thickness
def lip(E, inn, U1, name, view="body", box="torso", w=None, flip=False):
    X = np.concatenate([E, E + inn * .55 + 0, E + inn]); m = len(E); F = quads(3, m); part(name, X, F[:, ::-1] if flip else F, np.concatenate([U1] * 3), box, w if w is not None else jw(X), view, SP=np.concatenate([E] * 3), side=0)
cen = np.array([0, -.05, 0]); 
for j, fl in ((0, True), (M - 1, False)):
    E = V[:, j]; into = np.stack([np.sign(E[:, 0]) * .004, np.full(n, .020), np.zeros(n)], 1); lip(E, into, UU[:, j], "edge%d" % j, flip=fl)
E = V[-1]; inn = np.c_[-unit(E[:, :2] - [0, -.05]) * .022, np.full(M, .012)]; lip(E, inn, UU[-1], "hem", flip=False)
# shirt under it: closed, a little smaller
tr = np.concatenate([[331, 336, 343, 352, 364, 380], np.linspace(400, 800, 10)]); m2 = 33; V = []
neck = lambda t: np.stack([.071 * np.sin(t), -.044 - .073 * np.cos(t)], 1)
for r in tr:
    q = ringxy(r, -.016, m2)[:, :]; tt = np.linspace(0, 2 * np.pi, m2); k = np.clip((r - 331) / 62, 0, 1) ** .75; a = neck(tt); q = a * (1 - k) + q * k; dip = np.maximum(np.cos(tt), 0) ** 2 * 17 * (1 - np.clip((r - 331) / 60, 0, 1)) - np.maximum(-np.cos(tt), 0) * 10 * (1 - np.clip((r - 331) / 60, 0, 1)); V.append(np.c_[q, zr(r + dip)])
V = np.array(V); X = V.reshape(-1, 3); part("shirt", X, quads(len(tr), m2), np.stack([np.clip((X[:, 0] + .1) / .2, 0, 1), (zr(331) + .01 - X[:, 2]) / (zr(331) + .01 - zr(800))], 1), "shirt", (lambda w_, k_: w_ * (1 - k_) + bone(spine_03=.72, neck_01=.28) * k_)(jw(X) * .85 + bone(spine_03=.15) * np.clip((X[:, 2:] - 1.2) / .2, 0, 1), np.clip((X[:, 2:] - 1.42) / .05, 0, 1)), "body", side=0)
# collar: stands at the back, falls open in front
def curve(pts, m):
    p = np.array(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); return PchipInterpolator(s / s[-1], p)(np.linspace(0, 1, m))
px = lambda x, y, r: (x / S, y, float(zr(r)))
bs = curve([px(0, .044, 334), px(54, .026, 334), px(92, -.025, 338), px(86, -.090, 350), px(66, -.135, 368), px(36, -.170, 408)], 19); rm = curve([px(0, .062, 258), px(50, .046, 260), px(86, -.004, 274), px(114, -.070, 300), px(124, -.135, 333), px(44, -.181, 405)], 19)
rm[15:] = curve([rm[14], px(119, -.142, 338), px(80, -.158, 352), px(44, -.181, 405)], 5)[1:]
for sg in (1, -1):
    B, R = bs * [sg, 1, 1], rm * [sg, 1, 1]; G = []; nv = 7
    for v in np.linspace(0, 1, nv): q = B * (1 - v) + R * v; o = unit(np.c_[q[:, :2] - [0, -.055], np.zeros(19)]); G.append(q + o * (.014 * np.sin(np.pi * v) * np.linspace(1, .4, 19))[:, None])
    G = np.array(G); nn = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); ce = np.array([0, -.055, 0]); fl = np.sign(np.einsum("ijk,ijk->", nn, (G - ce) * [1, 1, 0])); nn = nn * fl
    uu = np.stack(np.meshgrid(.5 + sg * .5 * np.linspace(0, 1, 19), np.linspace(1, 0, nv)), -1).reshape(-1, 2); w = np.tile(bone(spine_03=.72, neck_01=.28), (nv * 19, 1)); F = quads(nv, 19); th = .0045 * np.concatenate([[1], np.ones(nv - 2), [.35]])[:, None, None]
    out, inn = G + nn * th, G - nn * th; fo = F if fl * 1 > 0 else F[:, ::-1]
    part("collar", out.reshape(-1, 3), fo, uu, "col", w, "body", side=0, face=1); part("lining", inn.reshape(-1, 3), fo[:, ::-1], uu, "lin", w, "body", side=0, face=-1)
    rim = np.concatenate([np.stack([out[-1], inn[-1]]), ]); fr = quads(2, 19); part("rim", rim.reshape(-1, 3), fr if fl > 0 else fr[:, ::-1], np.concatenate([uu[-19:]] * 2), "col", w[:38], "body", SP=np.concatenate([out[-1]] * 2), side=0)

# ---------------------------------------------------------------- sleeves
ax = tab([(340, 122), (370, 140), (400, 154), (450, 172), (500, 191), (550, 213), (600, 239), (650, 260), (700, 280), (745, 296), (790, 312)])            # centre of the sleeve in the front picture
wd = tab([(340, 50), (380, 57), (430, 58), (490, 54), (550, 46), (600, 40), (650, 38.5), (700, 35.5), (738, 35), (748, 38), (766, 37), (790, 34)]); sc = tab([(340, 1432), (400, 1430), (500, 1427), (600, 1417), (700, 1383), (770, 1350), (800, 1335)]); sw = tab([(340, 55), (400, 62), (500, 59), (600, 53), (700, 47), (738, 40), (748, 42), (770, 37), (800, 34)])
r0 = 392.; ar = np.concatenate([[352, 364, 378, 394, 412], np.linspace(432, 730, 17), [739, 743, 749, 758, 767, 771]]); axis = np.stack([ax(ar) / S, (sc(ar) - CS) / S, zr(ar)], 1)
f = np.linspace(330, 800, 471); ln = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ax(f)), np.diff(f)))]) / S; L = np.interp(ar, f, ln) - np.interp(r0, f, ln); full = np.interp(768, f, ln) - np.interp(r0, f, ln)
m = 23
for sg, sfx in ((1, "_l"), (-1, "_r")):
    a, b, c = (J[k + sfx] * [sg, 1, 1] for k in ("upperarm", "lowerarm", "hand")); a = a + [0, .0, -.004]; l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); s = L / full * (l1 + l2); ts = np.linspace(-.15, .75, 901); raw = np.where(ts[:, None] < l1, a + (b - a) / l1 * ts[:, None], b + (c - b) / l2 * (ts[:, None] - l1)); 
    raw = np.stack([smooth(raw[:, k], 28) for k in range(3)], 1); C = np.stack([np.interp(s, ts, raw[:, k]) for k in range(3)], 1); T = unit(np.stack([np.interp(s, ts, np.gradient(raw[:, k])) for k in range(3)], 1)); o = np.array([.75, 0, .66]); O = unit(o - (T @ o)[:, None] * T); Q = np.cross(O, T); Q *= np.sign(Q[2] @ np.array([0, -1, 0]))
    Ts = unit(np.gradient(axis, axis=0) * [1, 0, 1]); Os = np.stack([-Ts[:, 2], 0 * s, Ts[:, 0]], 1); Qs = np.array([0, -1., 0]); t = np.linspace(0, 2 * np.pi, m); cc, ss = sup(t, 2.1); cu = np.where(ar > 742, 1., 1.); tp_ = np.interp(ar, [352, 364, 378, 394, 412], [.50, .70, .86, .96, 1]); w1 = wd(ar) / S * np.where(ar > 769, .93, 1) * tp_; w2 = sw(ar) / S * np.where(ar > 769, .93, 1) * tp_; C = C - O * (np.interp(ar, [352, 378, 412], [.034, .014, 0]))[:, None]
    # soft folds: the sleeve gathers above the cuff and at the elbow
    fo = 1 + .035 * np.sin(np.linspace(0, 1, len(ar))[:, None] * 46 + 1.3 * np.sin(t)[None] * 2) * np.interp(ar, [420, 560, 600, 680, 730, 745], [0, .6, 1, .5, 1, 0])[:, None]
    V = C[:, None] + fo[..., None] * (O[:, None] * (w1[:, None] * cc)[..., None] + Q[:, None] * (w2[:, None] * ss)[..., None]); SP = axis[:, None] + Os[:, None] * (w1[:, None] * cc)[..., None] + Qs * (w2[:, None] * ss)[..., None]
    h = lambda lo, hi: np.clip((s - lo) / (hi - lo), 0, 1)[:, None] ** 1; sm = lambda x: x * x * (3 - 2 * x); kc = 1 - sm(h(-.07, .05)); kl = sm(h(l1 - .055, l1 + .055)); kh = .25 * sm(h(l1 + l2 - .03, l1 + l2 + .03)); W = kc * bone(**{"clavicle" + sfx: .7, "spine_03": .3}) + (1 - kc) * ((1 - kl) * bone(**{"upperarm" + sfx: 1}) + kl * ((1 - kh) * bone(**{"lowerarm" + sfx: 1}) + kh * bone(**{"hand" + sfx: 1})))
    # open end: turned in
    e, eS = V[-1], SP[-1]; V = np.concatenate([V, [C[-1] + (e - C[-1]) * .86, C[-3] + (e - C[-1]) * .8]]); SP = np.concatenate([SP, [eS, SP[-3]]]); W = np.concatenate([W, W[-1:], W[-1:]]); nr = len(V); vv = np.concatenate([(ar - 352) / (771 - 352), [.965, .955]])
    F = quads(nr, m); V = V * [sg, 1, 1]; W = np.repeat(W, m, 0); U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], vv[:, None]), -1).reshape(-1, 2); part("sleeve", V.reshape(-1, 3), F if sg < 0 else F[:, ::-1], U, "arm", W, "body", SP=SP.reshape(-1, 3), side=1, skip=sg < 0, sflip=sg)

# ---------------------------------------------------------------- trousers
lr = np.arange(884, 1368); e = np.array([[(CX - q[0][0], CX - q[0][1], q[-1][1] - CX, q[-1][0] - CX) for q in [runs(mb, r)] if 1][0] for r in lr], float) if all(len(runs(mb, r)) >= 2 for r in (890, 1000, 1300)) else None
legr = []
for r in lr:
    q = [a for a in runs(mb, r) if 330 < a[0] and a[1] < 720 and a[1] - a[0] > 50]; l = [a for a in q if a[1] < CX + 3]; g = [a for a in q if a[0] > CX - 3]; legr.append(((CX - l[0][0] + g[-1][1] - CX) / 2, (CX - l[0][1] + g[-1][0] - CX) / 2) if l and g else (np.nan,) * 2)
legr = np.array(legr); ok = ~np.isnan(legr[:, 0]); oo, ii = (smooth(np.interp(lr, lr[ok], legr[ok, k]), 5) for k in (0, 1)); ds = np.array([side(r) for r in range(810, 1368)], float); f0, b0 = smooth(ds[:, 0], 6), smooth(ds[:, 1], 6)
LO = tab([(770, 150), (800, 152), (840, 154), (870, 155)] + [(r, oo[r - 884]) for r in range(888, 1366, 22)]); LI = tab([(770, 0), (868, 0), (878, 1)] + [(r, max(ii[r - 884], 1.5)) for r in range(888, 1366, 22)])
FR = lambda r: 1  # hands hide the front edge near the hip in the side picture
YF2 = tab([(770, 1300), (820, 1301), (870, 1303), (920, 1306), (960, 1310)] + [(r, f0[r - 810]) for r in range(1000, 1240, 24)] + [(1270, 1362), (1310, 1362), (1366, 1366)]); YB2 = tab([(770, 1478)] + [(r, b0[r - 810]) for r in range(815, 1366, 24)])
gr = np.concatenate([[772, 800, 830, 852, 868, 880, 892], np.linspace(912, 1350, 24), [1362, 1372]]); m = 25
for sg, sfx in ((1, "_l"), (-1, "_r")):
    V = []; W = []
    for r in gr:
        rr = min(r, 1366); o, i = LO(rr) / S, LI(rr) / S; a, b = (YF2(rr) - CS) / S, (YB2(rr) - CS) / S; t = np.linspace(0, 2 * np.pi, m); k = np.clip((r - 868) / 60, 0, 1); hx, hy = (o - i) / 2, (b - a) / 2; 
        x, y = sup(t, 2.35); X = (o + i) / 2 + x * hx; Y = (a + b) / 2 + y * hy; full_x, full_y = sup(t / 2 - np.pi / 2 + 0 * t, 2.5)                     # above the crotch: half of one closed pelvis
        X2 = full_x * o; Y2 = (a + b) / 2 + full_y * hy; tt = np.interp(t, [0, np.pi * .62, np.pi, np.pi * 1.38, 2 * np.pi], [0, 0, 0, 0, 0]); q1 = np.stack([X, Y], 1); q1 = np.roll(q1[:-1], (m - 1) // 2 - 0, 0); q1 = np.concatenate([q1, q1[:1]]); q2 = np.stack([X2, Y2], 1)
        # both start at the inner side; the pelvis ring runs front -> outside -> back
        ang = np.linspace(-np.pi, np.pi, m); q1 = np.stack([(o + i) / 2 + sup(ang, 2.35)[0] * hx, (a + b) / 2 + sup(ang, 2.35)[1] * hy], 1); q = q2 * (1 - k) + q1 * k; tk = np.interp(r, [772, 800, 825, 852], [.68, .78, .93, 1]); q = (q - [0, (a + b) / 2]) * tk + [0, (a + b) / 2]; V.append(np.c_[q, np.full(m, zr(r))])
    V = np.array(V); zz = V[..., 2]; X = V.reshape(-1, 3); sm = lambda lo, hi, z: (lambda x: x * x * (3 - 2 * x))(np.clip((z - lo) / (hi - lo), 0, 1)); z = X[:, 2][:, None]; kp = sm(.80, .98, z); kk = 1 - sm(.44, .60, z); kf = .35 * (1 - sm(.07, .14, z)); inner = np.clip(1 - X[:, 0:1] / .05, 0, 1) * .5 * sm(.70, .82, z); mine, other = "thigh" + sfx, "thigh" + ("_r" if sfx == "_l" else "_l")
    W = kp * bone(pelvis=1) + (1 - kp) * ((1 - inner) * bone(**{mine: 1}) + inner * bone(**{other: .5, "pelvis": .5})); W = W * (1 - kk) + kk * ((1 - kf) * bone(**{"calf" + sfx: 1}) + kf * bone(**{"foot" + sfx: 1}))
    e = V[-1]; c0 = e.mean(0); V = np.concatenate([V, [c0 + (e - c0) * [.82, .82, 1] + [0, 0, .012]]]); W = np.concatenate([W, W[-m:]]); SP = np.concatenate([V[:-1], V[-2:-1]]); U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], np.concatenate([(gr - 772) / 600, [1]])[:, None]), -1).reshape(-1, 2); F = quads(len(V), m); V = V * [sg, 1, 1]
    part("leg", V.reshape(-1, 3), F if sg > 0 else F[:, ::-1], U, "leg", W, "body", SP=SP.reshape(-1, 3), side=1, skip=sg < 0, sflip=sg)

# ---------------------------------------------------------------- shoes
X, F, W = d["shoes_X"].copy(), d["shoes_F"], d["shoes_W"]
q = [f for f in F if (X[f[f >= 0], 2] < .125).all()]; tri = np.array([[f[0], f[k], f[k + 1]] for f in q for k in range(1, (f >= 0).sum() - 1)]); us = np.unique(tri); mp = -np.ones(len(X), int); mp[us] = np.arange(len(us)); X, W, tri = X[us], W[us], mp[tri]
y0, y1 = X[:, 1].min(), X[:, 1].max(); X[:, 1] = -.230 + (X[:, 1] - y0) / (y1 - y0) * .316; z0 = X[:, 2].min(); X[:, 2] = -.017 + (X[:, 2] - z0) * 1.06; axm = np.abs(X[:, 0]); X[:, 0] = np.sign(X[:, 0]) * (.202 + (axm - .205) * 1.04); nr = unit(np.stack([np.bincount(tri.ravel(), np.repeat(np.cross(X[tri[:, 1]] - X[tri[:, 0]], X[tri[:, 2]] - X[tri[:, 0]])[:, k], 3), len(X)) for k in range(3)], 1))
for sg in (1, -1):
    fs = tri[(X[tri, 0] * sg > 0).all(1)]; fn = nr[fs].mean(1); 
    for kind in ("side", "top"):
        sd_ = (np.abs(fn[:, 0]) > .5) | (fn[:, 1] > .3) & (fn[:, 2] < .75); sel = sd_ if kind == "side" else ~sd_; f = fs[sel]; us, inv = np.unique(f, return_inverse=True); v = X[us]; U = np.stack([(v[:, 1] + .235) / .325, (.14 - v[:, 2]) / .165], 1) if kind == "side" else np.stack([(np.abs(v[:, 0]) - .13) / .15, (v[:, 1] + .235) / .325], 1); part("shoe", v, inv.reshape(-1, 3), U, "shoe" if kind == "side" else "shoet", W[us], kind + "shoe", SP=v * [sg, 1, 1], side=1, skip=sg < 0, nfix=nr[us], sflip=sg)

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "head.py"), encoding="utf-8").read())
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bake.py"), encoding="utf-8").read())
