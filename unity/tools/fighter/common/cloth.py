"""Clothes: no slit between the trouser legs when the legs move, calm skin tone inside Pike's open collar."""
import numpy as np, cv2; from scipy.spatial import cKDTree; from hands import unit, s01, raster, vnorm, AW, AH
def run(name, m, J, ao, tex, nrm, mat, hair, K):
    m = {k: v.copy() for k, v in m.items()}; names = [str(x) for x in m["names"]]; P, V, W, U, F, N = (m[k] for k in ("part", "V", "W", "U", "F", "N")); p = "shorts" if (P == "shorts").any() else "leg"; i = np.flatnonzero(P == p); pel = names.index("pelvis"); k = J["head"][2] / 1.55
    if name != "tank": shoulders(m, J, name)      # the vest is a separate shell over the sleeve and would open
    hand_edges(m, tex, nrm)
    if name in ("zipp", "nova"): neck_seam(m, tex, name)
    if name == "pike": pike_neck(m, tex, nrm); pike_shorts(tex, nrm)
    mid = i[(np.abs(V[i, 0]) < .005) & (V[i, 2] > .60 * J["pelvis"][2])]; zc = V[mid, 2].min(); top = V[i, 2].max(); f = s01(1 - (np.abs(V[i, 0]) - .006) / (.060 * k)) * s01((V[i, 2] - (zc - .035 * k)) / (.045 * k)); one = np.zeros(W.shape[1]); one[pel] = 1; W[i] = W[i] * (1 - f[:, None]) + one * f[:, None]
    # a strip of the same cloth behind the seam, from the front under the body to the back
    z = np.linspace(min(zc + .13 * k, top - .01), zc + .015 * k, 7); near = i[np.abs(V[i, 0]) < .03 * k]; row = [near[np.argsort(np.abs(V[near, 2] - a))[:16]] for a in z]; yf = np.array([V[r_, 1].min() for r_ in row]); yb = np.array([V[r_, 1].max() for r_ in row]); t = np.linspace(0, np.pi, 7)[1:-1]; ym, r = (yf[-1] + yb[-1]) / 2, (yb[-1] - yf[-1]) / 2; g = (.022 if p == "shorts" else .013) * k
    path = np.concatenate([np.c_[yf + g, z], np.c_[ym - (r - g) * np.cos(t), z[-1] - .010 * k * np.sin(t)], np.c_[yb - g, z][::-1]]); xs = np.array([-.030, 0, .030]) * k; X = np.array([[x, y, a] for y, a in path for x in xs]); R = len(path); q = np.arange(R - 1)[:, None] * 3 + np.arange(2)[None]; q = q.ravel(); T = np.concatenate([np.stack([q, q + 3, q + 1], 1), np.stack([q + 1, q + 3, q + 4], 1)]); n = vnorm(X, T); 
    if n[1, 1] > 0: T = T[:, ::-1]; n = -n
    rt = i[V[i, 0] > .002]; near = cKDTree(V[rt]).query(np.c_[np.abs(X[:, 0]) + .012, X[:, 1:]])[1]; b = len(V); nv = len(X); w = np.tile(one, (nv, 1)); m.update(V=np.concatenate([V, X]), N=np.concatenate([N, n]), U=np.concatenate([U, U[rt][near]]), W=np.concatenate([W, w]), part=np.concatenate([P, np.full(nv, "gusset")]), blink=np.concatenate([m["blink"], np.zeros((nv, 3))]), F=np.concatenate([F, T + b]), card=np.concatenate([m["card"], np.zeros(len(T), bool)])); ao = np.r_[ao, np.ones(nv)]; print("crotch at", round(zc, 3), "strip", len(T))
    return m, ao
