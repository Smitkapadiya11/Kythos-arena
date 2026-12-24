"""Fighter from the detailed sheets: clothing layers + sculpted head, painted by projecting the sheets. All numbers of the fighter are in fig.py
   python build.py <sheets folder> <out folder>      metres, Blender axes, fighter faces -Y"""
import sys, os, numpy as np, cv2, warnings; warnings.filterwarnings("ignore")
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
HERE = os.path.dirname(os.path.abspath(__file__)); SH, OUT = sys.argv[1:3]; os.makedirs(OUT, exist_ok=True); sys.path.insert(0, HERE)
exec(open(HERE + "/fig.py", encoding="utf-8").read()); EXTRA = globals().get("EXTRA", False)
d = np.load(HERE + "/base.npz"); ref = np.load(HERE + "/base_ref.npz"); names = [str(n) for n in d["names"]]; J = dict(zip(names, d["head"])); NB = len(names)
zr = lambda r: EZ - (np.asarray(r, float) - EROW) / S
tab = lambda pts: PchipInterpolator(*np.array(sorted(pts), float).T, extrapolate=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
sstep = lambda lo, hi, z: (lambda x: x * x * (3 - 2 * x))(np.clip((z - lo) / (hi - lo), 0, 1))
_uv = cKDTree(d["body_UV"]); _rb = cKDTree(ref["body_X"])
def carry(b):
    """a point on the reference body -> the same place on this body"""
    b = np.atleast_2d(np.asarray(b, float)); i = _rb.query(b)[1]; j = _uv.query(ref["body_UV"][i], k=4)[1]; X = d["body_X"][j]; pick_ = np.argmin(np.abs(np.sign(X[..., 0]) - np.sign(ref["body_X"][i][:, None, 0])), 1); return X[np.arange(len(b)), pick_] + (b - ref["body_X"][i])

# ---------------------------------------------------------------- pictures
def figure(n):
    im = cv2.imread(f"{SH}/{NAME}_{n}.png")
    if n == "body":
        for x0, x1 in MIRROR: im[:, x0:x1] = im[:, x0:x1][:, ::-1].copy()
    s = im.astype(np.float32); sm = cv2.resize(s, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1); A = np.stack([xx**i * yy**j for i in range(5) for j in range(5 - i)], -1).reshape(h * w, -1); m = ((sm.min(2) > 195) & (np.ptp(sm, 2) < 14)).ravel()
    for _ in range(6): c = np.linalg.lstsq(A[m], sm.reshape(-1, 3)[m], rcond=None)[0]; bg = (A @ c).reshape(h, w, 3); m = (np.abs(sm - bg).max(2) < 9).ravel()
    dd = np.abs(s - cv2.resize(bg.astype(np.float32), (im.shape[1], im.shape[0]))).max(2); a = cv2.morphologyEx((dd > 26).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))); a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((3, 3)))
    o = np.zeros_like(a)
    for q in cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if cv2.contourArea(q) > 20000: cv2.drawContours(o, [q], -1, 1, -1)
    if n == "body": o = cv2.bitwise_and(o, a); o[SHOE_ROW:][(np.ptp(s, 2) < 16)[SHOE_ROW:] & (s.min(2) > 120)[SHOE_ROW:]] = 0
    return im, o
