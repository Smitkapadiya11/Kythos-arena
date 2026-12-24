"""Pike, built from her sheets: cropped leather jacket with fleece collar, shorts with pouches, bare legs, boots.
   python build.py <sheets folder> <base npz> <out folder>      metres, Blender axes, fighter faces -Y"""
import sys, os, numpy as np, cv2, warnings; warnings.filterwarnings("ignore")
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
SH, BASE, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True)
d = np.load(BASE); names = [str(n) for n in d["names"]]; J = dict(zip(names, d["head"])); NB = len(names)
S, EZ = 766., 1.5545; CX, CB, CS, CS4, EROW = 364.5, 1701., 1069., 2464., 245.          # body sheet: px per metre, centres, eye row
HS, HX, HB_X, HY, HROW = 2368., 450., 2266., 1120., 654.                    # head sheet
zr = lambda r: EZ - (np.asarray(r, float) - EROW) / S
tab = lambda pts: PchipInterpolator(*np.array(sorted(pts), float).T, extrapolate=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)

# ---------------------------------------------------------------- pictures
def figure(n):
    im = cv2.imread(f"{SH}/pike_{n}.png"); s = im.astype(np.float32); sm = cv2.resize(s, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1); A = np.stack([xx**i * yy**j for i in range(5) for j in range(5 - i)], -1).reshape(h * w, -1); m = ((sm.min(2) > 195) & (np.ptp(sm, 2) < 14)).ravel()
    for _ in range(6): c = np.linalg.lstsq(A[m], sm.reshape(-1, 3)[m], rcond=None)[0]; bg = (A @ c).reshape(h, w, 3); m = (np.abs(sm - bg).max(2) < 9).ravel()
    dd = np.abs(s - cv2.resize(bg.astype(np.float32), (im.shape[1], im.shape[0]))).max(2); a = cv2.morphologyEx((dd > 26).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))); a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((3, 3)))
    o = np.zeros_like(a)
    for q in cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if cv2.contourArea(q) > 20000: cv2.drawContours(o, [q], -1, 1, -1)
    if n == "body": o = cv2.bitwise_and(o, a); o[1370:][(np.ptp(s, 2) < 16)[1370:] & (s.min(2) > 120)[1370:]] = 0
    return im, o
def spread(im, m, e):
    """background replaced by the nearest pixel of the figure, so nothing grey ever lands on the model"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)); _, l = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(k); idx = np.zeros(l.max() + 1, int); idx[l[y, x]] = np.arange(len(y)); g = idx[l]; return im[y[g], x[g]]
def spread(im, m, e):
    """background replaced by the nearest pixel of the figure, so nothing grey ever lands on the model"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)); _, l = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(k); idx = np.zeros(l.max() + 1, int); idx[l[y, x]] = np.arange(len(y)); g = idx[l]; return im[y[g], x[g]]
body, mb = figure("body"); head, mh = figure("head"); hand, mg = figure("hand")
def runs(m, r):
    v = np.flatnonzero(np.diff(np.concatenate([[0], m[int(r)], [0]]))); return [(a, b) for a, b in v.reshape(-1, 2) if b - a > 6]
