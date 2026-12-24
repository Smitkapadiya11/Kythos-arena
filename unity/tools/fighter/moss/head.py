# ---------------------------------------------------------------- head: base head pulled onto the face of the sheet
X0, F0, W0 = d["body_X"], d["body_F"], d["body_W"]; ey, ef = d["eyes_X"], d["eyes_F"]; tris = lambda F: np.array([[f[0], f[k], f[k + 1]] for f in F for k in range(1, (f >= 0).sum() - 1)])
T0 = tris(F0); keep = (X0[T0, 2] > EZ - KEEPZ).all(1) & (np.abs(X0[T0, 0]) < KEEPX).all(1); ht = T0[keep]
hz = lambda r: EZ - (np.asarray(r, float) - HROW) / HS; hy = lambda sx: EYF + (np.asarray(sx, float) - HY) / HS
def tgt(off, r, sx): return [off / HS, hy(sx), hz(r)]
Cb = [(0, -.180, 1.6475), (0, -.166, 1.634), (0, -.159, 1.683), (0, -.162, 1.704), (0, -.157, 1.735), (0, -.135, 1.773), (0, -.169, 1.6195), (0, -.158, 1.6125), (0, -.163, 1.606), (0, -.157, 1.598), (0, -.160, 1.588), (0, -.145, 1.570), (0, -.102, 1.559), (0, -.093, 1.535)]
Lb = [(.0165, -.153, 1.642), (.026, -.146, 1.611), (.089, -.045, 1.679), (.085, -.050, 1.6915), (.078, -.057, 1.6365), (.0765, -.066, 1.660), (.076, -.055, 1.712), (.070, -.055, 1.755), (.058, -.045, 1.780), (.062, -.080, 1.610), (.066, -.075, 1.632), (.050, -.105, 1.585), (.055, -.135, 1.700), (.050, -.133, 1.655), (.030, -.153, 1.703), (.045, -.14, 1.74), (.057, -.020, 1.57)]
Bb = [(0, .045, 1.72), (0, .030, 1.76), (0, -.05, 1.798), (0, .020, 1.65), (0, .018, 1.60), (0, -.10, 1.792)]
b = [carry(q)[0] * [0, 1, 1] for q in Cb]; t = [tgt(0, *q) for q in C]; b += [carry(q)[0] * [0, 1, 1] for q in Bb]; t += [tgt(0, *q) for q in BK]
for q, w_ in zip(Lb, L):
    p_ = carry(q)[0]
    for s_ in (1, -1): b.append(p_ * [s_, 1, 1]); t.append(tgt(w_[0] * s_, w_[1], w_[2]))
def look(P3, T, val, box, k):
    w, h = int((box[1] - box[0]) * k), int((box[3] - box[2]) * k); im = np.zeros((h, w), np.int32); a = np.stack([(P3[:, 0] - box[0]) * k, (box[3] - P3[:, 2]) * k], 1)
    for i in np.argsort(-P3[T, 1].min(1)): cv2.fillPoly(im, [np.round(a[T[i]] * 16).astype(np.int32)], int(val[i]), 8, 4)
    return im
eb = ey[:, 1].min(); ezm = (ey[:, 2].min() + ey[:, 2].max()) / 2; et = tris(ef) + len(X0); A3 = np.concatenate([X0, ey]); nm = np.cross(A3[ht[:, 1]] - A3[ht[:, 0]], A3[ht[:, 2]] - A3[ht[:, 0]]); fr = ht[nm[:, 1] < 0]; T = np.concatenate([fr, et]); im = look(A3, T, np.r_[np.ones(len(fr)), np.full(len(et), 2)], (0, .075, ezm - .035, ezm + .035), 8000) == 2; ys, xs = np.nonzero(im); xx, zz = xs / 8000, ezm + .035 - ys / 8000
def at(x): q = np.abs(xx - x) < .0006; return zz[q].min(), zz[q].max()
xi, xo = np.percentile(xx, [.5, 99.5]); mid = (xi + xo) / 2; print("base eye", xi, xo, at(mid)); yb_ = lambda x: eb + max(0, abs(x - mid) - .004) ** 2 * 28
for b_, k_ in (((xi, yb_(xi), np.mean(at(xi + .001))), "i"), ((xo, yb_(xo), np.mean(at(xo - .001))), "o"), ((mid, eb, at(mid)[1]), "u"), ((mid, eb, at(mid)[0]), "l")):
    for s_ in (1, -1): b.append(np.array(b_) * [s_, 1, 1]); t.append(tgt(EYE[k_][0] * s_, EYE[k_][1], EYE[k_][2]))
