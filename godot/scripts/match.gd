class_name Match
extends Node3D
## One match: world, fighters, snowballs, effects, third-person camera, aim solver and input.
## Game rules run in Sim at a fixed 30 Hz; visuals interpolate between ticks at any frame rate.

signal finished(sim: Sim, me_id: int)
signal left

const SURFACE := {"rustyard": "concrete", "frostbyte": "snow", "neon": "concrete", "ruins": "grass", "magma": "rock"}

var sim: Sim
var me_id := 0
var brains: Dictionary = {}
var views: Dictionary = {}          # id -> FighterView
var prev_pos: Dictionary = {}       # id -> Vector3 at previous tick
var orb_nodes: Dictionary = {}      # orb id -> MeshInstance3D
var pickup_nodes: Array = []
var acc := 0.0
var countdown := 3.6
var paused := false
var ended := false
var slowmo := 0.0
var hud: Hud
var touch: TouchControls

# camera / aim
var cam_pivot: Node3D
var spring: SpringArm3D
var camera: Camera3D
var cam_yaw := 0.0
var cam_pitch := -0.18
var aim_yaw := 0.0
var aim_pitch := 0.2
var aim_target := 0
var aim_friction := 0.0
var shake := 0.0
var kick := 0.0
var freeze := 0.0
var fov_punch := 0.0
var assist_on := true

# input state
var fire_held := false
var mouse_captured := false
var keys_special := false

var snow_mat: StandardMaterial3D
var splat_tex: Texture2D
var env: WorldEnvironment
var sun: DirectionalLight3D
var particles_pool: Array[CPUParticles3D] = []
var decals: Array[Decal] = []
var streaks: Dictionary = {}
var last_kill_time := -10.0
var hurried := false

func start(mode: String, map_id: String, fighter: String, difficulty: String) -> void:
	sim = Sim.new(mode, map_id)
	BotBrain.claims.clear()
	BotBrain._grid = null
	var me := sim.add_fighter(Data.player_name, fighter, false, 0 if mode == "tdm" else -1)
	me_id = me.id
	var size: int = int(Data.modes[mode]["size"])
	var used := {}
	while sim.fighters.size() < size:
		var nm: String = Data.BOT_NAMES[randi() % Data.BOT_NAMES.size()]
		if used.has(nm):
			nm += str(randi() % 90 + 10)
		used[nm] = true
		var f := sim.add_fighter(nm, Data.fighter_ids[randi() % 6], true)
		var b := BotBrain.new(f.id, difficulty)
		if mode == "ai":
			b.focus_id = me_id
		brains[f.id] = b
	_build_world(map_id)
	_build_camera()
	for f in sim.fighters.values():
		_ensure_view(f)
		prev_pos[f.id] = Vector3(f.x, f.y, f.z)
	cam_yaw = me.aim
	hud = Hud.new()
	add_child(hud)
	hud.setup(self)
	if Data.touch_ui():
		touch = TouchControls.new()
		hud.add_child(touch)
		touch.setup(self)
	Sfx.start_ambience(map_id)
	set_process_unhandled_input(true)

