class_name FighterView
extends Node3D
## Visual fighter: imported Blender/MPFB2 character driven by an AnimationTree built in code.
## Legs run a locomotion blend (idle <-> mocap run with speed-matched cadence); the upper body layers
## charge / throw / flinch / dash on top through bone filters, so a throw never interrupts the run.

const HP_SHADER := """
shader_type spatial;
render_mode unshaded, depth_test_disabled, cull_disabled, shadows_disabled;
instance uniform float frac = 1.0;
instance uniform vec4 col : source_color = vec4(1.0);
void vertex() {
	MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0], INV_VIEW_MATRIX[1], INV_VIEW_MATRIX[2], MODEL_MATRIX[3]);
}
void fragment() {
	float inner = step(0.08, UV.y) * step(UV.y, 0.92) * step(0.015, UV.x) * step(UV.x, 0.985);
	vec3 c = UV.x < frac ? col.rgb : vec3(0.1);
	ALBEDO = mix(vec3(0.0), c, inner);
	ALPHA = 0.92;
}
"""
static var hp_mat: ShaderMaterial

var fid := 0
var type := ""
var model: Node3D
var skeleton: Skeleton3D
var player: AnimationPlayer
var tree: AnimationTree
var label: Label3D
var hpbar: MeshInstance3D
var ring: MeshInstance3D
var flash_mats: Array[StandardMaterial3D] = []
var flash := 0.0
var face_yaw := 0.0
var vel := Vector3.ZERO
var lean := 0.0
var bank := 0.0
var air_w := 0.0
var slide_w := 0.0
var windup := 0.0
var dead := false
var was_air := false
var step_phase := 0.0
var run_len := 0.8
var on_step: Callable
var on_land: Callable

func setup(f_id: int, f_type: String, team_color: Color, show_label: bool, display_name: String) -> void:
	fid = f_id
	type = f_type
	var scene: PackedScene = load("res://assets/models/h_%s.glb" % f_type)
	model = scene.instantiate()
	add_child(model)
	skeleton = _find(model, "Skeleton3D") as Skeleton3D
	player = _find(model, "AnimationPlayer") as AnimationPlayer
	for n in ["Idle", "Run", "Charge"]:
		if player.has_animation(n):
			player.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	if player.has_animation("Run"):
		run_len = player.get_animation("Run").length
	_build_tree()
	_setup_materials(team_color)
	# team ring under the feet
	ring = MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.55
	tm.outer_radius = 0.68
	tm.rings = 32
	tm.ring_segments = 6
	ring.mesh = tm
	ring.scale = Vector3(1, 0.05, 1)
	ring.position.y = 0.03
	var rm := StandardMaterial3D.new()
	rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rm.albedo_color = team_color
	rm.emission_enabled = true
	rm.emission = team_color
	rm.emission_energy_multiplier = 2.0
	ring.material_override = rm
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(ring)
	if show_label:
		label = Label3D.new()
		label.text = display_name
		label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		label.no_depth_test = false
		label.fixed_size = true
		label.pixel_size = 0.0011
		label.font_size = 26
		label.outline_size = 8
		label.modulate = team_color.lightened(0.25)
		label.position.y = 2.45
		label.font = load("res://assets/fonts/Rajdhani-Bold.woff2")
		add_child(label)
		hpbar = MeshInstance3D.new()
		var q := QuadMesh.new()
		q.size = Vector2(0.9, 0.09)
		hpbar.mesh = q
		if hp_mat == null:
			hp_mat = ShaderMaterial.new()
			var sh := Shader.new()
			sh.code = HP_SHADER
			hp_mat.shader = sh
		hpbar.material_override = hp_mat
		hpbar.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		hpbar.position.y = 2.25
		hpbar.set_instance_shader_parameter("col", team_color)
		add_child(hpbar)

func _find(n: Node, cls: String) -> Node:
	if n.get_class() == cls:
		return n
	for c in n.get_children():
		var r := _find(c, cls)
		if r:
			return r
	return null

