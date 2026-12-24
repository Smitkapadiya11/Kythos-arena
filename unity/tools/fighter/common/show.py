"""Pictures of one fighter for checking: blender -b --factory-startup -P common/show.py -- <work folder> <suffix of the files, "" or _b> <old fbx> <out jpg prefix> <sets: hands,head,body>
hands: relaxed, fist round a 9 cm ball, open, palm twisted 90 degrees, each from palm, back and thumb side."""
import bpy, sys, math, os, subprocess, numpy as np; from mathutils import Vector, Matrix
O, SUF, OLD, OUT, SETS = sys.argv[-5:]; SUF = SUF.strip("-"); SETS = SETS.split(",")
bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=OLD); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in [o for o in bpy.data.objects if o.type == "MESH"]: bpy.data.objects.remove(o)
d = np.load(f"{O}/mesh{SUF}.npz"); V, F, U, W, N = (d[k] for k in "VFUWN"); names = [str(n) for n in d["names"]]
me = bpy.data.meshes.new("m"); me.from_pydata(V.tolist(), [], F.tolist()); uv = me.uv_layers.new(name="UVMap"); li = np.array([l.vertex_index for l in me.loops]); uv.data.foreach_set("uv", (np.stack([U[li, 0], 1 - U[li, 1]], 1)).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.normals_split_custom_set_from_vertices(N.tolist()); ob = bpy.data.objects.new("m", me); bpy.context.scene.collection.objects.link(ob)
top = np.argsort(-W, 1)[:, :4]
for j, n in enumerate(names):
    g = ob.vertex_groups.new(name=n)
    for i in np.flatnonzero((top == j).any(1) & (W[:, j] > .01)): g.add([int(i)], float(W[i, j]), "REPLACE")
def pick(f): p = f"{O}/{f}{SUF}.png"; return p if os.path.exists(p) else f"{O}/{f}.png"
def tex(nt, f, data=False): n = nt.nodes.new("ShaderNodeTexImage"); n.image = bpy.data.images.load(pick(f)); n.image.colorspace_settings.name = "Non-Color" if data else "sRGB"; return n
for i, nm in enumerate(("skin", "hair")):
    m = bpy.data.materials.new(nm); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; t = tex(nt, "hair" if i else "tex"); nt.links.new(t.outputs[0], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = .7 if i else .6; b.inputs["Specular IOR Level"].default_value = .2 if i else .4; me.materials.append(m)
    if i: nt.links.new(t.outputs[1], b.inputs["Alpha"]); m.surface_render_method = "DITHERED"
    else: n = tex(nt, "nrm", True); q = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(n.outputs[0], q.inputs["Color"]); nt.links.new(q.outputs[0], b.inputs["Normal"])
me.polygons.foreach_set("material_index", d["card"].astype(np.int32)); ob.parent = arm; ob.matrix_parent_inverse = arm.matrix_world.inverted(); md = ob.modifiers.new("Armature", "ARMATURE"); md.object = arm
sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.72, .76, .82, 1); bg.inputs[1].default_value = .6; cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.clip_start = .01; sc.view_settings.view_transform = "Standard"; sc.eevee.taa_render_samples = 20
if "cull" in SETS: me.materials[0].use_backface_culling = True
if "clay" in SETS:
    me.materials[0].node_tree.links.clear(); nt = me.materials[0].node_tree; nt.links.new(nt.nodes["Principled BSDF"].outputs[0], nt.nodes["Material Output"].inputs[0]); nt.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.5, .45, .42, 1)
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sun.data.energy = 2.4; sun.data.angle = .2; sc.collection.objects.link(sun)
J = {b.name: np.array(arm.matrix_world @ b.head_local) for b in arm.data.bones}; Z = J["head"][2] / 1.55
unit = lambda v: v / np.linalg.norm(v)
def reset():
    for b in arm.pose.bones: b.rotation_mode = "QUATERNION"; b.rotation_quaternion = (1, 0, 0, 0)