# ---------------- world ----------------
func _build_world(map_id: String) -> void:
	var m: Dictionary = sim.map
	env = WorldEnvironment.new()
	var e := Environment.new()
	var sky := Sky.new()
	var psm := PanoramaSkyMaterial.new()
	psm.panorama = load("res://assets/models/sky_%s.jpg" % map_id)
	psm.energy_multiplier = 1.0
	sky.sky_material = psm
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
	e.ambient_light_energy = 0.9
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_AGX
	e.tonemap_exposure = 1.05
	e.glow_enabled = true
	e.glow_intensity = 0.7
	e.glow_bloom = 0.06
	e.glow_hdr_threshold = 1.1
	e.glow_blend_mode = Environment.GLOW_BLEND_MODE_SOFTLIGHT
	e.adjustment_enabled = true
	e.adjustment_saturation = 1.12
	e.adjustment_contrast = 1.06
	e.fog_enabled = true
	e.fog_light_color = Data.hex(m["fog"]).lerp(Color.WHITE, 0.35)
	e.fog_density = 0.004
	e.fog_sky_affect = 0.15
	if Data.quality == "high" and not Data.is_mobile():
		e.ssao_enabled = true
		e.ssao_radius = 1.2
		e.ssao_intensity = 1.6
		e.ssil_enabled = true
		e.ssil_intensity = 0.6
		e.ssr_enabled = map_id == "neon" or map_id == "frostbyte"
		e.volumetric_fog_enabled = true
		e.volumetric_fog_density = 0.008
		e.volumetric_fog_albedo = Data.hex(m["fog"]).lerp(Color.WHITE, 0.5)
		e.volumetric_fog_sky_affect = 0.0
	env.environment = e
	add_child(env)
	sun = DirectionalLight3D.new()
	sun.light_color = Data.hex(m["light"]).lerp(Color.WHITE, 0.55)
	sun.light_energy = 1.6
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 70.0
	sun.shadow_blur = 1.5
	sun.rotation = Vector3(deg_to_rad(-52), deg_to_rad(-35), 0)
	add_child(sun)
	# map art (Blender, Poly Haven textures)
	var scene: PackedScene = load("res://assets/models/map_%s.glb" % map_id)
	var art := scene.instantiate()
	add_child(art)
	for mi in art.find_children("*", "MeshInstance3D", true, false):
		var mm: MeshInstance3D = mi
		var big: bool = (mm.name.to_lower().contains("ground") or mm.name.to_lower().contains("floor") or mm.name.to_lower().contains("asphalt"))
		mm.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if big else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	# collision: walls + ground for the camera spring arm and aim rays
	var body := StaticBody3D.new()
	add_child(body)
	var ground := CollisionShape3D.new()
	var gs := BoxShape3D.new()
	gs.size = Vector3(200, 1, 200)
	ground.shape = gs
	ground.position.y = -0.5
	body.add_child(ground)
	for w in m["walls"]:
		var cs := CollisionShape3D.new()
		var bs := BoxShape3D.new()
		bs.size = Vector3(float(w["w"]), float(w["h"]), float(w["d"]))
		cs.shape = bs
		cs.position = Vector3(float(w["x"]), float(w["h"]) * 0.5, float(w["z"]))
		body.add_child(cs)
	# snow material for snowballs + splat texture
	snow_mat = StandardMaterial3D.new()
	snow_mat.albedo_texture = load("res://assets/textures/snow_diff.jpg") if ResourceLoader.exists("res://assets/textures/snow_diff.jpg") else null
	snow_mat.normal_enabled = ResourceLoader.exists("res://assets/textures/snow_nor.jpg")
	if snow_mat.normal_enabled:
		snow_mat.normal_texture = load("res://assets/textures/snow_nor.jpg")
	snow_mat.roughness = 0.75
	snow_mat.emission_enabled = true
	snow_mat.emission = Color(0.85, 0.9, 1.0)
	snow_mat.emission_energy_multiplier = 0.35
	splat_tex = _make_splat_texture()
	# pickups
	for p in sim.pickups:
		var n := _make_pickup(p["kind"])
		n.position = Vector3(p["x"], 0.9, p["z"])
		add_child(n)
		pickup_nodes.append(n)
	for i in 6:
		var cp := CPUParticles3D.new()
		cp.emitting = false
		cp.one_shot = true
		cp.amount = 28
		cp.lifetime = 0.7
		cp.explosiveness = 0.95
		cp.direction = Vector3.UP
		cp.spread = 80.0
		cp.initial_velocity_min = 2.0
		cp.initial_velocity_max = 6.0
		cp.gravity = Vector3(0, -12, 0)
		cp.scale_amount_min = 0.06
		cp.scale_amount_max = 0.16
		var pm := SphereMesh.new()
		pm.radius = 0.5
		pm.height = 1.0
		pm.radial_segments = 6
		pm.rings = 3
		var pmat := StandardMaterial3D.new()
		pmat.albedo_color = Color(0.97, 0.98, 1.0)
		pmat.emission_enabled = true
		pmat.emission = Color(0.8, 0.85, 0.95)
		pmat.emission_energy_multiplier = 0.4
		pm.material = pmat
		cp.mesh = pm
		add_child(cp)
		particles_pool.append(cp)

