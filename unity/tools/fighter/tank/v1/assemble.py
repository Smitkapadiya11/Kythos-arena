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
    sys.path.insert(0, __import__("os").path.dirname(__import__("os").path.abspath(__file__))); import fig; k = fig.EZ / 1.6846; port = PRE.endswith(".png")
    sc = bpy.context.scene; sc.render.engine = "BLENDER_EEVEE"; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]; bg.inputs[0].default_value = (.75, .78, .82, 1); bg.inputs[1].default_value = .75; cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; sc.view_settings.view_transform = "Standard"; sc.eevee.taa_render_samples = 24
    def sun(e, rx, rz, c=(1, 1, 1)): l = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); l.data.energy = e; l.data.color = c; l.data.angle = .3; l.rotation_euler = (math.radians(rx), 0, math.radians(rz)); sc.collection.objects.link(l)
    def shot(n, ang, z, dist, lens, size, up=0, x=0, y=-.05): a = math.radians(ang); z *= k; p = Vector((math.sin(a) * dist * k + x, -math.cos(a) * dist * k + y, z + up)); cam.location = p; cam.data.lens = lens; cam.rotation_euler = (Vector((x, y, z)) - p).to_track_quat("-Z", "Y").to_euler(); sc.render.resolution_x, sc.render.resolution_y = size; sc.render.filepath = n if port else f"{PRE}/{n}.png"; bpy.ops.render.render(write_still=True)
    def turn(b, axis, deg): q = arm.pose.bones[b]; q.rotation_mode = "QUATERNION"; m0 = (arm.matrix_world @ q.bone.matrix_local).to_3x3(); q.rotation_quaternion = (m0.inverted() @ Matrix.Rotation(math.radians(deg), 3, axis) @ m0).to_quaternion() @ q.rotation_quaternion
    if port:
        sc.render.film_transparent = True; sc.eevee.taa_render_samples = 64; bg.inputs[1].default_value = .55; sun(2.4, 48, -38, (1, .96, .9)); sun(2.6, 70, 150, (.75, .87, 1)); sun(.7, 60, 50, (.8, .9, 1)); sk.value = 0; [turn("lowerarm" + a, "X", 25) for a in ("_l", "_r")]; shot(PRE, 14, fig.PORT[0], fig.PORT[1], 85, (512, 512), .04)
    else:
        sun(2.2, 50, -30)
        for i, a in enumerate((0, 40, 90, 180, 250)): shot(f"b{i}", a, .92, 5, 80, (560, 900))
        for i, a in enumerate((0, 35, 90, 180)): shot(f"f{i}", a, 1.62, 1.5, 100, (700, 700), .03 if i == 1 else 0)
        sk.value = 1; shot("blink", 10, 1.67, .8, 120, (700, 700)); sk.value = 0; shot("eyes", 10, 1.67, .8, 120, (700, 700)); shot("up", 20, 1.70, 1.2, 80, (700, 700), .6); shot("chest", 15, 1.35, 1.6, 80, (700, 700), .1); shot("hand", 60, 1.05, 2.2, 90, (700, 700), .1); shot("hand2", -40, 1.12, 1.6, 100, (700, 700), .1, -.5)
        shot("palm", -60, 1.07 if k < 1.05 else 1.10, .6, 60, (700, 700), -.25, .55 * k, -.30 * k)
        shot("shoe", 40, .10, 1.8, 80, (700, 700), .5)
        turn("upperarm_l", "Y", -95); turn("upperarm_r", "X", 80); turn("lowerarm_r", "X", 40); turn("thigh_l", "X", 75); turn("calf_l", "X", -90); turn("thigh_r", "X", -20); turn("calf_r", "X", -25); turn("spine_01", "X", -10); turn("spine_02", "X", -8)
        for i, a in enumerate((25, 90, 200, -60)): shot(f"p{i}", a, 1.0, 5, 72, (640, 900))
