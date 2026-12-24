"""Lines the painted face up with the modelled one, evens out the light painted into the skin, and writes a small
material map (R skin, G gold and metal, B hair).   python face_fix.py <original textures> <Fighters folder>"""
import sys, numpy as np, cv2
SRC, OUT = sys.argv[1:3]
# where a feature is on the model : where it is in the painting (column, row)
MARKS = {
 "bolt": [((472,205),(470,206)),((552,205),(555,206)),((513,238),(512,246)),((513,248),(512,258)),((490,243),(491,253)),((536,243),(533,253)),((513,258),(512,275)),((513,267),(512,283)),((473,268),(478,283)),((553,268),(547,283)),((513,274),(512,294)),((513,288),(512,303)),((513,318),(512,330)),((468,300),(468,313)),((558,300),(558,313)),((455,275),(455,283)),((572,275),(572,283))],
 "glimmer": [((470,186),(469,186)),((556,186),(557,186)),((516,214),(512,225)),((516,231),(512,236)),((494,226),(492,233)),((536,226),(533,233)),((516,240),(512,252)),((516,247),(512,260)),((477,247),(479,260)),((551,247),(546,260)),((516,258),(512,273)),((516,269),(512,284)),((516,290),(512,303)),((472,274),(472,285)),((556,274),(556,285)),((460,250),(460,257)),((570,250),(570,257))]}
STILL = {"bolt": [(440,190),(588,190),(470,187),(555,187),(513,180),(513,150),(440,235),(588,235),(470,352),(558,352),(513,356),(440,130),(588,130),(430,300),(598,300)],
         "glimmer": [(440,170),(588,170),(470,168),(555,168),(513,165),(513,130),(436,215),(592,215),(460,330),(566,330),(513,330),(420,280),(605,280)]}
def tps(P, Q, X):
    f = lambda d: np.where(d > 0, d * d * np.log(np.maximum(d, 1e-9)), 0); n = len(P)
    K = f(np.linalg.norm(P[:, None] - P[None], axis=2)) + np.eye(n) * 8; A = np.zeros((n + 3, n + 3)); A[:n, :n] = K; A[:n, n] = 1; A[:n, n+1:] = P; A[n, :n] = 1; A[n+1:, :n] = P.T
    w = np.linalg.solve(A, np.vstack([Q - P, np.zeros((3, 2))])); return f(np.linalg.norm(X[:, None] - P[None], axis=2)) @ w[:n] + w[n] + X @ w[n+1:]
for n, marks in MARKS.items():
    im = cv2.imread(f"{SRC}/h_{n}_{n}_tex.jpg").astype(np.float32); H, W = im.shape[:2]; x0, x1, y0, y1 = 425, 602, 125, 360
    if n == "bolt":                                              # a patch with a hard edge on the forehead
        a, b = im[158:164, 519:550].mean((0, 1)), im[148:154, 519:550].mean((0, 1)); m = np.zeros((H, W, 1), np.float32); m[138:155, 520:549] = 1; m[:, :, 0] = cv2.GaussianBlur(m[:, :, 0], (0, 0), 1.0); im = im * (1 + m * (a / b - 1)); im[150:160, 517:552] = cv2.GaussianBlur(im, (0, 0), 2.2)[150:160, 517:552]
    P = np.array([m[0] for m in marks] + STILL[n], float); Q = np.array([m[1] for m in marks] + STILL[n], float)
    gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1)); D = tps(P, Q, np.stack([gx, gy], -1).reshape(-1, 2).astype(float)).reshape(gx.shape + (2,))
    e = np.minimum.reduce([gx - x0, x1 - 1 - gx, gy - y0, y1 - 1 - gy]) / 14.; e = np.clip(e, 0, 1)[..., None]; D = (D * e * e * (3 - 2 * e)).astype(np.float32)
    im[y0:y1, x0:x1] = cv2.remap(im, gx.astype(np.float32) + D[..., 0], gy.astype(np.float32) + D[..., 1], cv2.INTER_LANCZOS4)
    nr = cv2.imread(f"{SRC}/h_{n}_{n}_nrm.jpg").astype(np.float32); kx, ky = nr.shape[1] / W, nr.shape[0] / H; X0, X1, Y0, Y1 = int(x0*kx), int(x1*kx), int(y0*ky), int(y1*ky)
    Dn = cv2.resize(D, (X1 - X0, Y1 - Y0)); hx, hy = np.meshgrid(np.arange(X0, X1), np.arange(Y0, Y1)); nr[Y0:Y1, X0:X1] = cv2.remap(nr, (hx + Dn[..., 0] * kx).astype(np.float32), (hy + Dn[..., 1] * ky).astype(np.float32), cv2.INTER_LINEAR)
    hsv = cv2.cvtColor(np.clip(im, 0, 255).astype(np.uint8), cv2.COLOR_BGR2HSV).astype(np.float32); h, s, v = hsv[..., 0], hsv[..., 1] / 255, hsv[..., 2] / 255
    skin = ((h < 17) | (h > 172)) & (s > .16) & (s < .68) & (v > .30); gold = (h > 14) & (h < 30) & (s > .42) & (v > .38) & ~skin; skin = cv2.morphologyEx(skin.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5))); skin = cv2.morphologyEx(skin, cv2.MORPH_CLOSE, np.ones((9, 9))).astype(np.float32)
    # painted light on the face: keep the features, make left and right equally bright
    c = 513; r = 72; fy = slice(135, 335); L = im[fy, c - r:c + r].mean(2); w = np.clip(skin[fy, c - r:c + r], .02, 1); bl = lambda q: cv2.GaussianBlur(q, (0, 0), 9); low = bl(L * w) / bl(w); sym = np.maximum(low, low[:, ::-1]) * .75 + (low + low[:, ::-1]) * .125
    ex = np.clip((1 - ((np.arange(-r, r) / r) ** 2)[None] ) * 3, 0, 1) * np.clip(np.minimum(np.arange(200), 199 - np.arange(200)) / 25., 0, 1)[:, None] * cv2.GaussianBlur(w, (0, 0), 2)
    im[fy, c - r:c + r] *= (1 + (np.clip(sym / low, .8, 1.6) - 1) * ex)[..., None]
    m = cv2.erode(skin, np.ones((7, 7))) * (np.arange(H) > 372)[:, None]; g = lambda q: cv2.GaussianBlur(q, (0, 0), 7); sm = g(im * skin[..., None]) / np.maximum(g(skin), .02)[..., None]; m = cv2.GaussianBlur(m.astype(np.float32), (0, 0), 3)[..., None]; im = im * (1 - m * .85) + sm * m * .85   # arms: painted streaks stretch round the limb, so keep only the soft tone
    rows = np.arange(H)[:, None]; hair = (rows < (300 if n == "bolt" else 330)) * (1 - skin) * (v < .55) * (gold == 0)
    cv2.imwrite(f"{OUT}/h_{n}_{n}_tex.jpg", np.clip(im, 0, 255), [1, 95]); cv2.imwrite(f"{OUT}/h_{n}_{n}_nrm.jpg", np.clip(nr, 0, 255), [1, 95])
    mk = np.stack([hair, gold.astype(np.float32), skin], -1); mk = cv2.resize(cv2.GaussianBlur(mk.astype(np.float32), (0, 0), 1.2), (W // 3, H // 3), interpolation=cv2.INTER_AREA); cv2.imwrite(f"{OUT}/h_{n}_{n}_mat.png", (mk * 255).astype(np.uint8))
