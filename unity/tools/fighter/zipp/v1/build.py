"""Zipp from her sheets: clothing layers, sculpted head, hands and boots, painted by projecting the sheets.
   python build.py <sheets folder> <base npz> <out folder>      metres, Blender axes, fighter faces -Y"""
import sys, os, numpy as np, cv2, warnings; warnings.filterwarnings("ignore")
from scipy.interpolate import RBFInterpolator, PchipInterpolator
from scipy.spatial import cKDTree
SH, BASE, OUT = sys.argv[1:4]; os.makedirs(OUT, exist_ok=True); HERE = os.path.dirname(os.path.abspath(__file__))
d = np.load(BASE); names = [str(n) for n in d["names"]]; J = dict(zip(names, d["head"])); NB = len(names); BOLT = np.load(HERE + "/bolt_uv.npz")
exec(open(HERE + "/lib.py", encoding="utf-8").read())
WHO = "zipp"; SOLID = False
EY, EZ = d["eyes_X"][:, 1].min(), (d["eyes_X"][:, 2].min() + d["eyes_X"][:, 2].max()) / 2
S, EROW, CX, CB = 967., 202., 339.4, 1701.; CS = 962.4 - EY * S; CS2 = CS + 1416      # body sheet: px per metre, eye row, centres (CS: x of y = 0 in the side picture)
HS, HX, HB_X, HY, HROW = 3655., 447., 2272., 1062., 590.                              # head sheet; HY = cornea in the side picture
zr = lambda r: EZ - (np.asarray(r, float) - EROW) / S
body, mb = figure("body"); head, mh = figure("head"); hand, mg = figure("hand")
# leggings: the bare part of the legs in the sheet becomes knitted cloth with the same light and shade
LEG_TINT = (50, 47, 48)
def leggings(im, r0, r1, tint):
    a = im[r0:r1].astype(np.float32); sk = np.clip((a[..., 2] - a[..., 0] - 14) / 18, 0, 1) * ((a[..., 1] - a[..., 0]) < .6 * (a[..., 2] - a[..., 0]) + 4); g = a.mean(2); sk = cv2.GaussianBlur(cv2.dilate(sk, np.ones((3, 3))), (0, 0), .8); m = np.median(g[sk > .9]); yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]; kn = 1 + .05 * np.sin(xx * 2.1) + .02 * np.random.default_rng(1).normal(size=g.shape)
    c = np.array(tint, np.float32) * ((g / m) ** 1.15 * kn)[..., None]; fade = np.clip(np.minimum(yy, a.shape[0] - yy) / 3, 0, 1); im[r0:r1] = np.clip(a * (1 - (sk * fade)[..., None]) + c * (sk * fade)[..., None], 0, 255).astype(np.uint8)
# leggings(body, 888, 1396, LEG_TINT)   # off: bare legs as on the sheet
# the ponytail hides the back of the jacket in the sheet: put cloth there (mirrored from below)
_r = np.zeros(body.shape[:2], np.float32); cv2.fillPoly(_r, [np.array([(1652, 300), (1752, 300), (1768, 400), (1735, 452), (1662, 452), (1636, 400)])], 1); _h = cv2.dilate(((body.astype(int)[..., 2] < 175) & (_r > 0)).astype(np.uint8), np.ones((9, 9))).astype(np.float32) * (_r > 0); _h = cv2.GaussianBlur(cv2.morphologyEx(_h, cv2.MORPH_CLOSE, np.ones((15, 15))), (0, 0), 2)[..., None]; _m = body.copy(); _m[296:456] = body[456:616][::-1]; tailcloth = np.clip(body * (1 - _h) + _m * _h, 0, 255).astype(np.uint8)
SB = spread(body, mb, 5); SBT = spread(tailcloth, mb, 5); SHN = spread(hand, mg, 5); Z = 3
def sharp(im): b = cv2.resize(im, None, fx=Z, fy=Z, interpolation=cv2.INTER_CUBIC); return np.clip(b.astype(np.float32) * 1.7 - cv2.GaussianBlur(b, (0, 0), 3.2).astype(np.float32) * .7, 0, 255).astype(np.uint8)
big = sharp(SB); bigj = sharp(SBT)
BOX = dict(head=(0, 0, 1536, 920), torso=(1536, 0, 3072, 760), hair=(0, 920, 900, 1480), palm=(0, 1480, 470, 2048), back=(470, 1480, 940, 2048), col=(1536, 760, 2560, 960), lin=(1536, 960, 2560, 1160), leg=(1024, 1160, 1664, 2048), arm=(1664, 1160, 2184, 2048), hood=(2184, 1160, 2560, 1560), short=(2184, 1560, 2640, 2048), shoe=(2560, 760, 3072, 1560), tail=(2650, 1560, 3072, 1760), strap=(2640, 1760, 3072, 1840), gog=(900, 920, 1536, 1160), dark=(2640, 1840, 3072, 2048))
runs_ = lambda r: runs(mb, r)

