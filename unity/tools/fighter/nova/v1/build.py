"""Nova from her sheets: clothing layers, sculpted head, hands and boots, painted by projecting the sheets.
   python build.py <sheets folder> <base npz> <out folder>      metres, Blender axes, fighter faces -Y"""
import sys, os, numpy as np, cv2, warnings; warnings.filterwarnings("ignore")
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
SH, BASE, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); HERE = os.path.dirname(os.path.abspath(__file__))
d = np.load(BASE); names = [str(n) for n in d["names"]]; J = dict(zip(names, d["head"])); NB = len(names); BOLT = np.load(HERE + "/bolt_uv.npz")
exec(open(HERE + "/lib.py", encoding="utf-8").read())
WHO = "nova"; SOLID = True             # SOLID: silver, fleece and shirt look like the backdrop, so holes in the outline belong to her
_, (EY, EZ) = 0, (d["eyes_X"][:, 1].min(), (d["eyes_X"][:, 2].min() + d["eyes_X"][:, 2].max()) / 2)
S, EROW, CX, CB = 921., 189.7, 340.5, 1700.; CS = 962. - EY * S; CS2 = CS + 1416      # body sheet: px per metre, eye row, centres (CS: x of y = 0 in the side picture)
HS, HX, HB_X, HY, HROW = 3315., 454., 2266., 1112., 577.                              # head sheet; HY = cornea in the side picture
zr = lambda r: EZ - (np.asarray(r, float) - EROW) / S
body, mb = figure("body"); head, mh = figure("head"); hand, mg = figure("hand")
# leggings: the bare part of the legs in the sheet becomes knitted cloth with the same light and shade
LEG_TINT = (78, 50, 58)
def leggings(im, r0, r1, tint):
    a = im[r0:r1].astype(np.float32); sk = np.clip((a[..., 2] - a[..., 0] - 14) / 18, 0, 1) * ((a[..., 1] - a[..., 0]) < .6 * (a[..., 2] - a[..., 0]) + 4); g = a.mean(2); sk = cv2.GaussianBlur(cv2.dilate(sk, np.ones((3, 3))), (0, 0), .8); m = np.median(g[sk > .9]); yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]; kn = 1 + .05 * np.sin(xx * 2.1) + .02 * np.random.default_rng(1).normal(size=g.shape)
    c = np.array(tint, np.float32) * ((g / m) ** 1.15 * kn)[..., None]; fade = np.clip(np.minimum(yy, a.shape[0] - yy) / 3, 0, 1); im[r0:r1] = np.clip(a * (1 - (sk * fade)[..., None]) + c * (sk * fade)[..., None], 0, 255).astype(np.uint8)
# leggings(body, 974, 1312, LEG_TINT)   # off: bare legs as on the sheet
SB = spread(body, mb, 5); SHN = spread(hand, mg, 5); Z = 3
def sharp(im): b = cv2.resize(im, None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC); return np.clip(b.astype(np.float32) * 1.7 - cv2.GaussianBlur(b, (0, 0), 3.2).astype(np.float32) * .7, 0, 255).astype(np.uint8)
big = sharp(SB)
BOX = dict(head=(0, 0, 1536, 920), torso=(1536, 0, 3072, 760), hair=(0, 920, 900, 1480), palm=(0, 1480, 470, 2048), back=(470, 1480, 940, 2048), col=(1536, 760, 2560, 960), lin=(1536, 960, 2560, 1160), leg=(1024, 1160, 1664, 2048), arm=(1664, 1160, 2184, 2048), hood=(2184, 1160, 2560, 1560), short=(2184, 1560, 2640, 2048), shoe=(2560, 760, 3072, 1560), fur=(2640, 1560, 3072, 1760), strap=(2640, 1760, 3072, 1840), gog=(900, 920, 1536, 1160), dark=(2640, 1840, 3072, 2048))
runs_ = lambda r: runs(mb, r)

