"""New Unity look for the glacier: real snow relief, mountains, conifers and low sunset light, baked in Cycles.
blender -b --factory-startup -P glacier_build.py -- <repo/godot> <textures> <out folder> [--fast]"""
import bpy, bmesh, sys, json, math, os
import numpy as np
from mathutils import Vector, noise
GD, TEX, OUT, *opt = sys.argv[sys.argv.index("--") + 1:]; FAST = "--fast" in opt
SUN = Vector((.18, -1, 0)).normalized() * math.cos(math.radians(16)) + Vector((0, 0, math.sin(math.radians(16))))   # towards the sun
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
bpy.ops.import_scene.gltf(filepath=GD + "/assets/arena/frostbyte.glb")
m = json.load(open(GD + "/data/game_data.json", encoding="utf8"))["maps"]["frostbyte"]
obs = {o.name: o for o in bpy.data.objects}; props, glow = obs["props"], obs["glowing"]; bpy.data.objects.remove(obs["ground"])
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(min(1, max(0, (x - a) / (b - a))))
fbm = lambda x, y, f, o=4: noise.fractal(Vector((x * f, y * f, 3.7)), .9, 2.1, o)
walls = [w for w in m["walls"] if not w.get("walk") or w["h"] > 1]; ice = [z for z in m["zones"] if z["kind"] == "ice"]
def rect(w, x, z): return math.hypot(max(0, abs(x - w["x"]) - w["w"] / 2), max(0, abs(z - w["z"]) - w["d"] / 2))
def ground_h(X, Y):
    x, z = X, -Y; d = min(rect(w, x, z) for w in walls); stairs = min(math.hypot(max(0, abs(x) - 6.6), max(0, abs(z) - 2)), math.hypot(max(0, abs(x) - 2), max(0, abs(z) - 6.6)))
    i = 1 - ss(0, 1.6, min(rect(w, x, z) for w in ice) + fbm(x, z, .5) * .5)
    h = .05 * fbm(x, z, .22) + .025 * fbm(x + 9, z, .9) + (1 - ss(0, .95, d)) * (.2 + .12 * fbm(x, z, .8)) * ss(.2, 1.2, stairs)
    return h * (1 - i * .97) + .6 * ss(30.2, 34, max(abs(x), abs(z)))
def new(name, vs, fs, mat):
    me = bpy.data.meshes.new(name); me.from_pydata(vs, [], fs); me.materials.append(mat); me.polygons.foreach_set("use_smooth", [True] * len(fs)); me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); return o
def diffuse(name, c):
    q = bpy.data.materials.new(name); q.use_nodes = True; q.node_tree.nodes.clear(); a = q.node_tree.nodes.new("ShaderNodeBsdfDiffuse"); b = q.node_tree.nodes.new("ShaderNodeOutputMaterial"); a.inputs[0].default_value = (*c, 1); q.node_tree.links.new(a.outputs[0], b.inputs[0]); return q
# ---- ground
E, st = 34, 1.0; n = int(2 * E / st) + 1; snow = diffuse("ground_snow", (.8, .84, .9))
gv = [(-E + i * st, -E + j * st) for j in range(n) for i in range(n)]
g = new("ground", [(x, y, ground_h(x, y)) for x, y in gv], [(j * n + i, j * n + i + 1, j * n + n + i + 1, j * n + n + i) for j in range(n - 1) for i in range(n - 1)], snow)
# ---- mountains, lower towards the sun so its light reaches the arena
A, R = 176, 34; rows = []; sa = math.atan2(SUN.y, SUN.x)
def hill(X, Y):
    s = (abs(X) ** 6 + abs(Y) ** 6) ** (1 / 6); r = math.hypot(X, Y); away = abs((math.atan2(Y, X) - sa + math.pi) % math.tau - math.pi); gap = ss(.25, 1.0, away)
    c = ss(33.5, 38, s + 1.6 * fbm(X, Y, .13)) * (3.2 + 5.5 * gap + 2.5 * fbm(X, Y, .07)); rid = noise.ridged_multi_fractal(Vector((X * .017, Y * .017, 1.3)), .9, 2.1, 5, 1.0, 2.0)
    return .55 + c + ss(42, 125, r) * (5 + 27 * gap) * (.35 + .55 * rid) + 1.1 * fbm(X, Y, .16) * ss(36, 46, s)
