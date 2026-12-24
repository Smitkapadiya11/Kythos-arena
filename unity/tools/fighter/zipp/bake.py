# ---------------------------------------------------------------- paint: every texel looks its colour up in the pictures
QS = np.zeros((AH, AW, 3), np.float32); QN = np.zeros((AH, AW, 3), np.float32); QP = np.full((AH, AW), -1, np.int32); QC = np.zeros((AH, AW, 2), np.float32); QR = np.full((AH, AW), -9., np.float32)
TUBE = ("sleeve", "leg", "shorts", "boot"); SEAM = ("jacket", "hair", "hairin", "tail") + TUBE
def pnorm(p, X):
    n = HN(X, p["F"])
    if p["n"] in SEAM: k = np.round(X * 20000).astype(np.int64); _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel(); s = np.stack([np.bincount(inv, n[:, c]) for c in range(3)], 1); n = unit(s[inv])
    return n
def outsign(p, X, N): c = X.reshape(-1, p["m"], 3); o = (c - c.mean(1, keepdims=True)).reshape(-1, 3); return np.sign(np.median(np.einsum("ij,ij->i", N, o)[: len(o) * 3 // 4]))
hc = np.array([0, -.03, EZ + .02])
for p in P:
    p["N"] = pnorm(p, p["V"]); X, N = p["V"], p["N"]; s = 1
    if p["n"] in TUBE: s = outsign(p, X, N)
    elif p["n"] == "lock": s = 1 if np.median(np.einsum("ij,ij->i", N, p["nlock"])) > 0 else -1
    elif p["n"] in ("tail", "band"): c_ = X.reshape(-1, p["m"], 3); s = np.median(np.einsum("ij,ij->i", N, (c_ - c_.mean(1, keepdims=True)).reshape(-1, 3)))
    elif p["n"] == "hairin": s = -np.median(np.einsum("ij,ij->i", N[:, :2], X[:, :2] - [0, -.03]))
    elif p["n"] == "hood": s = np.median(N[:, 1])
    elif p["n"] == "goggles": s = -np.median(N[:, 1])
    elif p["n"] == "gogside": s = np.median(np.einsum("ij,ij->i", N, X - p["ref3"]))
    elif "ref" in p: s = np.median(np.einsum("ij,ij->i", N[:, :2], X[:, :2] - p["ref"]))
    if s < 0: p["F"] = p["F"][:, ::-1]; p["N"] = -p["N"]
    if "nfix" in p: p["N"] = p["nfix"]
    if "nlock" in p: p["N"] = p["nlock"]
    if p["n"] in TUBE: p["SN"] = pnorm(p, p["S"]); p["SN"] = p["SN"] * outsign(p, p["S"], p["SN"])
    else: p["SN"] = p["N"].copy()
    if p["n"] == "hair": p["SN"] = unit(p["S"] - hc) * .6 + p["N"] * .4
def raster(p, ip):
    U, F = p["U"], p["F"]
    for t in F:
        a = U[t]; x0, y0 = np.floor(a.min(0)).astype(int); x1, y1 = np.ceil(a.max(0)).astype(int) + 1; e1, e2 = a[1] - a[0], a[2] - a[0]; D_ = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(D_) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1, x0:x1]; dx, dy = xx + .5 - a[0, 0], yy + .5 - a[0, 1]; u = (dx * e2[1] - dy * e2[0]) / D_; v = (dy * e1[0] - dx * e1[1]) / D_; m = (u > -.02) & (v > -.02) & (u + v < 1.02)
        if not m.any(): continue
        y, x = yy[m], xx[m]; g = (y >= 0) & (x >= 0) & (y < AH) & (x < AW); y, x = y[g], x[g]; b = np.stack([1 - u[m] - v[m], u[m], v[m]], 1)[g]
        if p["n"] == "head": ra = b @ np.hypot(p["S"][t][:, 0], p["S"][t][:, 1] - HYC); g = ra > QR[y, x]; y, x, b = y[g], x[g], b[g]; QR[y, x] = ra[g]
        QS[y, x] = b @ p["S"][t]; QN[y, x] = b @ p["SN"][t]; QP[y, x] = ip; QC[y, x] = (b @ U[t]).astype(np.float32)
for i, p in enumerate(P):
    if not p.get("skip") and not p.get("nobake") and p["n"] not in ("rim", "hem", "hairrim"): raster(p, i)
col = np.zeros((AH, AW, 3), np.float32); QN = unit(QN).astype(np.float32); kk = np.zeros((AH, AW), np.uint8)
KIND = dict(jacket=1, collar=1, hood=1, sleeve=1, shorts=1, leg=10, boot=1, goggles=8, strap=8, lining=9, tail=3, band=1, head=2, hair=3, hairin=3, eyes=4, palm=5, back=6)
def pick(im, x, y): return cv2.remap(im, x.reshape(1, -1).astype(np.float32), y.reshape(1, -1).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[0].astype(np.float32) if x.size < 32000 else np.concatenate([pick(im, x[i:i + 30000], y[i:i + 30000]) for i in range(0, x.size, 30000)])
def mix(cs, ws): w = np.stack(ws, 0) + 1e-6; return (np.stack(cs, 0) * (w / w.sum(0))[..., None]).sum(0)
def wrapt(t_): return np.concatenate([np.concatenate([t_, t_[:, ::-1]], 1), np.concatenate([t_, t_[:, ::-1]], 1)[::-1]], 0)
def tile(im, x0, y0, x1, y1): return wrapt(im[y0:y1, x0:x1])
def tpick(t_, m): y, x = np.nonzero(m); return t_[y % t_.shape[0], x % t_.shape[1]].astype(np.float32)
bodyb = sharp(body)
def bodycol(m, n_, amp):
    s, n = QS[m].copy(), QN[m]; r = EROW + (EZ - s[:, 2]) * S; s, r = FIXPOS[n_](s, r) if n_ in FIXPOS else (s, r); ix, iy = -n[:, 0] * 5, -n[:, 1] * 5; cs = CS if n_ in ("sleeve", "strap", "tail", "band") else CS2; f_ = pick(big, (CX + S * s[:, 0] + ix) * Z, r * Z); b_ = pick(bigj if n_ == "jacket" else big, (CB - S * s[:, 0] - ix) * Z, r * Z); sd = pick(big, (cs + S * s[:, 1] + iy) * Z, r * Z); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 3, np.maximum(n[:, 1], 0) ** 3, amp(s, n, r)])
SIDEAMP = dict(jacket=lambda s, n, r: np.abs(n[:, 0]) ** 9 * 8 * np.clip((r - SIDE0) / 5, 0, 1), sleeve=lambda s, n, r: np.maximum(n[:, 0], 0) ** 3 * 1.3, hood=lambda s, n, r: np.abs(n[:, 0]) ** 3 * 1.2, shorts=lambda s, n, r: np.maximum(n[:, 0], 0) ** 3 * 1.3, leg=lambda s, n, r: np.abs(n[:, 0]) ** 3 * 1.2, boot=lambda s, n, r: np.abs(n[:, 0]) ** 2 * 1.5, strap=lambda s, n, r: np.abs(n[:, 0]) ** 2 * 1.5, tail=lambda s, n, r: np.abs(n[:, 0]) ** 2 * 1.2, band=lambda s, n, r: 1.)
exec(open(HERE + "/paint.py", encoding="utf-8").read())
skinm = SKINMASK(head, mh); SK = fillsoft(head, skinm, 7); HK = spread(head, HAIRMASK(head, mh), 5)
def headcol(m, push):
    s, n = QS[m], QN[m]; r = HROW + (EZ - s[:, 2]) * HS + np.maximum(n[:, 2], 0) * push; r = np.where(r > NECKROW, NECKROW + (r - NECKROW) * .1, r); f_ = pick(SK, HX + HS * s[:, 0] - n[:, 0] * 8, r); b_ = pick(SK, HB_X - HS * s[:, 0] + n[:, 0] * 8, r); sd = pick(SK, HY + (s[:, 1] - EY) * HS - n[:, 1] * 8, r); ax_ = np.abs(n[:, 0]); front = np.clip((-s[:, 1] - FRONTY) / .025, 0, 1); lo = np.clip((r - (HROW + 220)) / 60, 0, 1); ear = np.clip((np.abs(s[:, 0]) * HS - EARX) / 8, 0, 1) * np.clip((HROW + 160 - r) / 10, 0, 1) * np.clip((r - HROW + 60) / 10, 0, 1); wS = ax_ ** 4 * (1 - .8 * front) * (1 - lo) + ear * 40; return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 3 + lo * .2 * np.clip((.02 - s[:, 1]) / .04, 0, 1), np.maximum(n[:, 1], 0) ** 3, wS + .02 * np.maximum(n[:, 2], 0)])