def spread(im, m, e):
    """background replaced by the nearest pixel of the figure, so nothing grey ever lands on the model"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)); _, l = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(k); idx = np.zeros(l.max() + 1, int); idx[l[y, x]] = np.arange(len(y)); g = idx[l]; return im[y[g], x[g]]
body, mb = figure("body"); head, mh = figure("head"); hand, mg = figure("hand"); cv2.imwrite(OUT + "/mask.jpg", cv2.resize(np.vstack([np.where(m_[..., None] > 0, i_, (255, 0, 255)).astype(np.uint8) for i_, m_ in ((body, mb), (head, mh), (hand, mg))]), None, fx=.35, fy=.35))
def runs(m, r):
    v = np.flatnonzero(np.diff(np.concatenate([[0], m[int(r)], [0]]))); return [(a, b) for a, b in v.reshape(-1, 2) if b - a > 6]
SB = spread(body, mb, 7); SHD = spread(head, mh, 5); SHN = spread(hand, mg, 5)
Z = 3; big = cv2.resize(SB, None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC)
big = np.clip(big.astype(np.float32) * 1.7 - cv2.GaussianBlur(big, (0, 0), 3.2).astype(np.float32) * .7, 0, 255).astype(np.uint8)

# ---------------------------------------------------------------- atlas and parts
AW, AH = 3072, 2048
BOX = dict(head=(0, 0, 1536, 920), torso=(1536, 0, 3072, 760), hair=(0, 920, 1024, 1480), palm=(0, 1480, 470, 2048), back=(470, 1480, 940, 2048), col=(1536, 760, 2560, 960), lin=(1536, 960, 2560, 1160), leg=(1024, 1160, 1664, 2048), arm=(1664, 1160, 2184, 2048), shirt=(2184, 1160, 2640, 1800), shoe=(2560, 760, 3072, 1160), shoet=(2640, 1160, 3072, 1560), lock=(1024, 920, 1536, 1160), hood=(2184, 1560, 3072, 2048))
if EXTRA: BOX["shirt"] = (2184, 1160, 2640, 1550)
P = []
def part(n, V, F, U, box, W, view, SP=None, two=False, **k):
    F = np.asarray(F); x0, y0, x1, y1 = np.array(BOX[box]) + [5, 5, -5, -5]; U = np.clip(U, 0, 1) * [x1 - x0, y1 - y0] + [x0, y0]; W = np.asarray(W); W = W / W.sum(1, keepdims=True); P.append(dict(n=n, V=np.asarray(V, float), F=F, U=U, W=W, view=view, S=np.asarray(V if SP is None else SP, float), **k))
def quads(n, m, wrap=False):
    i, j = np.mgrid[0:n - 1, 0:m if wrap else m - 1]; j2 = (j + 1) % m; a, b, c, e = i * m + j, (i + 1) * m + j, (i + 1) * m + j2, i * m + j2; return np.stack([np.stack([a, b, c], -1), np.stack([a, c, e], -1)], 2).reshape(-1, 3)
def bone(**k): w = np.zeros(NB); [w.__setitem__(names.index(b), v) for b, v in k.items()]; return w
suit = cKDTree(d["suit_X"])
def near(V, k=10):
    D, i = suit.query(V, k=k); w = 1 / (D + .01) ** 2; return np.einsum("ij,ijk->ik", w / w.sum(1, keepdims=True), d["suit_W"][i])
def sup(t, p): c, s = np.cos(t), np.sin(t); return np.sign(c) * np.abs(c) ** (2 / p), np.sign(s) * np.abs(s) ** (2 / p)
smooth = lambda v, s: cv2.GaussianBlur(np.asarray(v, np.float32).reshape(-1, 1), (1, 0), sigmaX=.01, sigmaY=s, borderType=cv2.BORDER_REPLICATE).ravel().astype(float)

# ---------------------------------------------------------------- vest or jacket, shirt
HW, YF, YB = tab(HWT), tab(YFT), tab(YBT); OP = tab(OPEN); op = lambda r: 0. if r >= OPENEND else max(float(OP(r)), 0.)
print("chest", HW(450) / S, (YF(450) - CS) / S, (YB(450) - CS) / S)
def ringxy(r, grow=0., n=721):
    """closed outline of the torso at a sheet row, starting in the middle of the front, going to the fighter's left (+x)"""
    a, b = (YF(r) - CS) / S, (YB(r) - CS) / S; p = np.interp(r, *PEXP); t = np.linspace(0, 2 * np.pi, n); x, y = sup(t - np.pi / 2, p); h = HW(r) / S + grow; dd = (b - a) / 2 + grow; return np.stack([x * h, (a + b) / 2 + y * dd], 1)
def arc(P2, x0, x1, m):
    n = len(P2); h = n // 2; i1 = next(i for i in range(h) if P2[i, 0] >= x1 - 1e-9); i0 = next(i for i in range(n - 1, h, -1) if P2[i, 0] <= x0 + 1e-9); q = P2[i1:i0 + 1].copy(); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]); t = np.linspace(0, s[-1], m); return np.stack([np.interp(t, s, q[:, k]) for k in (0, 1)], 1)