SB = spread(body, mb, 7); SHN = spread(hand, mg, 5); Z = 3
def enlarge(im): b = cv2.resize(im, None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC); return np.clip(b.astype(np.float32) * 1.7 - cv2.GaussianBlur(b, (0, 0), 3.2).astype(np.float32) * .7, 0, 255).astype(np.uint8)
big = enlarge(SB); f32 = body.astype(np.float32); B0, G0, R0 = f32[..., 0], f32[..., 1], f32[..., 2]; opened = lambda m, k: cv2.morphologyEx((m & (mb > 0)).astype(np.uint8), cv2.MORPH_OPEN, np.ones((k, k)))
rr0 = np.arange(1530)[:, None]
skinb = opened((G0 > .475 * R0) & (G0 < .80 * R0) & (R0 - B0 > 28) & (R0 > 62) & (rr0 > 338) & ((rr0 < 712) | (rr0 > 886)) & (rr0 < 1285), 5); bigskin = enlarge(spread(body, skinb, 5))
fleece = opened((G0 > .76 * R0) & (R0 - B0 > 12) & (R0 > 105) & (rr0 > 318) & (rr0 < 412), 9); _n, _lab, _st, _ = cv2.connectedComponentsWithStats(fleece); fleece = np.isin(_lab, [i for i in range(1, _n) if _st[i, 4] > 700]).astype(np.uint8); bigfl = enlarge(spread(body, fleece, 5))
hairb = (rr0 < 400) & (R0 - B0 < 26) & (R0 < 75) & (rr0 < 352); neckb = np.zeros_like(mb); cv2.fillPoly(neckb, [np.array([(300, 335), (430, 335), (412, 380), (396, 402), (374, 440), (370, 456), (358, 456), (354, 440), (334, 402), (318, 380)])], 1); neckb[:345] = 1
bigboot = enlarge(spread(body, ((mb > 0) & ~((cv2.dilate(((G0 > .475 * R0) & (G0 < .72 * R0) & (R0 - B0 > 40) & (R0 > 85)).astype(np.uint8), np.ones((5, 5))) > 0) & (rr0 < 1298)) & (rr0 > 1255)).astype(np.uint8), 3))
nofl = (mb > 0) & ~(cv2.dilate(fleece, np.ones((9, 9))) > 0) & ~hairb & ~(neckb > 0) & ~((rr0 > 728) & (G0 > .52 * R0)); bigred = enlarge(spread(body, nofl.astype(np.uint8), 5))

# ---------------------------------------------------------------- atlas and parts
AW, AH = 3072, 2048
BOX = dict(head=(0, 0, 1536, 920), torso=(1536, 0, 3072, 760), hair=(0, 920, 1024, 1480), palm=(0, 1480, 470, 2048), back=(470, 1480, 940, 2048), col=(1536, 760, 2560, 960), lin=(1536, 960, 2048, 1160), mid=(2048, 960, 2560, 1160), leg=(1024, 1160, 1664, 2048), arm=(1664, 1160, 2184, 2048), shorts=(2184, 1160, 2700, 1640), chest=(2184, 1640, 2700, 2048), boot=(2700, 1160, 3072, 2048), pouch=(2560, 760, 3072, 1160), lock=(1024, 920, 1536, 1160))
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

sm = lambda lo, hi, z: (lambda x: x * x * (3 - 2 * x))(np.clip((np.asarray(z, float) - lo) / (hi - lo), 0, 1))
# ---------------------------------------------------------------- jacket
HW = tab([(340, 84), (346, 86), (356, 94), (368, 106), (380, 122), (392, 132), (408, 137), (430, 137), (460, 130), (500, 120), (540, 113), (580, 111), (612, 113), (628, 111), (640, 104), (655, 109), (668, 111), (676, 109)])
YF = tab([(340, 1035), (346, 1026), (360, 1008), (380, 990), (400, 976), (420, 967), (440, 959), (460, 949), (480, 940), (500, 934), (520, 932), (540, 934), (565, 936), (600, 938), (625, 938), (640, 942), (660, 942), (676, 944)])
YB = tab([(340, 1100), (346, 1108), (360, 1118), (380, 1129), (400, 1137), (420, 1141), (450, 1142), (480, 1140), (500, 1137), (520, 1133), (540, 1126), (560, 1120), (580, 1116), (605, 1118), (622, 1112), (638, 1100), (655, 1102), (676, 1099)])
def ringxy(r, grow=0., n=721):
    a, b = (YF(r) - CS) / S, (YB(r) - CS) / S; p = np.interp(r, [345, 430, 660], [2.05, 2.35, 2.5]); t = np.linspace(0, 2 * np.pi, n); x, y = sup(t - np.pi / 2, p); h = HW(r) / S + grow; return np.stack([x * h, (a + b) / 2 + y * ((b - a) / 2 + grow)], 1)
