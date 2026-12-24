# ---------------------------------------------------------------- head: base head pulled onto the face of the sheet
X0, F0, W0 = d["body_X"].astype(float), d["body_F"], d["body_W"]; ey, ef = d["eyes_X"].astype(float), d["eyes_F"]; tris = lambda F: np.array([[f[0], f[k], f[k + 1]] for f in F for k in range(1, (f >= 0).sum() - 1)]); YE = -.123
T0 = tris(F0); keep = (X0[T0, 2] > 1.335).all(1) & (np.abs(X0[T0, 0]) < .12).all(1)
_c = X0[T0].mean(1); keep &= ~((_c[:, 2] > 1.625) | (_c[:, 2] > 1.600) & (_c[:, 1] > -.095) | (_c[:, 1] > -.015) & (_c[:, 2] > 1.490))                      # under the hair nobody sees it
_z = (np.abs(X0[:, 0]) < .036) & (X0[:, 2] > 1.455) & (X0[:, 2] < 1.54) & (X0[:, 1] < -.03); _q = X0[_z]; _t = cKDTree(_q[:, [0, 2]])
for _i in np.flatnonzero(keep & (np.abs(_c[:, 0]) < .030) & (_c[:, 2] > 1.462) & (_c[:, 2] < 1.509) & (_c[:, 1] < -.03)): keep[_i] = _c[_i, 1] < _q[_t.query_ball_point(_c[_i, [0, 2]], .005), 1].min() + .011
ht = T0[keep]
def tgt(x, r, sx): return [(x - HX) / HS, YE + (sx - HY) / HS, EZ - (r - HROW) / HS]
lm = [  # base (m)            sheet: front x (or offset from the centre), row, side x
    ((0, -.1532, 1.5228), (450, 745, 1043)), ((0, -.1439, 1.5358), (450, 703, 1068)), ((0, -.1356, 1.557), (450, 652, 1089)), ((0, -.1368, 1.5748), (450, 600, 1078)), ((0, -.1320, 1.5913), (450, 550, 1083)), ((0, -.1243, 1.6076), (450, 505, 1097)), ((0, -.1008, 1.6359), (450, 425, 1150)),
    ((0, -.1467, 1.5120), (450, 772, 1076)), ((0, -.1510, 1.5040), (450, 800, 1066)), ((0, -.1516, 1.5010), (450, 808, 1064)), ((0, -.1447, 1.4935), (450, 829, 1080)), ((0, -.1497, 1.4878), (450, 845, 1073)), ((0, -.1478, 1.4797), (450, 860, 1083)), ((0, -.1396, 1.4736), (450, 873, 1097)), ((0, -.1388, 1.4666), (450, 893, 1098)), ((0, -.1325, 1.4573), (450, 919, 1110)), ((0, -.1118, 1.4528), (450, 934, 1150)), ((0, -.0828, 1.4487), (450, 936, 1222)), ((0, -.0721, 1.4253), (450, 980, 1256))]
