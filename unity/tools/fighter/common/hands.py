"""Better hands for every fighter, made from the finished build: one closed skin, padded palm, knuckles, slim fingers, an unfolded
picture without smeared sides, a clean glove edge, soft shadow between the fingers, and the real cuff from the hand sheet."""
import numpy as np, cv2; from scipy.spatial import cKDTree; from scipy.sparse import coo_matrix, diags; from scipy.sparse.linalg import splu; from scipy.sparse.csgraph import connected_components; from scipy import ndimage as nd
AW, AH = 3072, 2048; unit = lambda v: v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12); s01 = lambda x: (lambda t: t * t * (3 - 2 * t))(np.clip(x, 0, 1))
BOXP, BOXB = (2, 1482, 468, 2046), (472, 1482, 938, 2046)
def vnorm(v, t): n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]); r = np.zeros_like(v); [np.add.at(r, t[:, k], n) for k in range(3)]; return unit(r)
def edges(t): return np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
def adjacency(t, n): e = edges(t); a = coo_matrix((np.ones(len(e) * 2), (np.r_[e[:, 0], e[:, 1]], np.r_[e[:, 1], e[:, 0]])), (n, n)).tocsr(); a.data[:] = 1; return a
def raster(uv, tris, shape):
    """per texel: triangle number (-1 = none) and its three weights"""
    H, W = shape; ti = np.full((H, W), -1, np.int32); bc = np.zeros((H, W, 3), np.float32); n = np.zeros((H, W), np.uint8)
    for k, t in enumerate(tris):
        a, b, c = uv[t]; x0, y0 = np.floor(np.minimum(np.minimum(a, b), c) - .5).astype(int); x1, y1 = np.ceil(np.maximum(np.maximum(a, b), c) + .5).astype(int); x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H)
        de = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if x1 <= x0 or y1 <= y0 or abs(de) < 1e-9: continue
        X, Y = np.meshgrid(np.arange(x0, x1) + .5, np.arange(y0, y1) + .5); w1 = ((X - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (Y - a[1])) / de; w2 = ((b[0] - a[0]) * (Y - a[1]) - (X - a[0]) * (b[1] - a[1])) / de; w0 = 1 - w1 - w2; m = (w0 >= -.02) & (w1 >= -.02) & (w2 >= -.02); s = (slice(y0, y1), slice(x0, x1)); ti[s][m] = k; bc[s][m] = np.stack([w0, w1, w2], -1)[m]; n[s] += (w0 > .01) & (w1 > .01) & (w2 > .01)
    return ti, bc, n
def unfold(X, t, uv, it=60):
    """as rigid as possible picture of a surface patch, starting from uv (metres)"""
    n = len(X); e1 = X[t[:, 1]] - X[t[:, 0]]; e2 = X[t[:, 2]] - X[t[:, 0]]; l1 = np.linalg.norm(e1, axis=1); ax = e1 / l1[:, None]; nx = unit(np.cross(e1, e2)); ay = np.cross(nx, ax); q = np.stack([np.zeros((len(t), 2)), np.stack([l1, 0 * l1], 1), np.stack([(e2 * ax).sum(1), (e2 * ay).sum(1)], 1)], 1)
    if np.median(np.sign(np.cross(uv[t[:, 1]] - uv[t[:, 0]], uv[t[:, 2]] - uv[t[:, 0]]))) < 0: q[..., 1] *= -1
    A = []; c = np.zeros((len(t), 3))
    for k in range(3):
        a, b, o = (k + 1) % 3, (k + 2) % 3, k; u, v = q[:, a] - q[:, o], q[:, b] - q[:, o]; c[:, k] = np.clip((u * v).sum(1) / (np.abs(np.cross(u, v)) + 1e-12), .05, 8)
    i = np.concatenate([t[:, 1], t[:, 2], t[:, 0]]); j = np.concatenate([t[:, 2], t[:, 0], t[:, 1]]); w = c.T.ravel(); L = coo_matrix((np.r_[w, w, -w, -w], (np.r_[i, j, i, j], np.r_[i, j, j, i])), (n, n)).tocsc(); S = splu(L + diags(np.full(n, 1e-6)).tocsc())
    for _ in range(it):
        G = np.zeros((len(t), 2, 2))
        for k in range(3): a, b = (k + 1) % 3, (k + 2) % 3; G += c[:, k][:, None, None] * np.einsum("ni,nj->nij", uv[t[:, a]] - uv[t[:, b]], q[:, a] - q[:, b])
        U, _, Vt = np.linalg.svd(G); D = np.ones((len(t), 2)); D[:, 1] = np.sign(np.linalg.det(U @ Vt)); R = U @ (D[..., None] * Vt); rhs = np.zeros((n, 2))
        for k in range(3): a, b = (k + 1) % 3, (k + 2) % 3; f = c[:, k][:, None] * np.einsum("nij,nj->ni", R, q[:, a] - q[:, b]); np.add.at(rhs, t[:, a], f); np.add.at(rhs, t[:, b], -f)
        uv = S.solve(rhs + 1e-6 * uv)
    return uv
def refine(v, t, n, pick_, *ex):
    """splits the picked edges in the middle; new points sit on the round surface that the normals describe"""
    e = np.sort(edges(t), 1); eu, iv, cn = np.unique(e, axis=0, return_inverse=True, return_counts=True); iv = iv.ravel(); i, j = eu.T; s = pick_(i, j) & (cn == 2); id_ = np.where(s, np.cumsum(s) - 1 + len(v), -1); i, j = i[s], j[s]; d = v[j] - v[i]; pi = n[i] * (d * n[i]).sum(1)[:, None]; pj = n[j] * (d * n[j]).sum(1)[:, None]; mid = (v[i] + v[j]) / 2 + (pj - pi) / 8; m3 = id_[iv].reshape(3, -1).T; out = []
    for (a, b, c), (x, y, z) in zip(t, m3):
        k = [x >= 0, y >= 0, z >= 0]; q = sum(k)
        if q == 0: out.append((a, b, c)); continue
        if q == 3: out += [(a, x, z), (x, b, y), (z, y, c), (x, y, z)]; continue
        while not (k[0] and (q == 1 or k[1])): a, b, c, x, y, z = b, c, a, y, z, x; k = k[1:] + k[:1]
        out += [(a, x, c), (x, b, c)] if q == 1 else [(a, x, c), (x, y, c), (x, b, y)]
    return [np.concatenate([v, mid]), np.array(out)] + [np.concatenate([q, (q[i] + q[j]) / 2]) for q in ex]
def sample(im, x, y):
    x = np.float32(x).ravel(); n = len(x); w = 1024; h = -(-n // w); r = lambda q: np.resize(np.float32(q).ravel(), (h, w)); o = cv2.remap(im, r(x), r(y), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE); return o.reshape(h * w, -1)[:n][None]
def nearest(mask):
    """for every texel the row and column of the nearest texel where mask is true"""
    return nd.distance_transform_edt(~mask, return_indices=True)
def normal_map(h, k=.22): h = cv2.GaussianBlur(h.astype(np.float32), (0, 0), .7); gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125); return ((unit(np.stack([-gx * k, gy * k, np.ones_like(gx)], -1)) * .5 + .5) * 255).round().astype(np.uint8)[..., ::-1]

def hands(m, J, ao, tex, nrm, mat, full_glove=False, info=print):
    V, F, U, W, N, P = m["V"], m["F"], m["U"], m["W"], m["N"], m["part"]; names = [str(x) for x in m["names"]]; ih = np.isin(P, ["palm", "back"]); left = V[:, 0] > 0; ta = np.array([AW, AH])
    ids = np.flatnonzero(ih & left); mp = -np.ones(len(V), int); mp[ids] = np.arange(len(ids)); T = mp[F[(ih & left)[F[:, 0]]]]; v, uo, w, pt, a0 = V[ids], U[ids] * ta, W[ids], P[ids], ao[ids]; isb = pt == "back"
    # one closed skin: the palm and the back halves meet again
    e = np.sort(edges(T), 1); eu, cn = np.unique(e, axis=0, return_counts=True); bd = np.zeros(len(v), bool); bd[eu[cn == 1].ravel()] = True; pa, ba = np.flatnonzero(~isb & bd), np.flatnonzero(isb & bd); dd, ii = cKDTree(uo[pa]).query(uo[ba] - [470, 0]); dv = uo[ba] - uo[pa[ii]]; dv = dv[dd < 1]; off = np.median(dv, 0)
    flat_ = uo - np.where(isb[:, None], off, 0); B_ = np.flatnonzero(bd); pr = B_[cKDTree(flat_[B_]).query_pairs(.12, output_type="ndarray")]; pr = pr[(np.abs(w[pr[:, 0]] - w[pr[:, 1]]).max(1) < 1e-6) & (np.linalg.norm(v[pr[:, 0]] - v[pr[:, 1]], axis=1) < .0065)]; _, weld = connected_components(coo_matrix((np.ones(len(pr)), (pr[:, 0], pr[:, 1])), (len(v), len(v))), directed=False)
    us, inv = np.unique(weld, return_inverse=True); cnt_ = np.bincount(inv); mean = lambda x: np.stack([np.bincount(inv, x[:, q_]) for q_ in range(x.shape[1])], 1) / cnt_[:, None]; v2 = mean(v); a0 = np.array(nd.minimum(a0, inv, np.arange(len(us)))); fb_ = np.bincount(inv, isb) / cnt_; uo = flat_; seen = pr
    v, w, t = v2, mean(w), inv[T]; po = mean(uo); t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]; jn = [J[f"{x}_0{y}_l"] for x in ("index", "middle", "ring", "pinky") for y in (1, 2)]; sc_ = np.linalg.norm(J["middle_01_l"] - J["hand_l"]) / .095; near_ = np.min([np.linalg.norm(v - x, axis=1) / (.017 if q_ % 2 == 0 else .0115) for q_, x in enumerate(jn)], axis=0) < sc_; v, t, w, po, a0, fb_ = refine(v, t, vnorm(v, t), lambda i, j: near_[i] & near_[j] & (np.linalg.norm(v[i] - v[j], axis=1) > .0048 * sc_), w, po, a0, fb_)
    n = vnorm(v, t); A = adjacency(t, len(v)); deg = np.asarray(A.sum(1)).ravel(); sm = lambda x, k=1: x if k == 0 else sm((x + (A @ x) / (deg if x.ndim == 1 else deg[:, None])) / 2, k - 1)
    # frame of the hand
    j = lambda b: J[b + "_l"]; h0 = j("hand"); f = unit(j("middle_01") - h0); ac = j("index_01") - j("pinky_01"); ac = unit(ac - f * (ac @ f)); pn = np.cross(f, ac); pn = pn * np.sign((n[fb_ < .5] @ pn).mean()); LH = np.linalg.norm(j("middle_01") - h0); k = LH / .095; q = v - h0; a, b, c = q @ ac, q @ f, q @ pn; face = n @ pn
    # shape: pads of the palm, knuckles, slimmer middles of the finger bones, a hint of tendons
    bump = lambda p, r: np.exp(-((v - p) ** 2).sum(1) / (2 * (r * k) ** 2)); up = s01((face + .1) / .7); dn = s01((-face + .1) / .7); hand_w = sum(w[:, names.index(x)] for x in names if x == "hand_l"); d = np.zeros(len(v)); pad = lambda s, t_, r, h: h * up * np.exp(-(((a - s * k) / r[0]) ** 2 + ((b - t_ * k) / r[1]) ** 2) / (2 * k * k))
    d += pad(.026, .030, (.013, .020), .0040) + pad(-.026, .030, (.011, .024), .0032) + pad(.012, .084, (.016, .008), .0016) + pad(-.020, .078, (.014, .008), .0016) - pad(.000, .052, (.012, .016), .0014)
    for fn in ("index", "middle", "ring", "pinky"):
        p1, p2, p3 = (j(f"{fn}_0{i}") for i in (1, 2, 3)); tp = p3 + (p3 - p2) * .95; wf = np.clip(sum(w[:, names.index(f"{fn}_0{i}_l")] for i in (1, 2, 3)), 0, 1)
        d += dn * (.0018 * bump(p1 - pn * .009 * k, .0075) + .0009 * bump(p2 - pn * .006 * k, .0055) + .0005 * bump(p3 - pn * .005 * k, .0045)); s = (v - p1) @ unit(tp - p1) / np.linalg.norm(tp - p1); g = lambda x, r: np.exp(-((s - x) / r) ** 2 / 2); d += wf * k * (-.0006 * g(.30, .08) - .0006 * g(.64, .07) + .0004 * up * g(.32, .1) + .0004 * up * g(.86, .07) - .0007 * s01((s - .80) / .2) * (1 - up))
        ln = unit(p1 - h0); r = (v - h0) - ln * ((v - h0) @ ln)[:, None]; al = (v - h0) @ ln / np.linalg.norm(p1 - h0); d += dn * .0007 * k * np.exp(-(r @ np.cross(ln, pn) / (.0028 * k)) ** 2 / 2) * s01((al - .35) / .3) * (1 - s01((al - .85) / .15))
    ends = np.asarray((A @ np.ones(len(v))) > 0); e = np.sort(edges(t), 1); eu, cn = np.unique(e, axis=0, return_counts=True); rim = np.zeros(len(v), bool); rim[eu[cn == 1].ravel()] = True
    v = v + n * (sm(d, 1) * (~rim))[:, None]
    # where is glove and where is skin (R of the material picture), taken from the side that faces the picture
    def old(im, side, xy): xy = np.asarray(xy, float); return sample(im, xy[:, 0][None] + (off[0] if side else 0) - .5, xy[:, 1][None] + (off[1] if side else 0) - .5)[0].astype(float)
    sk = np.where(face > 0, old(mat, 0, po)[:, 2], old(mat, 1, po)[:, 2]) / 255; sk = s01((sm(np.where(np.abs(face) > .35, sk, np.nan_to_num(sk)), 1) - .30) / .3); hole = (b < .055 * k) & (sk > .5)
    if full_glove: sk[:] = 0
    ring = sm(sk, 1); step = np.where(sk < .5, s01((ring - .05) / .3), 0) * .0009 - np.where(sk >= .5, s01((.95 - ring) / .3), 0) * .0007; fing = b > .05 * k; v = v + n * (step * (~rim) * (fing | (a > .035 * k)))[:, None]; n = vnorm(v, t)
    # joints: a little smoother weights round the knuckles, never at the tips
    ww = sm(w, 2); mix = (.65 * s01((b - .06 * k) / (.02 * k)))[:, None]; w = w * (1 - mix) + ww * mix; w /= w.sum(1, keepdims=True)
    # cut line between palm and back, as smooth as the triangles allow
    fn = unit(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])) @ pn; lab = (sm(face, 2)[t].mean(1) + .5 * fn) > 0; ek = {}; 
    for i, tr_ in enumerate(np.sort(np.stack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]], 1), 2)):
        for e_ in tr_: ek.setdefault(tuple(e_), []).append(i)
    nb = [[] for _ in t]; [(nb[x[0]].append(x[1]), nb[x[1]].append(x[0])) for x in ek.values() if len(x) == 2]
    for _ in range(12):
        for i, z in enumerate(nb):
            if z and sum(lab[z]) * 2 != len(z) and abs(fn[i]) < .8: lab[i] = sum(lab[z]) * 2 > len(z)
    # unfold: the fingers first fanned out so that their sides find room
    fan = dict(index=9, middle=-1, ring=-11, pinky=-22, thumb=24); L2 = np.stack([a, b], 1); base = L2.copy()
    for fn_, g_ in fan.items(): p = j(fn_ + "_01") - h0; o = np.array([p @ ac, p @ f]); wf = np.clip(sum(w[:, names.index(f"{fn_}_0{i}_l")] for i in (1, 2, 3)), 0, 1); r = np.radians(-g_ * wf); x = base - o; L2 = np.where((wf > 0)[:, None], np.stack([x[:, 0] * np.cos(r) - x[:, 1] * np.sin(r), x[:, 0] * np.sin(r) + x[:, 1] * np.cos(r)], 1) + o, L2)
    out = []; seamcol = {}; charts = []; info("hand scale %.2f welded %d open edges %d" % (k, len(seen) // 2, (cn == 1).sum()))
    for side, box in ((0, BOXP), (1, BOXB)):
        ts = t[lab == (side == 0)]; u_, iv = np.unique(ts, return_inverse=True); ts = iv.reshape(-1, 3); uv = unfold(v[u_], ts, L2[u_].copy()); d0 = uv.min(0); sz = np.ptp(uv, 0); wh = np.array([box[2] - box[0], box[3] - box[1]]) - 6; s = wh / sz; s = np.minimum(s, s.min() * 1.25); px = np.stack([(uv[:, 0] - d0[0]) * s[0] + box[0] + 3 + (wh[0] - sz[0] * s[0]) / 2, box[3] - 3 - (uv[:, 1] - d0[1]) * s[1]], 1)
        loc = px - [box[0], box[1]]; ti, bc, cnt = raster(loc, ts, (box[3] - box[1], box[2] - box[0])); info("side", side, "px/mm", (s / 1000).round(2), "overlap %.1f%%" % (100 * (cnt > 1).sum() / (cnt > 0).sum())); yy, xx = np.nonzero(ti >= 0); tt = ts[ti[yy, xx]]; bb = bc[yy, xx].astype(float); at = lambda q_: np.einsum("nk,nk...->n...", bb, q_[u_][tt])
        o2 = at(po); fc = at(face) * (1 if side == 0 else -1); im = np.zeros((*ti.shape, 3), np.float32); mt = np.zeros_like(im); im[yy, xx] = old(tex, side, o2); mt[yy, xx] = old(mat, side, o2); hs = im.max(-1) - im.min(-1); bad = cv2.dilate(((im.min(-1) > 150) & (hs < 34) & (cv2.blur(im.max(-1), (25, 25)) < 135)).astype(np.uint8), np.ones((7, 7))) > 0; good = np.zeros(ti.shape, bool); good[yy, xx] = fc > .50; good &= ~bad; good = nd.binary_opening(good, iterations=2) & good
        wr_ = np.zeros(ti.shape, bool); wr_[yy, xx] = at(b) > .011 * k; good &= wr_; _, (ny, nx_) = nearest(good); Y, X = np.mgrid[:ti.shape[0], :ti.shape[1]]
        res = im[ny, nx_]; rm = mt[ny, nx_]; done = good.copy()   # mirror the good part over its edge, along the unfolded skin
        for f_ in (1., .7, .45, .25): y2, x2 = np.clip(ny + (ny - Y) * f_, 0, ti.shape[0] - 1).round().astype(int), np.clip(nx_ + (nx_ - X) * f_, 0, ti.shape[1] - 1).round().astype(int); g_ = good[y2, x2] & ~done; res[g_] = im[y2, x2][g_]; rm[g_] = mt[y2, x2][g_]; done |= g_
        fade = cv2.GaussianBlur(good.astype(np.float32), (0, 0), 1.5)[..., None]; flat = cv2.GaussianBlur(res, (0, 0), 2.2); gl_ = cv2.GaussianBlur((rm[..., 2] < 90).astype(np.float32), (0, 0), 1.5)[..., None]; far = nd.distance_transform_edt(~good); mx = cv2.GaussianBlur(np.clip(far / 4, 0, 1).astype(np.float32), (0, 0), 1.2)[..., None]
        wg = (gl_ > .5).astype(np.float32); lo_ = cv2.GaussianBlur(res * wg, (0, 0), 7) / np.maximum(cv2.GaussianBlur(wg, (0, 0), 7), .02)[..., None]; hp = res - cv2.GaussianBlur(res, (0, 0), 3); cl = np.where(good & (rm[..., 2] < 90), np.abs(hp).max(-1), 60).astype(np.float32); sc__ = cv2.blur(np.minimum(cl, 60) ** 2, (61, 61)); sc__[:31] = sc__[-31:] = 1e9; sc__[:, :31] = sc__[:, -31:] = 1e9; r_, c__ = np.array(np.unravel_index(sc__.argmin(), sc__.shape)) - 30; hp = np.clip(hp, -22, 22); tile = hp[r_:r_ + 60, c__:c__ + 60]; tile = np.concatenate([tile, tile[:, ::-1]], 1); tile = np.concatenate([tile, tile[::-1]], 0); fab = lo_ + 1.1 * tile[Y % 120, X % 120]; res = res * (1 - mx * gl_) + fab * mx * gl_; res = res * (1 - mx * (1 - gl_) * .75) + flat * mx * (1 - gl_) * .75
        charts.append(dict(box=box, u=u_, ts=ts, px=px, loc=loc, ti=ti, yx=(yy, xx), tt=tt, bb=bb, im=res, mt=rm))
    # same tone on both sides of the cut line, faded out into each side
    big = np.full((2, len(v), 3), np.nan)
    for i, c_ in enumerate(charts): bl = cv2.GaussianBlur(c_["im"], (0, 0), 5); x = np.clip(c_["loc"].round().astype(int), 0, [c_["ti"].shape[1] - 1, c_["ti"].shape[0] - 1]); big[i, c_["u"]] = bl[x[:, 1], x[:, 0]]
    sv = np.flatnonzero(~np.isnan(big[..., 0]).any(0)); sv = sv[~rim[sv]]; df = np.zeros((len(v), 3)); df[sv] = big[1, sv] - big[0, sv]; same = np.abs(df).max(1) < 200; df[~same] = 0
    for i, c_ in enumerate(charts):
        u_ = c_["u"]; Al = adjacency(c_["ts"], len(u_)); dg = np.asarray(Al.sum(1)).ravel(); fix = np.isin(u_, sv); x = np.zeros((len(u_), 3)); tg = df[u_] * (.5 if i == 0 else -.5); K = diags(dg * 1.10 + 1e-9) - Al; big_ = np.where(fix, 1e4, 0); x = splu((K + diags(big_)).tocsc()).solve(big_[:, None] * tg); cor = np.einsum("nk,nkc->nc", c_["bb"], x[c_["tt"]]); yy, xx = c_["yx"]; im = c_["im"]; im[yy, xx] += cor
        # soft shadow between fingers and in the hollow of the hand; dark line where the glove ends
        sh = np.einsum("nk,nk->n", c_["bb"], a0[u_][c_["tt"]]); S_ = np.ones(c_["ti"].shape, np.float32); S_[yy, xx] = .50 + .50 * np.clip(sh * 1.12, 0, 1); im *= S_[..., None] * np.array([1.0 , 1., 1.], np.float32) ** 1; g = cv2.GaussianBlur(np.where(np.clip(c_["mt"][..., 2], 0, 255) > 100, 1, 0).astype(np.float32), (0, 0), .8); fgm = np.zeros(c_["ti"].shape, np.float32); fgm[yy, xx] = np.einsum("nk,nk->n", c_["bb"], ((fing | (a > .036 * k)) & (b > .012 * k)).astype(float)[u_][c_["tt"]])
        if not full_glove: near = cv2.GaussianBlur(1 - g, (0, 0), 3.2); im *= (1 - .55 * np.clip(near * 1.6, 0, 1) * g * fgm)[..., None]; c_["edge"] = (1 - g) * cv2.GaussianBlur(g, (0, 0), 3) * fgm
        else: c_["edge"] = g * 0
        sharp = im + .30 * (im - cv2.GaussianBlur(im, (0, 0), 1.1)); hole_ = c_["ti"] < 0; _, (ny, nx_) = nearest(~hole_); sharp = np.clip(sharp, 0, 255)[ny, nx_]; mt = np.clip(c_["mt"], 0, 255)[ny, nx_]; mt[..., 0] = 0; b0 = c_["box"]; sl = (slice(b0[1], b0[3]), slice(b0[0], b0[2])); tex[sl] = sharp.round().astype(np.uint8); mat[sl] = mt.round().astype(np.uint8); lum = cv2.cvtColor(sharp.astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32); G = lambda s_: cv2.GaussianBlur(lum, (0, 0), s_)
        h = np.clip((G(1) - G(5)) * .26 + (G(4) - G(16)) * .16, -9, 9) + 9 * cv2.GaussianBlur(1 - g, (0, 0), 1.2) * np.clip(fgm, 0, 1) + 6 * c_["edge"][ny, nx_]; nrm[sl] = normal_map(h)
        out.append((u_, c_["ts"], c_["px"] / ta))
    # back into the mesh, the right hand is the mirrored left one
    keep = ~ih; mk = np.cumsum(keep) - 1; fk = keep[F[:, 0]]; sw = [names.index(x[:-2] + {"_l": "_r", "_r": "_l"}[x[-2:]]) if x[-2:] in ("_l", "_r") else i for i, x in enumerate(names)]; nV = {q_: [m[q_][keep]] for q_ in ("V", "U", "W", "N", "part", "blink")}; nF, nC, c0 = [mk[F[fk]]], [m["card"][fk]], keep.sum(); nao = [ao[keep]]
    for sg in (1, -1):
        for (u_, ts, uv), nm in zip(out, ("palm", "back")):
            nV["V"].append(v[u_] * [sg, 1, 1]); nV["N"].append(n[u_] * [sg, 1, 1]); nV["U"].append(uv); nV["W"].append(w[u_] if sg > 0 else w[u_][:, sw]); nV["part"].append(np.full(len(u_), nm)); nV["blink"].append(np.zeros((len(u_), 3))); nF.append((ts if sg > 0 else ts[:, ::-1]) + c0); nC.append(np.zeros(len(ts), bool)); c0 += len(u_); nao.append(a0[u_])
    o = {q_: np.concatenate(x) for q_, x in nV.items()}; o.update(F=np.concatenate(nF), card=np.concatenate(nC), names=m["names"]); return o, np.concatenate(nao), dict(f=f, ac=ac, pn=pn, h0=h0, k=k)

def cuffs(m, fr, J, tex, nrm, mat, sheet, spec, info=print):
    """the end of the sleeve painted from the hand sheet; spec: row of the atlas where the cuff starts, and for the palm and the back view (centre column, half width, top row, bottom row, +1 when the thumb is on the right)"""
    y0, views = spec; P, V, U = m["part"], m["V"], m["U"] * [AW, AH]; s = (P == "sleeve") & (V[:, 0] > 0); F = m["F"][s[m["F"][:, 0]]]; r0 = U[s, 1].min(); vs = V[s]; ys = U[s, 1]; h0, f, ac, pn = fr["h0"], None, fr["ac"], fr["pn"]; ax = unit(J["hand_l"] - J["lowerarm_l"]); out_ = m["N"] ; e = J["lowerarm_l"]
    ac = unit(ac - ax * (ac @ ax)); pn = unit(pn - ax * (pn @ ax)); pn = pn - ac * (pn @ ac); pn = unit(pn); rel = V - e; al = rel @ ax; rows = np.unique(ys.round(2)); C = {r: vs[np.abs(ys - r) < .02].mean(0) for r in rows}; vv = np.array([C[min(C, key=lambda r: abs(r - y))] if s[i] else V[i] * 0 for i, y in enumerate(U[:, 1])]); aa, bb = ((V - vv) * ac).sum(1), ((V - vv) * pn).sum(1); al = vv @ ax - e @ ax
    rk = [np.flatnonzero(s)[np.abs(ys - r) < .02].min() for r in rows]; od = np.argsort(rk); mono = [od[0]]; [mono.append(q_) for q_ in od[1:] if rows[q_] > rows[mono[-1]] and q_ in od[len(mono):len(mono) + 1]]; rows = rows[mono]; outr = np.min(np.abs(U[:, 1][:, None] - rows), axis=1) < .02; info("rings", len(od), "outer", len(rows)); sel = F[(U[F, 1] > y0 - 1).all(1) & outr[F].all(1)]; x0, y1 = 1664, 2048; ti, bc, _ = raster(U - [x0, y0], sel, (y1 - y0, 520)); yy, xx = np.nonzero(ti >= 0); t = sel[ti[yy, xx]]; b = bc[yy, xx]; g = lambda q: (b * q[t]).sum(1); a_, p_ = g(aa), g(bb); ph = np.arctan2(p_, a_); end = al[s & (U[:, 1] > y0)].max(); st = np.array([al[s][np.abs(ys - r) < .02].mean() for r in rows]); lo = np.interp(y0, rows[np.argsort(rows)], st[np.argsort(rows)]); tt = np.clip((end - g(al)) / max(end - lo, 1e-6), 0, 1); tt = .55 * tt + .45 * (y1 - 4 - y0 - yy).clip(0) / (y1 - 4 - y0)
    acc_ = []; wa = np.zeros(len(yy))
    for sgn, (cx, hw, top, bot, th) in ((1, views[0]), (-1, views[1])):
        fi = np.arcsin(np.clip(np.cos(ph), -1, 1)); w = s01((sgn * np.sin(ph) + .16) / .32); x = cx + th * hw * np.clip(fi / (np.pi / 2), -1, 1) * .90; y = top + (bot - top) * tt; col_ = sample(sheet, x[None], y[None])[0].astype(float); acc_.append((w, col_)); wa += w
    bnd = np.abs(np.sin(ph)) < .35; q_ = [np.percentile(c__.mean(1)[bnd], 70) for _, c__ in acc_]; md = np.sqrt(q_[0] * q_[1]); acc = sum(w[:, None] * c__ * np.clip(md / z_, .8, 1.25) for (w, c__), z_ in zip(acc_, q_)); c = acc / np.maximum(wa, 1e-6)[:, None]; im = np.zeros((*ti.shape, 3), np.float32); im[yy, xx] = c; al_ = np.zeros(ti.shape, np.float32); al_[yy, xx] = s01((1 - tt) / .10); _, (ny, nx_) = nearest(ti >= 0); im = im[ny, nx_]; al_ = al_[ny, nx_][..., None]; sl = (slice(y0, y1), slice(x0, x0 + 520)); lum = cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_BGR2GRAY).astype(np.float32); G = lambda q: cv2.GaussianBlur(lum, (0, 0), q); nm = normal_map(np.clip((G(.7) - G(4)) * .9 + (G(4) - G(14)) * .4, -14, 14)); tex[sl] = np.clip(tex[sl] * (1 - al_) + im * al_, 0, 255).round().astype(np.uint8); nrm[sl] = (nrm[sl] * (1 - al_) + nm * al_).round().astype(np.uint8); mat[sl] = (mat[sl] * (1 - al_)).round().astype(np.uint8); info("cuff length mm", ((end - lo) * 1000).round(1))
