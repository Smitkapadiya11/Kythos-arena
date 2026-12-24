# ---------------------------------------------------------------- head: base head pulled onto the face of the sheet
X0, F0, W0 = d["body_X"], d["body_F"], d["body_W"]; ey, ef = d["eyes_X"], d["eyes_F"]; NZ = J["neck_01"][2]
T0 = tris(F0); keep = (X0[T0, 2] > NZ - .05).all(1) & (np.abs(X0[T0, 0]) < .115).all(1); ht = T0[keep]
def tgt(x, r, sx): return [(x - HX) / HS, EY + (sx - HY) / HS, EZ - (r - HROW) / HS]
def ref(p): return X0[frombolt(p)[0]] * ([0, 1, 1] if p[0] == 0 else [1, 1, 1])
lm = []
for p, r, sx in (((0, -.180, 1.6475), 682, 1013), ((0, -.166, 1.634), 718, 1062), ((0, -.159, 1.683), 577, 1069), ((0, -.162, 1.704), 540, 1059), ((0, -.157, 1.735), 460, 1063), ((0, -.135, 1.773), 385, 1085), ((0, -.169, 1.6195), 759, 1051), ((0, -.158, 1.6125), 784, 1069), ((0, -.163, 1.606), 805, 1063), ((0, -.157, 1.598), 833, 1083), ((0, -.160, 1.588), 862, 1080), ((0, -.145, 1.570), 907, 1116), ((0, -.102, 1.559), 903, 1205), ((0, -.093, 1.535), 975, 1278), ((0, .045, 1.72), 500, 1622), ((0, .030, 1.76), 400, 1590), ((0, -.05, 1.798), 245, 1390), ((0, .020, 1.65), 680, 1575), ((0, .018, 1.60), 800, 1540), ((0, -.10, 1.792), 295, 1215)): lm.append((ref(p), tgt(HX, r, sx)))
for p, off, r, sx in (((.0165, -.153, 1.642), 48, 696, 1092), ((.026, -.146, 1.611), 76, 786, 1113), ((.089, -.045, 1.679), 250, 600, 1455), ((.085, -.050, 1.6915), 242, 550, 1410), ((.078, -.057, 1.6365), 208, 712, 1372), ((.0765, -.066, 1.660), 200, 640, 1372), ((.076, -.055, 1.712), 206, 500, 1400), ((.070, -.055, 1.755), 205, 400, 1400), ((.058, -.045, 1.780), 172, 305, 1400), ((.062, -.080, 1.610), 178, 785, 1310), ((.066, -.075, 1.632), 190, 725, 1320), ((.050, -.105, 1.585), 144, 850, 1225), ((.055, -.135, 1.700), 172, 535, 1152), ((.050, -.133, 1.655), 165, 665, 1165), ((.030, -.153, 1.703), 97, 527, 1083), ((.045, -.14, 1.74), 150, 445, 1115), ((.057, -.020, 1.57), 150, 905, 1420)):
    b = ref(p); lm.append((b, tgt(HX + off, r, sx))); lm.append((b * [-1, 1, 1], tgt(HX - off, r, sx)))
EYEP = dict(xi=51, xo=149, ri=590, ro=578, mid=100, top=556, bot=597)                              # eye opening in the sheet, px from the centre
def look(P3, T, val, box, k):
    w, h = int((box[1] - box[0]) * k), int((box[3] - box[2]) * k); im = np.zeros((h, w), np.int32); a = np.stack([(P3[:, 0] - box[0]) * k, (box[3] - P3[:, 2]) * k], 1)
    for i in np.argsort(-P3[T, 1].min(1)): cv2.fillPoly(im, [np.round(a[T[i]] * 16).astype(np.int32)], int(val[i]), 8, 4)
    return im