func _make_pickup(kind: String) -> Node3D:
	var root := Node3D.new()
	var mi := MeshInstance3D.new()
	var col := Color("4aff6a")
	match kind:
		"repair":
			var bm := BoxMesh.new()
			bm.size = Vector3(0.6, 0.18, 0.18)
			mi.mesh = bm
			var m2 := MeshInstance3D.new()
			var bm2 := BoxMesh.new()
			bm2.size = Vector3(0.18, 0.6, 0.18)
			m2.mesh = bm2
			mi.add_child(m2)
		"shield":
			col = Color("5ab0ff")
			var tm := TorusMesh.new()
			tm.inner_radius = 0.22
			tm.outer_radius = 0.32
			mi.mesh = tm
			mi.rotation.x = PI / 2
		_:
			col = Color("ffa02a")
			var pm := PrismMesh.new()
			pm.size = Vector3(0.5, 0.6, 0.5)
			mi.mesh = pm
	var mat := StandardMaterial3D.new()
	mat.albedo_color = col
	mat.emission_enabled = true
	mat.emission = col
	mat.emission_energy_multiplier = 2.5
	mat.metallic = 0.3
	mi.material_override = mat
	for c in mi.get_children():
		(c as MeshInstance3D).material_override = mat
	root.add_child(mi)
	var light := OmniLight3D.new()
	light.light_color = col
	light.light_energy = 1.2
	light.omni_range = 3.0
	root.add_child(light)
	return root

func _make_splat_texture() -> Texture2D:
	var img := Image.create(128, 128, false, Image.FORMAT_RGBA8)
	var blobs := []
	blobs.append(Vector3(64, 64, 34))
	for i in 12:
		var a := randf() * TAU
		var d := randf_range(14, 24)
		blobs.append(Vector3(64 + cos(a) * d, 64 + sin(a) * d, randf_range(8, 14)))
	for i in 40:
		var a2 := randf() * TAU
		var d2 := randf_range(30, 58)
		blobs.append(Vector3(64 + cos(a2) * d2, 64 + sin(a2) * d2, randf_range(1.5, 3.5)))
	for y in 128:
		for x in 128:
			var al := 0.0
			for b in blobs:
				var dd: float = Vector2(x - b.x, y - b.y).length() / b.z
				if dd < 1.0:
					al = maxf(al, 1.0 - dd * dd * 0.6)
			img.set_pixel(x, y, Color(1, 1, 1, clampf(al, 0, 1)))
	return ImageTexture.create_from_image(img)

# ---------------- camera ----------------
func _build_camera() -> void:
	cam_pivot = Node3D.new()
	add_child(cam_pivot)
	spring = SpringArm3D.new()
	spring.spring_length = 4.3
	spring.margin = 0.25
	var sphere := SphereShape3D.new()
	sphere.radius = 0.25
	spring.shape = sphere
	spring.collision_mask = 1
	cam_pivot.add_child(spring)
	camera = Camera3D.new()
	camera.fov = 66.0
	camera.near = 0.1
	camera.far = 400.0
	spring.add_child(camera)
	camera.current = true

func _update_camera(dt: float) -> void:
	var me: Sim.Fighter = sim.fighters.get(me_id)
	var v: FighterView = views.get(me_id)
	if v == null:
		return
	var target := v.global_position + Vector3(0, 1.65, 0)
	cam_pivot.global_position = cam_pivot.global_position.lerp(target, minf(1.0, dt * 20.0)) if cam_pivot.global_position.distance_to(target) < 4.0 else target
	# yaw convention: sim yaw 0 = +x; Godot camera looks down -Z, so basis yaw = PI/2 - cam_yaw + PI
	cam_pivot.rotation = Vector3(cam_pitch, -cam_yaw - PI / 2.0, 0)
	spring.position = Vector3(0.55, 0.05, 0)  # over-the-shoulder offset (right side)
	shake = maxf(0.0, shake - dt)
	camera.h_offset = randf_range(-1, 1) * shake * 0.15
	camera.v_offset = randf_range(-1, 1) * shake * 0.15
	kick = maxf(0.0, kick - dt * 5.0)
	fov_punch = maxf(0.0, fov_punch - dt * 12.0)
	var base_fov := 70.0 if Data.touch_ui() else 66.0
	camera.fov = base_fov + fov_punch - kick * 4.0
	if me and not me.alive:
		spring.spring_length = lerpf(spring.spring_length, 7.0, dt * 2.0)
	else:
		spring.spring_length = lerpf(spring.spring_length, 4.3, dt * 6.0)

