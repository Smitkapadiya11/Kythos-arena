# ---------------------------------------------------------------- head: base head pulled onto the face of the sheet
X0, F0, W0 = d["body_X"], d["body_F"], d["body_W"]; ey, ef = d["eyes_X"], d["eyes_F"]; tris = lambda F: np.array([[f[0], f[k], f[k + 1]] for f in F for k in range(1, (f >= 0).sum() - 1)])
wh = W0[:, names.index("head")] + W0[:, names.index("neck_01")]; T0 = tris(F0); keep = (X0[T0, 2] > 1.455).all(1) & (np.abs(X0[T0, 0]) < .14).all(1); ht = T0[keep]
def tgt(x, r, sx): return [(x - HX) / HS, -.1507 + (sx - HY) / HS, EZ - (r - HROW) / HS]
lm = [  # base (m)            sheet: front x (or offset from the centre), row, side x
    ((0, -.180, 1.6475), (452, 692, 1069)), ((0, -.166, 1.634), (452, 721, 1105)), ((0, -.159, 1.683), (452, 590, 1116)), ((0, -.162, 1.704), (452, 552, 1106)), ((0, -.157, 1.735), (452, 470, 1126)), ((0, -.135, 1.773), (452, 400, 1168)),
    ((0, -.169, 1.6195), (452, 764, 1101)), ((0, -.158, 1.6125), (452, 782, 1118)), ((0, -.163, 1.606), (452, 799, 1111)), ((0, -.157, 1.598), (452, 824, 1125)), ((0, -.160, 1.588), (452, 856, 1122)), ((0, -.145, 1.570), (452, 903, 1158)), ((0, -.102, 1.559), (452, 903, 1245)), ((0, -.093, 1.535), (452, 975, 1264))]
def lr2(b, off, r, sx): lm.append(((b[0], b[1], b[2]), (HX + off, r, sx))); lm.append(((-b[0], b[1], b[2]), (HX - off, r, sx)))
lr2((.0165, -.153, 1.642), 50, 700, 1137); lr2((.026, -.146, 1.611), 69, 784, 1152); lr2((.089, -.045, 1.679), 231, 600, 1452); lr2((.085, -.050, 1.6915), 222, 562, 1430); lr2((.078, -.057, 1.6365), 196, 720, 1382); lr2((.0765, -.066, 1.660), 188, 655, 1374)
lr2((.076, -.055, 1.712), 201, 500, 1400); lr2((.070, -.055, 1.755), 196, 420, 1400); lr2((.058, -.045, 1.780), 165, 330, 1400); lr2((.062, -.080, 1.610), 166, 780, 1330); lr2((.066, -.075, 1.632), 172, 725, 1340); lr2((.050, -.105, 1.585), 128, 850, 1265); lr2((.055, -.135, 1.700), 142, 548, 1190); lr2((.050, -.133, 1.655), 140, 670, 1210); lr2((.030, -.153, 1.703), 80, 541, 1122); lr2((.045, -.14, 1.74), 130, 455, 1160)
lr2((.057, -.020, 1.57), 150, 900, 1440); lm += [((0, .045, 1.72), (452, 500, 1606)), ((0, .030, 1.76), (452, 400, 1590)), ((0, -.05, 1.798), (452, 288, 1400)), ((0, .020, 1.65), (452, 680, 1545)), ((0, .018, 1.60), (452, 800, 1528)), ((0, -.10, 1.792), (452, 320, 1270))]
# eye openings: read them off the base head by looking at it from the front
def look(P3, T, val, box, k):
    w, h = int((box[1] - box[0]) * k), int((box[3] - box[2]) * k); im = np.zeros((h, w), np.int32); a = np.stack([(P3[:, 0] - box[0]) * k, (box[3] - P3[:, 2]) * k], 1)
    for i in np.argsort(-P3[T, 1].min(1)): cv2.fillPoly(im, [np.round(a[T[i]] * 16).astype(np.int32)], int(val[i]), 8, 4)
    return im