def turn(b, axis, deg):
    q = arm.pose.bones[b]; m0 = (arm.matrix_world @ q.bone.matrix_local).to_3x3().normalized(); ax = Vector(axis) if not isinstance(axis, str) else axis
    q.rotation_quaternion = (m0.inverted() @ Matrix.Rotation(math.radians(deg), 3, ax) @ m0).to_quaternion() @ q.rotation_quaternion
def world(b): bpy.context.view_layer.update(); q = arm.pose.bones[b]; return arm.matrix_world @ q.matrix @ q.bone.matrix_local.inverted() @ arm.matrix_world.inverted()  # rest world -> posed world
SHOTS = []
def look(p, t, up, lens, size, light=None):
    p, t = Vector(p), Vector(t); z = (p - t).normalized(); x = Vector(up).cross(z).normalized(); y = z.cross(x); cam.matrix_world = Matrix.Translation(p) @ Matrix((x, y, z)).transposed().to_4x4(); cam.data.lens = lens
    if light is not None or True: l = (z + .55 * y - .6 * x).normalized() if light is None else Vector(light).normalized(); sun.rotation_euler = l.to_track_quat("Z", "Y").to_euler()
    sc.render.resolution_x, sc.render.resolution_y = size; f = f"{OUT}_{len(SHOTS):02d}.png"; sc.render.filepath = f; bpy.ops.render.render(write_still=True); SHOTS.append(f)
def sheet(n, cols, s): subprocess.run(["magick", "montage", *SHOTS, "-tile", f"{cols}x", "-geometry", f"{s}+2+2", "-quality", "88", f"{OUT}_{n}.jpg"]); [os.remove(f) for f in SHOTS]; SHOTS.clear()
S = "_l"; h0 = J["hand" + S]; f_ = unit(J["middle_01" + S] - h0); ac = J["index_01" + S] - J["pinky_01" + S]; ac = unit(ac - f_ * (ac @ f_)); pn = np.cross(f_, ac); th = J["thumb_02" + S]; pn = unit(pn) * (1 if pn @ (J["middle_03" + S] - J["middle_01" + S] - f_ * ((J["middle_03" + S] - J["middle_01" + S]) @ f_)) > 0 else -1)
if "hands" in SETS: print("FRAME f", f_.round(2), "across", ac.round(2), "palm", pn.round(2), "thumb", (th - h0).round(3))
def curl(k1, k2, k3, t1=0, t2=0, t3=0, spread=0):
    for i, fn in enumerate(("index", "middle", "ring", "pinky")):
        dr = unit(J[f"{fn}_03{S}"] - J[f"{fn}_01{S}"]); ax = unit(np.cross(dr, pn)); [turn(f"{fn}_0{j + 1}{S}", ax, a) for j, a in enumerate((k1, k2, k3))]; turn(f"{fn}_01{S}", pn, spread * (1.2 - i) * (1 if np.cross(pn, f_) @ ac > 0 else -1))
    dt = unit(J["thumb_03" + S] - J["thumb_02" + S]); tx = unit(np.cross(dt, unit(pn * .75 - ac * .65))); [turn(f"thumb_0{j + 1}{S}", tx, a) for j, a in enumerate((t1, t2, t3))]
ball = None
def three(tag, sz=330):
    M = world("hand" + S); c = Vector(h0 + f_ * .085 * Z); R = M.to_3x3()
    for v, u in ((pn, f_), (-pn, f_), (unit(ac + .25 * pn), f_)): look(M @ (c + Vector(v) * .72), M @ c, R @ Vector(u), 95, (sz, sz))
if "hands" in SETS:
    reset(); curl(12, 16, 10, 4, 6, 6); three("relaxed")
    reset(); curl(48, 48, 28, 14, 14, 24); M = world("hand" + S)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=.045, segments=32, ring_count=16); ball = bpy.context.object; ball.location = M @ Vector(h0 + f_ * (.088 * Z) + pn * (.045 + .016 * Z)); bpy.ops.object.shade_smooth(); three("ball"); bpy.data.objects.remove(ball)
    reset(); curl(68, 85, 50, 25, 30, 40); three("fist")
    reset(); curl(-8, 0, 0, -8, -4, -4, 5); three("open")
    ex = unit(h0 - J["lowerarm" + S])
    for a in (90, -90):
        reset(); turn("hand" + S, ex, a); M = world("lowerarm" + S); c = Vector(h0 - f_ * .05 * Z); R = M.to_3x3()
        for v in ((ac, pn, -ac) if a > 0 else (-pn, ac, pn)): look(c + Vector(v) * .9, c, Vector(ex), 80, (330, 330))
    sheet("hands", 6, "300x300")