for k in range(R):
    t = k / (R - 1); s = 33.2 + 6.5 * min(1, t / .3) + max(0, t - .3) / .7 * 0 + 140 * max(0, (t - .3) / .7) ** 1.7
    for a in range(A):
        q = a / A * math.tau; c, d = math.cos(q), math.sin(q); sq = 1 / (abs(c) ** 6 + abs(d) ** 6) ** (1 / 6); f = 1 + (sq - 1) * max(0, 1 - t * 1.4); rows.append((c * s * f, d * s * f))
mt = new("mountain", [(x, y, hill(x, y) if i >= A else .5) for i, (x, y) in enumerate(rows)], [(k * A + a, k * A + (a + 1) % A, (k + 1) * A + (a + 1) % A, (k + 1) * A + a) for k in range(R - 1) for a in range(A)], diffuse("mountain", (.5, .52, .56)))
if sum(p.normal.z for p in mt.data.polygons) < 0: mt.data.flip_normals()
# ---- conifers: drooping boughs, one mesh; uv = (0 trunk / 1 needles + shade, how far it sways)
rng = np.random.default_rng(5); tv, tf, tu = [], [], []
def tree(X, Y, Z, h):
    o = len(tv); w = h * .021
    for y, r in ((-.6, w * 1.3), (h * .97, w * .15)):
        for i in range(5): a = i / 5 * math.tau; tv.append((X + math.cos(a) * r, Y + math.sin(a) * r, Z + y)); tu.append((0, max(0, y / h) ** 2 * .3))
    for i in range(5): tf.append((o + i, o + (i + 1) % 5, o + 5 + (i + 1) % 5, o + 5 + i))
    L = int(9 + h * .7)
    for l in range(L):
        t = l / (L - 1); y = h * (.13 + .84 * t); reach = h * (.235 * (1 - t) ** .85 + .018); c = max(5, int(10 - 5 * t)); off = rng.uniform(0, 6)
        for b in range(c):
            a = off + b / c * math.tau + rng.uniform(-.2, .2); q = reach * rng.uniform(.75, 1.15); ca, sa_ = math.cos(a), math.sin(a); wd = q * .3 + .05; dr = q * rng.uniform(.38, .6); o = len(tv); sh = rng.uniform(.3, 1)
            for u, v, z in ((0, 0, .04 * q), (.5, 0, -.12 * dr), (.42, 1, -.45 * dr), (.42, -1, -.45 * dr), (1, 0, -dr)):
                tv.append((X + ca * u * q - sa_ * v * wd, Y + sa_ * u * q + ca * v * wd, Z + y + z)); tu.append((sh, (y / h) ** 2 * .35 + u * .12))
            tf.extend([(o, o + 3, o + 1), (o, o + 1, o + 2), (o + 1, o + 3, o + 4), (o + 1, o + 4, o + 2)])
near = [(-29, 29, 8.5), (-24, 30.5, 6.5), (13, 31, 7.5), (28, 29.5, 9.5), (31, 14, 7.5), (31.5, 24, 8.5), (30.5, -15, 6.5)]; spots = [(s * x, -s * z, h) for x, z, h in near for s in (1, -1)]
while len(spots) < 74:
    a, r = rng.uniform(0, math.tau), rng.uniform(40, 78); x, y = math.cos(a) * r, math.sin(a) * r
    if hill(x + 1, y) - hill(x - 1, y) > 2.6 or abs(hill(x, y + 1) - hill(x, y - 1)) > 2.6 or min(math.hypot(x - p[0], y - p[1]) for p in spots) < 3: continue
    spots.append((x, y, rng.uniform(6, 12)))
for x, y, h in spots: tree(x, y, (ground_h(x, y) if max(abs(x), abs(y)) < 33.3 else hill(x, y)) - .1, h)
tr = new("trees", tv, tf, diffuse("trees", (.07, .1, .07))); uv = tr.data.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", np.array([tu[l.vertex_index] for l in tr.data.loops], np.float32).ravel())
# ---- old props without the toy cliffs, cones and stars; softer edges on snow blocks
def drop(o, test):
    b = bmesh.new(); b.from_mesh(o.data); names = [x.name.split(".")[0] if x else "" for x in o.data.materials]
    bmesh.ops.delete(b, geom=[f for f in b.faces if test(names[f.material_index], f.calc_center_median())], context="FACES"); b.to_mesh(o.data); b.free()
