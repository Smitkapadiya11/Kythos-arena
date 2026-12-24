# ---------------------------------------------------------------- paint: every texel looks its colour up in the pictures
QS = np.zeros((AH, AW, 3), np.float32); QN = np.zeros((AH, AW, 3), np.float32); QK = np.zeros((AH, AW), np.uint8); kinds = ["", "body", "head", "hair", "eye", "palm", "back", "sideshoe", "topshoe", "fabric"]; QC = np.zeros((AH, AW, 2), np.float32); QR = np.full((AH, AW), -9., np.float32)
def pnorm(p, X):
    n = HN(X, p["F"]); 
    if p["n"] in ("jacket", "shirt", "sleeve", "leg", "hair", "hood"):                       # close the seams: equal places share a normal
        k = np.round(X * 20000).astype(np.int64); _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel(); s = np.stack([np.bincount(inv, n[:, c]) for c in range(3)], 1); n = unit(s[inv])
    return n
for p in P:
    p["N"] = pnorm(p, p["V"]); rfx = {"jacket": (0, -.04), "shirt": (0, -.05), "hair": (0, -.055)}.get(p["n"])
    if p["n"] in ("sleeve", "leg"): c = p["V"].reshape(-1, 23 if p["n"] == "sleeve" else LEGN, 3); o = (c - c.mean(1, keepdims=True)).reshape(-1, 3); s = np.median(np.einsum("ij,ij->i", p["N"], o)[: len(o) * 3 // 4])
    elif p["n"] == "lock": s = np.median(np.einsum("ij,ij->i", p["N"], p["V"] - HC))
    elif rfx: s = np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - rfx))
    elif p["n"] == "collar": s = np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - [0, COLC]))
    elif p["n"] == "lining": s = -np.median(np.einsum("ij,ij->i", p["N"][:, :2], p["V"][:, :2] - [0, COLC]))
    elif p["n"] == "strand": s = -p["N"][:, 1].mean()
    else: s = 1
    if s < 0: p["F"] = p["F"][:, ::-1]; p["N"] = -p["N"]
    if "nfix" in p: p["N"] = p["nfix"]
    if "nlock" in p: p["N"] = p["nlock"]
    # normal in the pose of the picture
    p["SN"] = pnorm(p, p["S"]) if p["n"] in ("sleeve", "leg") else p["N"].copy()
    if p["n"] in ("sleeve", "leg"):
        w = 23 if p["n"] == "sleeve" else LEGN; c = p["S"].reshape(-1, w, 3); o = (c - c.mean(1, keepdims=True)).reshape(-1, 3); p["SN"] *= np.sign(np.median(np.einsum("ij,ij->i", p["SN"], o)[: len(o) * 3 // 4]))
def raster(p):
    k = kinds.index(p["view"]); U, F = p["U"], p["F"]
    for t in F:
        a = U[t]; x0, y0 = np.floor(a.min(0)).astype(int); x1, y1 = np.ceil(a.max(0)).astype(int) + 1; e1, e2 = a[1] - a[0], a[2] - a[0]; D_ = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(D_) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1, x0:x1]; dx, dy = xx + .5 - a[0, 0], yy + .5 - a[0, 1]; u = (dx * e2[1] - dy * e2[0]) / D_; v = (dy * e1[0] - dx * e1[1]) / D_; m = (u > -.02) & (v > -.02) & (u + v < 1.02)
        if not m.any(): continue
        y, x = yy[m], xx[m]; g = (y >= 0) & (x >= 0) & (y < AH) & (x < AW); y, x = y[g], x[g]; b = np.stack([1 - u[m] - v[m], u[m], v[m]], 1)[g]
        if k == 2: ra = b @ np.hypot(p["S"][t][:, 0], p["S"][t][:, 1] + .06); g = ra > QR[y, x]; y, x, b = y[g], x[g], b[g]; QR[y, x] = ra[g]
        QS[y, x] = b @ p["S"][t]; QN[y, x] = b @ p["SN"][t]; QK[y, x] = k; QC[y, x] = b @ U[t]
for p in P:
    if p["n"] == "hair": p["SN"] = unit(p["S"] - HC)
    if not p.get("skip") and not p.get("nobake") and p["n"] not in ("rim", "hem", "gusset") and not p["n"].startswith("edge"): raster(p)
col = np.zeros((AH, AW, 3), np.float32); QN = unit(QN)
def pick(im, x, y): return cv2.remap(im, x.reshape(1, -1).astype(np.float32), y.reshape(1, -1).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[0].astype(np.float32) if x.size < 32000 else np.concatenate([pick(im, x[i:i + 30000], y[i:i + 30000]) for i in range(0, x.size, 30000)])
def mix(cs, ws): w = np.stack(ws, 0) + 1e-6; return (np.stack(cs, 0) * (w / w.sum(0))[..., None]).sum(0)
m = QK == 1; s, n = QS[m].copy(), QN[m]; r = (EROW + (EZ - s[:, 2]) * S); yx = np.nonzero(m); inx = -n[:, 0] * 5; iny = -n[:, 1] * 5
inb = lambda k: (yx[1] >= BOX[k][0]) & (yx[1] < BOX[k][2]) & (yx[0] >= BOX[k][1]) & (yx[0] < BOX[k][3])
isarm, isleg, istor = inb("arm"), inb("leg"), inb("torso"); xs_ = s[:, 0] * S; e_ = HW(np.clip(r, HWT[0][0], HWT[-1][0])) + 8; xs_ = np.where(isarm & (r < ARMEDGE), np.where(xs_ < e_, np.minimum(2 * e_ - xs_, ax(r) + wd(r) * .8), xs_), xs_); sq = lambda e: np.where(isleg & (r > HEMFROM), HEMFROM + (r - HEMFROM) * (e - HEMFROM) / (LB - HEMFROM), r); rf, rb, rs_ = sq(HEMF), sq(HEMB), sq(HEMS); rs_ = np.where(istor & (r < SIDE_FROM + 8), SIDE_FROM + 8 + 60 - np.abs((SIDE_FROM + 8 - r) % 120 - 60), rs_)
sx_ = CS + S * s[:, 1] + iny; a3 = np.array(ARMSIDE, float); fi = np.arctan2(s[:, 1] * S / np.maximum(sw(r), 1), (s[:, 0] * S - ax(r)) / np.maximum(wd(r), 1)) / (np.pi / 2); q_ = np.where(np.abs(fi) > 1, np.sign(fi) * (2 - np.abs(fi)), fi); sx_ = np.where(isarm, np.interp(r, a3[:, 0], a3[:, 1]) + q_ * .88 * np.interp(r, a3[:, 0], a3[:, 2]), sx_)
c_ = CS - SIDECLAMP * S; sx_ = sx_ + np.where(istor, np.maximum(2 * c_ - 2 * sx_, 0) * np.clip((SIDE_FROM + 8 - r) / 40, 0, 1), 0); rs_ = np.where(isarm, np.where(rs_ < ARMTOP, 2 * ARMTOP - rs_, rs_), rs_); f_ = pick(big, (CX + xs_ + inx) * Z, rf * Z); b_ = pick(big, (CB - xs_ - inx) * Z, rb * Z); sd = pick(big, sx_ * Z, rs_ * Z); wF, wB = np.maximum(-n[:, 1], 0) ** 3, np.maximum(n[:, 1], 0) ** 3; u_ = np.where(isarm, np.clip((SIDEARM[1] - r) / (SIDEARM[1] - SIDEARM[0]), 0, .96), 0); wF, wB = wF * (1 - u_), wB * (1 - u_); sd = sd * (1 - (1 - SIDEGAIN) * u_)[:, None];
if globals().get("SIDETILE"):                                                 # under the arm the side picture shows only the arm: plain cloth there
    r0_, r1_, x0_, x1_ = CLOTH; t_ = big[r0_ * Z:r1_ * Z, x0_ * Z:x1_ * Z].astype(np.float32); lo_ = cv2.GaussianBlur(t_, (0, 0), 40); t_ = np.clip(t_ - lo_ + lo_.mean((0, 1)), 0, 255); t_ = np.concatenate([t_, t_[:, ::-1]], 1); t_ = np.concatenate([t_, t_[::-1]], 0); w_ = (istor * np.clip((SIDE_FROM + 45 - r) / 50, 0, 1))[:, None]; sd = sd * (1 - w_) + t_[yx[0] % t_.shape[0], yx[1] % t_.shape[1]] * .88 * w_
wS = u_ + np.maximum(n[:, 0], 0) ** 3 * (isarm | isleg) * 1.3 + np.abs(n[:, 0]) ** 3 * inb("hood") + np.abs(n[:, 0]) ** 3 * istor * np.clip((r - 345) / 30, 0, 1) * 1.6; col[m] = mix([f_, b_, sd], [wF, wB, wS])
m = QK == 9; yx = np.nonzero(m)
def tile(k): r0_, r1_, x0_, x1_ = k; t_ = big[r0_ * Z:r1_ * Z, x0_ * Z:x1_ * Z].astype(np.float32); lo_ = cv2.GaussianBlur(t_, (0, 0), 40); t_ = np.clip(t_ - lo_ + lo_.mean((0, 1)), 0, 255); t_ = np.concatenate([t_, t_[:, ::-1]], 1); t_ = np.concatenate([t_, t_[::-1]], 0); return t_[yx[0] % t_.shape[0], yx[1] % t_.shape[1]]
TC, TS = tile(CLOTH), tile(SHIRTT); vc = (yx[0] - BOX["col"][1]) / 200; vl = (yx[0] - BOX["lin"][1]) / 200; vh = (yx[0] - BOX["shirt"][1]) / (BOX["shirt"][3] - BOX["shirt"][1]); cl = TC.copy()
cl = np.where(inb("col")[:, None], TC * (1 - .32 * np.exp(-((vc - .11) / .010) ** 2) - .25 * np.clip((vc - .75) / .25, 0, 1))[:, None], cl); cl = np.where(inb("lin")[:, None], np.where((vl < .16)[:, None], TC * .92, TC * np.array(LINING)) * (1 - .4 * np.exp(-((vl - .17) / .010) ** 2) - .35 * np.clip((vl - .5) / .5, 0, 1))[:, None], cl); cl = np.where(inb("shirt")[:, None], TS * (1 - .35 * np.exp(-((vh - .11) / .010) ** 2) - .12 * (vh < .1))[:, None], cl)
if EXTRA: cl = EXTRAPAINT(cl, inb, yx, tile)
col[m] = cl

skinm = (mh > 0) & ~SKINOUT(head, np.arange(head.shape[0])[:, None]); skinm = cv2.morphologyEx(skinm.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3))); SK = spread(head, skinm, 7); gh = cv2.cvtColor(cv2.GaussianBlur(head, (0, 0), 3), cv2.COLOR_BGR2GRAY); hm = ((gh < HMAX) & (mh > 0) & (cv2.GaussianBlur(head[..., 2].astype(np.float32) - head[..., 0], (0, 0), 3) < HSAT)).astype(np.uint8); hm[570:] = 0; hm = cv2.morphologyEx(hm, cv2.MORPH_CLOSE, np.ones((9, 9))) & (cv2.cvtColor(head, cv2.COLOR_BGR2GRAY) < HMAX + 12).astype(np.uint8); HK = spread(head, cv2.morphologyEx(hm, cv2.MORPH_OPEN, np.ones((3, 3))), 5)
def headcol(m, push, SK=SK):
    s, n = QS[m], QN[m]; r = HROW + (EZ - s[:, 2]) * HS + np.maximum(n[:, 2], 0) * push; r = np.where(r > SKMAX, SKMAX + (r - SKMAX) * .1, r); f_ = pick(SK, HX + HS * s[:, 0] - n[:, 0] * 8, r); b_ = pick(SK, HB_X - HS * s[:, 0] + n[:, 0] * 8, r); sd = pick(SK, HY + (s[:, 1] - EYF) * HS - n[:, 1] * 8, r)
    if SK is HK: tp_ = np.clip((n[:, 2] - .25) / .3, 0, 1)[:, None]; sd = sd * (1 - tp_) + tp_ * pick(SK, HY + (s[:, 1] - EYF) * HS, TOP + 32 + np.abs(s[:, 0] + .012) * HS * .95 + np.maximum(0, s[:, 1] + .03) * 900); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 5 * (1 - tp_[:, 0]), np.maximum(n[:, 1], 0) ** 4 * (1 - tp_[:, 0] * .8), np.abs(n[:, 0]) ** 2 + tp_[:, 0]])
    ax_ = np.abs(n[:, 0]); front = np.clip((-s[:, 1] - SIDEY) / .03, 0, 1); lo = np.clip((r - LOWF[0]) / (LOWF[1] - LOWF[0]), 0, 1); wS = ax_ ** 2.6 * (1 - .75 * front) * (1 - lo); return mix([f_, b_, sd], [np.maximum(-n[:, 1], 0) ** 4 + lo * .2 * np.clip((.0 - s[:, 1]) / .05, 0, 1), np.maximum(n[:, 1], 0) ** 3, wS + .02 * np.maximum(n[:, 2], 0)])