func _setup_materials(team_color: Color) -> void:
	var copies := {}
	for mi in model.find_children("*", "MeshInstance3D", true, false):
		var m: MeshInstance3D = mi
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON
		for s in m.mesh.get_surface_count():
			var src := m.get_active_material(s)
			if src is StandardMaterial3D:
				var sm: StandardMaterial3D = src
				if sm.resource_name == "Team":
					var t := sm.duplicate() as StandardMaterial3D
					t.albedo_color = team_color
					t.emission_enabled = true
					t.emission = team_color
					t.emission_energy_multiplier = 1.6
					m.set_surface_override_material(s, t)
					continue
				if sm.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED or sm.resource_name.to_lower().contains("hair") or sm.resource_name.to_lower().contains("brow") or sm.resource_name.to_lower().contains("lash"):
					var h := sm.duplicate() as StandardMaterial3D
					h.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					h.alpha_scissor_threshold = 0.5
					h.cull_mode = BaseMaterial3D.CULL_DISABLED
					m.set_surface_override_material(s, h)
					continue
				var c: StandardMaterial3D = copies.get(sm)
				if c == null:
					c = sm.duplicate() as StandardMaterial3D
					c.emission_enabled = true
					c.emission = Color.WHITE
					c.emission_energy_multiplier = 0.0
					copies[sm] = c
					flash_mats.append(c)
				m.set_surface_override_material(s, c)

# ---------- animation graph ----------
func _anim(name: String) -> AnimationNodeAnimation:
	var a := AnimationNodeAnimation.new()
	a.animation = name
	return a

func _upper_paths() -> Array:
	# tracks of bones at/above spine_01 belong to the upper body
	var upper := {}
	if skeleton:
		var root := skeleton.find_bone("spine_01")
		for b in skeleton.get_bone_count():
			var p := b
			while p != -1:
				if p == root:
					upper[skeleton.get_bone_name(b)] = true
					break
				p = skeleton.get_bone_parent(p)
	var paths := {}
	for an in player.get_animation_list():
		var a := player.get_animation(an)
		for t in a.get_track_count():
			var path := str(a.track_get_path(t))
			var bone := path.get_slice(":", 1)
			if upper.has(bone):
				paths[path] = true
	return paths.keys()

func _filter(node: AnimationNode, paths: Array) -> void:
	node.filter_enabled = true
	for p in paths:
		node.set_filter_path(NodePath(p), true)

func _build_tree() -> void:
	tree = AnimationTree.new()
	model.add_child(tree)
	tree.root_node = tree.get_path_to(model)
	tree.anim_player = tree.get_path_to(player)
	var bt := AnimationNodeBlendTree.new()
	var up := _upper_paths()
	bt.add_node("idle", _anim("Idle"), Vector2(0, 0))
	bt.add_node("run", _anim("Run"), Vector2(0, 150))
	bt.add_node("runspeed", AnimationNodeTimeScale.new(), Vector2(200, 150))
	bt.add_node("loco", AnimationNodeBlend2.new(), Vector2(400, 0))
	bt.add_node("jump", _anim("Jump"), Vector2(400, 200))
	bt.add_node("jseek", AnimationNodeTimeSeek.new(), Vector2(550, 200))
	bt.add_node("air", AnimationNodeBlend2.new(), Vector2(700, 0))
	bt.add_node("slideanim", _anim("Slide"), Vector2(700, 200))
	bt.add_node("sseek", AnimationNodeTimeSeek.new(), Vector2(850, 200))
	bt.add_node("slide", AnimationNodeBlend2.new(), Vector2(1000, 0))
	var charge := AnimationNodeBlend2.new()
	_filter(charge, up)
	bt.add_node("chargeanim", _anim("Charge"), Vector2(1000, 200))
	bt.add_node("charge", charge, Vector2(1200, 0))
	for n in ["throw", "hit", "dash"]:
		var os := AnimationNodeOneShot.new()
		_filter(os, up)
		os.fadein_time = 0.06 if n != "hit" else 0.04
		os.fadeout_time = 0.18
		bt.add_node(n, os, Vector2(1400 + 200 * ["throw", "hit", "dash"].find(n), 0))
	bt.add_node("throwanim", _anim("Throw"), Vector2(1400, 200))
	bt.add_node("hitanim", _anim("Hit"), Vector2(1600, 200))
	bt.add_node("dashanim", _anim("Dash"), Vector2(1800, 200))
	bt.add_node("deathanim", _anim("Death"), Vector2(2000, 200))
	bt.add_node("dseek", AnimationNodeTimeSeek.new(), Vector2(2100, 200))
	bt.add_node("death", AnimationNodeBlend2.new(), Vector2(2200, 0))
	bt.connect_node("runspeed", 0, "run")
	bt.connect_node("loco", 0, "idle")
	bt.connect_node("loco", 1, "runspeed")
	bt.connect_node("jseek", 0, "jump")
	bt.connect_node("air", 0, "loco")
	bt.connect_node("air", 1, "jseek")
	bt.connect_node("sseek", 0, "slideanim")
	bt.connect_node("slide", 0, "air")
	bt.connect_node("slide", 1, "sseek")
	bt.connect_node("charge", 0, "slide")
	bt.connect_node("charge", 1, "chargeanim")
	bt.connect_node("throw", 0, "charge")
	bt.connect_node("throw", 1, "throwanim")
	bt.connect_node("hit", 0, "throw")
	bt.connect_node("hit", 1, "hitanim")
	bt.connect_node("dash", 0, "hit")
	bt.connect_node("dash", 1, "dashanim")
	bt.connect_node("dseek", 0, "deathanim")
	bt.connect_node("death", 0, "dash")
	bt.connect_node("death", 1, "dseek")
	bt.connect_node("output", 0, "death")
	tree.tree_root = bt
	tree.active = true
	tree.callback_mode_process = AnimationMixer.ANIMATION_CALLBACK_MODE_PROCESS_MANUAL