drop(props, lambda n, c: n in ("glacier", "pine") or n == "ice" and abs(c.y) > 34 or n == "wood" and max(abs(c.x), abs(c.y)) > 26.5 and c.z > 3.2 or n == "wood" and max(abs(c.x), abs(c.y)) > 33); drop(glow, lambda n, c: n == "star")
b = bmesh.new(); b.from_mesh(props.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=.002); si = [i for i, x in enumerate(props.data.materials) if x.name.startswith("snow")][0]
ed = [e for e in b.edges if len(e.link_faces) == 2 and all(f.material_index == si for f in e.link_faces) and e.calc_face_angle(0) > .9 and e.calc_length() > .25]
bmesh.ops.bevel(b, geom=ed, offset=.055, segments=1, affect="EDGES", profile=.6, clamp_overlap=True, material=-1); b.to_mesh(props.data); b.free()
for i, x in enumerate(props.data.materials):
    nm = x.name.split(".")[0]; props.data.materials[i] = diffuse(nm, dict(snow=(.8, .84, .9), ice=(.4, .6, .72), wood=(.25, .17, .11), metal=(.25, .23, .22)).get(nm, (.4, .4, .4)))
props.data.polygons.foreach_set("use_smooth", [True] * len(props.data.polygons)); bpy.ops.object.select_all(action="DESELECT"); props.select_set(True); bpy.context.view_layer.objects.active = props
props.data.set_sharp_from_angle(angle=math.radians(38))
# ---- light coordinates
l = g.data.uv_layers.new(name="UVMap"); co = np.array([g.data.vertices[q.vertex_index].co[:2] for q in g.data.loops], np.float32); l.data.foreach_set("uv", (co * .25).ravel()); g.data.uv_layers.new(name="Light").data.foreach_set("uv", ((co + E) / (2 * E)).ravel()); g.data.uv_layers.active_index = 1
props.data.uv_layers.active_index = 1; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0006, area_weight=0, correct_aspect=False); bpy.ops.object.mode_set(mode="OBJECT")
# ---- light: evening sky, low sun, warm lanterns
sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
for d in pr.devices: d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"; sc.cycles.samples = 48 if FAST else 320; sc.cycles.diffuse_bounces = 3; sc.cycles.sample_clamp_indirect = 4; sc.render.bake.margin = 6; sc.render.bake.use_pass_color = False
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = nt.nodes["Background"]; tc = nt.nodes.new("ShaderNodeTexCoord"); sep = nt.nodes.new("ShaderNodeSeparateXYZ"); rp = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(tc.outputs["Generated"], sep.inputs[0]); nt.links.new(sep.outputs[2], rp.inputs[0]); nt.links.new(rp.outputs[0], bg.inputs[0])
rp.color_ramp.elements[0].position = 0; rp.color_ramp.elements[0].color = (.95, .62, .48, 1); rp.color_ramp.elements[1].position = 1; rp.color_ramp.elements[1].color = (.16, .3, .62, 1); e = rp.color_ramp.elements.new(.3); e.color = (.42, .5, .74, 1); bg.inputs[1].default_value = .75
for i in range(0, len(m["halos"]), 7):
    x, y, z, r_, g_, b_, s = m["halos"][i:i + 7]
    if i == 0: continue
    L = bpy.data.lights.new("l", "POINT"); L.energy = 95 * s; L.color = (1, .5, .18); L.shadow_soft_size = .2; o = bpy.data.objects.new("l", L); o.location = (x, -z, y); sc.collection.objects.link(o)