b, t = np.array(b), np.array(t); fix = np.array([[x, y, z] for x in (-.13, 0, .13) for y in (-.11, .055) for z in FIXZ]); b, t = np.concatenate([b, fix]), np.concatenate([t, fix]); rbf = RBFInterpolator(b, t - b, kernel="thin_plate_spline", smoothing=2e-6)
us = np.unique(ht); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); HV = X0[us] + rbf(X0[us]); HT = mp[ht]; HW_ = W0[us]
rad = np.hypot(HV[:, 0], HV[:, 1] - SQ[4]); sq_ = SQ[0] + .040 * np.clip(np.where(HV[:, 1] > SQ[4], 1, np.abs(HV[:, 0]) / np.maximum(rad, 1e-6)), 0, 1) ** 2; k_ = np.clip((sq_ - HV[:, 2]) / SQ[1], 0, 1); lim_ = np.where(k_ > 0, np.minimum(1, (SQ[2] * (1 - k_) + SQ[3] * k_) / np.maximum(rad, 1e-6)), 1); HV[:, 0] *= lim_; HV[:, 1] = SQ[4] + (HV[:, 1] - SQ[4]) * lim_; res = b + rbf(b) - t; print("head verts", len(us), "tris", len(HT), "landmark error mm", np.abs(res).max() * 1000, "move mm", np.abs(t - b).max(0) * 1000)
EV = ey + rbf(ey); esc = (EYE["o"][0] - EYE["i"][0]) / HS / (xo - xi) * EYESC; print("eye scale", esc)
for s_ in (1, -1):                                                          # keep the eyeballs round: move and scale them, do not bend them
    q = ey[:, 0] * s_ > 0; c0 = ey[q].mean(0); c1 = c0 + rbf(c0[None])[0]; c1[0] = s_ * EYE["u"][0] / HS; EV[q] = c1 + (ey[q] - c0) * [esc, min(esc, 1.15), esc]; EV[q, 1] += EYF - EV[q, 1].min() + .0016
HN = lambda V, T: unit(np.stack([np.bincount(T.ravel(), np.repeat(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, k], 3), len(V)) for k in range(3)], 1))
def cyl(V, T, z0, z1, yc=-.06):
    u = np.arctan2(V[:, 0], -(V[:, 1] - yc)) / (2 * np.pi) + .5; v = (z1 - V[:, 2]) / (z1 - z0); seam = np.ptp(u[T], axis=1) > .5; ext = np.unique(T[seam][u[T[seam]] < .5]); m = {a: len(V) + i for i, a in enumerate(ext)}; T2 = T.copy()
    for i in np.flatnonzero(seam): T2[i] = [m.get(a, a) if u[a] < .5 else a for a in T[i]]
    idx = np.r_[np.arange(len(V)), ext]; u = np.r_[u, u[ext] + 1]; return idx, T2, np.stack([u, v[idx]], 1)
