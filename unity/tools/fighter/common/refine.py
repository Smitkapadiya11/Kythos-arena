"""Finishing steps for a built fighter: python common/refine.py <name> [steps]   steps: hands,cuffs,hair,face,cloth (default all)
Reads the plain build (mesh_b.npz, tex_b.png, ...; made from mesh.npz, tex.png by `keep`), writes mesh.npz, tex.png, nrm.png, mat.png, hair.png."""
import sys, os, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import numpy as np, cv2; import hands as H
K = "C:/Users/you/Documents/KythosArena/unity/"; n = sys.argv[1]; steps = sys.argv[2].split(",") if len(sys.argv) > 2 else ["hands", "cuffs", "hair", "face", "cloth"]; O = K + "work/" + n; d = np.load(O + "/mesh_b.npz"); m = {k: d[k] for k in d.files}; tex, nrm, mat, hair = (cv2.imread(f"{O}/{f}_b.png", -1) for f in ("tex", "nrm", "mat", "hair")); q = np.load(O + "/prep.npz"); J = dict(zip(map(str, q["jn"]), q["J"])); ao = q["ao"]
# cuffs: atlas row of the start, then for the palm view and the back view: centre, half width, top row, bottom row, side of the thumb
CUFF = dict(bolt=(1950, ((646, 236, 1212, 1345, 1), (2073, 236, 1158, 1310, -1))), moss=(1945, ((735, 240, 1235, 1420, 1), (2013, 245, 1175, 1370, -1))), pike=(1936, ((810, 205, 1240, 1480, -1), (1905, 205, 1300, 1530, 1))), zipp=(1942, ((2000, 188, 1105, 1255, 1), (718, 188, 1095, 1255, -1))), nova=(1942, ((672, 195, 1175, 1400, 1), (2050, 195, 1200, 1400, -1))), tank=(1972, ((1808, 198, 1130, 1300, 1), (910, 198, 1140, 1300, -1))))
fr = None
if "hands" in steps: m, ao, fr = H.hands(m, J, ao, tex, nrm, mat, n == "zipp")
if "cuffs" in steps: H.cuffs(m, fr, J, tex, nrm, mat, cv2.imread(f"{K}sheets/{n}_hand.png"), CUFF[n])
for s in ("hair", "face", "cloth"):
    if s in steps and os.path.exists(os.path.join(os.path.dirname(os.path.abspath(__file__)), s + ".py")): M = __import__(s); m, ao = M.run(n, m, J, ao, tex, nrm, mat, hair, K)
np.savez(O + "/mesh.npz", **m); [cv2.imwrite(f"{O}/{f}.png", i) for f, i in (("tex", tex), ("nrm", nrm), ("mat", mat), ("hair", hair))]; print("TRIS", len(m["F"]), "verts", len(m["V"]))