# ---------------- aim solver ----------------
func _solve_aim() -> void:
	var me: Sim.Fighter = sim.fighters.get(me_id)
	var mv: FighterView = views.get(me_id)
	if me == null or mv == null or not me.alive:
		return
	var charge := 1.0 if me.free_charges > 0 else (me.charge if me.charging else 0.0)
	var launch_off := me.radius + 0.3
	var sx := mv.global_position.x
	var sz := mv.global_position.z
	aim_friction = 0.0
	aim_target = 0
	# touch throw stick takes over aiming
	if touch and touch.aim_active():
		_solve_stick_aim(me, mv, charge)
		return
	var o := camera.global_position
	var dir := -camera.global_transform.basis.z
	var best := 80.0
	var tgt_view: FighterView = null
	for f in sim.fighters.values():
		if not f.alive or f.id == me_id or not sim.is_enemy(me, f):
			continue
		var fv: FighterView = views.get(f.id)
		if fv == null or not fv.visible:
			continue
		# ray vs upright cylinder r=0.7, h=2.2
		var px := o.x - fv.global_position.x
		var pz := o.z - fv.global_position.z
		var a := dir.x * dir.x + dir.z * dir.z
		var b := 2.0 * (px * dir.x + pz * dir.z)
		var c := px * px + pz * pz - 0.49
		var disc := b * b - 4.0 * a * c
		if disc < 0.0 or a < 1e-6:
			continue
		var t := (-b - sqrt(disc)) / (2.0 * a)
		var y := o.y + dir.y * t
		if t > 0.0 and t < best and y > fv.global_position.y and y < fv.global_position.y + 2.3:
			best = t
			tgt_view = fv
			aim_target = f.id
	var space := get_world_3d().direct_space_state
	var q := PhysicsRayQueryParameters3D.create(o, o + dir * best)
	var hit := space.intersect_ray(q)
	if hit:
		best = o.distance_to(hit["position"])
		tgt_view = null
		aim_target = 0
	# light assist: lock only when the crosshair is very close to an enemy
	if assist_on and tgt_view == null:
		var best_ang := 1e9
		for f in sim.fighters.values():
			if not f.alive or f.id == me_id or not sim.is_enemy(me, f):
				continue
			var fv: FighterView = views.get(f.id)
			if fv == null or not fv.visible:
				continue
			var to := fv.global_position + Vector3(0, 1.2, 0) - o
			var dist := to.length()
			if dist > 45.0 or dist < 1.0:
				continue
			var ang := to.angle_to(dir)
			var cone := (0.07 if touch else 0.015) + atan(0.45 / dist)
			if ang < cone * 1.6:
				aim_friction = maxf(aim_friction, 1.0 - ang / (cone * 1.6))
			if ang < cone and ang < best_ang:
				var los := PhysicsRayQueryParameters3D.create(o, o + to * 0.97)
				if space.intersect_ray(los):
					continue
				best_ang = ang
				tgt_view = fv
				aim_target = f.id
				best = dist
	var p := o + dir * best
	var d := Vector2(p.x - sx, p.z - sz).length()
	if d < 1.2:
		aim_yaw = cam_yaw
		aim_pitch = -0.1
		return
	aim_yaw = atan2(p.z - sz, p.x - sx)
	if best >= 80.0:
		aim_pitch = clampf(cam_pitch + 0.42, -0.3, 0.9)
	else:
		aim_pitch = Data.pitch_for(maxf(0.5, d - launch_off), charge)
	if tgt_view:
		_lead(me, mv, tgt_view, charge)