m = QK == 2; col[m] = headcol(m, 10); m = QK == 3; hc_ = headcol(m, 45, HK); hb_ = np.median(head[hm > 0], 0).astype(float); lh_ = hc_.mean(1); lh_ = hb_.mean() * np.clip(lh_ / hb_.mean(), .45, 1.5) ** .8; col[m] = lh_[:, None] * hb_ / hb_.mean(); x0, y0, x1, y1 = BOX["lock"]; col[y0:y1, x0:x1] = cv2.resize(cv2.rotate(HK[LOCKPIC[0]:LOCKPIC[1], LOCKPIC[2]:LOCKPIC[3]], cv2.ROTATE_90_CLOCKWISE), (x1 - x0, y1 - y0), interpolation=cv2.INTER_AREA); QK[y0:y1, x0:x1] = 3
m = QK == 4; s = QS[m]; col[m] = pick(SHD, HX + HS * s[:, 0], HROW + (EZ - s[:, 2]) * HS)
for k in (5, 6): m = QK == k; col[m] = pick(SHN, QS[m][:, 0], QS[m][:, 1])
raw = cv2.resize(SB[1300:], None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC); b_ = SHPIC; m = QK == 7; s = QS[m]; col[m] = pick(raw, (b_["x0"] + 2 + (s[:, 1] - SHY0) / SHLEN * (b_["x1"] - b_["x0"] - 4)) * Z, (b_["r0"] + (SZ1 - s[:, 2]) / (SZ1 - SZ0) * (b_["r1"] - b_["r0"]) - 1300) * Z); m = QK == 8; s = QS[m]; t_ = b_["top"]; col[m] = pick(raw, (t_[0] + (s[:, 0] - SHX) * S * .80) * Z, ((lambda a_, z_, w_: a_ * (1 - w_) + z_ * w_)(np.interp((s[:, 1] - SHY0) / SHLEN, [0, .10, .55, 1], [t_[1] - 14, t_[1] - 38, t_[2], t_[2] - 2]), b_["r0"] + (SZ1 - s[:, 2]) / (SZ1 - SZ0) * (b_["r1"] - b_["r0"]), sstep(.35, .55, (s[:, 1] - SHY0) / SHLEN) * sstep(.075, .10, s[:, 2])) - 1300) * Z)
mk = (QK > 0).astype(np.uint8); col = np.clip(col, 0, 255).astype(np.uint8)
def bleed(im): _, l = cv2.distanceTransformWithLabels(1 - mk, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(mk); g = np.zeros(l.max() + 1, int); g[l[y, x]] = np.arange(len(y)); g = g[l]; return im[y[g], x[g]]
col = bleed(col); lum = cv2.cvtColor(col, cv2.COLOR_BGR2GRAY).astype(np.float32); kk = bleed(QK); g = lambda s_: cv2.GaussianBlur(lum, (0, 0), s_)
cloth = np.isin(kk, [1, 7, 8, 9]) ; h = np.where(cloth, (g(.8) - g(4)) * .55 + (g(4) - g(22)) * .75, 0) + np.where(kk == 3, (g(.7) - g(4)) * .9, 0) + np.where(np.isin(kk, [5, 6]), (g(.8) - g(6)) * .5, 0) + np.where(kk == 2, (g(.8) - g(3)) * .22, 0); h = cv2.GaussianBlur(np.clip(h, -14, 14).astype(np.float32), (0, 0), .7)
gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125); nn_ = unit(np.stack([-gx * .22, gy * .22, np.ones_like(gx)], -1)); nim = ((nn_ * .5 + .5) * 255).round().astype(np.uint8)[..., ::-1]
c = col.astype(int); B_, G_, R_ = c[..., 0], c[..., 1], c[..., 2]; skin = np.where(np.isin(kk, [2, 5, 6]), np.clip((R_ - B_ - 10) / 30, 0, 1) * np.clip((lum - 45) / 40, 0, 1), 0); hr = np.where(kk == 3, 1., 0) + np.where((kk == 2), np.clip((75 - lum) / 30, 0, 1), 0); hr = np.clip(hr, 0, 1); rw = bleed(EROW + (EZ - QS[..., 2]) * S); xw = np.abs(bleed(QS[..., 0]) * S); gold = np.where((kk == 1) & (xw < 7) & (rw > ZIPROWS[0]) & (rw < ZIPROWS[1]) & (bleed(QN[..., 1]) < -.5), np.clip((lum - 60) / 50, 0, .8), 0); xk = np.arange(AW)[None]; yk = np.arange(AH)[:, None]; skin = np.where((kk == 1) & (xk >= BOX["arm"][0]) & (xk < BOX["arm"][2]) & (yk >= BOX["arm"][1]) & (rw > SKINARM[0]) & (rw < SKINARM[1]), np.clip((R_ - B_ - 20) / 30, 0, 1), skin); eye = kk == 4
mat = np.stack([cv2.GaussianBlur(q.astype(np.float32), (0, 0), 1.2) for q in (hr, gold, skin)], -1); mat[eye] = 0
cv2.imwrite(OUT + "/tex.png", col); cv2.imwrite(OUT + "/nrm.png", nim); cv2.imwrite(OUT + "/mat.png", (mat * 255).astype(np.uint8))
# strands: four columns from full to a few hairs, root at the top, colour from the head picture
def strands(w=1024, h=1024, seed=3):
    r_ = np.random.default_rng(seed); q = 2; W_, H_ = w * q, h * q; hp = head[hm > 0].astype(np.float32); base = np.median(hp, 0); base = base * .45 + base.mean() * .55; gry = globals().get("CARDS", {}).get("grey", 0); rgb = np.zeros((H_, W_, 3), np.float32) + base * .8; al = np.zeros((H_, W_), np.float32); cw = W_ // 4
    for k_, (n_, clump) in enumerate(((190, 9), (95, 7), (46, 5), (15, 3))):
        cx_ = r_.uniform(.16, .84, clump)
        for i in range(n_):
            c0 = cx_[r_.integers(clump)]; x0_ = r_.uniform(.10, .90); t_ = np.linspace(0, 1, 40); e_ = r_.uniform(.62, 1) if k_ else r_.uniform(.8, 1); s0 = r_.uniform(0, .05); pull = r_.uniform(.35, .85); x_ = x0_ + (c0 - x0_) * pull * t_ ** 1.6 + .02 * np.sin(t_ * r_.uniform(3, 8) + r_.uniform(0, 6)); y_ = s0 + (e_ - s0) * t_; br = np.interp(i / n_, [0, 1], [.45, 1.25]) * r_.uniform(.8, 1.25); br = br * (1.9 if r_.random() < gry * .45 else 1); c_ = tuple(float(z) for z in np.clip(base * br + 6 * (br > 1.1), 0, 255)); wd_ = r_.uniform(5, 9) if k_ < 2 else r_.uniform(4, 7)
            for j in range(39): p_, p2 = [(int(np.clip(k_ * cw + x_[z] * cw, k_ * cw + 8, (k_ + 1) * cw - 8)), int(y_[z] * (H_ - 1))) for z in (j, j + 1)]; th_ = max(1, int(round(wd_ * (1 - (j / 39) ** 2.5 * .85)))); cv2.line(rgb, p_, p2, c_, th_, cv2.LINE_AA); cv2.line(al, p_, p2, 1., th_, cv2.LINE_AA)
    rgb, al = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA); return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 1) * 255]).astype(np.uint8)
cv2.imwrite(OUT + "/hair.png", strands())
o = 0; V, F, U, W, N, I_ = [], [], [], [], [], []
for i, p in enumerate(P): V.append(p["V"]); F.append(p["F"] + o); U.append(p["U"] / [AW, AH]); W.append(p["W"]); N.append(p["N"]); I_ += [p["n"]] * len(p["V"]); o += len(p["V"])
np.savez(OUT + "/mesh.npz", V=np.concatenate(V), F=np.concatenate(F), U=np.concatenate(U), W=np.concatenate(W), N=np.concatenate(N), part=np.array(I_), card=np.concatenate([np.full(len(p["F"]), bool(p.get("card"))) for p in P]), blink=np.concatenate([p.get("blink", np.zeros_like(p["V"])) for p in P]), names=np.array(names)); cnt = {}
for p in P: cnt[p["n"]] = cnt.get(p["n"], 0) + len(p["F"])
print("TRIS", sum(cnt.values()), cnt)