sun = bpy.data.lights.new("sun", "SUN"); sun.energy = math.pi; sun.angle = .02; so = bpy.data.objects.new("sun", sun); so.rotation_euler = (-SUN).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(so); sun.color = (2.7, 1.55, .78) if hasattr(sun, "color") else (1, 1, 1)
glow.visible_shadow = False; os.makedirs(OUT, exist_ok=True); allo = [g, mt, tr, props]
def bake(ob, size, kind, filt, verts):
    bpy.ops.object.select_all(action="DESELECT"); ob.select_set(True); bpy.context.view_layer.objects.active = ob; kw = dict(type=kind, use_clear=True)
    if filt: kw["pass_filter"] = filt
    if verts:
        a = ob.data.color_attributes.get("Bake") or ob.data.color_attributes.new("Bake", "FLOAT_COLOR", "POINT"); ob.data.color_attributes.active_color = a; bpy.ops.object.bake(target="VERTEX_COLORS", **kw); r = np.empty(len(a.data) * 4, np.float32); a.data.foreach_get("color", r); return r.reshape(-1, 4)[:, :3].copy()
    im = bpy.data.images.new("b", size, size, float_buffer=True, alpha=False); ns = []
    for q in ob.data.materials: nd = q.node_tree.nodes.new("ShaderNodeTexImage"); nd.image = im; q.node_tree.nodes.active = nd; ns.append((q, nd))
    bpy.ops.object.bake(**kw); r = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(r); [q.node_tree.nodes.remove(nd) for q, nd in ns]; bpy.data.images.remove(im); return r.reshape(-1, 4)[:, :3].copy()
sc.render.bake.normal_space = "OBJECT"
MOON = Vector((-.75, -.66, 0)).normalized() * math.cos(math.radians(36)) + Vector((0, 0, math.sin(math.radians(36)))); lamps = [o for o in bpy.data.objects if o.type == "LIGHT" and o != so]; verts = {}
def pas(tag, away, col, stops, lamp):
    so.rotation_euler = (-away).to_track_quat("-Z", "Y").to_euler(); sun.color = col
    for e, c in zip(rp.color_ramp.elements, stops): e.color = (*c, 1)
    for o in lamps: o.data.energy *= lamp
    for ob, size, vert in ((g, 1024, False), (props, 1024 if FAST else 2048, False), (mt, 0, True), (tr, 0, True)):
        bg.inputs[1].default_value = .75; tot = bake(ob, size, "DIFFUSE", {"DIRECT", "INDIRECT"}, vert)
        bg.inputs[1].default_value = 0; [setattr(o, "hide_render", True) for o in lamps]; d = bake(ob, size, "DIFFUSE", {"DIRECT"}, vert); [setattr(o, "hide_render", False) for o in lamps]
        nr = bake(ob, size, "NORMAL", None, vert) * 2 - 1; nl = nr @ np.array(away); vis = np.where(nl > .06, np.clip(d[:, 0] / (col[0] * np.maximum(nl, .06)), 0, 1), np.where(nl > 0, .5, 0)); sky = np.clip(tot - d, 0, 2)
        print("BAKE", tag, ob.name, "sky mean", sky.mean(0).round(3), "share", vis.mean().round(3))
        if vert: verts[ob.name, tag] = np.sqrt(sky @ np.array([.3, .6, .1]) / 2), vis
        else:
            im = bpy.data.images.new("o", size, size, alpha=True); im.colorspace_settings.name = "Non-Color"; im.alpha_mode = "CHANNEL_PACKED"; im.pixels.foreach_set(np.c_[np.sqrt(sky / 2), vis].astype(np.float32).ravel()); im.filepath_raw = f"{OUT}/glacier_{ob.name}_{tag}.png"; im.file_format = "PNG"; im.save()
pas("light", SUN, (2.7, 1.55, .78), ((.95, .62, .48), (.42, .5, .74), (.16, .3, .62)), 1)
pas("night_light", MOON, (.5, .74, 1.3), ((.11, .17, .36), (.06, .11, .27), (.03, .06, .18)), 1.9)
for ob in (mt, tr):   # one colour per corner: evening sky, moon share, night sky, sun share
    (a, sv), (b_, mv) = verts[ob.name, "light"], verts[ob.name, "night_light"]; ob.data.color_attributes["Bake"].data.foreach_set("color", np.c_[a, mv, b_, sv].astype(np.float32).ravel())
for o in allo + [glow]: o.data.uv_layers.active_index = 0
bpy.ops.object.select_all(action="DESELECT"); [o.select_set(True) for o in allo + [glow]]
bpy.ops.export_scene.fbx(filepath=OUT + "/glacier.fbx", use_selection=True, object_types={"MESH"}, apply_scale_options="FBX_SCALE_UNITS", mesh_smooth_type="OFF", use_tspace=True, colors_type="LINEAR", path_mode="STRIP", bake_anim=False)
for o in allo + [glow]: print("TRIS", o.name, sum(len(p.vertices) - 2 for p in o.data.polygons), [x.name for x in o.data.materials])
print("SUN", tuple(SUN))