Lx = tab([(340, -80), (360, -72), (380, -58), (400, -36), (420, -18), (440, -10), (455, -5), (464, 0), (690, 0)]); Rx = tab([(340, 80), (360, 72), (380, 58), (400, 34), (420, 16), (440, 8), (455, 4), (464, 0), (690, 0)])
def arc(P2, x0, x1, m):
    """part of the ring from the left edge of the opening, round the back, to the right edge"""
    n = len(P2); h = n // 2; i1 = next(i for i in range(h) if P2[i, 0] >= x1); i0 = next(i for i in range(n - 1, h, -1) if P2[i, 0] <= x0); q = P2[i1:i0 + 1].copy(); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); t = np.linspace(0, s[-1], m); return np.stack([np.interp(t, s, q[:, k]) for k in (0, 1)], 1)
jr = np.concatenate([[345, 352, 360, 370, 382, 395, 410, 425, 440, 452, 464], np.linspace(476, 546, 6), [553, 556, 568, 580, 583], np.linspace(594, 628, 4), [634, 641, 652, 664, 671]]); M = 51; V = []; nj = len(jr)
for r in jr: q = arc(ringxy(r, .0055 if 554 < r < 582 else 0), min(Lx(r), 0) / S, max(Rx(r), 0) / S, M); fr = np.maximum(-unit(q - [0, -.05])[:, 1], 0); V.append(np.c_[q, zr(r + (fr ** 2 * 8 if r > 660 else 0 * fr))])
V = np.array(V); u = np.linspace(0, 1, M); UU = np.stack(np.broadcast_arrays(u[None], ((jr - 345) / (671 - 345))[:, None]), -1)
def jw(X): return near(X.reshape(-1, 3))
part("jacket", V.reshape(-1, 3), quads(nj, M), UU.reshape(-1, 2), "torso", jw(V), "jacket", side=0)
def lip(E, inn, U1, name, view="jacket", box="torso", w=None, flip=False):
    X = np.concatenate([E, E + inn * .55 + 0, E + inn]); m = len(E); F = quads(3, m); part(name, X, F[:, ::-1] if flip else F, np.concatenate([U1] * 3), box, w if w is not None else jw(X), view, SP=np.concatenate([E] * 3), side=0)
kj = 12
for j, fl in ((0, True), (M - 1, False)):
    E = V[:kj, j]; into = np.stack([np.sign(E[:, 0]) * .003, np.full(kj, .012), np.zeros(kj)], 1); lip(E, into, UU[:kj, j], "edge%d" % j, flip=fl)
E = V[-1]; inn = np.c_[-unit(E[:, :2] - [0, -.03]) * .014, np.full(M, .012)]; lip(E, inn, UU[-1], "hem", flip=False)
def closed(X, m): X = X.reshape(-1, m, 3); X[:, -1] = X[:, 0]; return X.reshape(-1, 3)
# skin in the open collar and at the waist
tr = np.array([350, 358, 366, 376, 388, 402, 418, 434, 452, 475, 500.]); m2 = 33; V = []; neck = lambda t: np.stack([.046 * np.sin(t), -.012 - .050 * np.cos(t)], 1)
for r in tr: tt = np.linspace(0, 2 * np.pi, m2); q = ringxy(r, -.013, m2); k = np.clip((r - 350) / 66, 0, 1) ** .8; q = neck(tt) * (1 - k) + q * k; V.append(np.c_[q, zr(r + (30 * np.maximum(np.cos(tt), 0) - 13 * np.sin(tt) ** 2 - 15 * np.maximum(-np.cos(tt), 0)) * (1 - np.clip((r - 350) / 80, 0, 1)))])
V = np.array(V); X = V.reshape(-1, 3); kk_ = sm(1.26, 1.34, X[:, 2:]); part("chest", X, quads(len(tr), m2), np.stack([np.clip((X[:, 0] + .1) / .2, 0, 1), (X[:, 2].max() - X[:, 2]) / np.ptp(X[:, 2])], 1), "chest", (jw(X) * .85 + bone(spine_03=.15)) * (1 - kk_) + bone(spine_03=.72, neck_01=.28) * kk_, "chest", side=0)
MW = tab([(630, 100), (660, 103), (690, 106), (712, 113), (735, 116)]); MF = tab([(630, 954), (690, 953), (735, 953)]); MB = tab([(630, 1090), (690, 1098), (712, 1106), (735, 1112)]); V = []; wr_ = np.array([640, 672, 690, 708, 738.])
for r in wr_: x, y = sup(np.linspace(0, 2 * np.pi, m2) - np.pi / 2, 2.3); a, b = (MF(r) - CS) / S, (MB(r) - CS) / S; V.append(np.c_[x * MW(r) / S, (a + b) / 2 + y * (b - a) / 2, np.full(m2, zr(r))])
V = np.array(V); X = V.reshape(-1, 3); part("waist", X, quads(len(wr_), m2), np.stack(np.broadcast_arrays(np.linspace(0, 1, m2)[None], np.linspace(0, 1, len(wr_))[:, None]), -1).reshape(-1, 2), "mid", (lambda k_: jw(X) * (1 - k_) + bone(pelvis=1) * k_)(1 - sm(.915, .985, X[:, 2:])), "waist", side=0)
# fleece collar: lies open over the shoulders
def curve(pts, m):
    p = np.array(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); return PchipInterpolator(s / s[-1], p)(np.linspace(0, 1, m))