et = tris(ef) + len(X0); A3 = np.concatenate([X0, ey]); nm = np.cross(A3[ht[:, 1]] - A3[ht[:, 0]], A3[ht[:, 2]] - A3[ht[:, 0]]); fr = ht[nm[:, 1] < 0]; T = np.concatenate([fr, et]); im = look(A3, T, np.r_[np.ones(len(fr)), np.full(len(et), 2)], (0, .07, 1.65, 1.72), 8000) == 2; ys, xs = np.nonzero(im); xx, zz = xs / 8000, 1.72 - ys / 8000
def at(x): q = np.abs(xx - x) < .0006; return zz[q].min(), zz[q].max()
xi, xo = np.percentile(xx, [.5, 99.5]); mid = (xi + xo) / 2; print("base eye", xi, xo, at(mid)); yb_ = lambda x: -.1507 + max(0, abs(x - .031) - .004) ** 2 * 28
lr2((xi, yb_(xi) , np.mean(at(xi + .001))), 44, 600, 1171); lr2((xo, yb_(xo) , np.mean(at(xo - .001))), 122, 592, 1190); lr2((mid, -.1507, at(mid)[1]), 83, 576, 1155); lr2((mid, -.1507, at(mid)[0]), 83, 604, 1158)
b = np.array([q[0] for q in lm]); t = np.array([tgt(*q[1]) for q in lm]); fix = np.array([[x, y, z] for x in (-.12, 0, .12) for y in (-.10, .05) for z in (1.44, 1.50)]); b, t = np.concatenate([b, fix]), np.concatenate([t, fix]); rbf = RBFInterpolator(b, t - b, kernel="thin_plate_spline", smoothing=2e-6)
us = np.unique(ht); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); HV = X0[us] + rbf(X0[us]); HT = mp[ht]; HW_ = W0[us]; k_ = np.clip((1.552 - HV[:, 2]) / .03, 0, 1); rad = np.hypot(HV[:, 0], HV[:, 1] + .045); lim_ = np.where(k_ > 0, np.minimum(1, (.095 * (1 - k_) + .058 * k_) / np.maximum(rad, 1e-6)), 1); HV[:, 0] *= lim_; HV[:, 1] = -.045 + (HV[:, 1] + .045) * lim_; res = b + rbf(b) - t; print("head verts", len(us), "tris", len(HT), "landmark error mm", np.abs(res).max() * 1000)
EV = ey + rbf(ey)
for s_ in (1, -1):                                                          # keep the eyeballs round: move and scale them, do not bend them
    q = ey[:, 0] * s_ > 0; c0 = ey[q].mean(0); c1 = c0 + rbf(c0[None])[0]; EV[q] = c1 + (ey[q] - c0) * [1.10, 1., 1.10]; EV[q, 1] += -.1507 - EV[q, 1].min() + .0016
# outline of the cheeks and jaw follows the front picture row by row
row = HROW + (EZ - HV[:, 2]) * HS; fz = (HV[:, 1] < -.085); ok = []
for r in range(620, 890, 12):
    q = [a for a in runs(mh, r) if a[0] < HX < a[1]]; m_ = fz & (np.abs(row - r) < 14)
    if r < 735 or not q or m_.sum() < 4: continue
    sk = head[r, :, 2].astype(int) - head[r, :, 0]; v = np.flatnonzero(sk[100:800] > 12) + 100; ok.append((r, np.abs(HV[m_, 0]).max(), (v.max() - v.min()) / 2 / HS))
ok = np.array(ok); print("jaw mm (row, mesh, sheet)", np.round(ok * [1, 1000, 1000], 1)[::3].tolist())
HN = lambda V, T: unit(np.stack([np.bincount(T.ravel(), np.repeat(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, k], 3), len(V)) for k in range(3)], 1))
def cyl(V, T, z0, z1, yc=-.06):
    u = np.arctan2(V[:, 0], -(V[:, 1] - yc)) / (2 * np.pi) + .5; v = (z1 - V[:, 2]) / (z1 - z0); seam = np.ptp(u[T], axis=1) > .5; ext = np.unique(T[seam][u[T[seam]] < .5]); m = {a: len(V) + i for i, a in enumerate(ext)}; T2 = T.copy()
    for i in np.flatnonzero(seam): T2[i] = [m.get(a, a) if u[a] < .5 else a for a in T[i]]
    idx = np.r_[np.arange(len(V)), ext]; u = np.r_[u, u[ext] + 1]; return idx, T2, np.stack([u, v[idx]], 1)
