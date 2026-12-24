# ---------------------------------------------------------------- paint: every texel looks its colour up in the pictures
QS = np.zeros((AH, AW, 3), np.float32); QN = np.zeros((AH, AW, 3), np.float32); QK = np.zeros((AH, AW), np.uint8); kinds = ["", "body", "head", "hair", "eye", "palm", "back", "sideshoe", "topshoe", "lining"]; QC = np.zeros((AH, AW, 2), np.float32); QR = np.full((AH, AW), -9., np.float32)
def pnorm(p, X):
    n = HN(X, p["F"]); 
    if p["n"] in ("jacket", "shirt", "sleeve", "leg", "hair"):                       # close the seams: equal places share a normal
        k = np.round(X * 20000).astype(np.int64); _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel(); s = np.stack([np.bincount(inv, n[:, c]) for c in range(3)], 1); n = unit(s[inv])
    return n
for p in P:
    p["N"] = pnorm(p, p["V"]); ref = {"jacket": (0, -.04), "shirt": (0, -.05), "hair": (0, -.055)}.get(p["n"])
    if p["n"] in ("sleeve", "leg"): c = p["V"].reshape(-1, 23 if p["n"] == "sleeve" else 25, 3); o = (c - c.mean(1, keepdims=True)).reshape(-1, 3); s = np.median(np.einsum("ij,ij->i", p["N"], o)[: len(o) * 3 // 4])
    elif p["n"] == "lock": s = np.median(np.einsum("ij,ij->i", p["N"], p["V"] - [0, -.055, 1.70]))
    elif ref: s = np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - ref))
    elif p["n"] == "collar": s = np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - [0, -.055]))
    elif p["n"] == "lining": s = -np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - [0, -.055]))
    elif p["n"] == "strand": s = -p["N"][:, 1].mean()
    else: s = 1
    if s < 0: p["F"] = p["F"][:, ::-1]; p["N"] = -p["N"]
    if "nfix" in p: p["N"] = p["nfix"]
    if "nlock" in p: p["N"] = p["nlock"]
    # normal in the pose of the picture
    p["SN"] = pnorm(p, p["S"]) if p["n"] in ("sleeve", "leg") else p["N"].copy()
    if p["n"] in ("sleeve", "leg"):
        w = 23 if p["n"] == "sleeve" else 25; c = p["S"].reshape(-1, w, 3); o = (c - c.mean(1, keepdims=True)).reshape(-1, 3); p["SN"] *= np.sign(np.median(np.einsum("ij,ij->i", p["SN"], o)[: len(o) * 3 // 4]))
def raster(p):
    k = kinds.index({"body": "lining" if p["n"] == "lining" else "body"}.get(p["view"], p["view"])); U, F = p["U"], p["F"]
    for t in F:
        a = U[t]; x0, y0 = np.floor(a.min(0)).astype(int); x1, y1 = np.ceil(a.max(0)).astype(int) + 1; e1, e2 = a[1] - a[0], a[2] - a[0]; D_ = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(D_) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1, x0:x1]; dx, dy = xx + .5 - a[0, 0], yy + .5 - a[0, 1]; u = (dx * e2[1] - dy * e2[0]) / D_; v = (dy * e1[0] - dx * e1[1]) / D_; m = (u > -.02) & (v > -.02) & (u + v < 1.02)
        if not m.any(): continue
        y, x = yy[m], xx[m]; g = (y >= 0) & (x >= 0) & (y < AH) & (x < AW); y, x = y[g], x[g]; b = np.stack([1 - u[m] - v[m], u[m], v[m]], 1)[g]
        if k == 2: ra = b @ np.hypot(p["S"][t][:, 0], p["S"][t][:, 1] + .06); g = ra > QR[y, x]; y, x, b = y[g], x[g], b[g]; QR[y, x] = ra[g]
        QS[y, x] = b @ p["S"][t]; QN[y, x] = b @ p["SN"][t]; QK[y, x] = k; QC[y, x] = b @ U[t]
for p in P:
    if p["n"] == "hair": p["SN"] = unit(p["S"] - [0, -.055, 1.69])
    if not p.get("skip") and not p.get("nobake") and p["n"] not in ("rim", "hem") and not p["n"].startswith("edge"): raster(p)
col = np.zeros((AH, AW, 3), np.float32); QN = unit(QN)
def pick(im, x, y): return cv2.remap(im, x.reshape(1, -1).astype(np.float32), y.reshape(1, -1).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[0].astype(np.float32) if x.size < 32000 else np.concatenate([pick(im, x[i:i + 30000], y[i:i + 30000]) for i in range(0, x.size, 30000)])
def mix(cs, ws): w = np.stack(ws, 0) + 1e-6; return (np.stack(cs, 0) * (w / w.sum(0))[..., None]).sum(0)
m = QK == 1; s, n = QS[m].copy(), QN[m]; r = (EROW + (EZ - s[:, 2]) * S); yx = np.nonzero(m); b0_ = BOX["shirt"]; sh = (yx[1] >= b0_[0]) & (yx[1] < b0_[2]) & (yx[0] >= b0_[1]) & (yx[0] < b0_[3]); q = s[:, 0] * S; q = np.clip(q, np.interp(r, [380, 410], [-38, -21]), np.interp(r, [345, 356, 410], [44, 30, 21])); s[:, 0] = np.where(sh, q / S, s[:, 0]); r = np.where(sh, np.maximum(r, np.interp(np.abs(q), [9, 16], [351, 357])), r); n = np.where(sh[:, None], np.array([0, -1., 0]), n); inx = -n[:, 0] * 5; iny = -n[:, 1] * 5
arm = np.zeros(m.sum(), bool); yx = np.nonzero(m); lim = [BOX[k] for k in ("arm", "leg")]; arm = np.any([(yx[1] >= a) & (yx[1] < c) & (yx[0] >= b) & (yx[0] < e) for a, b, c, e in lim], 0); colr = (yx[1] >= BOX["col"][0]) & (yx[1] < BOX["col"][2]) & (yx[0] >= 760) & (yx[0] < 960)
f_ = pick(big, (CX + S * s[:, 0] + inx) * Z, r * Z); b_ = pick(big, (CB - S * s[:, 0] - inx) * Z, r * Z); sd = pick(big, (CS + S * s[:, 1] + iny) * Z, r * Z); wF, wB, wS = np.maximum(-n[:, 1], 0) ** 3, np.maximum(n[:, 1], 0) ** 3, np.maximum(n[:, 0], 0) ** 3 * arm * 1.3; wS = np.where(colr, np.abs(n[:, 0]) ** 2 * 1.5, wS); wF = np.where(colr, wF * .02, wF); sx_ = CS + S * s[:, 1]; lg = arm & (yx[1] < BOX["leg"][2]); hb = np.clip((1379 - sx_) / 6, 0, 1) * lg * np.clip((930 - r) / 20, 0, 1); sd = sd * (1 - hb[:, None]) + pick(big, sx_ * Z, (936 + np.abs(936 - r) * .8) * Z) * hb[:, None]; col[m] = mix([f_, b_, sd], [wF, wB, wS])
m = QK == 9; s, n = QS[m], QN[m]; r = EROW + (EZ - s[:, 2]) * S; f_ = pick(big, (CX + S * s[:, 0]) * Z, r * Z); v = (QC[m][:, 1] - 965) / 190; yx = np.nonzero(m); wr = lambda t_: np.concatenate([np.concatenate([t_, t_[:, ::-1]], 1), np.concatenate([t_, t_[:, ::-1]], 1)[::-1]], 0); tl = wr(big[1050:1140, 6500:6700]); cl = tl[yx[0] % tl.shape[0], yx[1] % tl.shape[1]].astype(np.float32) * .8; tb_ = wr(big[1500:1600, 6500:6700]); blue = tb_[yx[0] % tb_.shape[0], yx[1] % tb_.shape[1]].astype(np.float32); kb = np.clip((.34 - v) / .02, 0, 1)[:, None]; cl = cl * (1 - kb) + blue * kb; st_ = np.exp(-((v - .37) / .006) ** 2)[:, None]; col[m] = cl * (1 - .35 * st_)
m = np.zeros_like(QK, bool); x0, y0, x1, y1 = BOX["col"]; m[y0:y1, x0:x1] = QK[y0:y1, x0:x1] > 0; yx = np.nonzero(m); v = (yx[0] - y0) / (y1 - y0); col[m] = tb_[yx[0] % tb_.shape[0], yx[1] % tb_.shape[1]].astype(np.float32) * (1 - .3 * np.exp(-((v - .10) / .008) ** 2) - .25 * np.clip((v - .75) / .25, 0, 1))[:, None]
skinm = (mh > 0) & ~((head[..., 0].astype(int) - head[..., 2]) > 8); skinm = cv2.morphologyEx(skinm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))); SK = spread(head, skinm, 7); gh = cv2.cvtColor(cv2.GaussianBlur(head, (0, 0), 3), cv2.COLOR_BGR2GRAY); hm = ((gh < 95) & (mh > 0) & (cv2.GaussianBlur(head[..., 2].astype(np.float32) - head[..., 0], (0, 0), 3) < 13)).astype(np.uint8); hm[570:] = 0; hm = cv2.morphologyEx(hm, cv2.MORPH_CLOSE, np.ones((9, 9))) & (cv2.cvtColor(head, cv2.COLOR_BGR2GRAY) < 120).astype(np.uint8); HK = spread(head, cv2.morphologyEx(hm, cv2.MORPH_OPEN, np.ones((3, 3))), 5)
def headcol(m, push, SK=SK):
    s, n = QS[m], QN[m]; r = HROW + (EZ - s[:, 2]) * HS + np.maximum(n[:, 2], 0) * push; r = np.where(r > 1010, 1010 + (r - 1010) * .1, r); f_ = pick(SK, HX + HS * s[:, 0] - n[:, 0] * 8, r); b_ = pick(SK, HB_X - HS * s[:, 0] + n[:, 0] * 8, r); sd = pick(SK, HY + (s[:, 1] + .1507) * HS - n[:, 1] * 8, r)
    if SK is HK: tp_ = np.clip((n[:, 2] - .25) / .3, 0, 1)[:, None]; sd = sd * (1 - tp_) + tp_ * pick(SK, HY + (s[:, 1] + .1507) * HS, 268 + np.abs(s[:, 0] + .012) * HS * .95 + np.maximum(0, s[:, 1] + .03) * 900); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 5 * (1 - tp_[:, 0]), np.maximum(n[:, 1], 0) ** 4 * (1 - tp_[:, 0] * .8), np.abs(n[:, 0]) ** 2 + tp_[:, 0]])
    ax_ = np.abs(n[:, 0]); front = np.clip((-s[:, 1] - .085) / .03, 0, 1); lo = np.clip((r - 770) / 60, 0, 1); wS = ax_ ** 4 * (1 - .75 * front) * (1 - lo); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 3 + lo * .2 * np.clip((.0 - s[:, 1]) / .05, 0, 1), np.maximum(n[:, 1], 0) ** 3, wS + .02 * np.maximum(n[:, 2], 0)])