def lr2(b, off, r, sx): lm.append(((b[0], b[1], b[2]), (HX + off, r, sx))); lm.append(((-b[0], b[1], b[2]), (HX - off, r, sx)))
near_f = lambda x, z: (lambda c: np.array([x, c[np.argmin(np.hypot(c[:, 0] - x, c[:, 2] - z) + .35 * (c[:, 1] + .16)), 1], z]))(X0[(X0[:, 1] < -.09) & (X0[:, 2] > 1.44)])
sil = lambda z: max((q for q in X0[(np.abs(X0[:, 2] - z) < .007) & (X0[:, 1] < -.05)]), key=lambda q: q[0])
ysx = lambda y: HY + (y - YE) * HS * (1.22 if y > YE else 1.0)                 # depth of the cheeks: the base head, a little deeper
def fl(x, z, off, r, sx): q = near_f(x, z); lr2(q, off, r, ysx(q[1]) if sx is None else sx)
fl(.0185, 1.520, 50, 749, 1106); fl(.024, 1.4915, 68, 826, 1124); fl(.013, 1.5025, 25, 803, 1072); fl(.030, 1.5745, 80, 596, 1104); fl(.046, 1.568, 130, 606, None); fl(.030, 1.60, 80, 520, 1105); fl(.043, 1.523, 110, 730, None); fl(.032, 1.505, 90, 790, None); fl(.025, 1.468, 60, 892, 1118)
for z, off, r, sx in ((1.545, 171, 680, 1262), (1.525, 168, 735, 1262), (1.505, 153, 792, 1262), (1.488, 132, 846, 1240), (1.474, 106, 880, 1215), (1.61, 168, 520, 1300), (1.575, 171, 610, 1290)): q = sil(z); print('sil', z, q.round(4), 'depth', round(ysx(q[1])), 'picture', sx); lr2(q, off, r, ysx(q[1]))
lr2((.069, -.047, 1.5055), 183, 768, 1345); lr2((.077, -.035, 1.545), 200, 655, 1375); lr2((.076, -.035, 1.522), 196, 725, 1375)
lm += [((0, .055, 1.584), (450, 580, 1560)), ((0, .042, 1.625), (450, 460, 1530)), ((0, -.0364, 1.6614), (450, 365, 1340)), ((0, .013, 1.480), (450, 860, 1470)), ((0, .024, 1.645), (450, 405, 1480))]
# eye openings: read them off the base head by looking at it from the front
def look(P3, T, val, box, k):
    w, h = int((box[1] - box[0]) * k), int((box[3] - box[2]) * k); im = np.zeros((h, w), np.int32); a = np.stack([(P3[:, 0] - box[0]) * k, (box[3] - P3[:, 2]) * k], 1)
    for i in np.argsort(-P3[T, 1].min(1)): cv2.fillPoly(im, [np.round(a[T[i]] * 16).astype(np.int32)], int(val[i]), 8, 4)
    return im
et = tris(ef) + len(X0); A3 = np.concatenate([X0, ey]); nm = np.cross(A3[ht[:, 1]] - A3[ht[:, 0]], A3[ht[:, 2]] - A3[ht[:, 0]]); fr = ht[nm[:, 1] < 0]; T = np.concatenate([fr, et]); im = look(A3, T, np.r_[np.ones(len(fr)), np.full(len(et), 2)], (0, .07, 1.52, 1.59), 8000) == 2; ys, xs = np.nonzero(im); xx, zz = xs / 8000, 1.59 - ys / 8000
def at(x): q = np.abs(xx - x) < .0006; return zz[q].min(), zz[q].max()
xi, xo = np.percentile(xx, [.5, 99.5]); mid = (xi + xo) / 2; print("base eye", xi, xo, at(mid)); yb_ = lambda x: YE + max(0, abs(x - .030) - .004) ** 2 * 28
lr2((xi, yb_(xi) , np.mean(at(xi + .001))), 42, 662, 1134); lr2((xo, yb_(xo) , np.mean(at(xo - .001))), 127, 656, 1154); lr2((mid, YE, at(mid)[1]), 84, 637, 1121); lr2((mid, YE, at(mid)[0]), 84, 667, 1126)
b = np.array([q[0] for q in lm]); t = np.array([tgt(*q[1]) for q in lm]); fix = np.array([[x, y, z] for x in (-.10, 0, .10) for y in (-.09, .05) for z in (1.30, 1.36)]); b, t = np.concatenate([b, fix]), np.concatenate([t, fix]); rbf = RBFInterpolator(b, t - b, kernel="thin_plate_spline", smoothing=2e-6)
us = np.unique(ht); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); HV = X0[us] + rbf(X0[us]); HT = mp[ht]; HW_ = W0[us]; k_ = np.clip((1.425 - HV[:, 2]) / .03, 0, 1); rad = np.hypot(HV[:, 0], HV[:, 1] + .013); lim_ = np.where(k_ > 0, np.minimum(1, (.085 * (1 - k_) + .056 * k_) / np.maximum(rad, 1e-6)), 1); HV[:, 0] *= lim_; HV[:, 1] = -.013 + (HV[:, 1] + .013) * lim_; res = b + rbf(b) - t; print("head verts", len(us), "tris", len(HT), "landmark error mm", np.abs(res).max() * 1000)
EV = ey + rbf(ey)
for s_ in (1, -1):                                                          # keep the eyeballs round: move and scale them, do not bend them
    q = ey[:, 0] * s_ > 0; c0 = ey[q].mean(0); c1 = c0 + rbf(c0[None])[0]; EV[q] = c1 + (ey[q] - c0) * [1.20, 1.10, 1.18]; EV[q, 1] += YE - EV[q, 1].min() + .0022