# eyelids that can close
BL = np.zeros_like(HV); hw2 = (EYE["o"][0] - EYE["i"][0]) / 2; em = (EYE["o"][0] + EYE["i"][0]) / 2
for s_ in (1, -1):
    q = EV[ey[:, 0] * s_ > 0]; ce_ = (q.min(0) + q.max(0)) / 2; r_ = (q.max(0) - q.min(0))[[0, 2]].mean() / 2; ce_[1] = q[:, 1].min() + r_; u_ = ((HV[:, 0] * s_ * HS) - em) / (hw2 + 1); arc_ = np.sqrt(np.maximum(1 - u_ ** 2, 0)); base_ = hz(np.interp(u_, [-1, 1], [EYE["i"][1], EYE["o"][1]])); zu_, zl_ = base_ + arc_ * EYE["up"] / HS, base_ - arc_ * EYE["lo"] / HS
    h_ = np.maximum(zu_ - zl_, 1e-5); v_ = (HV[:, 2] - zl_) / h_; on = (np.abs(u_) < 1) & (v_ > .45) & (v_ < 2.2) & (HV[:, 1] < ce_[1]); v2 = np.where(v_ < 1, .02 + (v_ - .45) * .08, .064 + (v_ - 1) * (2.2 - .064) / 1.2); z2 = zl_ + v2 * h_; ys_ = ce_[1] - np.sqrt(np.maximum((r_ + .0014) ** 2 - (HV[:, 0] - ce_[0]) ** 2 - (z2 - ce_[2]) ** 2, 0)); y2 = np.where(v_ < 2, np.minimum(HV[:, 1], ys_), HV[:, 1]); BL[on] = np.stack([0 * z2, y2 - HV[:, 1], z2 - HV[:, 2]], 1)[on]
print("eyelid points", (np.abs(BL).sum(1) > 0).sum())
kn = np.clip((NW[0] - HV[:, 2:]) / NW[1], 0, 1); kn = kn * kn * (3 - 2 * kn); HW_ = HW_ * (1 - kn) + bone(spine_03=.72, neck_01=.28) * kn
HZ1 = HV[:, 2].max() + .003; HZ0 = max(HV[:, 2].min(), SQ[0] - SQ[1] - .02); idx, T2, U = cyl(HV, HT, HZ0, HZ1); nrm = HN(HV, HT); U[:, 0] = U[:, 0] / 1.08 + .037; T2 = T2[(HV[HT, 2] > HZ0).any(1)]; part("head", HV[idx], T2, U, "head", HW_[idx], "head", side=2, nfix=nrm[idx], blink=BL[idx]); print("head z", HZ0, HZ1)
eU = np.stack([(np.abs(EV[:, 0]) * HS - em) / (hw2 * 2.6) * .10 + .05 + (EV[:, 0] < 0) * .11, .9 + np.clip(.5 + (EZ - EV[:, 2]) * HS / (hw2 * 2.6), 0, 1) * .098], 1); part("eyes", EV, tris(ef), eU, "head", np.tile(bone(head=1), (len(EV), 1)), "eye", side=0)

# ---------------------------------------------------------------- hair: volume from the outlines, then thin see-through strand cards over it
HC = np.array([0, -.053, EZ + .0154 * KH])
rs = np.arange(int(TOP) - 4, 562, 4); fw, fc, sf, sb = [], [], [], []
for r in rs:
    a = runs(mh, r); q = [k for k in a if k[0] < 700 and k[1] > 200 and k[1] < 900]; q2 = [k for k in a if 950 < k[0] < 1740 and k[1] < 1800]; fw.append(((q[-1][1] - q[0][0]) / 2, (q[-1][1] + q[0][0]) / 2) if q and r < 470 else (np.nan,) * 2); sf.append(q2[0][0] if q2 and r < FROW else np.nan); sb.append(q2[-1][1] if q2 else np.nan)
