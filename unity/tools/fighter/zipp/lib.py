tab = lambda pts: PchipInterpolator(*np.array(sorted(pts), float).T, extrapolate=True)
unit = lambda v: v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def figure(n):
    im = cv2.imread(f"{SH}/{WHO}_{n}.png"); s = im.astype(np.float32); sm = cv2.resize(s, None, fx=.25, fy=.25, interpolation=cv2.INTER_AREA); h, w = sm.shape[:2]
    yy, xx = np.mgrid[0:h, 0:w] / np.array([h, w]).reshape(2, 1, 1); A = np.stack([xx**i * yy**j for i in range(5) for j in range(5 - i)], -1).reshape(h * w, -1); m = ((sm.min(2) > 195) & (np.ptp(sm, 2) < 14)).ravel()
    for _ in range(6): c = np.linalg.lstsq(A[m], sm.reshape(-1, 3)[m], rcond=None)[0]; bg = (A @ c).reshape(h, w, 3); m = (np.abs(sm - bg).max(2) < 9).ravel()
    dd = np.abs(s - cv2.resize(bg.astype(np.float32), (im.shape[1], im.shape[0]))).max(2); a = cv2.morphologyEx((dd > 26).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5))); a = cv2.morphologyEx(a, cv2.MORPH_OPEN, np.ones((3, 3))); o = np.zeros_like(a)
    for q in cv2.findContours(a, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0]:
        if cv2.contourArea(q) > 20000: cv2.drawContours(o, [q], -1, 1, -1)
    if n == "body" and not SOLID: o = cv2.bitwise_and(o, a)
    if n == "body": o[1368:][(np.ptp(s, 2) < 16)[1368:] & (s.min(2) > 150)[1368:]] = 0
    return im, o
def spread(im, m, e):
    """background replaced by the nearest pixel of the figure, so nothing grey ever lands on the model"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)); _, l = cv2.distanceTransformWithLabels(1 - k, cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(k); idx = np.zeros(l.max() + 1, int); idx[l[y, x]] = np.arange(len(y)); g = idx[l]; return im[y[g], x[g]]
def fillsoft(im, m, e=5):
    """like spread, but the filled part is a smooth blend of the surroundings: no streaks on skin"""
    k = cv2.erode(m, np.ones((e, e), np.uint8)).astype(np.float32); out = im.astype(np.float32) * k[..., None]; acc, wt = np.zeros_like(out), np.zeros_like(k)
    for s in (4, 8, 16, 32, 64, 128, 256):
        f = max(1, s // 4); a, b = (cv2.GaussianBlur(cv2.resize(q, None, fx=1 / f, fy=1 / f, interpolation=cv2.INTER_AREA), (0, 0), s / f) for q in (out, k)); a, b = (cv2.resize(q, (im.shape[1], im.shape[0]), interpolation=cv2.INTER_LINEAR) for q in (a, b)); w = np.clip(1 - wt, 0, 1) * np.clip(b * 6, 0, 1); acc += (a / np.maximum(b, 1e-5)[..., None]) * w[..., None]; wt += w
    acc += np.median(im[m > 0], 0) * np.clip(1 - wt, 0, 1)[..., None]; ks = cv2.GaussianBlur(cv2.erode(k, np.ones((3, 3))), (0, 0), 2)[..., None]; return np.clip(im * ks + acc * (1 - ks), 0, 255).astype(np.uint8)
def runs(m, r): v = np.flatnonzero(np.diff(np.concatenate([[0], m[int(r)], [0]]))); return [(a, b) for a, b in v.reshape(-1, 2) if b - a > 6]
AW, AH = 3072, 2048; P = []
def part(n, V, F, U, box, W, view, SP=None, two=False, **k):
    F = np.asarray(F); x0, y0, x1, y1 = np.array(BOX[box]) + [5, 5, -5, -5]; U = np.clip(U, 0, 1) * [x1 - x0, y1 - y0] + [x0, y0]; W = np.asarray(W); W = W / W.sum(1, keepdims=True); P.append(dict(n=n, V=np.asarray(V, float), F=F, U=U, W=W, view=view, S=np.asarray(V if SP is None else SP, float), **k))
def quads(n, m, wrap=False):
    i, j = np.mgrid[0:n - 1, 0:m if wrap else m - 1]; j2 = (j + 1) % m; a, b, c, e = i * m + j, (i + 1) * m + j, (i + 1) * m + j2, i * m + j2; return np.stack([np.stack([a, b, c], -1), np.stack([a, c, e], -1)], 2).reshape(-1, 3)
def bone(**k): w = np.zeros(NB); [w.__setitem__(names.index(b), v) for b, v in k.items()]; return w
suit = cKDTree(d["suit_X"])
def near(V, k=10): D, i = suit.query(V, k=k); w = 1 / (D + .01) ** 2; return np.einsum("ij,ijk->ik", w / w.sum(1, keepdims=True), d["suit_W"][i])
def sup(t, p): c, s = np.cos(t), np.sin(t); return np.sign(c) * np.abs(c) ** (2 / p), np.sign(s) * np.abs(s) ** (2 / p)
smooth = lambda v, s: cv2.GaussianBlur(np.asarray(v, np.float32).reshape(-1, 1), (1, 0), sigmaX=.01, sigmaY=s, borderType=cv2.BORDER_REPLICATE).ravel().astype(float)
def lip(E, inn, U1, name, view="body", box="torso", w=None, flip=False):
    X = np.concatenate([E, E + inn * .55, E + inn]); m = len(E); F = quads(3, m); part(name, X, F[:, ::-1] if flip else F, np.concatenate([U1] * 3), box, w if w is not None else jw(X), view, SP=np.concatenate([E] * 3), side=0)
def curve(pts, m): p = np.array(pts, float); s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]); return PchipInterpolator(s / s[-1], p)(np.linspace(0, 1, m))
px = lambda x, y, r: (x / S, y, float(zr(r)))
tris = lambda F: np.array([[f[0], f[k], f[k + 1]] for f in F for k in range(1, (f >= 0).sum() - 1)])
HN = lambda V, T: unit(np.stack([np.bincount(T.ravel(), np.repeat(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, k], 3), len(V)) for k in range(3)], 1))
BT = cKDTree(BOLT["body_X"]); BU = cKDTree(d["body_UV"])
def frombolt(p): _, i = BT.query(np.atleast_2d(p)); _, j = BU.query(BOLT["body_UV"][i]); return j            # same point of the base mesh, found through its UV