func _lead(me: Sim.Fighter, mv: FighterView, tv: FighterView, charge: float) -> void:
	var sx := mv.global_position.x
	var sz := mv.global_position.z
	var px := tv.global_position.x
	var pz := tv.global_position.z
	for i in 3:
		var dd := maxf(0.5, Vector2(px - sx, pz - sz).length() - me.radius - 0.3)
		var pp := Data.pitch_for(dd, charge)
		var ft := Data.throw_range(charge, pp).y * 0.9
		px = tv.global_position.x + tv.vel.x * ft * 0.6
		pz = tv.global_position.z + tv.vel.z * ft * 0.6
		aim_pitch = pp
	aim_yaw = atan2(pz - sz, px - sx)

func _solve_stick_aim(me: Sim.Fighter, mv: FighterView, charge: float) -> void:
	var st := touch.aim_vector()   # x = right, y = forward (screen up), length 0..1
	var manual := touch.aim_manual
	var yaw := cam_yaw
	var dist := 14.0
	if manual:
		yaw = cam_yaw + atan2(st.x, st.y)
		dist = 3.0 + st.length() * 27.0
	var sx := mv.global_position.x
	var sz := mv.global_position.z
	var best: FighterView = null
	var bs := 1e9
	for f in sim.fighters.values():
		if not f.alive or f.id == me_id or not sim.is_enemy(me, f):
			continue
		var fv: FighterView = views.get(f.id)
		if fv == null or not fv.visible:
			continue
		var dx := fv.global_position.x - sx
		var dz := fv.global_position.z - sz
		var d := Vector2(dx, dz).length()
		if d > 32.0 or d < 0.5:
			continue
		var ang := absf(Data.wrap_angle(atan2(dz, dx) - yaw))
		if not sim.line_clear(sx, sz, fv.global_position.x, fv.global_position.z):
			continue
		var score: float
		if manual:
			if ang > 0.12 + atan(0.6 / d):
				continue
			score = ang * 30.0 + absf(d - dist) * 0.3
		else:
			if ang > 0.9 or d > 22.0:
				continue
			score = d + ang * 12.0
		if score < bs:
			bs = score
			best = fv
			aim_target = f.id
	if best:
		_lead(me, mv, best, charge)
		return
	aim_yaw = yaw
	aim_pitch = Data.pitch_for(maxf(0.5, dist - me.radius - 0.3), charge)

# ---------------- input ----------------
func _unhandled_input(ev: InputEvent) -> void:
	if ended:
		return
	if ev is InputEventMouseButton and not Data.touch_ui():
		var mb := ev as InputEventMouseButton
		if mb.pressed and not mouse_captured and not paused:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
			mouse_captured = true
			get_viewport().set_input_as_handled()
			return
		if mb.button_index == MOUSE_BUTTON_LEFT:
			fire_held = mb.pressed
		elif mb.button_index == MOUSE_BUTTON_RIGHT:
			keys_special = mb.pressed
	elif ev is InputEventMouseMotion and mouse_captured:
		var mm := ev as InputEventMouseMotion
		var s := 0.0024 * Data.sensitivity * (1.0 - 0.25 * aim_friction)
		look(mm.relative.x * s, mm.relative.y * s)
	elif ev is InputEventKey and ev.pressed and (ev as InputEventKey).keycode == KEY_ESCAPE:
		set_paused(not paused)

func look(dx: float, dy: float) -> void:
	cam_yaw += dx
	cam_pitch = clampf(cam_pitch - dy, -0.75, 0.55)

func set_paused(p: bool) -> void:
	if ended:
		return
	paused = p
	hud.show_pause(p)
	if p:
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
		mouse_captured = false
		fire_held = false

func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT or what == NOTIFICATION_APPLICATION_PAUSED:
		if not ended and not paused and sim and countdown <= 0.0:
			set_paused(true)