def pike_neck(m, tex, nrm):
    """neck and chest get one skin tone that meets at the seam; the jacket no longer shows inside the fleece collar"""
    P, V, U, F, N = m["part"], m["V"], m["U"] * [AW, AH], m["F"], m["N"]; hd = P == "head"; f = F[hd[F].all(1)]; e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); key = np.round(V * 5e4).astype(int); _, inv = np.unique(key, axis=0, return_inverse=True); inv = inv.ravel(); ew = np.sort(inv[e], 1); u, ix, c = np.unique(ew, axis=0, return_index=True, return_counts=True); b = np.unique(e[ix[c == 1]]); zl = V[hd, 2].min(); b = b[V[b, 2] < zl + .10]; li = np.flatnonzero(np.isin(P, ["lining"])); dl = cKDTree(V[li]).query(V)[0]; db = cKDTree(V[b]).query(V)[0]
    nk = np.flatnonzero(hd & (db > .012) & (db < .05) & (V[:, 1] < V[b, 1].mean()) & (np.abs(V[:, 0]) < .045)); x = np.clip(U[nk].astype(int), 0, [AW - 1, AH - 1]); soft = cv2.GaussianBlur(tex, (0, 0), 6); tone = np.median(soft[x[:, 1], x[:, 0]].astype(np.float32), 0); print("neck tone", tone, len(nk), "edge", len(b)); r = np.random.default_rng(5); no = r.normal(0, 1, (AH, AW)).astype(np.float32); no = cv2.GaussianBlur(no, (0, 0), 1.0) * 9 + cv2.GaussianBlur(no, (0, 0), 7) * 45
    sh = .70 + .30 * s01(dl / .045); jag = 0
    for part, wv in (("chest", np.ones(len(V))), ("head", s01(1 - (db - .004) / .040))):
        f = F[(P[F] == part).all(1)]; f = f[wv[f].max(1) > 0]; lo = np.floor(U[f].min((0, 1))).astype(int).clip(0); hi = np.ceil(U[f].max((0, 1))).astype(int) + 2; ti, bc, _ = raster(U - lo, f, (hi[1] - lo[1], hi[0] - lo[0])); y, x = np.nonzero(ti >= 0); g = lambda q: (bc[y, x] * q[f[ti[y, x]]]).sum(1); w = g(wv); s = g(sh); y, x = y + lo[1], x + lo[0]; old = tex[y, x].astype(np.float32); skin = s01((old[:, 2] - old[:, 0] - 6) / 14) if part == "chest" else 1.; w = (w * skin)[:, None]; w = np.where(part == "chest", np.where(w > .25, 1, w), w); new = tone * s[:, None] + no[y, x][:, None]; hp = old - cv2.GaussianBlur(tex, (0, 0), 3)[y, x] if part == "head" else 0; tex[y, x] = np.clip(old * (1 - w) + (new + hp) * w, 0, 255).astype(np.uint8)
        if part == "chest": nrm[y, x] = (nrm[y, x] * (1 - w) + np.array([255, 128, 128]) * w).astype(np.uint8)
    d, i = cKDTree(V[li]).query(V); s = ((V - V[li][i]) * N[li][i]).sum(1); ax = V[b].mean(0); inner = np.isin(P, ["rim", "shirt"]) & (d < .05) & (V[:, 2] > V[li, 2].min() + .02) & (np.hypot(V[:, 0], V[:, 1] - ax[1]) < np.hypot(V[li][i][:, 0], V[li][i][:, 1] - ax[1]) + .002); m["U"][inner] = m["U"][li][i][inner]; print("inside collar", inner.sum())
def pike_shorts(tex, nrm):
    """the dark hole painted between the legs of the shorts becomes cloth, mirrored from right beside it"""
    for a in (tex, nrm):
        for x0, x1, mir in ((2184, 2244, 2244), (2656, 2700, 2656)):
            y = np.arange(1478, 1540); x = np.arange(x0, x1); src = a[np.ix_(y, 2 * mir - x)].astype(np.float32)
            if a is nrm: src[..., 2] = 255 - src[..., 2]
            wy = np.minimum(s01((y - 1478) / 10), s01((1540 - y) / 5))[:, None, None]; wx = s01(np.abs(x - mir) / 6)[None, :, None]; w = wy * wx; a[1478:1540, x0:x1] = np.clip(a[1478:1540, x0:x1] * (1 - w) + src * w, 0, 255).astype(np.uint8)