px = lambda x, y, r: (x / S, y, float(zr(r)))
def jy(x, r): q = ringxy(r); q = q[q[:, 1] < -.04 if x < 100 else slice(None)]; return q[np.argmin(np.abs(q[:, 0] - x / S) + .001 * q[:, 1]), 1]
nc = 23; bs = curve([px(0, .046, 325), px(36, .034, 327), px(56, -.006, 337), px(54, -.050, 354), px(46, -.082, 376), px(33, -.110, 398), px(18, jy(18, 422) - .003, 422), px(8, jy(8, 448) - .004, 448)], nc)
rm = curve([px(0, .078, 356), px(46, .070, 356), px(84, .030, 361), px(104, -.020, 376), px(112, -.068, 394), px(108, jy(100, 405) - .016, 405), px(80, jy(80, 402) - .012, 402), px(50, jy(50, 402) - .008, 402), px(28, jy(28, 418) - .006, 418), px(11, jy(11, 448) - .005, 450)], nc)
for sg in (1, -1):
    B, R = bs * [sg, 1, 1], rm * [sg, 1, 1]; G = []; nv = 8
    for v in np.linspace(0, 1, nv): q = B * (1 - v) + R * v; o = unit(np.c_[q[:, :2] - [0, -.02], np.full(nc, .055)]); G.append(q + o * (.020 * np.sin(np.pi * v ** .8) * np.interp(np.linspace(0, 1, nc), [0, .6, .85, 1], [1, .9, .4, .1]))[:, None])
    G = np.array(G); nn = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); fl = np.sign((nn[..., 2]).sum()); nn = nn * fl
    uu = np.stack(np.meshgrid(.5 + sg * .5 * np.linspace(0, 1, nc), np.linspace(0, 1, nv)), -1).reshape(-1, 2); w = np.tile(bone(spine_03=.72, neck_01=.28), (nv * nc, 1)); kk_ = np.linspace(0, 1, nv)[:, None, None] * .75; w = (w.reshape(nv, nc, -1) * (1 - kk_) + jw(G).reshape(nv, nc, -1) * kk_).reshape(nv * nc, -1); F = quads(nv, nc); th = .004
    out, inn = G + nn * th, G - nn * th; inn[-1] = G[-1] - nn[-1] * th * .5; fo = F if fl > 0 else F[:, ::-1]
    part("collar", out.reshape(-1, 3), fo, uu, "col", w, "collar", side=0); part("lining", inn.reshape(-1, 3), fo[:, ::-1], uu, "lin", w, "lining", side=0)
    for a_ in (0, -1): rim = np.stack([out[a_], inn[a_]]); part("rim", rim.reshape(-1, 3), quads(2, nc), np.concatenate([uu.reshape(nv, nc, 2)[a_]] * 2), "col", np.concatenate([w.reshape(nv, nc, -1)[a_]] * 2), "collar", SP=np.concatenate([out[a_]] * 2), side=0, rimdir=(R - B if a_ else B - R))