# ---------------------------------------------------------------- jacket body: one closed ring per row, pushed in where the shirt shows
HW = tab([(300, 70), (318, 92), (335, 110), (350, 122), (370, 131), (400, 135), (440, 135), (480, 130), (520, 124), (550, 121.5), (580, 121), (600, 126), (625, 129), (636, 122), (645, 121), (670, 128), (690, 128)])
YF = tab([(300, 1012), (320, 996), (340, 981), (370, 960), (400, 949), (430, 938), (460, 926), (490, 920), (520, 919), (550, 920), (580, 919), (610, 918), (640, 921), (690, 924)])
YB = tab([(300, 1100), (320, 1112), (340, 1124), (370, 1135), (400, 1140), (460, 1141), (520, 1138), (580, 1132), (610, 1128), (636, 1110), (660, 1110), (690, 1112)])
def ringxy(r, grow=0., n=73):
    a, b = (YF(r) - CS) / S, (YB(r) - CS) / S; p = np.interp(r, [320, 420, 690], [2.05, 2.35, 2.4]); t = np.linspace(0, 2 * np.pi, n); x, y = sup(t - np.pi / 2, p); h = HW(r) / S + grow; dd = (b - a) / 2 + grow; return np.stack([x * h, (a + b) / 2 + y * dd], 1)
M = 53; jr = np.concatenate([[300, 306, 314, 323, 333, 344, 356], np.linspace(370, 610, 17), [622, 630, 636, 648, 660, 672, 684]]); V = []; tt = np.linspace(0, 2 * np.pi, M)
Vedge = tab([(300, 46), (335, 44), (352, 37), (385, 17), (418, 3), (440, 0), (700, 0)])
for r in jr:
    k = np.clip((r - 300) / 75, 0, 1) ** 1.1; nk = np.stack([.045 * np.sin(tt), -.028 - .046 * np.cos(tt)], 1); dip = np.maximum(np.cos(tt), 0) ** 2 * 20 * (1 - np.clip((r - 300) / 130, 0, 1)) + np.sin(tt) ** 2 * 16 * (1 - np.clip((r - 300) / 60, 0, 1)); q = np.stack([[np.interp(a, tt, ringxy(rr, 0, M)[:, c]) for a, rr in zip(tt, r + dip)] for c in (0, 1)], 1) if dip.max() > 1 else ringxy(r, 0, M)
    q = nk * (1 - k) + q * k; rr = r + dip; ve = Vedge(rr) / S; ins = np.clip((ve - np.abs(q[:, 0])) / .010, 0, 1) * (np.cos(tt) > 0) * .010 * np.clip((rr - 320) / 20, 0, 1); q[:, 1] += ins; V.append(np.c_[q, zr(rr)])
V = np.array(V); n = len(jr)
def jw(X):
    X = X.reshape(-1, 3); w = near(X); k = np.clip((zr(470) - X[:, 2]) / .22, 0, 1)[:, None]; sd = np.clip(X[:, 0] / .10, -1, 1)[:, None]; pel = bone(pelvis=.30, spine_01=.40, spine_02=.30) + np.maximum(sd, 0) * bone(thigh_l=.08) + np.maximum(-sd, 0) * bone(thigh_r=.08); return w * (1 - k) + pel * k
UU = np.stack(np.broadcast_arrays(np.linspace(0, 1, M)[None], ((jr - 300) / 384)[:, None]), -1)
ktop = np.clip((V[..., 2:].reshape(-1, 1) - zr(350)) / .04, 0, 1); part("jacket", V.reshape(-1, 3), quads(n, M), UU.reshape(-1, 2), "torso", jw(V) * (1 - ktop) + ktop * bone(spine_03=.8, neck_01=.2), "body", side=0, ref=(0, -.03))
E_ = V[-1]; inn = np.c_[-unit(E_[:, :2] - [0, -.045]) * .022, np.full(M, .012)]; lip(E_, inn, UU[-1], "hem")