# ---------------------------------------------------------------- jacket body: one closed ring per row, pushed in where the shirt shows
HW = tab([(296, 48), (312, 68), (325, 96), (336, 116), (348, 126), (370, 130), (400, 129), (440, 124), (480, 118), (520, 112), (550, 109.5), (580, 110), (602, 117), (622, 118.5), (628, 113), (640, 114), (660, 120), (680, 121)])
YF = tab([(296, 1030), (312, 1016), (330, 1000), (348, 985), (370, 972), (400, 960), (420, 951), (440, 943), (460, 934), (490, 930), (520, 930), (580, 930), (610, 930), (640, 934), (680, 938)])
YB = tab([(296, 1097), (312, 1103), (330, 1112), (360, 1123), (400, 1132), (460, 1135), (490, 1132), (520, 1129), (580, 1125), (610, 1120), (627, 1104), (640, 1103), (680, 1107)])
def ringxy(r, grow=0., n=73):
    a, b = (YF(r) - CS) / S, (YB(r) - CS) / S; p = np.interp(r, [320, 420, 690], [2.05, 2.35, 2.4]); t = np.linspace(0, 2 * np.pi, n); x, y = sup(t - np.pi / 2, p); h = HW(r) / S + grow; dd = (b - a) / 2 + grow; return np.stack([x * h, (a + b) / 2 + y * dd], 1)
M = 53; jr = np.concatenate([[300, 306, 314, 323, 333, 344, 356], np.linspace(370, 604, 17), [616, 623, 628, 638, 650, 662, 671]]); V = []; tt = np.linspace(0, 2 * np.pi, M)
Vedge = tab([(300, 46), (335, 45), (355, 41), (365, 32), (380, 20), (398, 10), (415, 3), (440, 0), (700, 0)])
for r in jr:
    k = np.clip((r - 300) / 75, 0, 1) ** 1.1; nk = np.stack([.039 * np.sin(tt), -.026 - .041 * np.cos(tt)], 1); dip = np.maximum(np.cos(tt), 0) ** 2 * 20 * (1 - np.clip((r - 300) / 130, 0, 1)) + np.sin(tt) ** 2 * 16 * (1 - np.clip((r - 300) / 60, 0, 1)); q = np.stack([[np.interp(a, tt, ringxy(rr, 0, M)[:, c]) for a, rr in zip(tt, r + dip)] for c in (0, 1)], 1) if dip.max() > 1 else ringxy(r, 0, M)
    q = nk * (1 - k) + q * k; rr = r + dip; ve = Vedge(rr) / S; ins = np.clip((ve - np.abs(q[:, 0])) / .010, 0, 1) * (np.cos(tt) > 0) * .010 * np.clip((rr - 320) / 20, 0, 1); q[:, 1] += ins; V.append(np.c_[q, zr(rr)])
V = np.array(V); n = len(jr)
def jw(X):
    X = X.reshape(-1, 3); w = near(X); k = np.clip((zr(470) - X[:, 2]) / .20, 0, 1)[:, None]; sd = np.clip(X[:, 0] / .10, -1, 1)[:, None]; pel = bone(pelvis=.30, spine_01=.40, spine_02=.30) + np.maximum(sd, 0) * bone(thigh_l=.08) + np.maximum(-sd, 0) * bone(thigh_r=.08); return w * (1 - k) + pel * k
UU = np.stack(np.broadcast_arrays(np.linspace(0, 1, M)[None], ((jr - 300) / 371)[:, None]), -1)
ktop = np.clip((V[..., 2:].reshape(-1, 1) - zr(350)) / .04, 0, 1); part("jacket", V.reshape(-1, 3), quads(n, M), UU.reshape(-1, 2), "torso", jw(V) * (1 - ktop) + ktop * bone(spine_03=.8, neck_01=.2), "body", side=0, ref=(0, -.03))
E_ = V[-1]; inn = np.c_[-unit(E_[:, :2] - [0, -.045]) * .022, np.full(M, .012)]; lip(E_, inn, UU[-1], "hem")