# ---------------------------------------------------------------- sleeves
ax = tab([(385, 108), (400, 117), (430, 127), (460, 138), (500, 150), (540, 158), (580, 164.5), (600, 171), (640, 182), (680, 197), (700, 201.5), (720, 209.5), (740, 214), (760, 221), (784, 227)])
wd = tab([(385, 38), (400, 41), (430, 44), (460, 44), (500, 42), (540, 42), (580, 43), (620, 43.5), (640, 42), (680, 41), (700, 38.5), (720, 38), (732, 36.5), (740, 31), (760, 28), (784, 27)]); sc = tab([(385, 1072), (480, 1074), (540, 1077), (600, 1078), (640, 1072), (686, 1058), (729, 1037), (760, 1031), (784, 1028)]); sw = tab([(385, 44), (400, 47), (480, 48), (540, 45), (600, 44), (640, 45), (686, 46), (729, 41), (741, 35), (760, 33), (784, 31)])
r0 = 426.; ar = np.concatenate([[386, 397, 410, 425, 442], np.linspace(460, 727, 15), [735, 740, 746, 757, 770, 781]]); axis = np.stack([ax(ar) / S, (sc(ar) - CS) / S, zr(ar)], 1)
f = np.linspace(370, 800, 431); ln = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ax(f)), np.diff(f)))]) / S; L = np.interp(ar, f, ln) - np.interp(r0, f, ln); full = np.interp(776, f, ln) - np.interp(r0, f, ln)
m = 23; s3 = lambda x: x * x * (3 - 2 * x)
for sg, sfx in ((1, "_l"), (-1, "_r")):
    a, b, c = (J[k + sfx] * [sg, 1, 1] for k in ("upperarm", "lowerarm", "hand")); a = a + [0, .0, -.004]; l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); s = L / full * (l1 + l2); ts = np.linspace(-.15, .75, 901); raw = np.where(ts[:, None] < l1, a + (b - a) / l1 * ts[:, None], b + (c - b) / l2 * (ts[:, None] - l1)); 
    raw = np.stack([smooth(raw[:, k], 28) for k in range(3)], 1); C = np.stack([np.interp(s, ts, raw[:, k]) for k in range(3)], 1); T = unit(np.stack([np.interp(s, ts, np.gradient(raw[:, k])) for k in range(3)], 1)); o = np.array([.75, 0, .66]); O = unit(o - (T @ o)[:, None] * T); Q = np.cross(O, T); Q *= np.sign(Q[2] @ np.array([0, -1, 0]))
    Ts = unit(np.gradient(axis, axis=0) * [1, 0, 1]); Os = np.stack([-Ts[:, 2], 0 * s, Ts[:, 0]], 1); Qs = np.array([0, -1., 0]); t = np.linspace(0, 2 * np.pi, m); cc, ss = sup(t, 2.1); cu = np.where(ar > 742, 1., 1.); tp_ = np.interp(ar, [386, 397, 410, 425, 442], [.42, .62, .77, .89, .97]); w1 = wd(ar) / S * np.where(ar > 780, .93, 1) * tp_; w2 = sw(ar) / S * np.where(ar > 780, .93, 1) * tp_; C = C - O * (np.interp(ar, [386, 410, 442], [.030, .012, 0]))[:, None]
    # soft folds: the sleeve gathers above the cuff and at the elbow
    fo = 1 + .035 * np.sin(np.linspace(0, 1, len(ar))[:, None] * 46 + 1.3 * np.sin(t)[None] * 2) * np.interp(ar, [450, 560, 610, 680, 725, 740], [0, .6, 1, .6, 1, 0])[:, None]
    V = C[:, None] + fo[..., None] * (O[:, None] * (w1[:, None] * cc)[..., None] + Q[:, None] * (w2[:, None] * ss)[..., None]); SP = axis[:, None] + Os[:, None] * (w1[:, None] * cc)[..., None] + Qs * (w2[:, None] * ss)[..., None]
    h = lambda lo, hi: np.clip((s - lo) / (hi - lo), 0, 1)[:, None] ** 1; kc = 1 - s3(h(-.07, .05)); kl = s3(h(l1 - .055, l1 + .055)); kh = .25 * s3(h(l1 + l2 - .03, l1 + l2 + .03)); W = kc * bone(**{"clavicle" + sfx: .7, "spine_03": .3}) + (1 - kc) * ((1 - kl) * bone(**{"upperarm" + sfx: 1}) + kl * ((1 - kh) * bone(**{"lowerarm" + sfx: 1}) + kh * bone(**{"hand" + sfx: 1})))
    # open end: turned in
    e, eS = V[-1], SP[-1]; V = np.concatenate([V, [C[-1] + (e - C[-1]) * .86, C[-3] + (e - C[-1]) * .8]]); SP = np.concatenate([SP, [eS, SP[-3]]]); W = np.concatenate([W, W[-1:], W[-1:]]); nr = len(V); vv = np.concatenate([(ar - 386) / (781 - 386), [.965, .955]])
    F = quads(nr, m); V = V * [sg, 1, 1]; W = np.repeat(W, m, 0); U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], vv[:, None]), -1).reshape(-1, 2); part("sleeve", V.reshape(-1, 3), F if sg < 0 else F[:, ::-1], U, "arm", W, "sleeve", SP=SP.reshape(-1, 3), side=1, skip=sg < 0, sflip=sg)