HN = lambda V, T: unit(np.stack([np.bincount(T.ravel(), np.repeat(np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])[:, k], 3), len(V)) for k in range(3)], 1))
AXY = lambda z: np.interp(z, [1.405, 1.455], [-.013, -.06])
def cyl(V, T, z0, z1):
    yc = AXY(V[:, 2])
    u = np.arctan2(V[:, 0], -(V[:, 1] - yc)) / (2 * np.pi) + .5; v = (z1 - V[:, 2]) / (z1 - z0); seam = np.ptp(u[T], axis=1) > .5; ext = np.unique(T[seam][u[T[seam]] < .5]); m = {a: len(V) + i for i, a in enumerate(ext)}; T2 = T.copy()
    for i in np.flatnonzero(seam): T2[i] = [m.get(a, a) if u[a] < .5 else a for a in T[i]]
    idx = np.r_[np.arange(len(V)), ext]; u = np.r_[u, u[ext] + 1]; return idx, T2, np.stack([u, v[idx]], 1)
# eyelids that can close
BL = np.zeros_like(HV)
for s_ in (1, -1):
    q = EV[ey[:, 0] * s_ > 0]; ce_ = (q.min(0) + q.max(0)) / 2; r_ = (q.max(0) - q.min(0))[[0, 2]].mean() / 2; ce_[1] = q[:, 1].min() + r_; w_ = 127 - 42; u_ = ((HV[:, 0] * s_ * HS) - 84.5) / (w_ / 2 + 1); arc_ = np.sqrt(np.maximum(1 - u_ ** 2, 0)); base_ = EZ - (np.interp(u_, [-1, 1], [662, 656]) - HROW) / HS; zu_, zl_ = base_ + arc_ * 22 / HS, base_ - arc_ * 8 / HS
    h_ = np.maximum(zu_ - zl_, 1e-5); v_ = (HV[:, 2] - zl_) / h_; on = (np.abs(u_) < 1) & (v_ > .45) & (v_ < 2.2) & (HV[:, 1] < ce_[1]); v2 = np.where(v_ < 1, .02 + (v_ - .45) * .08, .064 + (v_ - 1) * (2.2 - .064) / 1.2); z2 = zl_ + v2 * h_; ys_ = ce_[1] - np.sqrt(np.maximum((r_ + .0014) ** 2 - (HV[:, 0] - ce_[0]) ** 2 - (z2 - ce_[2]) ** 2, 0)); y2 = np.where(v_ < 2, np.minimum(HV[:, 1], ys_), HV[:, 1]); BL[on] = np.stack([0 * z2, y2 - HV[:, 1], z2 - HV[:, 2]], 1)[on]
print("eyelid points", (np.abs(BL).sum(1) > 0).sum())
kn = np.clip((1.432 - HV[:, 2:]) / .055, 0, 1); kn = kn * kn * (3 - 2 * kn); HW_ = HW_ * (1 - kn) + bone(spine_03=.72, neck_01=.28) * kn
idx, T2, U = cyl(HV, HT, 1.33, 1.70); nrm = HN(HV, HT); U[:, 0] = U[:, 0] / 1.08 + .037; part("head", HV[idx], T2, U, "head", HW_[idx], "head", side=2, nfix=nrm[idx], blink=BL[idx])
eU = np.stack([(np.abs(EV[:, 0]) - .012) / .052 * .10 + (EV[:, 0] < 0) * .11, .9 + (EZ + .024 - EV[:, 2]) / .052 * .098], 1); part("eyes", EV, tris(ef), eU, "head", np.tile(bone(head=1), (len(EV), 1)), "eye", side=0)
print("neck", np.abs(HV[np.abs(HV[:, 2] - 1.41) < .01]).max(0), HV[np.abs(HV[:, 2] - 1.41) < .01].min(0))