et = tris(ef) + len(X0); A3 = np.concatenate([X0, ey]); nm = np.cross(A3[ht[:, 1]] - A3[ht[:, 0]], A3[ht[:, 2]] - A3[ht[:, 0]]); fr = ht[nm[:, 1] < 0]; T = np.concatenate([fr, et]); im = look(A3, T, np.r_[np.ones(len(fr)), np.full(len(et), 2)], (0, .07, EZ - .035, EZ + .035), 8000) == 2; ys, xs = np.nonzero(im); xx, zz = xs / 8000, EZ + .035 - ys / 8000
def at(x): q = np.abs(xx - x) < .0006; return zz[q].min(), zz[q].max()
xi, xo = np.percentile(xx, [.5, 99.5]); mid = (xi + xo) / 2; ecx = np.abs(ey[:, 0]).mean(); print("base eye", xi, xo, at(mid)); yb_ = lambda x: EY + max(0, abs(x - ecx) - .004) ** 2 * 28; e_ = EYEP
for b, t in (((xi, yb_(xi), np.mean(at(xi + .001))), (e_["xi"], e_["ri"], HY + 13)), ((xo, yb_(xo), np.mean(at(xo - .001))), (e_["xo"], e_["ro"], HY + 36)), ((mid, EY, at(mid)[1]), (e_["mid"], e_["top"], HY)), ((mid, EY, at(mid)[0]), (e_["mid"], e_["bot"], HY + 3))):
    for sg in (1, -1): lm.append((np.array(b) * [sg, 1, 1], tgt(HX + sg * t[0], t[1], t[2])))
b, t = np.array([q[0] for q in lm]), np.array([q[1] for q in lm]); fix = np.array([[x, y, z] for x in (-.10, 0, .10) for y in (-.09, .04) for z in (NZ - .085, NZ - .035)]); b, t = np.concatenate([b, fix]), np.concatenate([t, fix]); rbf = RBFInterpolator(b, t - b, kernel="thin_plate_spline", smoothing=2e-6)
CHIN = EZ - (907 - HROW) / HS; NY, NR = -.028, .049
us = np.unique(ht); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); HV = X0[us] + rbf(X0[us]); HT = mp[ht]; HW_ = W0[us]; k_ = np.clip((CHIN - .012 - HV[:, 2]) / .026, 0, 1); rad = np.hypot(HV[:, 0], HV[:, 1] - NY); lim_ = np.where(k_ > 0, np.minimum(1, (.082 * (1 - k_) + NR * k_) / np.maximum(rad, 1e-6)), 1); HV[:, 0] *= lim_; HV[:, 1] = NY + (HV[:, 1] - NY) * lim_; print("head verts", len(us), "tris", len(HT), "landmark error mm", np.abs(b + rbf(b) - t).max() * 1000)
EV = ey + rbf(ey)
for s_ in (1, -1):
    q = ey[:, 0] * s_ > 0; c0 = ey[q].mean(0); c1 = c0 + rbf(c0[None])[0]; EV[q] = c1 + (ey[q] - c0) * [1.10, 1., 1.10]; EV[q, 1] += EY - EV[q, 1].min() + .0014
def cyl(V, T, z0, z1, yc):
    u = np.arctan2(V[:, 0], -(V[:, 1] - yc)) / (2 * np.pi) + .5; v = (z1 - V[:, 2]) / (z1 - z0); seam = np.ptp(u[T], axis=1) > .5; ext = np.unique(T[seam][u[T[seam]] < .5]); m = {a: len(V) + i for i, a in enumerate(ext)}; T2 = T.copy()
    for i in np.flatnonzero(seam): T2[i] = [m.get(a, a) if u[a] < .5 else a for a in T[i]]
    idx = np.r_[np.arange(len(V)), ext]; u = np.r_[u, u[ext] + 1]; return idx, T2, np.stack([u, v[idx]], 1)