# ---------------------------------------------------------------- legs, shorts, pouches: sheet pose first, then moved over the bones
sx_t = tab([(790, 0), (840, .006), (884, .013), (960, .022), (1077, .031), (1250, .034), (1460, .034)]); sy_t = tab([(790, 0), (884, -.004), (1000, -.018), (1077, -.026), (1250, -.030), (1460, -.030)])
def pose(X): r = EROW + (EZ - X[:, 2]) * S; k = np.clip(np.abs(X[:, 0]) / (.075 * np.interp(r, [884, 1000, 1100], [1, .4, .05])), 0, 1); Y = X.copy(); Y[:, 0] += sx_t(r) * k; Y[:, 1] += sy_t(r); z0 = float(zr(1452)); Y[:, 2] += (-.012 - z0) * np.clip((r - 1300) / 152, 0, 1); return Y
def lw(X, sfx):
    z = X[:, 2:]; mine, other = "thigh" + sfx, "thigh" + ("_r" if sfx == "_l" else "_l"); kp = sm(.70, .875, z); kk = 1 - sm(.395, .545, z); inner = np.clip(1 - np.abs(X[:, :1]) / .045, 0, 1) * .5 * sm(.60, .72, z); kf = .9 * (1 - sm(.06, .150, z)); kb = sm(.115, .165, -X[:, 1:2]) * (1 - sm(.05, .09, z))
    W = kp * bone(pelvis=1) + (1 - kp) * ((1 - inner) * bone(**{mine: 1}) + inner * bone(**{other: .5, "pelvis": .5})); return W * (1 - kk) + kk * ((1 - kf) * bone(**{"calf" + sfx: 1}) + kf * ((1 - kb) * bone(**{"foot" + sfx: 1}) + kb * bone(**{"ball" + sfx: 1})))
lr = np.arange(890, 1250); e = []; g4 = []
for r in lr:
    q = [a for a in runs(mb, r) if 200 < a[0] and a[1] < 530 and a[1] - a[0] > 50]; l = [a for a in q if a[1] < CX + 3]; g = [a for a in q if a[0] > CX - 3]; e.append(((g[-1][1] - l[0][0]) / 2, (g[-1][0] - l[0][1]) / 2)); w = [a for a in runs(mb, r) if a[0] > 2300][0]; g4.append(w)