# eyelids that can close
BL = np.zeros_like(HV)
for s_ in (1, -1):
    q = EV[ey[:, 0] * s_ > 0]; ce_ = (q.min(0) + q.max(0)) / 2; r_ = (q.max(0) - q.min(0))[[0, 2]].mean() / 2; ce_[1] = q[:, 1].min() + r_; w_ = 122 - 44; u_ = ((HV[:, 0] * s_ * HS) - 83) / (w_ / 2 + 1); arc_ = np.sqrt(np.maximum(1 - u_ ** 2, 0)); base_ = EZ - (np.interp(u_, [-1, 1], [600, 592]) - HROW) / HS; zu_, zl_ = base_ + arc_ * 20 / HS, base_ - arc_ * 8 / HS
    h_ = np.maximum(zu_ - zl_, 1e-5); v_ = (HV[:, 2] - zl_) / h_; on = (np.abs(u_) < 1) & (v_ > .45) & (v_ < 2.2) & (HV[:, 1] < ce_[1]); v2 = np.where(v_ < 1, .02 + (v_ - .45) * .08, .064 + (v_ - 1) * (2.2 - .064) / 1.2); z2 = zl_ + v2 * h_; ys_ = ce_[1] - np.sqrt(np.maximum((r_ + .0014) ** 2 - (HV[:, 0] - ce_[0]) ** 2 - (z2 - ce_[2]) ** 2, 0)); y2 = np.where(v_ < 2, np.minimum(HV[:, 1], ys_), HV[:, 1]); BL[on] = np.stack([0 * z2, y2 - HV[:, 1], z2 - HV[:, 2]], 1)[on]
print("eyelid points", (np.abs(BL).sum(1) > 0).sum())
nb = (np.abs(HV[:, 2] - 1.578) < .006) & (HV[:, 1] > -.06); nw = np.abs(HV[nb, 0]).max(); lo_ = np.clip((1.578 - HV[:, 2]) / .02, 0, 1); HV[:, 0] = np.where(np.abs(HV[:, 0]) > nw, np.sign(HV[:, 0]) * (np.abs(HV[:, 0]) * (1 - lo_) + nw * lo_), HV[:, 0]); kn = np.clip((1.575 - HV[:, 2:]) / .055, 0, 1); kn = kn * kn * (3 - 2 * kn); HW_ = HW_ * (1 - kn) + bone(spine_03=.72, neck_01=.28) * kn; print("neck half width", nw)
idx, T2, U = cyl(HV, HT, 1.50, 1.80); nrm = HN(HV, HT); U[:, 0] = U[:, 0] / 1.08 + .037; part("head", HV[idx], T2, U, "head", HW_[idx], "head", side=2, nfix=nrm[idx], blink=BL[idx])
eU = np.stack([(np.abs(EV[:, 0]) - .012) / .042 * .10 + (EV[:, 0] < 0) * .11, .9 + (1.705 - EV[:, 2]) / .042 * .098], 1); part("eyes", EV, tris(ef), eU, "head", np.tile(bone(head=1), (len(EV), 1)), "eye", side=0)

# ---------------------------------------------------------------- hair: swept volume from the outlines, then separate locks over it
rs = np.arange(232, 562, 4); fw, fc, sf, sb = [], [], [], []
for r in rs:
    a = runs(mh, r); q = [k for k in a if k[0] < 700 and k[1] > 200]; q2 = [k for k in a if 1040 < k[1] and k[0] < 1700 and k[1] < 1760]; fw.append(((q[-1][1] - q[0][0]) / 2, (q[-1][1] + q[0][0]) / 2) if q and r < 450 else (np.nan,) * 2); sf.append(q2[0][0] if q2 and r < 405 else np.nan); sb.append(q2[-1][1] if q2 else np.nan)