func read_input() -> Dictionary:
	var fx := 0.0
	var sx := 0.0
	if Input.is_physical_key_pressed(KEY_W) or Input.is_physical_key_pressed(KEY_UP): fx += 1.0
	if Input.is_physical_key_pressed(KEY_S) or Input.is_physical_key_pressed(KEY_DOWN): fx -= 1.0
	if Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT): sx -= 1.0
	if Input.is_physical_key_pressed(KEY_D) or Input.is_physical_key_pressed(KEY_RIGHT): sx += 1.0
	var fire := fire_held
	var dash := Input.is_physical_key_pressed(KEY_SHIFT)
	var jump := Input.is_physical_key_pressed(KEY_SPACE)
	var slide := Input.is_physical_key_pressed(KEY_C) or Input.is_physical_key_pressed(KEY_CTRL)
	var special := Input.is_physical_key_pressed(KEY_E) or Input.is_physical_key_pressed(KEY_Q) or keys_special
	if touch:
		var mvv := touch.move_vector()
		if mvv.length() > 0.05:
			fx = mvv.y
			sx = mvv.x
			# auto-camera: running sideways swings the view around
			if not touch.looking():
				cam_yaw += sx * absf(sx) * 0.045
		fire = fire or touch.fire_down()
		dash = dash or touch.btn("dash")
		jump = jump or touch.btn("jump")
		slide = slide or touch.btn("slide")
		special = special or touch.btn("special")
	var cy := cos(cam_yaw)
	var syw := sin(cam_yaw)
	return {
		"mx": fx * cy - sx * syw, "mz": fx * syw + sx * cy,
		"aim": aim_yaw, "pitch": aim_pitch, "fire": fire, "dash": dash, "jump": jump, "slide": slide,
		"special": special, "tgt": aim_target,
	}

# ---------------- main loop ----------------
func _process(delta: float) -> void:
	if sim == null:
		return
	var dt := delta
	if slowmo > 0.0:
		slowmo -= delta
		dt = delta * 0.25
		if slowmo <= 0.0:
			_show_results()
	if countdown > 0.0 and not paused:
		var before := int(ceil(countdown - 0.6))
		countdown -= delta
		var after := int(ceil(countdown - 0.6))
		if after != before:
			if after > 0:
				hud.big_count(str(after))
				Sfx.announce(str(after))
			elif before > 0:
				hud.big_count("GO!")
				Sfx.announce("go")
	if not paused and countdown <= 0.0 and not sim.over:
		acc += dt
		var steps := 0
		while acc >= Sim.TICK and steps < 5:
			acc -= Sim.TICK
			steps += 1
			for f in sim.fighters.values():
				prev_pos[f.id] = Vector3(f.x, f.y, f.z)
			var inputs := {}
			inputs[me_id] = read_input()
			for id in brains:
				inputs[id] = brains[id].think(sim, sim.fighters[id], Sim.TICK)
			sim.events.clear()
			sim.step(Sim.TICK, inputs)
			_handle_events(sim.events)
		if acc > Sim.TICK:
			acc = 0.0
		if sim.over and not ended:
			ended = true
			slowmo = 1.8
			Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
			mouse_captured = false
			if sim.duration - sim.time <= 0.1:
				Sfx.announce("timeover")
	# hit-stop: visuals nearly freeze for a few frames on a solid hit
	var vdt := dt
	if freeze > 0.0:
		freeze -= delta
		vdt = dt * 0.08
	_render(vdt, delta)
	var left_t := sim.duration - sim.time
	if not hurried and left_t < 30.0 and left_t > 29.0:
		hurried = true
		Sfx.announce("hurry")