e, g4 = np.array(e, float), np.array(g4, float); k_ = np.arange(0, 360, 20); K_ = lambda v, pts: tab(pts + [(lr[i], smooth(v, 5)[i]) for i in k_])
TO, TI, TF, TB = K_(e[:, 0], [(850, 143)]), K_(e[:, 1], [(850, 4)]), K_(g4[:, 0], [(850, 2362)]), K_(g4[:, 1], [(850, 2503)]); m = 25; lrows = np.concatenate([[862, 874], np.linspace(888, 1244, 18), [1262, 1284, 1300]]); fz_ = lambda r: min(r, 1250)
SO = tab([(676, 112), (690, 119), (700, 122), (720, 126), (740, 133), (760, 138), (780, 141.5), (800, 144), (820, 146), (840, 148), (850, 149), (884, 149)]); SI = tab([(676, 0), (838, 0), (848, 1.2), (860, 3.2), (884, 5)]); SF = tab([(676, 2344), (700, 2342), (720, 2340), (740, 2343), (760, 2346), (780, 2352), (800, 2357), (850, 2357), (884, 2359)]); SBk = tab([(676, 2494), (690, 2502), (705, 2510), (720, 2518), (740, 2528), (760, 2535), (780, 2538), (800, 2537), (820, 2532), (840, 2521), (850, 2512), (884, 2506)])
srows = np.array([682, 690, 700, 712, 726, 742, 758, 774, 790, 804, 816, 827, 837, 846, 850, 853, 864, 876, 881.2, 882.])
def legring(o, i, a, b, p, n=25): ang = np.linspace(-np.pi, np.pi, n); x, y = sup(ang, p); return np.stack([(o + i) / 2 + x * (o - i) / 2, (a + b) / 2 + y * (b - a) / 2], 1)
for sg, sfx in ((1, "_l"), (-1, "_r")):
    V = np.array([np.c_[legring(TO(fz_(r)) / S, TI(fz_(r)) / S, (TF(fz_(r)) - CS4) / S, (TB(fz_(r)) - CS4) / S, 2.1), np.full(m, zr(r))] for r in lrows]); SP = V.reshape(-1, 3); X = pose(SP); part("leg", X * [sg, 1, 1], quads(len(lrows), m)[:, ::sg], np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], ((lrows - 862) / 438)[:, None]), -1).reshape(-1, 2), "leg", lw(X, sfx), "leg", SP=SP, side=1, skip=sg < 0, sflip=sg)
    V = []
    for r in srows:
        gr_ = .0045 if 852 < r else 0; o, i, a, b = SO(r) / S + gr_, SI(r) / S, (SF(r) - CS4) / S - gr_, (SBk(r) - CS4) / S + gr_; k = sm(800, 850, r); q1 = legring(o, i, a, b, 2.3); fx, fy = sup(np.linspace(0, np.pi, m) - np.pi / 2, 2.35); q2 = np.stack([fx * o, (a + b) / 2 + fy * (b - a) / 2], 1); q = q2 * (1 - k) + q1 * k; front = -fy; V.append(np.c_[q, zr(np.maximum(r, 694 + 13 * front + .2 * (r - 682)) if r < 715 else r + 0 * front)])
    V = np.array(V); e = V[-1]; c0 = e.mean(0); t0 = V[0]; lipi = np.array([t0 - np.c_[unit(t0[:, :2] - [0, -.03]) * [1, 1], np.zeros(m)] * .007 - [0, 0, .010]]); V = np.concatenate([lipi, V, [c0 + (e - c0) * [.90, .90, 1] + [0, 0, .016]]]); SP = V.reshape(-1, 3).copy(); SP[-m:, 2] = SP[-2 * m:-m, 2] + .002; SP[-m:, :2] = SP[-2 * m:-m, :2]; SP[:m] = SP[m:2 * m] - [0, 0, .001]; X = pose(V.reshape(-1, 3)); vv = np.concatenate([[0], .02 + (srows - 682) / 200 * .95, [1]]); part("shorts", X * [sg, 1, 1], quads(len(V), m)[:, ::sg], np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], vv[:, None]), -1).reshape(-1, 2), "shorts", lw(X, sfx), "shorts", SP=SP, side=1, skip=sg < 0, sflip=sg)
    # pouch on the hip
    n_ = 24; ang = np.linspace(0, 2 * np.pi, n_, endpoint=False); cy, cz = sup(ang, 7); yc, hy, rc, hr = (2431.5 - CS4) / S, 39 / S, 789.5, 47.5; L = []
    for k_i, (sc_, f_) in enumerate(((1.0, 0), (1.0, .45), (1.0, .86), (.93, 1.0), (.55, 1.03), (0., 1.04))): rr = rc - cz * hr * sc_; xi = np.interp(rr, [742, 836], [122, 138]); xo = np.interp(rr, [742, 750, 765, 800, 838], [150, 156, 161, 166, 166]); L.append(np.c_[(xi + (xo - xi) * f_) / S, yc + cy * hy * sc_, zr(rr)])
    V = np.array(L); SP = V.reshape(-1, 3); X = pose(SP); X[:, 2] += .0; rad = np.array([1, .88, .76, .70, .40, 0])[:, None, None]; U = (.5 + .5 * rad * np.stack([cy, -cz], 1)[None]).reshape(-1, 2); ring = lw(np.array([[.17, yc, zr(789.5)]]), sfx); part("pouch", X * [sg, 1, 1], quads(6, n_, wrap=True)[:, ::sg], U, "pouch", np.tile(ring, (len(X), 1)), "pouch", SP=SP, side=1, skip=sg < 0, sflip=sg)