# ---------------------------------------------------------------- hair: big round volume from the outlines, ringlets on top of it
hv = lambda n_: np.tile(bone(head=1), (n_, 1)); rng = np.random.default_rng(4); IN = 10
tabl = lambda pts: (lambda r: np.interp(r, *np.array(pts, float).T))
FW = tabl([(246, 0), (252, 95), (264, 160), (280, 205), (302, 245), (340, 290), (380, 318), (420, 344), (460, 362), (500, 372), (560, 380), (620, 382), (700, 374), (740, 356), (780, 332), (820, 302), (860, 266), (905, 210)]); YFh = tabl([(246, 1350), (252, 1255), (264, 1200), (280, 1160), (302, 1122), (340, 1078), (380, 1052), (420, 1036), (460, 1028), (500, 1030), (700, 1040), (760, 1060), (860, 1110), (905, 1140)]); YBh = tabl([(246, 1350), (252, 1445), (264, 1500), (280, 1535), (302, 1575), (340, 1620), (380, 1662), (420, 1692), (460, 1712), (500, 1724), (580, 1738), (700, 1730), (740, 1712), (780, 1702), (820, 1672), (860, 1635), (905, 1595)])
RIM = lambda th: np.interp(np.abs(th), [0, .3, .55, .8, .95, 1.08, 1.2, 1.4, 1.8, np.pi], [452, 462, 490, 545, 610, 735, 840, 888, 902, 902]) + 7 * np.sin(th * 9)
_r = np.linspace(246, 905, 400); _l = np.concatenate([[0], np.cumsum(np.hypot(np.diff(FW(_r)), np.diff(_r)))])
def shell(th, v, lift=0.):
    """hair surface: th = angle round the head (0 = front, + = the fighter's left), v = 0 top .. 1 rim, more hangs below"""
    th, v = np.broadcast_arrays(np.asarray(th, float), np.asarray(v, float)); b_ = RIM(th); vv = np.clip(v, 0, 1); r = np.interp(vv * np.interp(b_, _r, _l), _l, _r); s_, c_ = np.sin(th), np.cos(th); p = 2.15; s_, c_ = np.sign(s_) * np.abs(s_) ** (2 / p), np.sign(c_) * np.abs(c_) ** (2 / p); yf, yb = YFh(r), YBh(r)
    P3 = np.stack([(5 + (FW(r) - IN) * s_) / HS, YE + ((yf + yb) / 2 - (yb - yf - 2 * IN) / 2 * c_ - HY) / HS, EZ - (r - HROW) / HS], -1); o = unit(P3 - [0, -.02, 1.60]); return P3 + o * (np.asarray(lift) * np.ones_like(v))[..., None] + np.maximum(v - 1, 0)[..., None] * (np.array([0, 0, -.24]) + o * [.02, .02, 0])