# ---------------------------------------------------------------- hood opening: fleece lining, lapels, fur, bag
nv, nu = 8, 23
bs = curve([px(0, .016, 314), px(38, .000, 317), px(47, -.025, 325), px(46, -.055, 339), px(40, -.080, 352), px(24, -.100, 374), px(3, -.122, 413)], nu); rm = curve([px(0, .026, 285), px(38, .014, 287), px(60, -.012, 301), px(77, -.036, 321), px(88, -.062, 349), px(62, -.089, 358), px(40, -.100, 363), px(22, -.113, 380), px(8, -.125, 404), px(4, -.130, 416)], nu)
COL = {}
for sg in (1, -1):
    B, R = bs * [sg, 1, 1], rm * [sg, 1, 1]; G = []
    for v in np.linspace(0, 1, nv): q = B * (1 - v) + R * v; o = unit(np.c_[q[:, :2] - [0, -.03], np.zeros(nu)]); bulge = np.interp(np.linspace(0, 1, nu), [0, .5, .7, 1], [.0, .004, .010, .002]); G.append(q + np.c_[o[:, :2] * 0, np.ones(nu)] * (bulge * np.sin(np.pi * v))[:, None] + o * (.008 * np.sin(np.pi * v) * np.interp(np.linspace(0, 1, nu), [0, .6, 1], [0, 1, .4]))[:, None])
    G = np.array(G); nn = unit(np.cross(np.gradient(G, axis=1), np.gradient(G, axis=0))); fl = np.sign(np.einsum("ijk,ijk->", nn[:, :14], (G - [0, -.03, 0])[:, :14] * [1, 1, -1.5])); nn = nn * fl
    uu = np.stack(np.meshgrid(.5 + sg * .5 * np.linspace(0, 1, nu), np.linspace(1, 0, nv)), -1).reshape(-1, 2); w = near(G.reshape(-1, 3)) * .3 + .7 * bone(spine_03=.80, neck_01=.20); F = quads(nv, nu); th = .004 * np.concatenate([[1], np.ones(nv - 2), [.4]])[:, None, None]; out, inn = G + nn * th, G - nn * th; fo = F if fl > 0 else F[:, ::-1]
    part("collar", out.reshape(-1, 3), fo, uu, "col", w, "body", side=0); part("lining", inn.reshape(-1, 3), fo[:, ::-1], uu, "lin", w, "lining", side=0); part("rim", np.stack([out[-1], inn[-1]]).reshape(-1, 3), quads(2, nu) if fl > 0 else quads(2, nu)[:, ::-1], np.concatenate([uu[-nu:]] * 2), "lin", w[-2 * nu:], "lining", side=0)

# ---------------------------------------------------------------- sleeves
exec(open(HERE + "/limbs.py", encoding="utf-8").read())
sleeve(ox=[(340, 133), (370, 157), (400, 167), (430, 175), (460, 181.5), (490, 187.5), (520, 193), (550, 198.5), (580, 203.5), (610, 208), (640, 213), (670, 219.5), (700, 224), (730, 230), (737, 229), (745, 226), (778, 224)],
       wd=[(340, 44), (370, 47), (400, 46), (430, 45), (460, 43), (490, 42), (520, 41), (550, 39.5), (580, 39), (610, 38), (640, 36.5), (670, 34.5), (700, 32.5), (728, 31), (736, 28), (743, 24), (760, 23), (778, 22)],
       sc=[(340, 1066), (400, 1072), (460, 1080), (510, 1082), (591, 1080), (655, 1058), (729, 1037), (760, 1025), (778, 1020)], sw=[(340, 44), (400, 47), (460, 44), (510, 42), (591, 41), (655, 39), (727, 34), (736, 30), (743, 27), (778, 25)],
       rows=np.concatenate([[346, 356, 368, 382, 398], np.linspace(414, 700, 17), [716, 728, 735, 742, 750, 760, 770, 777]]), r0=398., wrist=775., gather=[(400, 0), (560, .4), (600, .9), (660, .6), (720, .8), (735, 0)])

# ---------------------------------------------------------------- shorts, leggings with knee pads
HEMROW, LEGEND, SOLE, D = 897, 1376, .0, 1.05594; LEGY = tab([(.72, 0), (.40, -.010), (.12, -.028), (0, -.030)])
SHIFT = tab([(.75, 0), (.67, .003), (.55, .012), (.40, .026), (.25, .029), (.10, .031), (.0, .030)])
outline = legoutline(690, 1345)
shorts(outline, crotch=824, hem=897, waist=645, wfac=[(645, .90), (680, .965), (715, 1)])
legs(outline, np.concatenate([[862, 890, 904, 916], np.linspace(940, 1330, 22), [1350, 1362, 1376, 1395]]))
boot(front=[(a * D, b * D) for a, b in ((1391, 888), (1386, 880), (1376, 877), (1368, 879), (1358, 884), (1350, 895), (1344, 912), (1338, 932), (1330, 948), (1320, 958), (1310, 968), (1302, 976), (1297, 980))], back=[(a * D, b * D) for a, b in ((1391, 1078), (1384, 1083), (1376, 1083), (1355, 1078), (1330, 1072), (1310, 1066), (1297, 1062))],
     width=[(1391 * D, .045), (1384 * D, .049), (1372 * D, .049), (1360 * D, .046), (1345 * D, .042), (1330 * D, .038), (1315 * D, .035), (1297 * D, .033)], gy=[(-.153, .80), (-.125, .98), (-.09, 1.), (-.03, .88), (.02, .82), (.07, .80)], cx=[(-.15, .128), (.07, .114)], dy=-.030, collar=.86)
UNDERHAIR = lambda a, r: ((a > 2.05) & (r < 740)) | (r < 300); GLOVE = 1.
exec(open(HERE + "/head.py", encoding="utf-8").read())
exec(open(HERE + "/bake.py", encoding="utf-8").read())
