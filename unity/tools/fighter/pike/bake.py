# ---------------------------------------------------------------- paint: every texel looks its colour up in the pictures
kinds = ["", "jacket", "head", "hair", "eye", "palm", "back", "sleeve", "leg", "shorts", "boot", "pouch", "chest", "waist", "collar", "lining"]; KI = {k: i for i, k in enumerate(kinds)}
QS = np.zeros((AH, AW, 3), np.float32); QN = np.zeros((AH, AW, 3), np.float32); QK = np.zeros((AH, AW), np.uint8); QC = np.zeros((AH, AW, 2), np.float32); QR = np.full((AH, AW), -9., np.float32)
RW = {"jacket": M, "chest": m2, "waist": m2, "sleeve": 23, "leg": 25, "shorts": 25, "pouch": 24, "boot": mb_}
def pnorm(p, X):
    n = HN(X, p["F"])
    if p["n"] in RW or p["n"] == "hair":                       # close the seams: equal places share a normal
        k = np.round(X * 20000).astype(np.int64); _, inv = np.unique(k, axis=0, return_inverse=True); inv = inv.ravel(); s = np.stack([np.bincount(inv, n[:, c]) for c in range(3)], 1); n = unit(s[inv])
    return n
def outward(p, X, n):
    if p["n"] in RW: c = X.reshape(-1, RW[p["n"]], 3); o = c - ((c.max(1, keepdims=True) + c.min(1, keepdims=True)) / 2); o[..., 2] = 0 if p["n"] != "sleeve" else o[..., 2]; k = len(c); lo, hi = (k // 4, 3 * k // 4 + 1); return np.median((n.reshape(c.shape) * o).sum(-1)[lo:hi])
    if p["n"] == "hair": return np.median(np.einsum("ij,ij->i", n, X - [0, -.02, 1.60])[: 61 * 11])
    return None
for p in P:
    p["N"] = pnorm(p, p["V"]); s = outward(p, p["V"], p["N"])
    if s is None: s = 1
    if p['n'] == 'hair': s_hair = s
    if p['n'] == 'hairin': s = s_hair
    if p["n"] == "lock": s = np.median(np.einsum("ij,ij->i", p["N"], p["V"] - [0, -.02, 1.60]))
    elif p["n"] == "collar": s = p["N"][:, 2].sum()
    elif p["n"] == "lining": s = -p["N"][:, 2].sum()
    elif p["n"] == "rim": s = np.einsum("ij,ij->", p["N"], np.concatenate([p["rimdir"]] * 2))
    elif p["n"] == "hem": s = -p["N"][:, 2].sum()
    elif p["n"].startswith("edge"): s = 1 if (p["N"][:, 0] * (1 if p["n"] == "edge1" or p["n"] == "edge%d" % (M - 1) else 1)).mean() * (-np.sign(p["V"][:5, 0].mean())) > 0 else -1
    if s < 0: p["F"] = p["F"][:, ::-1]; p["N"] = -p["N"]
    if "nfix" in p: p["N"] = p["nfix"]
    if "nlock" in p: p["N"] = p["nlock"]
    p["SN"] = p["N"].copy()                                                    # normal in the pose of the picture
    if p["n"] in ("sleeve", "leg", "shorts", "boot", "pouch"): p["SN"] = pnorm(p, p["S"]); p["SN"] *= np.sign(outward(p, p["S"], p["SN"]))
def raster(p):
    k = KI[p["view"]]; U, F = p["U"], p["F"]
    for t in F:
        a = U[t]; x0, y0 = np.floor(a.min(0)).astype(int); x1, y1 = np.ceil(a.max(0)).astype(int) + 1; e1, e2 = a[1] - a[0], a[2] - a[0]; D_ = e1[0] * e2[1] - e1[1] * e2[0]
        if abs(D_) < 1e-9: continue
        yy, xx = np.mgrid[y0:y1, x0:x1]; dx, dy = xx + .5 - a[0, 0], yy + .5 - a[0, 1]; u = (dx * e2[1] - dy * e2[0]) / D_; v = (dy * e1[0] - dx * e1[1]) / D_; m = (u > -.02) & (v > -.02) & (u + v < 1.02)
        if not m.any(): continue
        y, x = yy[m], xx[m]; g = (y >= 0) & (x >= 0) & (y < AH) & (x < AW); y, x = y[g], x[g]; b = np.stack([1 - u[m] - v[m], u[m], v[m]], 1)[g]
        if k == 2: ra = b @ np.hypot(p["S"][t][:, 0], p["S"][t][:, 1] - AXY(p["S"][t][:, 2])); g = ra > QR[y, x]; y, x, b = y[g], x[g], b[g]; QR[y, x] = ra[g]
        QS[y, x] = b @ p["S"][t]; QN[y, x] = b @ p["SN"][t]; QK[y, x] = k; QC[y, x] = b @ U[t]
for p in P:
    if p["n"] == "hair": p["SN"] = unit(p["S"] - [0, -.02, 1.58])
    if not p.get("skip") and not p.get("nobake") and p["n"] not in ("rim", "hem") and not p["n"].startswith("edge"): raster(p)
col = np.zeros((AH, AW, 3), np.float32); QN = unit(QN)
def pick(im, x, y): return (lambda o: o if im.ndim == 3 else o.ravel())(cv2.remap(im, x.reshape(1, -1).astype(np.float32), y.reshape(1, -1).astype(np.float32), cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)[0].astype(np.float32)) if x.size < 32000 else np.concatenate([pick(im, x[i:i + 30000], y[i:i + 30000]) for i in range(0, x.size, 30000)])
def _p(): pass
def mix(cs, ws): w = np.stack(ws, 0) + 1e-6; return (np.stack(cs, 0) * (w / w.sum(0))[..., None]).sum(0)
def three(k, im, cs, wf=1., wb=1., ws=1., pw=3, inset=5, rlo=0, rhi=9999, top=None, xmax=None, shift=0.):
    m = QK == KI[k]; s, n = QS[m], QN[m]; r = np.clip(EROW + (EZ - s[:, 2]) * S, rlo(n) if callable(rlo) else rlo, rhi); x = S * s[:, 0]; inx, iny = -n[:, 0] * inset, -n[:, 1] * inset; ny, nx = n[:, 1], n[:, 0]
    if xmax is not None: lim_ = xmax(r); xf = np.clip(x + inx, -lim_, lim_)
    else: xf = x + inx
    f_ = pick(im, (CX + shift + xf) * Z, r * Z); b_ = pick(im, (CB - xf) * Z, r * Z); sd = pick(im, (cs + S * s[:, 1] + iny) * Z, r * Z); up = np.maximum(n[:, 2], 0) ** 2 * (wf if top == "front" else 0)
    col[m] = mix([f_, b_, sd], [np.maximum(-ny, 0) ** pw * wf + up, np.maximum(ny, 0) ** pw * wb, np.abs(nx) ** pw * ws])
three("jacket", bigred, CS4, ws=.8, xmax=lambda r: HW(r) - 5); three("sleeve", bigred, CS, ws=1.3, rhi=777); three("shorts", big, CS4, ws=1.2, rlo=lambda n: 700 - 12 * n[:, 1], rhi=873, shift=6.5, xmax=lambda r: np.interp(r, [712, 735, 745, 836, 842, 884], [122, 122, 122, 124, 143, 146])); three("leg", bigskin, CS4, ws=1.2, inset=8); three("boot", bigboot, CS4, ws=1.1, inset=3, top="front", rhi=1451, rlo=lambda n: 1268 + 26 * np.clip(n[:, 1] * 1.2 + 1, 0, 1)); three("pouch", big, CS4, ws=1.6, inset=6); three("waist", bigskin, CS4, ws=.8, rlo=677, rhi=704); three("collar", bigfl, CS, ws=.9, top="front", inset=2)
m = QK == KI["collar"]; s = QS[m]; n = QN[m]; fd = cv2.distanceTransform(1 - cv2.erode(fleece, np.ones((3, 3))), cv2.DIST_L2, 5); r = EROW + (EZ - s[:, 2]) * S; x = CX + S * s[:, 0]; tri_ = lambda v, a, w: a + np.abs((v % (2 * w)) - w); tile = pick(bigfl, tri_(x * 1.0 + 3 * r * 0, 268, 36) * Z, tri_(r + s[:, 1] * S * .8, 352, 34) * Z); front_ = (n[:, 1] < .25) & (s[:, 1] < .02); dd = np.where(front_, pick(fd.astype(np.float32), x, r), 9.); k_ = np.clip((dd - 1) / 4, 0, 1)[:, None]; col[m] = col[m] * (1 - k_) + tile * k_
# under the pouch the side picture would show the pouch twice: plain cloth there
m = QK == KI["shorts"]; s, n = QS[m], QN[m]; r = EROW + (EZ - s[:, 2]) * S; sx_ = CS4 + S * s[:, 1]; hide = (np.abs(n[:, 0]) > .5) & (np.abs(sx_ - 2431) < 46) & (r > 738) & (r < 842); c_ = pick(big, (2486 + (sx_ - 2431) * .25) * Z, r * Z); q = col[m]; q[hide] = c_[hide]; col[m] = q
m = QK == KI["chest"]; s = QS[m]; r = np.maximum(EROW + (EZ - s[:, 2]) * S, 374); w_ = np.interp(r, [352, 380, 400, 420, 440, 452], [24, 24, 17, 9, 5, 3]); col[m] = pick(np.where(np.arange(big.shape[0])[:, None, None] < 442 * Z, bigskin, big).astype(np.uint8), (CX - 1 + np.clip(s[:, 0] * S, -w_, w_)) * Z, np.minimum(r, 453) * Z)
m = QK == KI["lining"]; col[m] = pick(bigfl, np.full(m.sum(), 285.) * Z + (np.nonzero(m)[1] % 90), 365. * Z + (np.nonzero(m)[0] % 60)) * .8
sk0 = head.astype(np.float32); lumh = cv2.cvtColor(cv2.GaussianBlur(head, (0, 0), 2), cv2.COLOR_BGR2GRAY).astype(np.float32); warm = cv2.GaussianBlur(sk0[..., 2] - sk0[..., 0], (0, 0), 2)
skinm = ((mh > 0) & (warm > 34) & (lumh > 48)).astype(np.uint8); skinm = cv2.morphologyEx(skinm, cv2.MORPH_OPEN, np.ones((5, 5))); face = np.zeros_like(skinm); cv2.fillPoly(face, [np.array([(300, 560), (330, 505), (385, 462), (450, 458), (520, 490), (570, 560), (592, 640), (590, 740), (570, 830), (510, 900), (390, 900), (330, 830), (300, 740), (290, 640)])], 1); cv2.fillPoly(face, [np.array([(1040, 560), (1110, 560), (1190, 600), (1225, 690), (1200, 860), (1060, 900), (1040, 740)])], 1); skinm |= face & (mh > 0).astype(np.uint8); SK = spread(head, skinm, 5)
hm = ((lumh < 74) & (mh > 0) & (warm < 30)).astype(np.uint8); hm[930:] = 0; hm = cv2.morphologyEx(hm, cv2.MORPH_CLOSE, np.ones((7, 7))); hm = cv2.erode(cv2.morphologyEx(hm, cv2.MORPH_OPEN, np.ones((9, 9))), np.ones((5, 5))); hm[cv2.dilate(face, np.ones((9, 9))) > 0] = 0; HK = spread(head, hm, 3); cv2.imwrite(OUT + '/hk.jpg', np.vstack([cv2.resize(HK, None, fx=.4, fy=.4), cv2.resize(col[920:1480, :1024].astype(np.uint8) * 0, (1088, 10))]))
m = QK == KI["head"]; s, n = QS[m], QN[m]; r = HROW + (EZ - s[:, 2]) * HS + np.maximum(n[:, 2], 0) * 10; r = np.where(r > 1000, 1000 + (r - 1000) * .1, r); elim = np.interp(r, [500, 560, 680, 740, 800, 850, 880, 910, 935, 1000], [138, 150, 158, 156, 138, 116, 92, 62, 80, 105]); f_ = pick(SK, HX + np.clip(HS * s[:, 0] - n[:, 0] * 8, -elim, elim), r); b_ = pick(SK, HB_X - HS * s[:, 0] + n[:, 0] * 8, np.maximum(r, 940)); sd = pick(SK, HY + (s[:, 1] - YE) * HS - n[:, 1] * 8, r)
tt_ = np.abs(s[:, 0]) * HS / elim; tt_ = np.where((s[:, 0] > 0) & (r > 590), tt_ + .22 * np.clip((tt_ - .3) / .2, 0, 1), tt_); fs = (1 - sm(.70, .97, tt_)) * (s[:, 1] < .0)
for sg in (1, -1):                                                         # side picture takes the tone of the front picture where they meet
    q = (s[:, 0] * sg > 0) & (s[:, 1] < -.03) & (tt_ > .70) & (tt_ < .92); rb = np.arange(560, 960, 20); g_ = []
    for r_ in rb: k = q & (np.abs(r - r_) < 25); g_.append(np.median(f_[k], 0) / np.maximum(np.median(sd[k], 0), 1) if k.sum() > 50 else np.full(3, np.nan))
    g_ = np.array(g_); ok = ~np.isnan(g_[:, 0]); g_ = np.stack([smooth(np.interp(rb, rb[ok], g_[ok, c]), 2) for c in range(3)], 1); print("cheek tone", g_[::5].round(2).tolist()); k = s[:, 0] * sg > 0; gg = np.clip(np.stack([np.interp(r[k], rb, g_[:, c]) for c in range(3)], 1), .5, 1.5); sd[k] = sd[k] * gg 
col[m] = mix([f_, b_, sd], [fs, np.where(s[:, 1] > -.01, np.maximum(n[:, 1], 0) ** 3, 0), (1 - fs) * np.maximum(np.abs(n[:, 0]), .1)])
hc = np.median(head[hm > 0], 0); scalp = np.clip((np.interp(np.abs(s[:, 0]), [0, .035, .06, .075], [462, 480, 530, 640]) - r) / 14, 0, 1) * (s[:, 1] < -.03) + (s[:, 1] >= -.03) * np.clip((890 - r) / 20, 0, 1) * np.clip((s[:, 1] + .03) / .01, 0, 1); col[m] = col[m] * (1 - scalp[:, None]) + hc * .8 * scalp[:, None]
m = QK == KI["hair"]; s, n = QS[m], QN[m]; r = np.clip(HROW + (EZ - s[:, 2]) * HS, 290, 890); f_ = pick(HK, HX + HS * s[:, 0] * .94, r); b_ = pick(HK, HB_X - HS * s[:, 0] * .94, r); sd = pick(HK, HY + ((s[:, 1] - YE) * HS - 270) * .92 + 270, r); tp_ = pick(HK, 1380 + s[:, 0] * HS * .8, 560 + s[:, 1] * HS * .8); inner = np.clip((QC[m][:, 1] - (920 + 560 * .91)) / 10, 0, 1)[:, None]; col[m] = mix([f_, b_, sd, tp_], [np.maximum(-n[:, 1], 0) ** 4, np.maximum(n[:, 1], 0) ** 4, np.abs(n[:, 0]) ** 4, np.maximum(n[:, 2], 0) ** 4 * 2]) * (1 - inner) + hc * .45 * inner; q = col[m]; q = (q @ np.array([.11, .59, .3]))[:, None] * hc / (hc @ np.array([.11, .59, .3])) * [.96, 1, 1.05]; col[m] = q
x0, y0, x1, y1 = BOX["lock"]; col[y0:y1, x0:x1] = hc; QK[y0:y1, x0:x1] = 3
m = QK == KI["eye"]; s = QS[m]; col[m] = pick(head, HX + HS * s[:, 0], HROW + (EZ - s[:, 2]) * HS)
for k in (5, 6): m = QK == k; col[m] = pick(SHN, QS[m][:, 0], QS[m][:, 1])
# the strong shine of the photo light is softened, the game adds its own
m = QK == KI["head"]; q = col[m]; L_ = q @ np.array([.11, .59, .3]); L2_ = np.where(L_ > 128, 128 + (L_ - 128) * .45, L_); hue = np.median(q[(L_ > 95) & (L_ < 135)], 0); hue = hue / (hue @ np.array([.11, .59, .3])); k_ = np.clip((L_ - 120) / 60, 0, .6)[:, None]; lips = (q[:, 2] - q[:, 1] < .33 * q[:, 2])[:, None] * 1.; q = q * (L2_ / np.maximum(L_, 1))[:, None]; col[m] = q * (1 - k_ * lips) + hue * L2_[:, None] * k_ * lips
# neck and chest come from two pictures: same tone where they meet
mc, mh_ = QK == KI["chest"], QK == KI["head"]; zc = QS[..., 2]; zt = 1.366; near_ = np.abs(QS[..., 0]) < .025; a_ = np.median(col[mc & near_ & (np.abs(zc - zt) < .010)], 0); b_ = np.median(col[mh_ & near_ & (np.abs(zc - 1.392) < .010) & (QS[..., 1] < -.03)], 0); print("neck tone", zt, a_, b_); g_ = 1 + (np.clip(b_ / a_, .6, 1.6) - 1) * .4; col[mc] = col[mc] * (1 + (g_ - 1) * np.clip((zc[mc] - zt + .06) / .05, 0, 1)[:, None])
mk = (QK > 0).astype(np.uint8); col = np.clip(col, 0, 255).astype(np.uint8)
def bleed(im): _, l = cv2.distanceTransformWithLabels(1 - mk, cv2.DIST_L2, 3, labelType=cv2.DIST_LABEL_PIXEL); y, x = np.nonzero(mk); g = np.zeros(l.max() + 1, int); g[l[y, x]] = np.arange(len(y)); g = g[l]; return im[y[g], x[g]]
col = bleed(col); lum = cv2.cvtColor(col, cv2.COLOR_BGR2GRAY).astype(np.float32); kk = bleed(QK); g = lambda s_: cv2.GaussianBlur(lum, (0, 0), s_)
cloth = np.isin(kk, [1, 7, 9, 10, 11, 14]) ; h = np.where(cloth, (g(.8) - g(4)) * .55 + (g(4) - g(22)) * .75, 0) + np.where(kk == 3, (g(.7) - g(4)) * .9, 0) + np.where(np.isin(kk, [5, 6]), (g(.8) - g(6)) * .5, 0) + np.where(kk == 2, (g(.8) - g(3)) * .22, 0); h = cv2.GaussianBlur(np.clip(h, -14, 14).astype(np.float32), (0, 0), .7)
gx, gy = cv2.Sobel(h, cv2.CV_32F, 1, 0, scale=.125), cv2.Sobel(h, cv2.CV_32F, 0, 1, scale=.125); nn_ = unit(np.stack([-gx * .22, gy * .22, np.ones_like(gx)], -1)); nim = ((nn_ * .5 + .5) * 255).round().astype(np.uint8)[..., ::-1]
c = col.astype(int); B_, G_, R_ = c[..., 0], c[..., 1], c[..., 2]; skin = np.where(np.isin(kk, [2, 5, 6, 8, 12, 13]), np.clip((R_ - B_ - 14) / 22, 0, 1) * np.clip((lum - 18) / 20, 0, 1), 0); hr = np.where(kk == 3, 1., 0) + np.where((kk == 2), np.clip((75 - lum) / 30, 0, 1) * np.clip((36 - (R_ - B_)) / 14, 0, 1), 0); hr = np.clip(hr, 0, 1); gold = np.where(np.isin(kk, [1, 7, 9, 10, 11]), np.clip((G_ - .62 * R_) / (.08 * R_ + 1), 0, 1) * np.clip((R_ - B_ - 28) / 25, 0, 1) * np.clip((lum - 85) / 40, 0, 1), 0); eye = kk == 4
mat = np.stack([cv2.GaussianBlur(q.astype(np.float32), (0, 0), 1.2) for q in (hr, gold, skin)], -1); mat[eye] = 0
cv2.imwrite(OUT + "/tex.png", col); cv2.imwrite(OUT + "/nrm.png", nim); cv2.imwrite(OUT + "/mat.png", (mat * 255).astype(np.uint8))
# ringlets: four columns (0 full, 1 full with gaps, 2 one thin curl, 3 a few hairs), root at the top, colour from the head picture
def strands(w=1024, h=1024, seed=3):
    r_ = np.random.default_rng(seed); q = 2; W_, H_ = w * q, h * q; hp = head[hm > 0].astype(np.float32); base = np.median(hp, 0); hot = np.percentile(hp, 97, axis=0) * np.array([.92, 1, 1.12]); base = base * np.array([.92, .98, 1.10]); rgb = np.zeros((H_, W_, 3), np.float32) + base; al = np.zeros((H_, W_), np.float32); cw = W_ // 4
    for k_, coils in enumerate(([(.31, .19, 5.6, 40, .9), (.68, .20, 6.3, 40, .9)], [(.5, .31, 5.2, 58, 1.0)], [(.5, .24, 6, 16, .45)], [(.35, .14, 6, 5, .9), (.66, .16, 5, 5, .9)])):
        seg_ = []
        for c0, A, turns, n_, spread_ in coils:
            ph0 = r_.uniform(0, 6.3); wob = r_.uniform(0, 6.3)
            for i in range(n_):
                fz = r_.random() < .22; t_ = np.linspace(r_.uniform(0, .05), r_.uniform(.80, 1), 260); off = r_.normal(0, spread_ * (2.2 if fz else 1)); amp = A * (r_.uniform(.5, 1.45) if fz else r_.uniform(.62, 1.12)); ph = ph0 + off + 2 * np.pi * turns * (t_ + .035 * np.sin(t_ * 7 + wob) + (.03 * np.sin(t_ * r_.uniform(8, 16) + i) if fz else 0)); x_ = c0 + .06 * np.sin(t_ * 5 + wob) + amp * np.sin(ph) * np.interp(t_, [0, .08, .8, 1], [.5, 1, 1, .6]) * (1 + .15 * np.sin(t_ * 17 + wob)); y_ = t_ + .016 * np.cos(ph) + r_.normal(0, .004); dep = np.cos(ph) + r_.normal(0, .2); br = r_.uniform(.6, 1.25)
                for j in range(259): seg_.append((dep[j], x_[j], y_[j], x_[j + 1], y_[j + 1], br, t_[j]))
        seg_.sort(key=lambda z: z[0]); th_ = 4
        for dp, xa, ya, xb, yb, br, tt in seg_:
            f = np.clip((dp + 1) / 2, 0, 1); c_ = base * (.15 + .95 * f) * br + (hot - base) * max(0, f - .58) * 2.3 * br; p_ = (int(np.clip(k_ * cw + xa * cw, k_ * cw + 8, (k_ + 1) * cw - 8)), int(np.clip(ya, 0, .998) * H_)); p2 = (int(np.clip(k_ * cw + xb * cw, k_ * cw + 8, (k_ + 1) * cw - 8)), int(np.clip(yb, 0, .998) * H_)); c_ = tuple(float(z) for z in np.clip(c_, 0, 255)); cv2.line(rgb, p_, p2, c_, th_, cv2.LINE_AA); cv2.line(al, p_, p2, 1., th_, cv2.LINE_AA)
    rgb, al = cv2.resize(rgb, (w, h), interpolation=cv2.INTER_AREA), cv2.resize(al, (w, h), interpolation=cv2.INTER_AREA); return np.dstack([np.clip(rgb, 0, 255), np.clip(al, 0, 1) * 255]).astype(np.uint8)
cv2.imwrite(OUT + "/hair.png", strands())
o = 0; V, F, U, W, N, I_ = [], [], [], [], [], []
for i, p in enumerate(P): V.append(p["V"]); F.append(p["F"] + o); U.append(p["U"] / [AW, AH]); W.append(p["W"]); N.append(p["N"]); I_ += [p["n"]] * len(p["V"]); o += len(p["V"])
np.savez(OUT + "/mesh.npz", V=np.concatenate(V), F=np.concatenate(F), U=np.concatenate(U), W=np.concatenate(W), N=np.concatenate(N), part=np.array(I_), card=np.concatenate([np.full(len(p["F"]), bool(p.get("card"))) for p in P]), blink=np.concatenate([p.get("blink", np.zeros_like(p["V"])) for p in P]), names=np.array(names)); cnt = {}
for p in P: cnt[p["n"]] = cnt.get(p["n"], 0) + len(p["F"])
print("TRIS", sum(cnt.values()), cnt)