nr_, na = 14, 60; vr = np.linspace(0, 1, nr_); aa = np.linspace(-np.pi, np.pi, na + 1); VV, AA = np.meshgrid(vr, aa, indexing="ij"); bump = (.0060 * np.abs(np.sin(AA * 9 + 2.2 * np.sin(VV * 5 + AA * 2))) + .005 * np.sin(VV * 13 + AA * 5) * np.sin(AA * 4 + 1)) * np.minimum(1, VV * 4) - .009
part_ = -.016 * np.exp(-((AA + .35) / .35) ** 2) * np.exp(-((VV - .12) / .16) ** 2)        # the dip of the parting
V = shell(AA, VV, bump + part_); rim = V[-1]; cc = np.array([0, -.035, 0]); sc_ = lambda k, dz: cc * (1 - k) + rim * k * [1, 1, 0] + rim * [0, 0, 1] + [0, 0, dz]; V = np.concatenate([V, [sc_(np.array([.80, .80, 1]), .000), sc_(np.array([.60, .60, 1]), .008), sc_(np.array([.40, .40, 1]), .022)]]) if False else np.concatenate([V, [(rim - cc) * [k, k, 1] + cc + [0, 0, dz] for k, dz in ((.82, .002), (.62, .010), (.42, .024))]])
hu = np.stack(np.broadcast_arrays((AA[:1] + np.pi) / (2 * np.pi), np.linspace(0, 1, nr_)[:, None]), -1).reshape(-1, 2); ns_ = nr_ * (na + 1); VI = V[nr_ - 1:].reshape(-1, 3); V = V[:nr_]; part("hair", V.reshape(-1, 3), quads(nr_, na + 1), hu, "hair", hv(ns_), "hair", side=2)
u1 = np.linspace(-.5, .5, na + 1); u1 = .5 + np.sign(u1) * np.minimum(.5, np.abs(u1) * .72 + .14 * np.minimum(1, np.abs(u1) / .08)); hu = np.stack(np.broadcast_arrays(u1[None], np.array([.92, .80, .66, .50])[:, None]), -1).reshape(-1, 2); part("hairin", VI, quads(4, na + 1), hu, "hair", hv(len(VI)), "hair", side=2, nobake=True)       # the inside of the volume, next to the face and neck
def ringlet(th, v0, ln, half, lift, k, seg=6, tip=0., root=-.006, sway=.0, roll=None, deep=1.):
    s_ = np.linspace(0, 1, seg); per = ln / .24; v = v0 + s_ * per * (.9 if v0 > .3 else .75); a_ = th + sway * s_ + rng.uniform(-.09, .09) * np.sin(s_ * 4 + rng.uniform(0, 6)); c = shell(a_, v, root + (lift - root) * np.minimum(1, s_ * 3) ** .8 + tip * s_ ** 2 + .0025 * np.sin(s_ * 5 + rng.uniform(0, 6))); c = (c - cc) * [deep, deep, 1] + cc; tn = unit(np.gradient(c, axis=0)); o = unit(c - [0, -.02, 1.60]); sd = unit(np.cross(tn, o)); up_ = unit(np.cross(sd, tn)); roll = rng.uniform(-.5, .5) if roll is None else roll; wd = sd * np.cos(roll) + up_ * np.sin(roll); w = half * np.interp(s_, [0, .15, .8, 1], [.8, 1, 1, .8])[:, None]
    V = np.stack([c - wd * w, c + wd * w], 1).reshape(-1, 3); nn = np.stack([unit(up_ - .7 * sd), unit(up_ + .7 * sd)], 1).reshape(-1, 3); u0 = [.02, .98] if rng.random() < .5 else [.98, .02]; part("lock", V, quads(seg, 2), np.zeros((seg * 2, 2)), "lock", hv(seg * 2), "hair", side=2, nobake=True, nlock=nn); P[-1]["U"] = np.stack([(k + np.tile(u0, seg)) / 4, np.repeat(s_, 2) * .985 + .008], 1) * [AW, AH]; P[-1]["card"] = True
R_ = rng.uniform; sgn = lambda: rng.choice([-1, 1])
for i in range(290): ringlet(R_(-np.pi, np.pi), R_(.05, .80) ** .8, R_(.06, .11), R_(.0095, .0135), R_(-.001, .011), int(rng.integers(0, 2)), sway=R_(-.16, .16))
for i in range(90): ringlet(R_(1.12, np.pi) * sgn(), R_(.66, .93), R_(.05, .09), R_(.009, .013), R_(.000, .010), int(rng.integers(0, 2)), tip=R_(-.012, .008), sway=R_(-.1, .1))
for i in range(60): ringlet(R_(-1.05, 1.05), R_(.58, .84), R_(.035, .06), R_(.007, .010), R_(.000, .008), int(rng.integers(0, 3)), tip=-.012 * rng.random(), sway=R_(-.2, .2))
for i in range(98): ringlet(R_(.80, 1.40) * (1 if i % 2 else -1), R_(.40, .82), R_(.06, .10), R_(.008, .012), 0, int(rng.integers(0, 2)), deep=R_(.50, .90), roll=R_(-.7, .7), sway=R_(-.1, .1))       # beside the face
for i in range(70): ringlet(R_(-np.pi, np.pi), R_(.10, .85), R_(.05, .08), R_(.009, .012), R_(.012, .020), 2, tip=R_(.004, .022), roll=R_(-1.2, 1.2), sway=R_(-.2, .2), seg=6)
for i in range(58): ringlet(R_(-np.pi, np.pi), R_(.02, .95), R_(.035, .065), R_(.007, .011), R_(.008, .015), int(rng.integers(1, 4)), tip=R_(.002, .015), roll=R_(-1.4, 1.4), sway=R_(-.35, .35), seg=5)