if "big" in SETS:
    def one(v, u, fl=95, c=None, R=None): M = world("hand" + S); c = Vector(h0 + f_ * .085 * Z); R = M.to_3x3(); look(M @ (c + Vector(v) * .60), M @ c, R @ Vector(u), 100, (560, 560))
    TS = unit(ac + .25 * pn); reset(); curl(12, 16, 10, 4, 6, 6); one(unit(pn + .3 * ac), f_); one(TS, f_); one(unit(-pn + .5 * ac), f_); one(-TS, f_)
    reset(); curl(48, 48, 28, 14, 14, 24); one(TS, f_); one(unit(-pn - .5 * f_), f_); one(unit(pn + .4 * ac), f_); one(unit(pn - .9 * ac), f_)
    sheet("big", 4, "480x480")
def cam_at(ang, z, dist, lens, size, up=0, x=0, y=-.05): a = math.radians(ang); t = Vector((x, y, z * Z)); look(t + Vector((math.sin(a) * dist, -math.cos(a) * dist, up)), t, (0, 0, 1), lens, size)
if "head" in SETS:
    reset()
    for a, up in ((0, 0), (40, .1), (90, 0), (180, .05), (20, .75), (-60, .25)): cam_at(a, 1.62 * 1.0, 1.35, 100, (520, 520), up)
    sheet("head", 3, "520x520")
if "face" in SETS: reset(); cam_at(12, 1.63, .8, 105, (640, 640), .02); cam_at(-35, 1.66, .8, 105, (640, 640), .15); sheet("face", 2, "640x640")
if "shoulder" in SETS:
    h = J["head"][2]
    for d, ax in ((40, "Y"), (-75, "Y")):
        reset(); [turn("upperarm" + a, ax, d * q) for a, q in (("_l", 1), ("_r", -1))]; cam_at(20, h - .13, 1.7, 60, (520, 420)); cam_at(160, h - .13, 1.7, 60, (520, 420))
    sheet("shoulder", 4, "520x420")
if "collar" in SETS: reset(); cam_at(0, 1.44, .75, 75, (520, 520), .12); cam_at(35, 1.44, .75, 75, (520, 520), .3); cam_at(150, 1.50, .8, 75, (520, 520), .25); sheet("collar", 3, "520x520")
if "crotch" in SETS:
    reset(); cam_at(0, .86, 1.3, 70, (520, 520), .35); cam_at(0, .82, .55, 70, (520, 520), .05); [turn("thigh" + a, "Y", d) for a, d in (("_l", -9), ("_r", 9))]; turn("thigh_l", "X", 25); cam_at(-15, .86, 1.3, 70, (520, 520)); sheet("crotch", 3, "420x420")
if "body" in SETS:
    def both(f):
        for s, m in (("_l", 1), ("_r", -1)): f(s, m)
    reset(); cam_at(0, .92, 5 * Z, 80, (400, 620)); cam_at(90, .92, 5 * Z, 80, (400, 620)); cam_at(180, .92, 5 * Z, 80, (400, 620))
    # throw: right arm overhead, left arm forward
    both(lambda s, m: turn("upperarm" + s, "Y", -m * 120)); turn("clavicle_l", "Y", -18); turn("clavicle_r", "Y", 18); turn("lowerarm_r", "X", 30)
    for a in (20, 180, 70): cam_at(a, 1.45, 2.4 * Z, 60, (400, 400 * 155 // 100), .1)
    reset(); both(lambda s, m: (turn("thigh" + s, "X", 100), turn("calf" + s, "X", -110), turn("upperarm" + s, "X", 70), turn("lowerarm" + s, "X", 60))); turn("spine_01", "X", -15)
    for a in (30, 95, 200): cam_at(a, 1.05, 3.4 * Z, 60, (400, 620), .1)
    sheet("body", 9, "250x388")