m = QK == 2; col[m] = headcol(m, 10); m = QK == 3; col[m] = headcol(m, 45, HK); x0, y0, x1, y1 = BOX["lock"]; col[y0:y1, x0:x1] = cv2.resize(cv2.rotate(HK[296:392, 1190:1540], cv2.ROTATE_90_CLOCKWISE), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA); QK[y0:y1, x0:x1] = 3
m = QK == 4; s = QS[m]; col[m] = pick(SHD, HX + HS * s[:, 0], HROW + (EZ - s[:, 2]) * HS)
for k in (5, 6): m = QK == k; col[m] = pick(SHN, QS[m][:, 0], QS[m][:, 1])
raw = cv2.resize(body[1300:], None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC); m = QK == 7; s = QS[m]; col[m] = pick(raw, (1262 + (s[:, 1] + .230) / .316 * 212) * Z, (np.minimum(EROW + (EZ - s[:, 2]) * S + 9, 1453) - 1300) * Z); m = QK == 8; s = QS[m]; col[m] = pick(raw, (664 + (s[:, 0] - .202) * S * .86) * Z, (np.maximum(1441 - (s[:, 2] + .017) * S * .55 - (s[:, 1] + .23) * 200, 1384) - 1300) * Z)
mk = (QK > 0).astype(np.uint8); col = np.clip(col, 0, 255).astype(np.uint8)
def bleed(im): _, l = cv2.distanceTransformWithLabels(1 - mk, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(mk); g = np.zeros(l.max() + 1, int); g[l[y, x]] = np.arange(len(y)); g = g[l]; return im[y[g], x[g]]
col = bleed(col); lum = cv2.cvtColor(col, cv2.COLOR_BGR2GRAY).astype(np.float32); kk = bleed(QK); g = lambda s_: cv2.GaussianBlur(lum, (0, 0), s_)
cloth = np.isin(kk, [1, 7, 8, 9]) ; h = np.where(cloth, (g(.8) - g(4)) * .55 + (g(4) - g(22)) * .75, 0) + np.where(kk == 3, (g(.7) - g(4)) * .9, 0) + np.where(np.isin(kk, [5, 6]), (g(.8) - g(6)) * .5, 0) + np.where(kk == 2, (g(.8) - g(3)) * .22, 0); h = cv2.GaussianBlur(np.clip(h, -14, 14).astype(np.float32), (0, 0), .7)
gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125); nn_ = unit(np.stack([-gx * .22, gy * .22, np.ones_like(gx)], -1)); nim = ((nn_ * .5 + .5) * 255).round().astype(np.uint8)[..., ::-1]
c = col.astype(int); B_, G_, R_ = c[..., 0], c[..., 1], c[..., 2]; skin = np.where(np.isin(kk, [2, 5, 6]), np.clip((R_ - B_ - 10) / 30, 0, 1) * np.clip((lum - 45) / 40, 0, 1), 0); hr = np.where(kk == 3, 1., 0) + np.where((kk == 2), np.clip((75 - lum) / 30, 0, 1), 0); hr = np.clip(hr, 0, 1); gold = np.where(np.isin(kk, [1, 9]), np.clip((R_ - B_ - 12) / 30, 0, 1) * np.clip((lum - 70) / 40, 0, 1), 0); eye = kk == 4
mat = np.stack([cv2.GaussianBlur(q.astype(np.float32), (0, 0), 1.2) for q in (hr, gold, skin)], -1); mat[eye] = 0
cv2.imwrite(OUT + "/tex.png", col); cv2.imwrite(OUT + "/nrm.png", nim); cv2.imwrite(OUT + "/mat.png", (mat * 255).astype(np.uint8))
# strands: four columns from full to a few hairs, root at the top, colour from the head picture
def strands(w=1024, h=1024, seed=3):
    r_ = np.random.default_rng(seed); q = 2; W_, H_ = w * q, h * q; hp = head[hm > 0].astype(np.float32); base = np.median(hp, 0); base = base * .45 + base.mean() * .55; rgb = np.zeros((H_, W_, 3), np.float32) + base * .8; al = np.zeros((H_, W_), np.float32); cw = W_ // 4
    for k_, (n_, clump) in enumerate(((190, 9), (95, 7), (46, 5), (15, 3))):
        cx_ = r_.uniform(.16, .84, clump)
        for i in range(n_):
            c0 = cx_[r_.integers(clump)]; x0_ = r_.uniform(.10, .90); t_ = np.linspace(0, 1, 40); e_ = r_.uniform(.62, 1) if k_ else r_.uniform(.8, 1); s0 = r_.uniform(0, .05); pull = r_.uniform(.35, .85); x_ = x0_ + (c0 - x0_) * pull * t_ ** 1.6 + .02 * np.sin(t_ * r_.uniform(3, 8) + r_.uniform(0, 6)); y_ = s0 + (e_ - s0) * t_; br = np.interp(i / n_, [0, 1], [.45, 1.25]) * r_.uniform(.8, 1.25); c_ = tuple(float(z) for z in np.clip(base * br + 6 * (br > 1.1), 0, 255)); wd_ = r_.uniform(5, 9) if k_ < 2 else r_.uniform(4, 7)
            for j in range(39): p_, p2 = [(int(np.clip(k_ * cw + x_[z] * cw, k_ * cw + 8, (k_ + 1) * cw - 8)), int(y_[z] * (H_ - 1))) for z in (j, j + 1)]; th_ = max(1, int(round(wd_ * (1 - (j / 39) ** 2.5 * .85)))); cv2.line(rgb, p_, p2, c_, th_, cv2.LINE_AA); cv2.line(al, p_, p2, 1., th_, cv2.LINE_AA)
    rgb, al = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA); return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 1) * 255]).astype(np.uint8)
cv2.imwrite(OUT + "/hair.png", strands())
o = 0; V, F, U, W, N, I_ = [], [], [], [], [], []
for i, p in enumerate(P): V.append(p["V"]); F.append(p["F"] + o); U.append(p["U"] / [AW, AH]); W.append(p["W"]); N.append(p["N"]); I_ += [p["n"]] * len(p["V"]); o += len(p["V"])
np.savez(OUT + "/mesh.npz", V=np.concatenate(V), F=np.concatenate(F), U=np.concatenate(U), W=np.concatenate(W), N=np.concatenate(N), part=np.array(I_), card=np.concatenate([np.full(len(p["F"]), bool(p.get("card"))) for p in P]), blink=np.concatenate([p.get("blink", np.zeros_like(p["V"])) for p in P]), names=np.array(names)); cnt = {}
for p in P: cnt[p["n"]] = cnt.get(p["n"], 0) + len(p["F"])
print("TRIS", sum(cnt.values()), cnt)