# eyelids that can close
BL = np.zeros_like(HV); ew = (e_["xo"] - e_["xi"]); em = (e_["xo"] + e_["xi"]) / 2; rm_ = (e_["ri"] + e_["ro"]) / 2
for s_ in (1, -1):
    q = EV[ey[:, 0] * s_ > 0]; ce_ = (q.min(0) + q.max(0)) / 2; r_ = (q.max(0) - q.min(0))[[0, 2]].mean() / 2; ce_[1] = q[:, 1].min() + r_; u_ = ((HV[:, 0] * s_ * HS) - em) / (ew / 2 + 1); arc_ = np.sqrt(np.maximum(1 - u_ ** 2, 0)); base_ = EZ - (np.interp(u_, [-1, 1], [e_["ri"], e_["ro"]]) - HROW) / HS; zu_, zl_ = base_ + arc_ * (rm_ - e_["top"]) / HS, base_ - arc_ * (e_["bot"] - rm_) / HS
    h_ = np.maximum(zu_ - zl_, 1e-5); v_ = (HV[:, 2] - zl_) / h_; on = (np.abs(u_) < 1) & (v_ > .45) & (v_ < 2.0) & (HV[:, 1] < ce_[1]); v2 = np.where(v_ < 1, .02 + (v_ - .45) * .08, .064 + (v_ - 1) * (2.0 - .064)); z2 = zl_ + v2 * h_; ys_ = ce_[1] - np.sqrt(np.maximum((r_ + .0014) ** 2 - (HV[:, 0] - ce_[0]) ** 2 - (z2 - ce_[2]) ** 2, 0)); y2 = np.where(v_ < 1.8, np.minimum(HV[:, 1], ys_), HV[:, 1]); BL[on] = np.stack([0 * z2, y2 - HV[:, 1], z2 - HV[:, 2]], 1)[on]
nz_ = CHIN + .006; nb = (np.abs(HV[:, 2] - nz_) < .006) & (HV[:, 1] > NY - .01); nw = min(np.abs(HV[nb, 0]).max(), .052); lo_ = np.clip((nz_ - HV[:, 2]) / .02, 0, 1); HV[:, 0] = np.where(np.abs(HV[:, 0]) > nw, np.sign(HV[:, 0]) * (np.abs(HV[:, 0]) * (1 - lo_) + nw * lo_), HV[:, 0]); kn = s01((CHIN + .002 - HV[:, 2:]) / .05); HW_ = HW_ * (1 - kn) + bone(spine_03=.80, neck_01=.20) * kn; print("neck half width", nw, "eyelid points", (np.abs(BL).sum(1) > 0).sum())
HZ0, HZ1, HYC = NZ - .035, EZ - (232 - HROW) / HS, -.042
ang_ = np.abs(np.arctan2(HV[:, 0], -(HV[:, 1] - HYC))); rw_ = HROW + (EZ - HV[:, 2]) * HS; hid = UNDERHAIR(ang_, rw_); HTv = HT[~hid[HT].all(1)]; nrm = HN(HV, HT); u_, HT = np.unique(HTv, return_inverse=True); HT = HT.reshape(-1, 3); HV, HW_, BL, nrm = HV[u_], HW_[u_], BL[u_], nrm[u_]; print("head tris left", len(HT))
idx, T2, U = cyl(HV, HT, HZ0, HZ1, HYC); U[:, 0] = U[:, 0] / 1.08 + .037; part("head", HV[idx], T2, U, "head", HW_[idx], "head", side=2, nfix=nrm[idx], blink=BL[idx])
eU = np.stack([(np.abs(EV[:, 0]) - .012) / .042 * .10 + (EV[:, 0] < 0) * .11, .9 + (EZ + .021 - EV[:, 2]) / .042 * .098], 1); part("eyes", EV, tris(ef), eU, "head", np.tile(bone(head=1), (len(EV), 1)), "eye", side=0)
hv = lambda n_: np.tile(bone(head=1), (n_, 1)); exec(open(HERE + "/hair.py", encoding="utf-8").read())