jr = np.concatenate([JR, np.linspace(JR[-1] + 15, JB - 4, 24), [JB]]); M = 61; V = []
for r in jr: q = arc(ringxy(r, -.004 if r == JB else 0), -op(r) / S, op(r) / S, M); V.append(np.c_[q, np.full(M, zr(r))])
V = np.array(V); n = len(jr)
for i, r in enumerate(jr): V[i, :, :2] *= 1 - HEMK * np.exp(-((r - HEMR) / 7) ** 2)
if globals().get("SHRUG"): V[..., 2] += SHRUG(V[..., 0] * S, jr[:, None]) / S
u = np.linspace(0, 1, M); UU = np.stack(np.broadcast_arrays(u[None], ((jr - JT) / (JB - JT))[:, None]), -1); Z0, ZH = float(zr(np.interp(.33, [0, 1], [JT, JB]))), (zr(JT) - zr(JB)) * .62
def jw(X): w = near(X.reshape(-1, 3)); k = np.clip((Z0 - X.reshape(-1, 3)[:, 2]) / (ZH * .72), 0, 1)[:, None]; sd = np.clip(X.reshape(-1, 3)[:, 0] / .12, -1, 1)[:, None]; pel = bone(pelvis=.26, spine_01=.42, spine_02=.32) + np.maximum(sd, 0) * bone(thigh_l=.10) + np.maximum(-sd, 0) * bone(thigh_r=.10); return w * (1 - k) + pel * k
part("jacket", V.reshape(-1, 3), quads(n, M), UU.reshape(-1, 2), "torso", jw(V), "body", side=0)
def lip(E, inn, U1, name, view="body", box="torso", w=None, flip=False):
    X = np.concatenate([E, E + inn * .55, E + inn]); m = len(E); F = quads(3, m); part(name, X, F[:, ::-1] if flip else F, np.concatenate([U1] * 3), box, w if w is not None else jw(X), view, SP=np.concatenate([E] * 3), side=0)
no = sum(jr < OPENEND) + 1
for j, fl in ((0, True), (M - 1, False)):
    E = V[:no, j]; into = np.stack([np.sign(E[:, 0]) * .004, np.full(no, .020), np.zeros(no)], 1); lip(E, into, UU[:no, j], "edge%d" % j, flip=fl)
E = V[-1]; lip(E, np.c_[-unit(E[:, :2] - [0, -.05]) * .022, np.full(M, .012)], UU[-1], "hem", flip=False)
m2 = 33; V = []; tt = np.linspace(0, 2 * np.pi, m2) + np.pi
for r in SHR:
    q = ringxy(r, -.018, m2); q = np.roll(q[:-1], m2 // 2, 0); q = np.concatenate([q, q[:1]]); k = np.clip((r - SHR[0]) / 62, 0, 1) ** .75; a = np.stack([NECK[0] * np.sin(tt), NECK[2] - NECK[1] * np.cos(tt)], 1); q = a * (1 - k) + q * k; f1 = 1 - np.clip((r - SHR[0]) / 60, 0, 1); V.append(np.c_[q, zr(r + (np.maximum(np.cos(tt), 0) ** 2 * NDIP[0] - np.maximum(-np.cos(tt), 0) * NDIP[1]) * f1)])
V = np.concatenate([np.array(V[:1]) * [.97, .97, 1] - [0, 0, .010], np.array(V)]); X = V.reshape(-1, 3); vs = np.r_[0, np.linspace(.03, 1, len(SHR))]; k_ = np.clip((X[:, 2:] - ZW["sn"][0]) / ZW["sn"][1], 0, 1)
part("shirt", X, quads(len(V), m2), np.stack(np.broadcast_arrays(np.linspace(0, 1, m2)[None], vs[:, None]), -1).reshape(-1, 2), "shirt", (jw(X) * .85 + bone(spine_03=.15) * np.clip((X[:, 2:] - ZW["sh"][0]) / ZW["sh"][1], 0, 1)) * (1 - k_) + bone(spine_03=.72, neck_01=.28) * k_, "fabric", side=0)
def curve(pts, m):
    p = np.array(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); return PchipInterpolator(s / s[-1], p)(np.linspace(0, 1, m))
px = lambda q: (q[0] / S, q[1], float(zr(q[2]))); NC = 19; bs, rm = (curve([px(q) for q in t_], NC) for t_ in (COLB, COLR))
for sg in (1, -1):
    B, R = bs * [sg, 1, 1], rm * [sg, 1, 1]; G = []; nv = 7
    for v in np.linspace(0, 1, nv): q = B * (1 - v) + R * v; o = unit(np.c_[q[:, :2] - [0, COLC], np.zeros(NC)]); G.append(q + o * (BULGE * np.sin(np.pi * v) * np.linspace(1, .4, NC))[:, None])
    G = np.array(G); nn = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); ce = np.array([0, COLC, 0]); fl = np.sign(np.einsum("ijk,ijk->", nn, (G - ce) * [1, 1, 0])); nn = nn * fl
    uu = np.stack(np.meshgrid(.5 + sg * .5 * np.linspace(0, 1, NC), np.linspace(1, 0, nv)), -1).reshape(-1, 2); w = np.tile(bone(spine_03=.72, neck_01=.28), (nv * NC, 1)); F = quads(nv, NC); th = .0045 * np.concatenate([[1], np.ones(nv - 2), [.35]])[:, None, None]
    out, inn = G + nn * th, G - nn * th; fo = F if fl > 0 else F[:, ::-1]
    part("collar", out.reshape(-1, 3), fo, uu, "col", w, "fabric", side=0, face=1); part("lining", inn.reshape(-1, 3), fo[:, ::-1], uu, "lin", w, "fabric", side=0, face=-1)
    rim = np.concatenate([out[-1], inn[-1]]); fr = quads(2, NC); part("rim", rim, fr if fl > 0 else fr[:, ::-1], np.concatenate([uu[-NC:]] * 2), "col", w[:2 * NC], "fabric", side=0)
    e_ = np.concatenate([out[:, -1], inn[:, -1]]); fr = quads(2, nv); part("rim", e_, fr if fl < 0 else fr[:, ::-1], np.concatenate([uu.reshape(nv, NC, 2)[:, -1]] * 2), "col", w[:2 * nv], "fabric", side=0)