def neck_seam(m, tex, m_name):
    """the lower neck of the head takes on the tone of the skin painted inside the collar, so no line shows where they meet"""
    P, V, U, F = m["part"], m["V"], m["U"] * [AW, AH], m["F"]; soft = cv2.GaussianBlur(tex, (0, 0), 5).astype(np.float32); hd = P == "head"; at = lambda i: soft[U[i][:, 1].astype(int).clip(0, AH - 1), U[i][:, 0].astype(int).clip(0, AW - 1)]; yc = V[hd, 1].mean(); front = (np.abs(V[:, 0]) < .035) & (V[:, 1] < yc); hi = np.flatnonzero(hd & front); zl = V[hi, 2].min(); lo = hi[V[hi, 2] < zl + .012]; d, _ = cKDTree(V[lo]).query(V); o = np.flatnonzero(~hd & (d < .055) & ~np.isin(P, ["lining", "collar", "rim", "lock", "hair", "fur"])); c = at(o); sk = (c[:, 2] > c[:, 1] * 1.12) & (c[:, 0] > c[:, 2] * .52) & (c[:, 2] > 90)
    print("neck", len(lo), "chest skin points", sk.sum(), at(lo).mean(0).round(), c[sk].mean(0).round() if sk.any() else "")
    if sk.sum() < 2: return
    g = np.array(dict(zipp=(1.13, 1.11, 1.12), nova=(1.05, 1.05, 1.05))[m_name]); wv = s01(1 - (V[:, 2] - zl) / .050) * hd; f = F[hd[F].all(1)]; f = f[wv[f].max(1) > 0]; a, b = np.floor(U[f].min((0, 1))).astype(int).clip(0), np.ceil(U[f].max((0, 1))).astype(int) + 2; ti, bc, _ = raster(U - a, f, (b[1] - a[1], b[0] - a[0])); w = np.zeros(ti.shape, np.float32); q = ti >= 0; w[q] = (bc[q] * wv[f[ti[q]]]).sum(1); w = np.maximum(w, cv2.dilate(w, np.ones((5, 5))) * ~q)[..., None]; sl = (slice(a[1], b[1]), slice(a[0], b[0])); w = w[:tex[sl].shape[0], :tex[sl].shape[1]]; tex[sl] = np.clip(tex[sl] * (1 + (g - 1) * w), 0, 255).astype(np.uint8)
def hand_edges(m, tex, nrm):
    """no painted ridge where the pictures of palm and back meet: relief and dark lines fade out along the edge of each island"""
    P, U, F = m["part"], m["U"] * [AW, AH], m["F"]
    for part in ("palm", "back"):
        f = F[(P[F] == part).all(1)]
        if not len(f): continue
        a, b = np.floor(U[f].min((0, 1))).astype(int).clip(0), np.minimum(np.ceil(U[f].max((0, 1))).astype(int) + 2, [AW, AH]); g = (raster(U - a, f, (b[1] - a[1], b[0] - a[0]))[0] >= 0).astype(np.uint8); g = cv2.copyMakeBorder(cv2.morphologyEx(g, cv2.MORPH_CLOSE, np.ones((3, 3))), 1, 1, 1, 1, cv2.BORDER_CONSTANT); d = cv2.distanceTransform(g, cv2.DIST_L2, 5)[1:-1, 1:-1]; w = s01(1 - (d - 3) / 9)[..., None]; sl = (slice(a[1], b[1]), slice(a[0], b[0])); nrm[sl] = (nrm[sl] * (1 - w) + np.array([255, 128, 128]) * w).astype(np.uint8); t = tex[sl].astype(np.float32); lo = np.maximum(t, cv2.GaussianBlur(cv2.morphologyEx(tex[sl], cv2.MORPH_CLOSE, np.ones((9, 9))), (0, 0), 2)); tex[sl] = (t * (1 - .8 * w) + lo * .8 * w).astype(np.uint8)
def shoulders(m, J, name, it=14):
    """weights flow along the cloth over the shoulder, so the seam neither stands up as a shelf nor bulges when the arm hangs or rises"""
    from scipy.sparse import coo_matrix, diags
    V, W, F, P = m["V"], m["W"], m["F"], m["part"]; cl = np.isin(P, ["jacket", "sleeve", "strap", "harness", "vest"]); f = F[cl[F].all(1)]; _, inv = np.unique(np.round(V * 2e4).astype(int), axis=0, return_inverse=True); inv = inv.ravel(); n = inv.max() + 1; e = np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e = inv[np.concatenate([e, e[:, ::-1]])]; A = coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (n, n)).tocsr(); A.data[:] = 1; dg = np.asarray(A.sum(1)).ravel(); A = diags(1 / np.maximum(dg, 1)) @ A; k = J["head"][2] / 1.55; c = np.bincount(inv, minlength=n); Q = np.stack([np.bincount(inv, V[:, a], n) / c for a in range(3)], 1); X = np.stack([np.bincount(inv, W[:, a], n) / c for a in range(W.shape[1])], 1); X0 = X.copy()
    fade = np.zeros(n)
    for s in ("_l", "_r"): d = np.linalg.norm(Q - J["upperarm" + s], axis=1) / k; fade = np.maximum(fade, s01((.19 - d) / .07))
    co = np.isin(P, ["collar", "lining", "rim", "hood", "fur", "shirt", "chest", "head"]); fade *= (dg > 0) * s01((cKDTree(V[co]).query(Q)[0] / k - .008) / .045)
    for _ in range(it): X = X + (.6 * fade)[:, None] * (A @ X - X)
    on = cl & (fade[inv] > 0); W[on] = X[inv][on]; W[on] /= W[on].sum(1, keepdims=True); print("shoulder points", on.sum())