fill = lambda v: smooth(np.interp(rs, rs[~np.isnan(v)], v[~np.isnan(v)]), 1.5); fw = np.array(fw); fw, fc, sf, sb = fill(fw[:, 0]), fill(fw[:, 1]), fill(np.array(sf, float)), fill(np.array(sb, float)); I = lambda v: (lambda r: np.interp(r, rs, v)); fw, fc, sf, sb = I(fw), I(fc), I(sf), I(sb)
TOP = 236.
def rimrow(th): return np.interp(np.abs(th), [0, .5, .9, 1.35, 1.9, 2.5, np.pi], [394, 399, 416, 442, 480, 535, 560])
def shell(q, lift=0.):
    """q: points of the unit disc (x to the fighter's left, y to the back) -> hair surface"""
    q = np.asarray(q, float); v = np.linalg.norm(q, axis=-1); th = np.arctan2(q[..., 0], -q[..., 1]); vv = np.minimum(v, 1); r = TOP + (rimrow(th) - TOP) * vv ** 1.9; k = np.minimum(1, vv / .10) ** .5 * (1 - .10 * np.exp(-((vv - .1) / .1) ** 2)); s_, c_ = np.sin(th), np.cos(th)
    lim = np.interp(np.abs(th), [0, .8, 1.3, np.pi], [410, 425, 470, 560]); r2 = np.minimum(r, lim); yf, yb = sf(np.minimum(r, 404)), sb(r2); bb = np.clip((vv - .70) / .30, 0, 1); bb = bb * bb * (3 - 2 * bb) * np.clip((1.25 - np.abs(th)) / .45, 0, 1); yf = yf * (1 - bb) + 1160 * bb; yc = (yf + yb) / 2; x = fc(np.minimum(r, 440)) + fw(np.minimum(r, 440)) * s_ * k * np.interp(vv, [0, .85, 1], [1, 1, .985]); y = yc - (yb - yf) / 2 * c_ * k
    P3 = np.stack([(x - HX) / HS * .97, -.1507 + (y - HY) / HS, EZ - (r - HROW) / HS], -1); o = unit(P3 - [0, -.055, 1.70]); over = np.maximum(v - 1, 0)[..., None]; return P3 + o * np.asarray(lift)[..., None] + over * (np.array([0, 0, -.055]) + o * [.0, .0, 0])
nr_, na = 15, 60; vr = np.concatenate([[0], np.linspace(.09, 1, nr_ - 1)]); aa = np.linspace(-np.pi, np.pi, na, endpoint=False); D = np.stack([vr[:, None] * np.sin(aa), -vr[:, None] * np.cos(aa)], -1).reshape(-1, 2); rng = np.random.default_rng(4)
V = shell(D * .945, -.0035 + (.0052 * np.abs(np.sin(D[:, 0] * 8.5 + .9 + 1.1 * D[:, 1] * D[:, 0])) ** .7 - .001) * np.clip(vr.repeat(na) * 3, 0, 1)); rimV = V[-na:]; cc = np.array([0, -.055, 0]); inn = rimV + (cc - rimV) * [.17, .17, 0] + [0, 0, .004]; V = np.concatenate([V, inn]); D2 = np.concatenate([D, D[-na:] * .97]); hairU = lambda q: np.stack([.5 + q[:, 0] * .47, .5 + q[:, 1] * .47], 1)
F = quads(nr_ + 1, na, wrap=True); hv = lambda n_: np.tile(bone(head=1), (n_, 1)); part("hair", V, F, hairU(D2), "hair", hv(len(V)), "hair", side=2, center=(0, -.055, 1.70))
# thin cards with painted, see-through strands lie in layers over the dark cap; k = column in the strand picture: 0 full, 1 medium, 2 wispy, 3 a few hairs
PART = .40
def flow(q):
    side = np.clip((q[0] - PART) * 1.5, -.85, .85) * np.clip(1.05 - (q[1] + .9) * .62, .12, 1); return unit(np.array([side + q[0] * .22 * max(q[1], 0), 1.]))