# ---------------------------------------------------------------- hood opening: fleece lining, lapels, fur, bag
nv, nu = 8, 23
bs = curve([px(0, .030, 318), px(40, .020, 318), px(58, -.020, 320), px(53, -.066, 330), px(44, -.086, 345), px(24, -.114, 380), px(3, -.138, 419)], nu); rm = curve([px(0, .078, 292), px(62, .062, 293), px(106, .022, 298), px(119, -.020, 306), px(119, -.060, 325), px(114, -.090, 342), px(82, -.110, 356), px(50, -.125, 368), px(20, -.140, 396), px(4, -.147, 422)], nu)
COL = {}
for sg in (1, -1):
    B, R = bs * [sg, 1, 1], rm * [sg, 1, 1]; G = []
    for v in np.linspace(0, 1, nv): q = B * (1 - v) + R * v; o = unit(np.c_[q[:, :2] - [0, -.03], np.zeros(nu)]); bulge = np.interp(np.linspace(0, 1, nu), [0, .5, .7, 1], [-.012, -.004, .012, .003]); G.append(q + np.c_[o[:, :2] * 0, np.ones(nu)] * (bulge * np.sin(np.pi * v))[:, None] + o * (.008 * np.sin(np.pi * v) * np.interp(np.linspace(0, 1, nu), [0, .6, 1], [0, 1, .4]))[:, None])
    G = np.array(G); nn = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); fl = np.sign(np.einsum("ijk,ijk->", nn[:, :14], (G - [0, -.03, 0])[:, :14] * [1, 1, -1.5])); nn = nn * fl
    uu = np.stack(np.meshgrid(.5 + sg * .5 * np.linspace(0, 1, nu), np.linspace(1, 0, nv)), -1).reshape(-1, 2); w = near(G.reshape(-1, 3)) * .3 + .7 * bone(spine_03=.80, neck_01=.20); F = quads(nv, nu); th = .004 * np.concatenate([[1], np.ones(nv - 2), [.4]])[:, None, None]; out, inn = G + nn * th, G - nn * th; fo = F if fl > 0 else F[:, ::-1]
    part("collar", out.reshape(-1, 3), fo, uu, "col", w, "body", side=0); part("lining", inn.reshape(-1, 3), fo[:, ::-1], uu, "lin", w, "lining", side=0); part("rim", np.stack([out[-1], inn[-1]]).reshape(-1, 3), quads(2, nu) if fl > 0 else quads(2, nu)[:, ::-1], np.concatenate([uu[-nu:]] * 2), "lin", w[-2 * nu:], "lining", side=0)
fw_ = bone(spine_03=.80, neck_01=.20); full_ = np.concatenate([rm[:0:-1] * [-1, 1, 1], rm]); s_ = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(full_, axis=0), axis=1))]); cut = np.interp(.60, np.linspace(0, 1, nu), s_[nu - 1:] - s_[nu - 1]); NF, MF = 41, 9; q_ = np.linspace(s_[nu - 1] - cut, s_[nu - 1] + cut, NF); C = PchipInterpolator(s_, full_)(q_); C[:, 2] += .002; Tn = unit(np.gradient(C, axis=0)); up = np.array([0, 0, 1.]); A_ = unit(np.cross(Tn, up)); B_ = np.cross(A_, Tn); ph = np.linspace(0, 2 * np.pi, MF); end = np.minimum(1, np.minimum(np.arange(NF), NF - 1 - np.arange(NF)) / 3.) ** .5; rng = np.random.default_rng(7)
rad = .0215 * (.35 + .65 * end)[:, None] * (1 + .10 * rng.normal(size=(NF, MF))); rad[:, -1] = rad[:, 0]; V = C[:, None] + A_[:, None] * (rad * np.cos(ph))[..., None] + B_[:, None] * (rad * np.sin(ph))[..., None]; part("fur", V.reshape(-1, 3), quads(NF, MF), np.stack(np.broadcast_arrays(np.linspace(0, 1, NF)[:, None], np.linspace(0, 1, MF)[None]), -1).reshape(-1, 2), "fur", np.tile(fw_, (NF * MF, 1)), "fur", side=0, SN_=None)
FURC = (C, A_, B_, end)
hr = np.array([296, 304, 316, 330, 346, 362, 376, 388, 399, 408, 415.]); HB = tab([(296, 118), (316, 122), (330, 120), (350, 112), (370, 95), (390, 71), (404, 46), (415, 10)]); HY_ = tab([(296, 1168), (316, 1174), (340, 1177), (370, 1178), (390, 1174), (404, 1164), (415, 1146)]); mh_ = 21; V = []
for r in hr:
    t = np.linspace(-np.pi / 2, np.pi / 2, mh_); x = HB(r) / S * np.sin(t); a, b, h = (YF(r) - CS) / S, (YB(r) - CS) / S, HW(r) / S; ty = (a + b) / 2 + (b - a) / 2 * np.maximum(1 - np.minimum(np.abs(x) / h, 1) ** 2.3, 0) ** (1 / 2.3) - .006; y = ty + np.maximum((HY_(r) - CS) / S - b + .006, 0) * np.cos(t) ** .75; V.append(np.c_[x, y, np.full(mh_, zr(r))])