# ---------------------------------------------------------------- boots
br = np.array([1262, 1276, 1288, 1300, 1311, 1315, 1330, 1345, 1358, 1370, 1380, 1388, 1394, 1399, 1404, 1411, 1419, 1424, 1426, 1436, 1446, 1452.]); bf = tab([(1262, 2430), (1288, 2433), (1311, 2431), (1330, 2427), (1345, 2421), (1358, 2413), (1370, 2404), (1380, 2396), (1388, 2386), (1394, 2374), (1399, 2352), (1404, 2331), (1411, 2322), (1419, 2319), (1424, 2319), (1426, 2314), (1436, 2313), (1446, 2316), (1452, 2322)]); bb = tab([(1262, 2511), (1311, 2509), (1315, 2505), (1345, 2509), (1370, 2513), (1390, 2516), (1424, 2517), (1426, 2520), (1452, 2519)])
bh = tab([(1262, 36), (1276, 37), (1311, 36), (1315, 33), (1345, 32), (1370, 33), (1390, 35), (1404, 36.5), (1424, 37.5), (1426, 40), (1446, 40), (1452, 38)]); mb_ = 25
for sg, sfx in ((1, "_l"), (-1, "_r")):
    V = []
    for r in br:
        ft = sm(1345, 1404, r); x, y = sup(np.linspace(-np.pi, np.pi, mb_), 2.15 + .55 * ft); a, b = (bf(r) - CS4) / S, (bb(r) - CS4) / S; Y = (a + b) / 2 + y * (b - a) / 2; ty = np.clip((.072 - Y) / .269, 0, 1); cx_ = 103 * (1 - ft) + ft * (101 + 23 * ty); wv = 1 - ft * .14 * (1 - sm(.2, .6, ty)); V.append(np.c_[(cx_ + x * bh(r) * wv) / S, Y, zr(r + 0 * y if r > 1270 else 1262 + 14 * (y > -.55))])
    V = np.array(V); t0 = V[0]; c0 = t0.mean(0); e = V[-1]; c1 = e.mean(0); V = np.concatenate([[c0 + (t0 - c0) * [.86, .86, 1] - [0, 0, .016]], V, [c1 + (e - c1) * [.5, .8, 1]], [c1 + (e - c1) * [0, .5, 1]]]); SP = V.reshape(-1, 3); X = pose(SP); vv = np.concatenate([[0], .03 + (br - 1262) / 190 * .92, [.98, 1]]); part("boot", X * [sg, 1, 1], quads(len(V), mb_)[:, ::sg], np.stack(np.broadcast_arrays(np.linspace(0, 1, mb_)[None], vv[:, None]), -1).reshape(-1, 2), "boot", lw(X, sfx), "boot", SP=SP, side=1, skip=sg < 0, sflip=sg)

exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "head.py"), encoding="utf-8").read())
exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "bake.py"), encoding="utf-8").read())