# ---------------------------------------------------------------- hands: base hand, gloves from the close-up
CL = np.array([(-65, 88), (-31, 160), (7, 170), (37, 158), (55, 125), (-32, 95), (-14, 100), (10, 98), (30, 88), (41, 74), (-37, 58), (-52, 50), (-46, 35), (-24, 10), (-22, -5), (24, -5), (28, 15), (37, 45), (41, 80), (-26, 116), (6, 122), (28, 113), (42, 100), (-30, 134), (8, 146), (34, 134), (-57, 66), (-22, -35), (21, -35)], float) / 1000
PA = np.array([(345, 640), (625, 196), (822, 130), (980, 204), (1140, 392), (590, 625), (725, 632), (870, 635), (1000, 710), (1065, 745), (575, 840), (440, 880), (480, 960), (595, 1140), (610, 1200), (1005, 1200), (1020, 1120), (1062, 960), (1090, 690), (645, 485), (803, 450), (950, 505), (1085, 520), (627, 360), (812, 285), (970, 360), (410, 790), (612, 1290), (1005, 1290)], float)
BA = np.array([(2350, 625), (2100, 200), (1900, 133), (1740, 208), (1580, 398), (2130, 625), (1990, 660), (1855, 660), (1725, 730), (1655, 760), (2150, 850), (2260, 900), (2230, 975), (2105, 1130), (2095, 1200), (1715, 1200), (1700, 1090), (1665, 960), (1625, 700), (2085, 470), (1905, 445), (1755, 505), (1620, 530), (2092, 330), (1905, 270), (1738, 345), (2300, 790), (2090, 1290), (1720, 1290)], float)
CL[:, 0] *= -1
tp, tb = (RBFInterpolator(CL * [1, 1], q, kernel="thin_plate_spline", smoothing=1e-7) for q in (PA, BA)); parts_ = ("hand", "thumb", "index", "middle", "ring", "pinky")
for sg, sfx in ((-1, "_r"), (1, "_l")):
    h0 = J["hand" + sfx].astype(float); f_ = unit(J["middle_01" + sfx] - h0); ac = J["index_01" + sfx] - J["pinky_01" + sfx]; bk = unit(np.cross(f_, ac)) * -sg; ac = unit(ac - f_ * (ac @ f_)); hw_ = sum(W0[:, names.index(n)] for n in names if n.endswith(sfx) and n.startswith(parts_)); q = X0 - h0; m_ = (hw_ > .02) & (q @ f_ > -.032); t_ = T0[m_[T0].all(1)]; us = np.unique(t_); mp = -np.ones(len(X0), int); mp[us] = np.arange(len(us)); v, t_ = X0[us], mp[t_]; n_ = HN(v, t_); L2 = np.stack([(v - h0) @ ac, (v - h0) @ f_], 1); pp, pb = tp(L2), tb(L2); back = n_ @ bk
    col = np.where((back > 0)[:, None], SHN[np.clip(pb[:, 1], 0, 1529).astype(int), np.clip(pb[:, 0], 0, 2719).astype(int)], SHN[np.clip(pp[:, 1], 0, 1529).astype(int), np.clip(pp[:, 0], 0, 2719).astype(int)]).astype(float); gl = (col.max(1) < 118).astype(float); ed = np.concatenate([t_[:, [0, 1]], t_[:, [1, 2]], t_[:, [2, 0]]]); 
    for _ in range(2): gl = .4 * gl + .6 * np.bincount(ed.ravel(), gl[ed[:, ::-1]].ravel(), len(v)) / np.maximum(np.bincount(ed.ravel(), minlength=len(v)), 1)
    v = v + n_ * (.0022 * gl)[:, None]; fb = (HN(v, t_) @ bk)[t_].mean(1) > 0; print("hand" + sfx, len(v), len(t_), "glove", gl.mean().round(2))
    for nm_, sel, pm in (("palm", ~fb, 1), ("back", fb, -1)):
        f = t_[sel]; u_, inv = np.unique(f, return_inverse=True); l2 = L2[u_]; part(nm_, v[u_], inv.reshape(-1, 3), np.stack([(l2[:, 0] + .082) / .176, (.208 - l2[:, 1]) / .256], 1), nm_, W0[us][u_], nm_, SP=np.c_[(pp if pm > 0 else pb)[u_], np.zeros(len(u_))], side=0, skip=sg > 0, nfix=n_[u_])