def card(q0, ln, half, lift, k, seg=8, root=-.0035, tip=0., wob=.10, d0=None):
    q = [np.asarray(q0, float)]; ph = rng.uniform(0, 6.3); st = ln / (seg - 1)
    for i in range(seg - 1): d_ = flow(q[-1]) if d0 is None else np.asarray(d0, float); a_ = wob * np.sin(ph + i * .9); q.append(q[-1] + st * np.array([d_[0] - a_ * d_[1], d_[1] + a_ * d_[0]]))
    q = np.array(q); R_ = np.linalg.norm(q, axis=1); q = q * (np.minimum(R_, 1.20) / np.maximum(R_, 1e-6))[:, None]; s_ = np.linspace(0, 1, seg); c = shell(q, root + (lift - root) * np.minimum(1, s_ * 2.6) ** .8 + tip * s_ ** 3)
    tn = unit(np.gradient(c, axis=0)); o = unit(c - [0, -.055, 1.70]); sd = unit(np.cross(tn, o)); up_ = unit(np.cross(sd, tn)); roll = rng.uniform(-.32, .32); wd = sd * np.cos(roll) + up_ * np.sin(roll); w = half * np.interp(s_, [0, .2, .7, 1], [.75, 1, .9, .5])[:, None]; V = np.stack([c - wd * w, c + wd * w], 1).reshape(-1, 3); nn = np.stack([unit(up_ - .55 * sd), unit(up_ + .55 * sd)], 1).reshape(-1, 3)
    U_ = np.stack([(k + np.tile([.03, .97] if rng.random() < .5 else [.97, .03], seg)) / 4, np.repeat(s_, 2) * .985 + .008], 1); part("lock", V, quads(seg, 2), U_ * 0, "lock", hv(seg * 2), "hair", side=2, nobake=True, nlock=nn); P[-1]["U"] = U_ * [AW, AH]; P[-1]["card"] = True
disc = lambda r0, r1: (lambda t_, r_: np.array([r_ * np.sin(t_), -r_ * np.cos(t_)]))(rng.uniform(-np.pi, np.pi), np.sqrt(rng.uniform(r0 ** 2, r1 ** 2)))
for i in range(130): q_ = disc(0, .96); card(q_, rng.uniform(.45, .8), rng.uniform(.008, .012), rng.uniform(.0005, .003), 0, 7)
for i in range(95): q_ = disc(0, .92); card(q_, rng.uniform(.5, .95), rng.uniform(.006, .011), rng.uniform(.003, .0075), int(rng.integers(1, 3)), 8, tip=rng.uniform(0, .006))
for i in range(64):                                                        # hairline: rooted on the forehead, swept up and back
    th = -1.35 + 2.7 * (i + rng.random()) / 64; rr = rng.uniform(.95, 1.05); card([rr * np.sin(th), -rr * np.cos(th)], rng.uniform(.4, .75), rng.uniform(.006, .009), rng.uniform(.002, .006), 1 if i % 3 else 2, 8, root=-.0045)
for i in range(84):                                                        # loose ends over the short sides and the neck
    th = rng.uniform(1.15, np.pi) * rng.choice([-1, 1]); e_ = np.array([np.sin(th), -np.cos(th)]); card(e_ * rng.uniform(.62, .8), rng.uniform(.38, .55), rng.uniform(.006, .010), rng.uniform(.001, .004), int(rng.integers(1, 4)), 6, tip=rng.uniform(-.002, .004), d0=unit(e_ + [rng.normal(0, .25), .35]))
s_ = np.linspace(0, 1, 7); cx_, cr = np.interp(s_, [0, .25, .6, 1], [352, 322, 306, 299]), np.interp(s_, [0, .25, .6, 1], [372, 396, 450, 516]); hy_ = np.array([(HV[(np.abs(HV[:, 0] - (x - HX) / HS) < .012) & (np.abs(HV[:, 2] - (EZ - (r - HROW) / HS)) < .012), 1].min()) for x, r in zip(cx_, cr)]) - .006 - .006 * np.sin(np.pi * s_); c = np.stack([(cx_ - HX) / HS, hy_, EZ - (cr - HROW) / HS], 1); w = .0026 * np.sqrt(1 - s_ ** 2 * .99)
w = w * 0 + .0075; part("strand", np.stack([c - w[:, None] * [1, 0, 0], c + w[:, None] * [1, 0, 0]], 1).reshape(-1, 3), quads(7, 2)[:, ::-1], np.zeros((14, 2)), "lock", hv(14), "hair", side=2, nobake=True); P[-1]["U"] = np.stack([(3 + np.tile([.03, .97], 7)) / 4, np.repeat(s_, 2) * .985 + .008], 1) * [AW, AH]; P[-1]["card"] = True