func fire(oneshot: String) -> void:
	tree.set("parameters/%s/request" % oneshot, AnimationNodeOneShot.ONE_SHOT_REQUEST_FIRE)

func on_throw() -> void: fire("throw")
func on_hit() -> void:
	fire("hit")
	flash = 1.0
func on_dash() -> void: fire("dash")

func set_dead(d: bool) -> void:
	if d and not dead:
		tree.set("parameters/dseek/seek_request", 0.0)
	dead = d

## Called every rendered frame with the interpolated sim state.
func animate(dt: float, pos: Vector3, aim_yaw: float, aiming: bool, airborne: bool, sliding: bool, charging: bool, hp_frac: float, visible_now: bool) -> void:
	visible = visible_now
	var prev := global_position
	global_position = pos
	var v := (pos - prev) / maxf(dt, 0.0001)
	vel = vel.lerp(Vector3(v.x, 0, v.z), minf(1.0, dt * 10.0))
	var spd := vel.length()
	# orient to movement; square up to the aim only while winding up / throwing
	var want := face_yaw
	if aiming or dead:
		want = aim_yaw
	elif spd > 1.0:
		want = atan2(vel.z, vel.x)
	var da := Data.wrap_angle(want - face_yaw)
	face_yaw += da * (1.0 - exp(-dt * (22.0 if aiming else 11.0)))
	model.rotation.y = PI / 2.0 - face_yaw
	# lean into acceleration, bank into turns
	var move := smoothstep(0.15, 2.2, spd)
	var turn_rate := da / maxf(dt, 0.001)
	bank = lerpf(bank, clampf(-turn_rate * 0.03, -0.2, 0.2) * move, minf(1.0, dt * 6.0))
	lean = lerpf(lean, 0.08 * move, minf(1.0, dt * 5.0))
	model.rotation.x = lean
	model.rotation.z = bank
	# blend weights
	air_w = lerpf(air_w, 1.0 if airborne else 0.0, minf(1.0, dt * (18.0 if airborne else 10.0)))
	slide_w = lerpf(slide_w, 1.0 if sliding else 0.0, minf(1.0, dt * (20.0 if sliding else 8.0)))
	if airborne and not was_air:
		tree.set("parameters/jseek/seek_request", 0.0)
	if not airborne and was_air and on_land.is_valid():
		on_land.call(self)
	was_air = airborne
	if sliding and slide_w < 0.1:
		tree.set("parameters/sseek/seek_request", 0.0)
	windup = lerpf(windup, 1.0 if charging else 0.0, minf(1.0, dt * 14.0))
	var cadence := clampf(pow(maxf(0.01, spd) / 1.93 * run_len, 0.8), 0.55, 1.85)
	tree.set("parameters/loco/blend_amount", move)
	tree.set("parameters/runspeed/scale", cadence)
	tree.set("parameters/air/blend_amount", air_w * (1.0 - slide_w))
	tree.set("parameters/slide/blend_amount", slide_w)
	tree.set("parameters/charge/blend_amount", windup)
	tree.set("parameters/death/blend_amount", 1.0 if dead else 0.0)
	tree.advance(dt)
	# footsteps from the run cycle phase (two plants per cycle)
	if move > 0.4 and not airborne and not sliding and not dead:
		var ph := step_phase + dt * cadence / run_len * 2.0
		if floor(ph) != floor(step_phase) and on_step.is_valid():
			on_step.call(self, move)
		step_phase = fmod(ph, 2.0)
	# hit flash
	if flash > 0.0:
		flash = maxf(0.0, flash - dt * 7.0)
		for m in flash_mats:
			m.emission_energy_multiplier = flash * flash * 1.2
	if hpbar:
		hpbar.set_instance_shader_parameter("frac", hp_frac)
		hpbar.visible = not dead
		label.visible = not dead
	ring.visible = not dead