def haircol(m):
    s, n = QS[m], QN[m]; r = HROW + (EZ - s[:, 2]) * HS + 14; f_ = pick(HK, HX + HS * s[:, 0] - n[:, 0] * 10, r); b_ = pick(HK, HB_X - HS * s[:, 0] + n[:, 0] * 10, r); sd = pick(HK, HY + (s[:, 1] - EY) * HS - n[:, 1] * 10, r); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 3, np.maximum(n[:, 1], 0) ** 3, np.abs(n[:, 0]) ** 2])
for i, p in enumerate(P):
    m = QP == i
    if not m.any(): continue
    n_ = p["n"]; kk[m] = KIND.get(n_, 1)
    if n_ in PAINT: col[m] = PAINT[n_](m)
    elif n_ == "head": col[m] = headcol(m, 10)
    elif n_ == "hair": col[m] = haircol(m)
    elif n_ == "eyes": s = QS[m]; col[m] = pick(head, HX + HS * s[:, 0], HROW + (EZ - s[:, 2]) * HS)
    elif n_ in ("palm", "back"): col[m] = pick(SHN, QS[m][:, 0], QS[m][:, 1])
    else: col[m] = bodycol(m, n_, SIDEAMP[n_])
    if n_ in POST: col[m] = POST[n_](m, col[m])
