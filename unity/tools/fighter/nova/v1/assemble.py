"""blender -b --factory-startup -P assemble.py -- <work folder> <old fbx with the skeleton> <out fbx or -> <preview folder or ->"""
import bpy, sys, numpy as np, math; from mathutils import Vector, Matrix
O, OLD, FBX, PRE = sys.argv[-4:]; bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.fbx(filepath=OLD); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
for o in [o for o in bpy.data.objects if o.type == "MESH"]: print("OLD", o.name, o.matrix_world.to_scale(), len(o.data.polygons)); nm = o.name; bpy.data.objects.remove(o)
d = np.load(O + "/mesh.npz"); V, F, U, W, N, names = d["V"], d["F"], d["U"], d["W"], d["N"], [str(n) for n in d["names"]]; print("ARM", arm.name, arm.matrix_world.to_scale(), [round(x, 3) for x in (arm.matrix_world @ arm.data.bones["head"].head_local)])
me = bpy.data.meshes.new(nm); me.from_pydata(V.tolist(), [], F.tolist()); uv = me.uv_layers.new(name="UVMap"); li = np.array([l.vertex_index for l in me.loops]); uv.data.foreach_set("uv", (np.stack([U[li, 0], 1 - U[li, 1]], 1)).ravel()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.normals_split_custom_set_from_vertices(N.tolist()); ob = bpy.data.objects.new(nm, me); bpy.context.scene.collection.objects.link(ob)
top = np.argsort(-W, 1)[:, :4]
for j, n in enumerate(names):
    g = ob.vertex_groups.new(name=n)
    for i in np.flatnonzero((top == j).any(1) & (W[:, j] > .01)): g.add([int(i)], float(W[i, j]), "REPLACE")
m = bpy.data.materials.new("skin"); m.use_nodes = True; nt = m.node_tree; bs = nt.nodes["Principled BSDF"]; im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(O + "/tex.png"); nt.links.new(im.outputs[0], bs.inputs["Base Color"]); bs.inputs["Roughness"].default_value = .65; ni = nt.nodes.new("ShaderNodeTexImage"); ni.image = bpy.data.images.load(O + "/nrm.png"); ni.image.colorspace_settings.name = "Non-Color"; nn = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(ni.outputs[0], nn.inputs["Color"]); nt.links.new(nn.outputs[0], bs.inputs["Normal"]); me.materials.append(m)
hmt = bpy.data.materials.new("hair"); hmt.use_nodes = True; nt = hmt.node_tree; bs = nt.nodes["Principled BSDF"]; im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(O + "/hair.png"); nt.links.new(im.outputs[0], bs.inputs["Base Color"]); nt.links.new(im.outputs[1], bs.inputs["Alpha"]); bs.inputs["Roughness"].default_value = .5; hmt.surface_render_method = "DITHERED"; me.materials.append(hmt); me.polygons.foreach_set("material_index", d["card"].astype(np.int32))
ob.shape_key_add(name="Basis"); sk = ob.shape_key_add(name="blink"); sk.value = 0; sk.data.foreach_set("co", (V + d["blink"]).ravel()); ob.parent = arm; ob.matrix_parent_inverse = arm.matrix_world.inverted(); md = ob.modifiers.new("Armature", "ARMATURE"); md.object = arm
if FBX != "-": bpy.ops.object.select_all(action="SELECT"); bpy.ops.export_scene.fbx(filepath=FBX, use_selection=True, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", mesh_smooth_type="OFF", use_tspace=False, path_mode="STRIP", object_types={"ARMATURE", "MESH"}); print("EXPORTED", FBX)
if PRE != "-":
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (.75, .78, .82, 1); w.node_tree.nodes["Background"].inputs[1].default_value = .75; l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = 2.2; l.rotation_euler = (math.radians(50), 0, math.radians(-30)); sc.collection.objects.link(l); cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; sc.view_settings.view_transform = "Standard"; sc.eevee.taa_render_samples = 24
    def shot(n, ang, z, dist, lens, size, up=0): a = math.radians(ang); p = Vector((math.sin(a) * dist, -math.cos(a) * dist - .05, z + up)); cam.location = p; cam.data.lens = lens; cam.rotation_euler = (Vector((0, -.05, z)) - p).to_track_quat("-Z", "Y").to_euler(); sc.render.resolution_x, sc.render.resolution_y = size; sc.render.filepath = f"{PRE}/{n}.png"; bpy.ops.render.render(write_still=True)
    zz = float(next(b for b in arm.data.bones if b.name == "head").head_local.z * arm.matrix_world.to_scale()[2]) if False else float((arm.matrix_world @ arm.data.bones["head"].head_local).z)
    def rot(b, ax, deg): p = arm.pose.bones[b]; m = arm.matrix_world.to_3x3() @ p.bone.matrix_local.to_3x3(); p.rotation_mode = "QUATERNION"; q = (m.inverted() @ Matrix.Rotation(math.radians(deg), 3, ax) @ m).to_quaternion(); p.rotation_quaternion = q @ p.rotation_quaternion
    def rest():
        for p in arm.pose.bones: p.rotation_mode = "QUATERNION"; p.rotation_quaternion = (1, 0, 0, 0)
    rest(); f = zz / 1.645
    import os
    if os.environ.get("ZOOM"):
        for n_, g in (("z0", (5, zz - .13, .75, 90, (800, 800), .08)), ("z1", (-50, zz - .06, .8, 90, (800, 800), .1)), ("z2", (150, zz - .05, 1.0, 80, (800, 800), .3)), ("z3", (0, zz + .03, .55, 110, (800, 800))), ("z4", (120, .2, 1.0, 90, (800, 800), .25)), ("z5", (60, zz - .4, 1.2, 90, (800, 800), .1)), ("z6", (-10, .42 * f, 1.2, 90, (800, 800), .2)), ("z7", (75, zz - .02, .8, 90, (800, 800), .02))): shot(n_, *g)
        sys.exit()
    for i, a in enumerate((0, 40, 90, 180, 250)): shot(f"b{i}", a, .92 * f, 5 * f, 80, (560, 900))
    for i, a in enumerate((0, 35, 90, 180)): shot(f"f{i}", a, zz + .02, 1.5, 90, (700, 700), .03 if i == 1 else 0)
    sk.value = 1; shot("blink", 10, zz + .035, .8, 120, (700, 700)); sk.value = 0; shot("eyes", 10, zz + .035, .8, 120, (700, 700)); shot("up", 20, zz + .05, 1.2, 80, (700, 700), .6); shot("chest", 15, 1.35 * f, 1.6, 80, (700, 700), .1); shot("hand", 60, 1.05 * f, 2.0, 90, (700, 700), .1); shot("feet", 40, .2, 1.6, 80, (700, 700), .25)
    for s, sg in (("_l", 1), ("_r", -1)): rot("upperarm" + s, "Y", -sg * 95); rot("thigh_l" if sg > 0 else "clavicle_r", "X", -75 if sg > 0 else 0)
    rot("calf_l", "X", 95); rot("lowerarm_r", "X", -70)
    for i, a in enumerate((0, 50, 180, 270)): shot(f"p{i}", a, .92 * f, 5 * f, 70, (700, 900))
    shot("p4", 40, .75 * f, 2.2, 70, (700, 900), .1); rest()
    port = PRE + "/../out/port_" + OLD.replace("\\", "/").split("/")[-1][:-4] + ".png"
    sc.render.film_transparent = True; l.data.energy = 2.6; l.data.angle = .3; l.data.color = (1, .96, .9); l.rotation_euler = (math.radians(52), 0, math.radians(38))
    for ang_, en, col_ in ((205, 3.2, (.75, .85, 1)), (-70, .7, (.85, .9, 1))): l2 = bpy.data.objects.new("s", bpy.data.lights.new("s", "SUN")); l2.data.energy = en; l2.data.color = col_; l2.rotation_euler = (math.radians(60), 0, math.radians(ang_)); sc.collection.objects.link(l2)
    w.node_tree.nodes["Background"].inputs[1].default_value = .55; sc.eevee.taa_render_samples = 64; hd = arm.pose.bones["head"]; rot("head", "Z", 6); cam.data.shift_y = 0
    shot("../out/portrait_tmp", 16, zz - .055, 1.75, 105, (1024, 1024), .02)