# ---------------------------------------------------------------- sleeves (with the bare forearm and the cuff of the glove when they are on the sheet)
ax, wd, sw = tab(AX), tab(WD), tab(SW); ar = AR; axis = np.stack([ax(ar) / S, 0 * ar, zr(ar)], 1); f = np.linspace(ar[0] - 20, ar[-1] + 30, 700); ln = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ax(f)), np.diff(f)))]) / S; Lr = np.interp(ar, f, ln) - np.interp(R0, f, ln); full = np.interp(RW, f, ln) - np.interp(R0, f, ln); m = 23
for sg, sfx in ((1, "_l"), (-1, "_r")):
    a, b, c = (J[k + sfx] * [sg, 1, 1] for k in ("upperarm", "lowerarm", "hand")); a = a + [0, .0, -.004]; l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); s = Lr / full * (l1 + l2); ts = np.linspace(-.15, .80, 951); raw = np.where(ts[:, None] < l1, a + (b - a) / l1 * ts[:, None], b + (c - b) / l2 * (ts[:, None] - l1))
    raw = np.stack([smooth(raw[:, k], 28) for k in range(3)], 1); C_ = np.stack([np.interp(s, ts, raw[:, k]) for k in range(3)], 1); T = unit(np.stack([np.interp(s, ts, np.gradient(raw[:, k])) for k in range(3)], 1)); o = np.array([.75, 0, .66]); O = unit(o - (T @ o)[:, None] * T); Q = np.cross(O, T); Q *= np.sign(Q[2] @ np.array([0, -1, 0]))
    Ts = unit(np.gradient(axis, axis=0) * [1, 0, 1]); Os = np.stack([-Ts[:, 2], 0 * s, Ts[:, 0]], 1); Qs = np.array([0, -1., 0]); t = np.linspace(0, 2 * np.pi, m); cc, ss = sup(t, 2.1); tp_ = np.interp(ar, *TIP); w1 = wd(ar) / S * tp_; w2 = sw(ar) / S * tp_; C_ = C_ - O * (np.interp(ar, [ar[0], ar[2], ar[4]], [.034, .014, 0]))[:, None]
    fo = 1 + .035 * np.sin(np.linspace(0, 1, len(ar))[:, None] * 46 + 1.3 * np.sin(t)[None] * 2) * np.interp(ar, *FOLD)[:, None]
    V = C_[:, None] + fo[..., None] * (O[:, None] * (w1[:, None] * cc)[..., None] + Q[:, None] * (w2[:, None] * ss)[..., None]); SP = axis[:, None] + Os[:, None] * (w1[:, None] * cc)[..., None] + Qs * (w2[:, None] * ss)[..., None]
    h = lambda lo, hi: np.clip((s - lo) / (hi - lo), 0, 1)[:, None]; sm = lambda x: x * x * (3 - 2 * x); kc = 1 - sm(h(-.07, .05)); kl = sm(h(l1 - .055, l1 + .055)); kh = .25 * sm(h(l1 + l2 - .03, l1 + l2 + .03)); W = kc * bone(**{"clavicle" + sfx: .7, "spine_03": .3}) + (1 - kc) * ((1 - kl) * bone(**{"upperarm" + sfx: 1}) + kl * ((1 - kh) * bone(**{"lowerarm" + sfx: 1}) + kh * bone(**{"hand" + sfx: 1})))
    e, eS = V[-1], SP[-1]; V = np.concatenate([V, [C_[-1] + (e - C_[-1]) * .86, C_[-3] + (e - C_[-1]) * .8]]); SP = np.concatenate([SP, [eS, SP[-3]]]); W = np.concatenate([W, W[-1:], W[-1:]]); nr = len(V); vv = np.concatenate([(ar - ar[0]) / (ar[-1] - ar[0]), [.985, .975]])
    F = quads(nr, m); V = V * [sg, 1, 1]; W = np.repeat(W, m, 0); U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], vv[:, None]), -1).reshape(-1, 2); part("sleeve", V.reshape(-1, 3), F if sg < 0 else F[:, ::-1], U, "arm", W, "body", SP=SP.reshape(-1, 3), side=1, skip=sg < 0, sflip=sg)