# ---------------------------------------------------------------- hands: base hand, gloves from the close-up
CL = np.array([(-64, 148), (-46, 188), (-8, 203), (37, 190), (80, 108), (-36, 104), (-13, 118), (12, 122), (41, 76), (-46, 80), (-38, 35), (-30, 0), (27, -3), (42, 22), (60, 90), (74, 75), (27, 150), (43, 150), (-14, 160), (4, 160), (-43, 150), (-27, 150), (-62, 128), (-48, 128), (-32, -40), (28, -40)], float) / 1000
exec(open(HERE + "/handpts.py", encoding="utf-8").read())
BJ = dict(zip([str(q) for q in BOLT["names"]], BOLT["head"]))
def handframe(J, sfx, sg): h0 = J["hand" + sfx]; f_ = unit(J["middle_01" + sfx] - h0); ac = J["index_01" + sfx] - J["pinky_01" + sfx]; bk = unit(np.cross(f_, ac)) * -sg; return h0, f_, unit(ac - f_ * (ac @ f_)), bk
def clhere(sfx, sg):
    """the same places on this fighter's hand, by way of the shared base mesh"""
    h0, f_, ac, bk = handframe(BJ, sfx, sg); X = BOLT["body_X"]; q = X - h0; on = np.linalg.norm(q, axis=1) < .24; L = np.stack([q @ ac, q @ f_], 1); L[~on] = 9; g0, g1, g2, g3 = handframe(J, sfx, sg); sc = np.linalg.norm(J["middle_01" + sfx] - g0) / np.linalg.norm(BJ["middle_01" + sfx] - h0); R = []
    for c in CL:
        i = np.argsort(np.linalg.norm(L - c, axis=1))[:4]; D_, j = BU.query(BOLT["body_UV"][i]); p = X0[j] - g0; l = np.stack([p @ g2, p @ g1], 1) + (c - L[i]) * sc; ok = (D_ < 1e-4) & (np.linalg.norm(L[i] - c, axis=1) < .02) & (np.linalg.norm(l - c * sc, axis=1) < .03); R.append(l[ok].mean(0) if ok.any() else c * sc)
    return np.array(R)
parts_ = ("hand", "thumb", "index", "middle", "ring", "pinky"); GLOVE = globals().get("GLOVE", None)
for sg, sfx in ((-1, "_r"), (1, "_l")):
    cl = clhere(sfx, sg); tp, tb = (RBFInterpolator(cl, q, kernel="thin_plate_spline", smoothing=1e-7) for q in (PA, BA)); h0, f_, ac, bk = handframe(J, sfx, sg); hw_ = sum(W0[:, names.index(n)] for n in names if n.endswith(sfx) and n.startswith(parts_)); q = X0 - h0; m_ = (hw_ > .02) & (q @ f_ > -.040); t_ = T0[m_[T0].all(1)]; us = np.unique(t_); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); v, t_ = X0[us], mp[t_]; n_ = HN(v, t_); L2 = np.stack([(v - h0) @ ac, (v - h0) @ f_], 1); pp, pb = tp(L2), tb(L2); back = n_ @ bk
    col = np.where((back > 0)[:, None], SHN[np.clip(pb[:, 1], 0, 1529).astype(int), np.clip(pb[:, 0], 0, 2719).astype(int)], SHN[np.clip(pp[:, 1], 0, 1529).astype(int), np.clip(pp[:, 0], 0, 2719).astype(int)]).astype(float); gl = ((col[:, 0] - col[:, 2]) > -6).astype(float) if GLOVE is None else np.full(len(v), GLOVE); ed = np.concatenate([t_[:, [0, 1]], t_[:, [1, 2]], t_[:, [2, 0]]])
    for _ in range(2): gl = .4 * gl + .6 * np.bincount(ed.ravel(), gl[ed[:, ::-1]].ravel(), len(v)) / np.maximum(np.bincount(ed.ravel(), minlength=len(v)), 1)
    v = v + n_ * (.0020 * gl)[:, None]; fb = (HN(v, t_) @ bk)[t_].mean(1) > 0; lo, hi = L2.min(0) - .004, L2.max(0) + .004; print("hand" + sfx, len(v), len(t_), "glove", gl.mean().round(2), lo.round(3), hi.round(3))
    for nm_, sel, pm in (("palm", ~fb, 1), ("back", fb, -1)):
        f = t_[sel]; u_, inv = np.unique(f, return_inverse=True); l2 = L2[u_]; part(nm_, v[u_], inv.reshape(-1, 3), np.stack([(l2[:, 0] - lo[0]) / (hi - lo)[0], (hi[1] - l2[:, 1]) / (hi - lo)[1]], 1), nm_, W0[us][u_], nm_, SP=np.c_[(pp if pm > 0 else pb)[u_], np.zeros(len(u_))], side=0, skip=sg > 0, nfix=n_[u_])
