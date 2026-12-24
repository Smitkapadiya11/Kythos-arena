"""Joints of the skeleton and soft contact shadow (occlusion per vertex): blender -b --factory-startup -P common/prep.py -- <old fbx> <mesh npz> <out npz>"""
import bpy, sys, numpy as np; from mathutils import Vector; from mathutils.bvhtree import BVHTree
OLD, IN, OUT = sys.argv[-3:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=OLD); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); b_ = arm.data.bones
d = np.load(IN); V, F, N, P, card = d["V"], d["F"], d["N"], d["part"], d["card"]; rng = np.random.default_rng(1); D = rng.normal(size=(56, 3)); D /= np.linalg.norm(D, axis=1)[:, None]
t0 = BVHTree.FromPolygons(V.tolist(), F[~card].tolist()); lk = F[card]; t1 = BVHTree.FromPolygons(V.tolist(), lk.tolist()) if len(lk) else None; ao = np.ones(len(V)); hz = np.array(b_["head"].head_local)
want = np.isin(P, ["palm", "back", "head", "eyes", "shirt", "chest", "lining", "collar", "hair", "hood"]) | (V[:, 2] > (arm.matrix_world @ b_["neck_01"].head_local)[2])
for i in np.flatnonzero(want & ~np.isin(P, ["lock", "strand", "fur", "tail"])):
    n = N[i]; p = Vector(V[i] + n * .0012); R = .03 if P[i] in ("palm", "back") else .07; o = s = 0.
    for r in D:
        c = r @ n
        if c <= .08: continue
        s += c; q = Vector(r); h = t0.ray_cast(p, q, R)
        if h[0] is not None: o += c * (1 - h[3] / R)
        elif t1 is not None and P[i] not in ("palm", "back"):
            h = t1.ray_cast(p, q, R)
            if h[0] is not None: o += .75 * c * (1 - h[3] / R)
    ao[i] = 1 - o / max(s, 1e-6)
np.savez(OUT, ao=ao, jn=np.array([b.name for b in b_]), J=np.array([list(arm.matrix_world @ b.head_local) for b in b_]), T=np.array([list(arm.matrix_world @ b.tail_local) for b in b_])); print("AO", ao[want].min().round(2), ao[want].mean().round(2))