# ---------------------------------------------------------------- trousers
LOt, LIt, YF2t, YB2t = tab(LO), tab(LI), tab(YF2), tab(YB2); gr = GR; m = LEGN
for sg, sfx in ((1, "_l"), (-1, "_r")):
    V = []; SPl = []
    for r in gr:
        rr = min(r, LB - 4); o, i = LOt(rr) / S, LIt(rr) / S; a, b = (YF2t(rr) - CS) / S, (YB2t(rr) - CS) / S; k = np.clip((r - CROT) / 60, 0, 1); hx, hy = (o - i) / 2, (b - a) / 2; t = np.linspace(0, 2 * np.pi, m); full_x, full_y = sup(t / 2 - np.pi / 2, 2.5); q2 = np.stack([full_x * o, (a + b) / 2 + full_y * hy], 1); ang = np.linspace(-np.pi, np.pi, m); q1 = np.stack([(o + i) / 2 + sup(ang, 2.35)[0] * hx, (a + b) / 2 + sup(ang, 2.35)[1] * hy], 1)
        q = q2 * (1 - k) + q1 * k; tk = np.interp(r, *LTK); q = (q - [0, (a + b) / 2]) * tk + [0, (a + b) / 2]; SPl.append(np.c_[q, np.full(m, zr(r))]); g_ = [np.interp(r, GXY[0], GXY[1]), np.interp(r, GXY[0], GXY[2])]; V.append(np.c_[q + g_, np.full(m, zr(r))])
    V, SP = np.array(V), np.array(SPl)
    if globals().get("KNEE"): V = KNEE(V, gr)
    X = V.reshape(-1, 3); z = X[:, 2][:, None]; kp = sstep(*ZL["kp"], z); kk = 1 - sstep(*ZL["kk"], z); kf = .35 * (1 - sstep(*ZL["kf"], z)); inner = np.clip(1 - X[:, 0:1] / .05, 0, 1) * .5 * sstep(*ZL["inn"], z); mine, other = "thigh" + sfx, "thigh" + ("_r" if sfx == "_l" else "_l")
    W = kp * bone(pelvis=1) + (1 - kp) * ((1 - inner) * bone(**{mine: 1}) + inner * bone(**{other: .5, "pelvis": .5})); W = W * (1 - kk) + kk * ((1 - kf) * bone(**{"calf" + sfx: 1}) + kf * bone(**{"foot" + sfx: 1}))
    e = V[-1]; c0 = e.mean(0); V = np.concatenate([V, [c0 + (e - c0) * [.82, .82, 1] + [0, 0, .012]]]); W = np.concatenate([W, W[-m:]]); SP = np.concatenate([SP, SP[-1:]]); U = np.stack(np.broadcast_arrays(np.linspace(0, 1, m)[None], np.concatenate([(gr - LT) / (LB + 2 - LT), [1]])[:, None]), -1).reshape(-1, 2); F = quads(len(V), m); V = V * [sg, 1, 1]
    part("leg", V.reshape(-1, 3), F if sg > 0 else F[:, ::-1], U, "leg", W, "body", SP=SP.reshape(-1, 3), side=1, skip=sg < 0, sflip=sg)