fill = lambda v: smooth(np.interp(rs, rs[~np.isnan(v)], v[~np.isnan(v)]), 1.5); fw = np.array(fw); fw, fc, sf, sb = fill(fw[:, 0]), fill(fw[:, 1]), fill(np.array(sf, float)), fill(np.array(sb, float)); I = lambda v: (lambda r: np.interp(r, rs, v)); fw, fc, sf, sb = I(fw), I(fc), I(sf), I(sb)
def rimrow(th): return np.interp(np.abs(th), *RIM)
def shell(q, lift=0.):
    """q: points of the unit disc (x to the fighter's left, y to the back) -> hair surface"""
    q = np.asarray(q, float); v = np.linalg.norm(q, axis=-1); th = np.arctan2(q[..., 0], -q[..., 1]); vv = np.minimum(v, 1); r = TOP + (rimrow(th) - TOP) * vv ** 1.9; k = np.minimum(1, vv / .10) ** .5 * (1 - .10 * np.exp(-((vv - .1) / .1) ** 2)); s_, c_ = np.sin(th), np.cos(th)
    lim = np.interp(np.abs(th), [0, .8, 1.3, np.pi], HLIM); r2 = np.minimum(r, lim); yf, yb = sf(np.minimum(r, FROW - 2)), sb(r2); bb = np.clip((vv - .70) / .30, 0, 1); bb = bb * bb * (3 - 2 * bb) * np.clip((1.25 - np.abs(th)) / .45, 0, 1); yf = yf * (1 - bb) + FSX * bb; yc = (yf + yb) / 2; x = (fc(np.minimum(r, 440)) - HX) * .6 + HX + fw(np.minimum(r, 440)) * s_ * k * np.interp(vv, [0, .85, 1], [1, 1, .985]); y = yc - (yb - yf) / 2 * c_ * k
    P3 = np.stack([(x - HX) / HS * .985, hy(y), hz(r)], -1); o = unit(P3 - HC); over = np.maximum(v - 1, 0)[..., None]; return P3 + o * np.asarray(lift)[..., None] + over * np.array([0, 0, -.055])
nr_, na = 15, 60; vr = np.concatenate([[0], np.linspace(.09, 1, nr_ - 1)]); aa = np.linspace(-np.pi, np.pi, na, endpoint=False); D = np.stack([vr[:, None] * np.sin(aa), -vr[:, None] * np.cos(aa)], -1).reshape(-1, 2); rng = np.random.default_rng(4)
V = shell(D * .955, -CAPIN + (.0040 * np.abs(np.sin(D[:, 0] * 8.5 + .9 + 1.1 * D[:, 1] * D[:, 0])) ** .7 - .001) * np.clip(vr.repeat(na) * 3, 0, 1) - .008 * np.clip((vr.repeat(na) - .85) / .15, 0, 1)); rimV = V[-na:]; cc = HC * [0, 1, 0]; inn = rimV + (cc - rimV) * [.17, .17, 0] + [0, 0, .004]; V = np.concatenate([V, inn]); D2 = np.concatenate([D, D[-na:] * .97]); hairU = lambda q: np.stack([.5 + q[:, 0] * .47, .5 + q[:, 1] * .47], 1)
F = quads(nr_ + 1, na, wrap=True); hv = lambda n_: np.tile(bone(head=1), (n_, 1)); part("hair", V, F, hairU(D2), "hair", hv(len(V)), "hair", side=2)
def flow(q):
    if globals().get("FLOW"): return unit(np.array(FLOW(q)))
    side = np.clip((q[0] - .40) * 1.5, -.85, .85) * np.clip(1.05 - (q[1] + .9) * .62, .12, 1); return unit(np.array([side + q[0] * .22 * max(q[1], 0), 1.]))