func _render(dt: float, real_dt: float) -> void:
	var alpha := clampf(acc / Sim.TICK, 0.0, 1.0)
	var me: Sim.Fighter = sim.fighters.get(me_id)
	for f in sim.fighters.values():
		var v := _ensure_view(f)
		var pv: Vector3 = prev_pos.get(f.id, Vector3(f.x, f.y, f.z))
		var cur := Vector3(f.x, f.y, f.z)
		var pos := pv.lerp(cur, alpha) if pv.distance_to(cur) < 3.0 else cur
		var aiming: bool = f.charging
		var aim_dir: float = aim_yaw if f.id == me_id else f.aim
		var airborne: bool = f.y - sim.floor_at(f.x, f.z, f.radius * 0.6, f.y) > 0.25
		var hidden_from_me: bool = me != null and sim.hidden(f) and sim.is_enemy(me, f) and Vector2(me.x - f.x, me.z - f.z).length() > 4.0
		v.set_dead(not f.alive)
		var show: bool = (f.alive or (sim.time - (f.respawn_at - Data.RESPAWN)) < 2.6) and not hidden_from_me
		v.animate(dt, pos, aim_dir, aiming or v.tree.get("parameters/throw/active"), airborne, f.slide_time > 0.0, f.charging, f.hp / f.max_hp, show)
		if v.label:
			# names only for nearby fighters (or the one you're locked on), so they don't pile up
			var dcam: float = camera.global_position.distance_to(pos) if camera else 0.0
			var near: bool = dcam < 18.0 or f.id == aim_target
			v.label.visible = show and near and f.alive
			if v.hpbar:
				v.hpbar.visible = show and f.alive and (near or f.hp < f.max_hp) and dcam < 30.0 and dcam > 3.5
	# snowballs
	var seen := {}
	for o in sim.orbs:
		seen[o.id] = true
		var n: MeshInstance3D = orb_nodes.get(o.id)
		if n == null:
			n = MeshInstance3D.new()
			var sm := SphereMesh.new()
			sm.radius = 0.22 if o.big else 0.15
			sm.height = sm.radius * 2.0
			sm.radial_segments = 12
			sm.rings = 6
			n.mesh = sm
			n.material_override = snow_mat
			n.position = Vector3(o.x, o.y, o.z)
			add_child(n)
			orb_nodes[o.id] = n
		var target := Vector3(o.x, o.y, o.z) + Vector3(o.vx, o.vy, o.vz) * acc
		n.position = n.position.lerp(target, minf(1.0, real_dt * 30.0))
		n.rotate_x(real_dt * 9.0)
	for id in orb_nodes.keys():
		if not seen.has(id):
			orb_nodes[id].queue_free()
			orb_nodes.erase(id)
	for i in pickup_nodes.size():
		var pn: Node3D = pickup_nodes[i]
		pn.visible = sim.pickups[i]["active"]
		pn.rotation.y += real_dt * 1.6
		pn.position.y = 0.9 + sin(sim.time * 2.4 + i) * 0.12
	_update_camera(real_dt)
	_solve_aim()
	hud.update_hud(real_dt)

func _ensure_view(f: Sim.Fighter) -> FighterView:
	var v: FighterView = views.get(f.id)
	if v:
		return v
	var me: Sim.Fighter = sim.fighters.get(me_id)
	var col: Color
	if f.id == me_id:
		col = Data.ME_COLOR
	elif sim.mode == "tdm":
		col = Data.TEAM_COLORS[f.team]
	else:
		col = Data.ENEMY_COLOR
	v = FighterView.new()
	add_child(v)
	v.setup(f.id, f.type, col, f.id != me_id, f.name)
	v.global_position = Vector3(f.x, f.y, f.z)
	v.face_yaw = f.aim
	v.on_step = func(fv, k): Sfx.step(SURFACE.get(sim.map["id"], "concrete"), fv.global_position, fv.fid == me_id)
	v.on_land = func(fv): Sfx.at("land", fv.global_position, -6.0)
	views[f.id] = v
	return v

# ---------------- events -> feedback ----------------
func _pos_of(id: int, e: Dictionary) -> Vector3:
	var v: FighterView = views.get(id)
	if v:
		return v.global_position + Vector3(0, 1.2, 0)
	return Vector3(float(e.get("x", 0)), float(e.get("y", 0.5)), float(e.get("z", 0)))