# a small piece under the crotch closes the gap between the legs
gv, gu = np.meshgrid(np.linspace(0, np.pi, 7), np.linspace(0, 2 * np.pi, 13), indexing="ij"); ya, yb = (YF2t(CROT) - CS) / S, (YB2t(CROT) - CS) / S; X = np.stack([.055 * np.sin(gv) * np.cos(gu), (ya + yb) / 2 + (yb - ya) * .43 * np.sin(gv) * np.sin(gu), zr(CROT) + .022 + .034 * np.cos(gv)], -1).reshape(-1, 3)
F = quads(7, 13); part("gusset", X, F, np.stack([.03 + .04 * gu.ravel() / 6.3, (CROT - 40 - LT + gv.ravel() * 8) / (LB + 2 - LT)], 1), "leg", np.tile(bone(pelvis=.4, thigh_l=.3, thigh_r=.3), (len(X), 1)), "body", side=0, nfix=unit((X - [0, (ya + yb) / 2, zr(CROT) + .022]) / [.055 ** 2, ((yb - ya) * .43) ** 2, .034 ** 2])); P[-1]["F"] = P[-1]["F"] if np.einsum("ij,ij->i", np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]), P[-1]["nfix"][F[:, 0]]).sum() > 0 else F[:, ::-1]

# ---------------------------------------------------------------- shoes
X, F, W = d["shoes_X"].copy(), d["shoes_F"], d["shoes_W"]
q = [f for f in F if (X[f[f >= 0], 2] < SHZ).all()]; tri = np.array([[f[0], f[k], f[k + 1]] for f in q for k in range(1, (f >= 0).sum() - 1)]); us = np.unique(tri); mp = -np.ones(len(X), int); mp[us] = np.arange(len(us)); X, W, tri = X[us], W[us], mp[tri]; print("shoe", X.min(0), X.max(0), len(tri))
y0, y1 = X[:, 1].min(), X[:, 1].max(); X[:, 1] = SHY0 + (X[:, 1] - y0) / (y1 - y0) * SHLEN; z0 = X[:, 2].min(); X[:, 2] = z0 + (X[:, 2] - z0) * SHZK; axm = np.abs(X[:, 0]); mid_ = (axm.min() + axm.max()) / 2; X[:, 0] = np.sign(X[:, 0]) * (SHX + (axm - mid_) * SHK); q_ = X[:, 2] > SHAFT[0]; w_ = 1 + (SHAFT[2] - 1) * sstep(SHAFT[0], SHAFT[1], X[:, 2]); top_ = X[:, 2] > SHAFT[1]; cy_ = X[top_, 1].mean() if top_.any() else 0; X[:, 1] = cy_ + SHAFT[3] * (w_ - 1) + (X[:, 1] - cy_) * w_; X[:, 0] = np.sign(X[:, 0]) * (SHX + (np.abs(X[:, 0]) - SHX) * w_); nr = unit(np.stack([np.bincount(tri.ravel(), np.repeat(np.cross(X[tri[:, 1]] - X[tri[:, 0]], X[tri[:, 2]] - X[tri[:, 0]])[:, k], 3), len(X)) for k in range(3)], 1)); SZ0, SZ1, SW_ = z0, X[:, 2].max(), (axm.max() - axm.min()) * SHK
for sg in (1, -1):
    fs = tri[(X[tri, 0] * sg > 0).all(1)]; fn = nr[fs].mean(1)
    for kind in ("side", "top"):
        sd_ = (np.abs(fn[:, 0]) > .5) | (fn[:, 1] > .3) & (fn[:, 2] < .75); sel = sd_ if kind == "side" else ~sd_; f = fs[sel]; us, inv = np.unique(f, return_inverse=True); v = X[us]; vy = (v[:, 1] - SHY0) / SHLEN; U = np.stack([vy, (SZ1 - v[:, 2]) / (SZ1 - SZ0)], 1) if kind == "side" else np.stack([(np.abs(v[:, 0]) - SHX) / SW_ + .5, vy], 1); part("shoe", v, inv.reshape(-1, 3), U, "shoe" if kind == "side" else "shoet", W[us], kind + "shoe", SP=v * [sg, 1, 1], side=1, skip=sg < 0, nfix=nr[us], sflip=sg)

for f_ in (["extra.py"] if EXTRA else []) + ["head.py", "bake.py"]: exec(open(HERE + "/" + f_, encoding="utf-8").read())