mk = (kk > 0).astype(np.uint8); col = np.clip(col, 0, 255).astype(np.uint8)
_, l = cv2.distanceTransformWithLabels(1 - mk, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(mk); g = np.zeros(l.max() + 1, int); g[l[y, x]] = np.arange(len(y)); g = g[l]; BY, BX = y[g], x[g]; bleed = lambda im: im[BY, BX]
col = bleed(col); lum = cv2.cvtColor(col, cv2.COLOR_BGR2GRAY).astype(np.float32); kk = bleed(kk); QPb = bleed(QP); g = lambda s_: cv2.GaussianBlur(lum, (0, 0), s_)
cloth = np.isin(kk, [1, 9, 10]); h = np.where(cloth, (g(.8) - g(4)) * .55 + (g(4) - g(22)) * .75, 0) + np.where(kk == 3, (g(.7) - g(4)) * .9, 0) + np.where(np.isin(kk, [5, 6]), (g(.8) - g(6)) * .5, 0) + np.where(kk == 2, (g(.8) - g(3)) * .22, 0); h = cv2.GaussianBlur(np.clip(h, -14, 14).astype(np.float32), (0, 0), .7)
gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125); nn_ = unit(np.stack([-gx * .22, gy * .22, np.ones_like(gx)], -1)); nim = ((nn_ * .5 + .5) * 255).round().astype(np.uint8)[..., ::-1]
c = col.astype(int); B_, G_, R_ = c[..., 0], c[..., 1], c[..., 2]; skin = np.where(np.isin(kk, [2, 5, 6, 10]), np.clip((R_ - B_ - 10) / 30, 0, 1) * np.clip((lum - 45) / 40, 0, 1), 0); hr_ = np.clip(np.where(kk == 3, 1., 0) + np.where(kk == 2, np.clip((60 - lum) / 30, 0, 1), 0), 0, 1); gold = np.where(np.isin(QPb, [i for i, p in enumerate(P) if p["n"] in METALPARTS]), METAL(c, lum), 0); gold = np.where(kk == 8, .5, gold)
mat = np.stack([cv2.GaussianBlur(q.astype(np.float32), (0, 0), 1.2) for q in (hr_, gold, skin)], -1); mat[kk == 4] = 0
cv2.imwrite(OUT + "/tex.png", col); cv2.imwrite(OUT + "/nrm.png", nim); cv2.imwrite(OUT + "/mat.png", (mat * 255).astype(np.uint8)); cv2.imwrite(OUT + "/skinfill.jpg", SK)
def strands(w=1024, h=1024, seed=3):
    r_ = np.random.default_rng(seed); q = 2; W_, H_ = w * q, h * q; hp = head[HAIRMASK(head, mh) > 0].astype(np.float32); base = np.median(hp, 0) * HAIRGAIN; base = np.clip(base.mean() + (base - base.mean()) * HAIRSAT, 4, 255); rgb = np.zeros((H_, W_, 3), np.float32) + base * .8; al = np.zeros((H_, W_), np.float32); cw = W_ // 4
    for k_, (n_, clump) in enumerate(((190, 9), (95, 7), (46, 5), FURCOL or (15, 3))):
        cx_ = r_.uniform(.16, .84, clump); fur = k_ == 3 and FURCOL
        if fur: rgb[:, 3 * cw:] = 210.
        for i in range(n_):
            c0 = cx_[r_.integers(clump)]; x0_ = r_.uniform(.10, .90); t_ = np.linspace(0, 1, 40); e_ = r_.uniform(.62, 1) if k_ else r_.uniform(.8, 1); s0 = r_.uniform(0, .05); e_ = r_.uniform(.5, 1) ** .8 if fur else e_; pull = r_.uniform(.35, .85); clr = r_.uniform(.62, 1.0) if fur else 1; x_ = x0_ + (c0 - x0_) * pull * t_ ** 1.6 + .02 * np.sin(t_ * r_.uniform(3, 8) + r_.uniform(0, 6)); y_ = s0 + (e_ - s0) * t_; br = np.interp(i / n_, [0, 1], [.45, 1.25]) * r_.uniform(.8, 1.25); tint = np.array([.85, .97, 1.22]) if r_.random() < STREAK else 1.; c_ = tuple(float(z) for z in np.clip(base * br * tint + 6 * (br > 1.1), 0, 255)); wd_ = r_.uniform(5, 9) if k_ < 2 else r_.uniform(4, 7)
            if fur: v_ = np.interp(i / n_, [0, 1], [178, 240]) * r_.uniform(.94, 1.04); c_ = (v_ * .955, v_ * .98, v_); wd_ = r_.uniform(3, 6)
            for j in range(39): p_, p2 = [(int(np.clip(k_ * cw + x_[z] * cw, k_ * cw + 8, (k_ + 1) * cw - 8)), int(y_[z] * (H_ - 1))) for z in (j, j + 1)]; th_ = max(1, int(round(wd_ * (1 - (j / 39) ** 2.5 * .85)))); cv2.line(rgb, p_, p2, c_, th_, cv2.LINE_AA); cv2.line(al, p_, p2, 1., th_, cv2.LINE_AA)
    rgb, al = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA); return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 1) * 255]).astype(np.uint8)
cv2.imwrite(OUT + "/hair.png", strands())
o = 0; V, F, U, W, N, I_ = [], [], [], [], [], []
for i, p in enumerate(P): V.append(p["V"]); F.append(p["F"] + o); U.append(p["U"] / [AW, AH]); W.append(p["W"]); N.append(p["N"]); I_ += [p["n"]] * len(p["V"]); o += len(p["V"])
np.savez(OUT + "/mesh.npz", V=np.concatenate(V), F=np.concatenate(F), U=np.concatenate(U), W=np.concatenate(W), N=np.concatenate(N), part=np.array(I_), card=np.concatenate([np.full(len(p["F"]), bool(p.get("card"))) for p in P]), blink=np.concatenate([p.get("blink", np.zeros_like(p["V"])) for p in P]), names=np.array(names)); cnt = {}
for p in P: cnt[p["n"]] = cnt.get(p["n"], 0) + len(p["F"])
print("TRIS", sum(cnt.values()), cnt)