V = np.array(V); part("hood", V.reshape(-1, 3), quads(len(hr), mh_), np.stack(np.broadcast_arrays(np.linspace(0, 1, mh_)[None], ((hr - 296) / 119)[:, None]), -1).reshape(-1, 2), "hood", np.tile(bone(spine_03=.85, neck_01=.15), (V.size // 3, 1)), "body", side=0, ref=(0, .0))

# ---------------------------------------------------------------- sleeves
exec(open(HERE + "/limbs.py", encoding="utf-8").read())
sleeve(ox=[(340, 143), (370, 166), (400, 177.5), (430, 186), (460, 194), (490, 202), (520, 208.5), (550, 216), (580, 221), (610, 228.5), (640, 235.5), (670, 242.5), (700, 251), (725, 254), (734, 254), (742, 253), (775, 252)],
       wd=[(340, 48), (370, 52), (400, 51), (430, 50), (460, 49), (490, 48), (520, 47), (550, 46), (580, 45), (610, 44.5), (640, 43), (670, 41), (700, 39), (722, 37), (731, 33), (738, 29), (750, 28.5), (775, 27.5)],
       sc=[(340, 1062), (400, 1061), (460, 1071), (530, 1072), (580, 1069), (634, 1056), (686, 1037), (729, 1027), (755, 1016), (775, 1010)], sw=[(340, 50), (400, 53), (460, 50), (530, 46), (580, 44), (634, 42), (686, 40), (722, 37), (731, 34), (738, 32), (775, 30)],
       rows=np.concatenate([[346, 356, 368, 382, 398], np.linspace(414, 700, 17), [714, 724, 731, 738, 748, 758, 768, 773]]), r0=385., wrist=772., gather=[(400, 0), (560, .5), (600, 1), (660, .6), (715, 1), (730, 0)])

# ---------------------------------------------------------------- shorts, leggings with knee pads
SHIFT = tab([(.80, 0), (.72, .003), (.60, .015), (.42, .034), (.25, .040), (.10, .043), (.0, .034)])
outline = legoutline(700, 1290)
shorts(outline, crotch=826, hem=977, waist=655, wfac=[(655, .86), (690, .955), (720, 1)])
legs(outline, np.concatenate([[930, 965, 985, 1005, 1022, 1027, 1034, 1046], np.linspace(1060, 1130, 7), [1144, 1152, 1157, 1166], np.linspace(1185, 1290, 6), [1310, 1330]]))
LEGY = tab([(.75, 0), (.42, -.006), (.21, -.018), (0, -.018)]); SOLE = .0; D = 1.05594
boot(front=[(a * D, b * D) for a, b in ((1400, 874), (1396, 866), (1386, 861), (1380, 864), (1370, 863), (1358, 868), (1350, 880), (1346, 900), (1340, 922), (1330, 937), (1315, 949), (1295, 960), (1275, 969), (1255, 978), (1236, 985))], back=[(a * D, b * D) for a, b in ((1400, 1066), (1392, 1069), (1374, 1068), (1366, 1062), (1330, 1062), (1300, 1057), (1270, 1055), (1240, 1057), (1230, 1057))],
     width=[(1400 * D, .049), (1390 * D, .053), (1380 * D, .053), (1370 * D, .050), (1350 * D, .046), (1330 * D, .0425), (1300 * D, .040), (1270 * D, .041), (1220 * D, .0425)], gy=[(-.18, .92), (-.135, 1.0), (-.08, .96), (-.02, .90), (.02, .92), (.06, .95)], cx=[(-.18, .135), (.06, .113)], dy=-.018, collar=.90)
UNDERHAIR = lambda a, r: ((a > 1.55) & (r < 915)) | (r < 300)
exec(open(HERE + "/head.py", encoding="utf-8").read())
exec(open(HERE + "/bake.py", encoding="utf-8").read())