def card(q0, ln, half, lift, k, seg=8, root=-.0035, tip=0., wob=.10, d0=None):
    q = [np.asarray(q0, float)]; ph = rng.uniform(0, 6.3); st = ln / (seg - 1)
    for i in range(seg - 1): d_ = flow(q[-1]) if d0 is None else np.asarray(d0, float); a_ = wob * np.sin(ph + i * .9); q.append(q[-1] + st * np.array([d_[0] - a_ * d_[1], d_[1] + a_ * d_[0]]))
    q = np.array(q); R_ = np.linalg.norm(q, axis=1); q = q * (np.minimum(R_, RMAX + rng.uniform(-.05, .03)) / np.maximum(R_, 1e-6))[:, None]; s_ = np.linspace(0, 1, seg); R_ = np.linalg.norm(q, axis=1); dive = .009 * np.clip((R_ - .82) / .15, 0, 1) * np.clip((np.abs(np.arctan2(q[:, 0], -q[:, 1])) - .85) / .35, 0, 1); c = shell(q, root + (lift - root) * np.minimum(1, s_ * 2.6) ** .8 + tip * s_ ** 3 - dive)
    tn = unit(np.gradient(c, axis=0)); o = unit(c - HC); sd = unit(np.cross(tn, o)); up_ = unit(np.cross(sd, tn)); roll = rng.uniform(-.32, .32); wd_ = sd * np.cos(roll) + up_ * np.sin(roll); w = half * np.interp(s_, [0, .2, .7, 1], [.75, 1, .9, .5])[:, None]; V = np.stack([c - wd_ * w, c + wd_ * w], 1).reshape(-1, 3); nn = np.stack([unit(up_ - .55 * sd), unit(up_ + .55 * sd)], 1).reshape(-1, 3)
    U_ = np.stack([(k + np.tile([.03, .97] if rng.random() < .5 else [.97, .03], seg)) / 4, np.repeat(s_, 2) * .985 + .008], 1); part("lock", V, quads(seg, 2), U_ * 0, "lock", hv(seg * 2), "hair", side=2, nobake=True, nlock=nn); P[-1]["U"] = U_ * [AW, AH]; P[-1]["card"] = True
disc = lambda r0, r1: (lambda t_, r_: np.array([r_ * np.sin(t_), -r_ * np.cos(t_)]))(rng.uniform(-np.pi, np.pi), np.sqrt(rng.uniform(r0 ** 2, r1 ** 2)))
cl_, cf_, n_ = CARDS["ln"], CARDS["lift"], CARDS["n"]
for i in range(n_[0]): q_ = disc(0, .96); card(q_, rng.uniform(.8, 1.3) * cl_, rng.uniform(.008, .012), rng.uniform(.0005, .003) * cf_, 0, 6)
for i in range(n_[1]): q_ = disc(0, .92); card(q_, rng.uniform(.8, 1.4) * cl_, rng.uniform(.006, .010), rng.uniform(.003, .0075) * cf_, int(rng.integers(1, 3)), 6, tip=rng.uniform(0, .006) * cf_)
for i in range(n_[2]):                                                       # hairline: rooted on the forehead
    th = -1.35 + 2.7 * (i + rng.random()) / n_[2]; rr = rng.uniform(*HAIRLINE[0:2]); card([rr * np.sin(th), -rr * np.cos(th)], rng.uniform(.7, 1.25) * cl_ * HL[0], rng.uniform(.005, .009) * HL[1], rng.uniform(.002, .007) * HAIRLINE[3] * max(np.cos(th), .15), HL[3] if i % 3 else HL[3] + 1, 7, root=-.0045, tip=rng.uniform(0, .006) * max(np.cos(th), 0), d0=unit(np.array(HAIRLINE[2]) + [rng.normal(0, HL[2]) - .25 * np.sin(th), 0]) if HAIRLINE[2] else None)
for i in range(n_[3]):                                                       # loose ends over the short sides and the neck
    th = rng.uniform(1.15, np.pi) * rng.choice([-1, 1]); e_ = np.array([np.sin(th), -np.cos(th)]); card(e_ * rng.uniform(.70, .90), rng.uniform(.6, .9) * cl_, rng.uniform(.006, .010), rng.uniform(.0000, .002) * cf_, int(rng.integers(1, 4)), 5, tip=rng.uniform(-.003, .001), d0=unit(e_ + [rng.normal(0, .25), .35]))
if globals().get("FRINGE"): FRINGE()