func _handle_events(events: Array) -> void:
	for e in events:
		match e["kind"]:
			"throw":
				var v: FighterView = views.get(e["a"])
				if v:
					v.on_throw()
				var big: bool = e.get("s", "") == "big"
				if not Sfx.at("throw_big" if big else "whoosh", _pos_of(e["a"], e), 0.0 if big else -3.0):
					pass
				if e["a"] == me_id:
					shake = maxf(shake, 0.12 if big else 0.06)
					fov_punch = 3.0 if big else 1.6
			"splash":
				var p := Vector3(e["x"], e["y"], e["z"])
				_burst(p, 0.8 if e.get("s", "") != "big" else 1.2)
				_splat(p)
				Sfx.at("splat", p, -6.0, 0.1, 25)
			"hit":
				var t: Sim.Fighter = sim.fighters.get(e["b"])
				var hp := Vector3(e["x"], (t.y if t else 0.0) + 1.3, e["z"])
				_burst(hp, 1.1)
				var v2: FighterView = views.get(e["b"])
				if v2:
					v2.on_hit()
				Sfx.at("snow_hit", hp, -2.0)
				Sfx.at("body_hit", hp, -3.0)
				var parts: PackedStringArray = str(e["s"]).split(" ")
				var dmg := int(parts[0])
				var heavy := dmg >= 45 or str(e["s"]).contains("head")
				if e["b"] == me_id:
					shake = 0.45 if heavy else 0.3
					freeze = 0.09 if heavy else 0.05
					hud.hurt()
				if e["a"] == me_id:
					freeze = 0.08 if heavy else 0.04
					kick = 1.0 if heavy else 0.5
					Sfx.ui("headshot" if str(e["s"]).contains("head") else "hitmark", -2.0)
					hud.hitmarker(str(e["s"]).contains("head"))
					hud.damage_number(hp + Vector3(0, 0.6, 0), dmg, str(e["s"]).contains("head"))
			"kill":
				var v3: FighterView = views.get(e["b"])
				if e["b"] == me_id:
					shake = 0.5
					Sfx.ui("death", -2.0)
				if e["a"] == me_id:
					var now := sim.time
					var st: int = streaks.get(me_id, 0)
					st = st + 1 if now - last_kill_time < 4.0 else 1
					streaks[me_id] = st
					last_kill_time = now
					var vic: Sim.Fighter = sim.fighters.get(e["b"])
					hud.banner("KNOCKOUT", vic.name if vic else "")
					if st == 2:
						Sfx.announce("double"); hud.banner("DOUBLE KNOCKOUT", "")
					elif st == 3:
						Sfx.announce("triple"); hud.banner("TRIPLE KNOCKOUT", "")
					elif st >= 5:
						Sfx.announce("unstoppable"); hud.banner("UNSTOPPABLE", "")
				_burst(Vector3(e["x"], 1.2, e["z"]), 1.6)
			"pickup":
				Sfx.at("pickup", Vector3(e["x"], 1, e["z"]), 0.0)
			"dash":
				var v4: FighterView = views.get(e["a"])
				if v4:
					v4.on_dash()
				Sfx.at("dash", _pos_of(e["a"], e), -3.0)
			"erupt":
				if e["s"] == "boom":
					_burst(Vector3(e["x"], 0.5, e["z"]), 2.5)
					if views.has(me_id) and views[me_id].global_position.distance_to(Vector3(e["x"], 0, e["z"])) < 14.0:
						shake = 0.4
		hud.on_event(e)

func _burst(p: Vector3, k: float) -> void:
	for cp in particles_pool:
		if not cp.emitting:
			cp.global_position = p
			cp.amount = int(20 * k) + 8
			cp.initial_velocity_max = 4.0 + 2.5 * k
			cp.restart()
			cp.emitting = true
			return

func _splat(p: Vector3) -> void:
	var d := Decal.new()
	d.texture_albedo = splat_tex
	var s := randf_range(0.7, 1.2)
	d.size = Vector3(s, 0.6, s)
	d.upper_fade = 0.3
	d.lower_fade = 0.3
	d.modulate = Color(1, 1, 1, 0.95)
	add_child(d)
	d.global_position = p + Vector3(0, 0.1, 0)
	d.rotation.y = randf() * TAU
	decals.append(d)
	# tween is owned by the decal, so it dies with it if the decal is recycled early
	var tw := d.create_tween()
	tw.tween_interval(6.0)
	tw.tween_property(d, "modulate:a", 0.0, 2.5)
	tw.tween_callback(func():
		decals.erase(d)
		d.queue_free())
	while decals.size() > 40:
		var old: Decal = decals.pop_front()
		if is_instance_valid(old):
			old.queue_free()

func _show_results() -> void:
	var me: Sim.Fighter = sim.fighters.get(me_id)
	var won := false
	if sim.mode == "tdm":
		won = sim.team_score[me.team] > sim.team_score[1 - me.team]
	else:
		won = sim.standings()[0] == me
	if sim.winner == "Draw":
		Sfx.announce("draw")
	elif won:
		Sfx.announce("victory")
	else:
		Sfx.announce("defeat")
	hud.show_results(won)
	finished.emit(sim, me_id)

func leave() -> void:
	Sfx.stop_ambience()
	Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	left.emit()