# ---------------------------------------------------------------- hands: base hand, gloves from the close-up
CL = np.array([(-64, 148), (-46, 188), (-8, 203), (37, 190), (80, 108), (-36, 104), (-13, 118), (12, 122), (41, 76), (-46, 80), (-38, 35), (-30, 0), (27, -3), (42, 22), (60, 90), (74, 75), (27, 150), (43, 150), (-14, 160), (4, 160), (-43, 150), (-27, 150), (-62, 128), (-48, 128), (-32, -40), (28, -40)], float) / 1000
PA = np.array([(365, 368), (508, 208), (655, 145), (838, 203), (1075, 582), (493, 665), (611, 605), (735, 590), (877, 795), (380, 720), (405, 960), (440, 1130), (860, 1110), (960, 960), (985, 650), (1085, 700), (772, 431), (888, 431), (615, 381), (718, 381), (478, 421), (578, 421), (345, 502), (432, 502), (430, 1138), (868, 1138)], float)
BA = np.array([(2360, 370), (2218, 210), (2064, 147), (1893, 207), (1655, 583), (2243, 683), (2133, 630), (1995, 625), (1835, 835), (2340, 760), (2320, 940), (2285, 1120), (1860, 1115), (1745, 960), (1745, 650), (1640, 700), (1955, 431), (1842, 431), (2118, 381), (2012, 381), (2268, 421), (2165, 421), (2385, 502), (2290, 502), (2290, 1132), (1862, 1125)], float)
tp, tb = (RBFInterpolator(CL, q, kernel="thin_plate_spline", smoothing=1e-7) for q in (PA, BA)); parts_ = ("hand", "thumb", "index", "middle", "ring", "pinky")
for sg, sfx in ((-1, "_r"), (1, "_l")):
    h0 = J["hand" + sfx]; f_ = unit(J["middle_01" + sfx] - h0); ac = J["index_01" + sfx] - J["pinky_01" + sfx]; bk = unit(np.cross(f_, ac)) * -sg; ac = unit(ac - f_ * (ac @ f_)); hw_ = sum(W0[:, names.index(n)] for n in names if n.endswith(sfx) and n.startswith(parts_)); q = X0 - h0; m_ = (hw_ > .02) & (q @ f_ > -.045); t_ = T0[m_[T0].all(1)]; us = np.unique(t_); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); v, t_ = X0[us], mp[t_]; n_ = HN(v, t_); L2 = np.stack([(v - h0) @ ac, (v - h0) @ f_], 1); pp, pb = tp(L2), tb(L2); back = n_ @ bk
    col = np.where((back > 0)[:, None], SHN[np.clip(pb[:, 1], 0, 1529).astype(int), np.clip(pb[:, 0], 0, 2719).astype(int)], SHN[np.clip(pp[:, 1], 0, 1529).astype(int), np.clip(pp[:, 0], 0, 2719).astype(int)]).astype(float); gl = ((col[:, 0] - col[:, 2]) > -6).astype(float); ed = np.concatenate([t_[:, [0, 1]], t_[:, [1, 2]], t_[:, [2, 0]]]); 
    for _ in range(2): gl = .4 * gl + .6 * np.bincount(ed.ravel(), gl[ed[:, ::-1]].ravel(), len(v)) / np.maximum(np.bincount(ed.ravel(), minlength=len(v)), 1)
    v = v + n_ * (.0024 * gl)[:, None]; fb = (HN(v, t_) @ bk)[t_].mean(1) > 0; print("hand" + sfx, len(v), len(t_), "glove", gl.mean().round(2))
    for nm_, sel, pm in (("palm", ~fb, 1), ("back", fb, -1)):
        f = t_[sel]; u_, inv = np.unique(f, return_inverse=True); l2 = L2[u_]; part(nm_, v[u_], inv.reshape(-1, 3), np.stack([(l2[:, 0] + .082) / .176, (.208 - l2[:, 1]) / .256], 1), nm_, W0[us][u_], nm_, SP=np.c_[(pp if pm > 0 else pb)[u_], np.zeros(len(u_))], side=0, skip=sg > 0, nfix=n_[u_])