# ---------------------------------------------------------------- hands: base hand, gloves from the close-up
CLr = np.array([(-64, 148), (-46, 188), (-8, 203), (37, 190), (80, 108), (-36, 104), (-13, 118), (12, 122), (41, 76), (-46, 80), (-38, 35), (-30, 0), (27, -3), (42, 22), (60, 90), (74, 75), (27, 150), (43, 150), (-14, 160), (4, 160), (-43, 150), (-27, 150), (-62, 128), (-48, 128), (-32, -40), (28, -40)], float) / 1000
parts_ = ("hand", "thumb", "index", "middle", "ring", "pinky"); Jr = dict(zip([str(n) for n in ref["names"]], ref["head"]))
def frame(J_, sfx, sg): h0 = J_["hand" + sfx]; f_ = unit(J_["middle_01" + sfx] - h0); ac = J_["index_01" + sfx] - J_["pinky_01" + sfx]; bk = unit(np.cross(f_, ac)) * -sg; return h0, f_, unit(ac - f_ * (ac @ f_)), bk
h0, f_, ac, bk = frame(Jr, "_r", -1); rX = ref["body_X"]; q = rX - h0; ok = (np.linalg.norm(q, axis=1) < .26) & (rX[:, 0] * J["hand_r"][0] > 0) & (q @ f_ > -.07); ri = np.flatnonzero(ok); r2 = np.stack([q[ri] @ ac, q[ri] @ f_], 1); near_ = cKDTree(r2).query(CLr, k=6)[1]; h0, f_, ac, bk = frame(J, "_r", -1); q = X0[_uv.query(ref["body_UV"][ri[near_.ravel()]])[1]] - h0; CL = CLr + (np.stack([q @ ac, q @ f_], 1).reshape(-1, 6, 2) - r2[near_]).mean(1); print("hand points moved mm", np.abs(CL - CLr).max(0) * 1000)
tp, tb = (RBFInterpolator(CL, q, kernel="thin_plate_spline", smoothing=1e-7) for q in (PA, BA))
for sg, sfx in ((-1, "_r"), (1, "_l")):
    h0, f_, ac, bk = frame(J, sfx, sg); hw_ = sum(W0[:, names.index(n)] for n in names if n.endswith(sfx) and n.startswith(parts_)); q = X0 - h0; m_ = (hw_ > .02) & (q @ f_ > -.045); t_ = T0[m_[T0].all(1)]; us = np.unique(t_); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); v, t_ = X0[us], mp[t_]; n_ = HN(v, t_); L2 = np.stack([(v - h0) @ ac, (v - h0) @ f_], 1); pp, pb = tp(L2), tb(L2); back = n_ @ bk
    look_ = lambda p: SHN[np.clip(p[:, 1], 0, 1529).astype(int), np.clip(p[:, 0], 0, 2719).astype(int)]; col = np.where((back > 0)[:, None], look_(pb), look_(pp)).astype(float); gl = GLOVE(col).astype(float); ed = np.concatenate([t_[:, [0, 1]], t_[:, [1, 2]], t_[:, [2, 0]]])
    for _ in range(2): gl = .4 * gl + .6 * np.bincount(ed.ravel(), gl[ed[:, ::-1]].ravel(), len(v)) / np.maximum(np.bincount(ed.ravel(), minlength=len(v)), 1)
    v = v + n_ * (.0026 * gl)[:, None]; fb = (HN(v, t_) @ bk)[t_].mean(1) > 0; lo2, hi2 = L2.min(0) - .004, L2.max(0) + .004; print("hand" + sfx, len(v), len(t_), "glove", gl.mean().round(2))
    for nm_, sel, pm in (("palm", ~fb, 1), ("back", fb, -1)):
        f = t_[sel]; u_, inv = np.unique(f, return_inverse=True); l2 = L2[u_]; part(nm_, v[u_], inv.reshape(-1, 3), np.stack([(l2[:, 0] - lo2[0]) / (hi2[0] - lo2[0]), (hi2[1] - l2[:, 1]) / (hi2[1] - lo2[1])], 1), nm_, W0[us][u_], nm_, SP=np.c_[(pp if pm > 0 else pb)[u_], np.zeros(len(u_))], side=0, skip=sg > 0, nfix=n_[u_])
