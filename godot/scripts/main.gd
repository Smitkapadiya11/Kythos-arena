extends Node
## App flow: loading screen (threaded preload of every model, map and sound) -> main menu with a live
## 3D fighter showcase -> match -> results -> back to menu.

const GOLD := Color("ffc23a")
const INK := Color("0b1020")

var ui: CanvasLayer
var showcase: Node3D
var showcase_env: WorldEnvironment
var preview: FighterView
var preview_cam: Camera3D
var match_node: Match
var font_disp: Font
var font_ui: Font
var font_semi: Font
var screen: Control
var loading_list: Array[String] = []
var loading_done := 0
var loader_bar: ProgressBar
var loader_lbl: Label
var loading := true
var preview_t := 0.0
var cache: Array = []       # keeps preloaded resources alive
var fighter_name_lbl: Label
var fighter_info_lbl: Label
var fighter_stats: VBoxContainer
var mode_buttons := {}
var map_buttons := {}
var diff_buttons := {}

func _ready() -> void:
	add_to_group("main")
	font_disp = load("res://assets/fonts/BebasNeue.woff2")
	font_ui = load("res://assets/fonts/Rajdhani-Bold.woff2")
	font_semi = load("res://assets/fonts/Rajdhani-SemiBold.woff2")
	get_window().min_size = Vector2i(960, 540)
	_apply_quality()
	ui = CanvasLayer.new()
	ui.layer = 5
	add_child(ui)
	_build_showcase()
	_show_loader()
	if "--smoke-match" in OS.get_cmdline_user_args():
		loading_list.clear()
		get_tree().create_timer(12.0).timeout.connect(func():
			print("SMOKE OK fighters=%d time=%.1f" % [match_node.sim.fighters.size(), match_node.sim.time])
			get_tree().quit())

func _exit_tree() -> void:
	if showcase_env and showcase_env.get_parent() == null:
		showcase_env.free()

# ---------------- quality ----------------
func _apply_quality() -> void:
	var vp := get_viewport()
	match Data.quality:
		"low":
			vp.scaling_3d_scale = 0.75
			vp.msaa_3d = Viewport.MSAA_DISABLED
			vp.screen_space_aa = Viewport.SCREEN_SPACE_AA_FXAA
		"medium":
			vp.scaling_3d_scale = 0.9
			vp.msaa_3d = Viewport.MSAA_2X
		_:
			vp.scaling_3d_scale = 1.0
			vp.msaa_3d = Viewport.MSAA_2X
	Engine.max_fps = 60 if Data.is_mobile() else 0

# ---------------- loading ----------------
func _show_loader() -> void:
	for id in Data.fighter_ids:
		loading_list.append("res://assets/models/h_%s.glb" % id)
	for id in Data.map_ids:
		loading_list.append("res://assets/models/map_%s.glb" % id)
		if ResourceLoader.exists("res://assets/models/sky_%s.jpg" % id):
			loading_list.append("res://assets/models/sky_%s.jpg" % id)
	if ResourceLoader.exists("res://assets/models/props.glb"):
		loading_list.append("res://assets/models/props.glb")
	for p in loading_list:
		ResourceLoader.load_threaded_request(p, "", true)
	var root := _screen()
	var bg := ColorRect.new()
	bg.color = INK
	bg.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.add_child(bg)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.position = Vector2(-300, -120)
	v.custom_minimum_size = Vector2(600, 0)
	v.add_theme_constant_override("separation", 14)
	root.add_child(v)
	var t := _lbl("KYTHOS ARENA", 110, font_disp, GOLD)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var s := _lbl("SNOWBALL BRAWL", 28, font_ui, Color(1, 1, 1, 0.75))
	s.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(s)
	loader_bar = ProgressBar.new()
	loader_bar.custom_minimum_size = Vector2(600, 14)
	loader_bar.show_percentage = false
	loader_bar.max_value = 1.0
	var bgs := StyleBoxFlat.new()
	bgs.bg_color = Color(1, 1, 1, 0.1)
	bgs.set_corner_radius_all(7)
	var fgs := StyleBoxFlat.new()
	fgs.bg_color = GOLD
	fgs.set_corner_radius_all(7)
	loader_bar.add_theme_stylebox_override("background", bgs)
	loader_bar.add_theme_stylebox_override("fill", fgs)
	v.add_child(loader_bar)
	loader_lbl = _lbl("Loading fighters and arenas…", 22, font_semi, Color(1, 1, 1, 0.7))
	loader_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(loader_lbl)

func _poll_loading() -> void:
	var total := 0.0
	var all_done := true
	for p in loading_list:
		var prog := []
		var st := ResourceLoader.load_threaded_get_status(p, prog)
		match st:
			ResourceLoader.THREAD_LOAD_LOADED:
				total += 1.0
			ResourceLoader.THREAD_LOAD_IN_PROGRESS:
				total += float(prog[0]) if prog.size() > 0 else 0.0
				all_done = false
			_:
				total += 1.0
	loader_bar.value = lerpf(loader_bar.value, total / maxf(1.0, loading_list.size()), 0.25)
	if all_done:
		for p in loading_list:
			if ResourceLoader.load_threaded_get_status(p) == ResourceLoader.THREAD_LOAD_LOADED:
				cache.append(ResourceLoader.load_threaded_get(p))
		loading = false
		if "--smoke-match" in OS.get_cmdline_user_args():
			_start_match()
		else:
			_show_menu()

# ---------------- 3D showcase ----------------
func _build_showcase() -> void:
	showcase = Node3D.new()
	add_child(showcase)
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("0d1428")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("6a7fb0")
	env.ambient_light_energy = 0.7
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.glow_enabled = true
	env.glow_intensity = 0.6
	env.glow_bloom = 0.08
	we.environment = env
	showcase_env = we
	showcase.add_child(we)
	var key := DirectionalLight3D.new()
	key.rotation = Vector3(-0.7, 0.6, 0)
	key.light_energy = 1.6
	key.light_color = Color("ffe2b8")
	key.shadow_enabled = true
	showcase.add_child(key)
	var rim := OmniLight3D.new()
	rim.position = Vector3(-1.6, 2.4, -1.8)
	rim.light_color = Color("3ac8ff")
	rim.light_energy = 3.0
	rim.omni_range = 6.0
	showcase.add_child(rim)
	var rim2 := OmniLight3D.new()
	rim2.position = Vector3(1.8, 1.4, -1.4)
	rim2.light_color = Color("ff4ab0")
	rim2.light_energy = 2.0
	rim2.omni_range = 5.0
	showcase.add_child(rim2)
	var plat := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 1.3
	cyl.bottom_radius = 1.4
	cyl.height = 0.16
	plat.mesh = cyl
	var pm := StandardMaterial3D.new()
	pm.albedo_color = Color("1b2340")
	pm.metallic = 0.6
	pm.roughness = 0.3
	plat.material_override = pm
	plat.position.y = -0.08
	showcase.add_child(plat)
	var ring := MeshInstance3D.new()
	var tor := TorusMesh.new()
	tor.inner_radius = 1.32
	tor.outer_radius = 1.38
	ring.mesh = tor
	var rm := StandardMaterial3D.new()
	rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	rm.albedo_color = GOLD * 2.2
	ring.material_override = rm
	ring.position.y = 0.01
	showcase.add_child(ring)
	preview_cam = Camera3D.new()
	preview_cam.fov = 34
	preview_cam.position = Vector3(-0.55, 1.15, 4.6)
	preview_cam.rotation.x = -0.05
	showcase.add_child(preview_cam)
	preview_cam.current = true

func _set_preview(id: String) -> void:
	if preview:
		preview.queue_free()
	preview = FighterView.new()
	showcase.add_child(preview)
	preview.setup(0, id, GOLD, false, "")
	if preview.ring:
		preview.ring.visible = false
	if preview.hpbar:
		preview.hpbar.visible = false
	preview.face_yaw = PI / 2 - 0.35
	preview_t = 0.0

func _process(dt: float) -> void:
	if loading:
		_poll_loading()
		return
	if preview and is_instance_valid(preview) and showcase.visible:
		preview_t += dt
		preview.animate(dt, Vector3.ZERO, PI / 2 - 0.35 + sin(preview_t * 0.4) * 0.25, false, false, false, false, 1.0, true)

# ---------------- menu ----------------
func _show_menu() -> void:
	showcase.visible = true
	if showcase_env.get_parent() == null:
		showcase.add_child(showcase_env)
	preview_cam.current = true
	_set_preview(Data.fighter)
	var root := _screen()
	# soft vignette on the left so text reads over the 3D scene
	var grad := TextureRect.new()
	var gt := GradientTexture2D.new()
	var g := Gradient.new()
	g.set_color(0, Color(INK, 0.95))
	g.set_color(1, Color(INK, 0.0))
	gt.gradient = g
	gt.fill_to = Vector2(1, 0)
	grad.texture = gt
	grad.stretch_mode = TextureRect.STRETCH_SCALE
	grad.anchor_bottom = 1.0
	grad.anchor_right = 0.62
	root.add_child(grad)
	var left := VBoxContainer.new()
	left.position = Vector2(56, 36)
	left.custom_minimum_size = Vector2(560, 0)
	left.add_theme_constant_override("separation", 10)
	root.add_child(left)
	left.add_child(_lbl("KYTHOS ARENA", 84, font_disp, GOLD))
	left.add_child(_section("MODE"))
	var mrow := HBoxContainer.new()
	mrow.add_theme_constant_override("separation", 10)
	for id in ["tdm", "ffa", "ai"]:
		var b := _chip(String(Data.modes[id]["name"]).to_upper(), 176)
		b.pressed.connect(_pick_mode.bind(id))
		mode_buttons[id] = b
		mrow.add_child(b)
	left.add_child(mrow)
	var blurb := _lbl("", 20, font_semi, Color(1, 1, 1, 0.7))
	blurb.name = "ModeBlurb"
	left.add_child(blurb)
	left.add_child(_section("ARENA"))
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 10)
	grid.add_theme_constant_override("v_separation", 10)
	for id in ["random"] + Data.map_ids:
		var nm := "RANDOM" if id == "random" else String(Data.maps[id]["name"]).to_upper()
		var b := _chip(nm, 176)
		b.pressed.connect(_pick_map.bind(id))
		map_buttons[id] = b
		grid.add_child(b)
	left.add_child(grid)
	left.add_child(_section("BOTS"))
	var drow := HBoxContainer.new()
	drow.add_theme_constant_override("separation", 10)
	for id in ["easy", "normal", "hard"]:
		var b := _chip(id.to_upper(), 120)
		b.pressed.connect(_pick_diff.bind(id))
		diff_buttons[id] = b
		drow.add_child(b)
	left.add_child(drow)
	var spacer := Control.new()
	spacer.custom_minimum_size = Vector2(0, 8)
	left.add_child(spacer)
	var play := _big_button("PLAY", true)
	play.custom_minimum_size = Vector2(360, 86)
	play.add_theme_font_size_override("font_size", 52)
	play.pressed.connect(_start_match)
	left.add_child(play)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	var how := _big_button("HOW TO PLAY")
	how.custom_minimum_size = Vector2(175, 54)
	how.pressed.connect(_show_howto)
	var set := _big_button("SETTINGS")
	set.custom_minimum_size = Vector2(175, 54)
	set.pressed.connect(_show_settings)
	row.add_child(how)
	row.add_child(set)
	left.add_child(row)
	# fighter selector (right side)
	var right := VBoxContainer.new()
	right.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	right.position = Vector2(-470, -250)
	right.custom_minimum_size = Vector2(430, 0)
	right.add_theme_constant_override("separation", 6)
	root.add_child(right)
	var nav := HBoxContainer.new()
	nav.alignment = BoxContainer.ALIGNMENT_CENTER
	nav.add_theme_constant_override("separation", 16)
	var prev_b := _chip("◀", 64)
	prev_b.pressed.connect(_cycle_fighter.bind(-1))
	fighter_name_lbl = _lbl("", 64, font_disp, Color.WHITE)
	fighter_name_lbl.custom_minimum_size = Vector2(250, 0)
	fighter_name_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var next_b := _chip("▶", 64)
	next_b.pressed.connect(_cycle_fighter.bind(1))
	nav.add_child(prev_b)
	nav.add_child(fighter_name_lbl)
	nav.add_child(next_b)
	right.add_child(nav)
	fighter_info_lbl = _lbl("", 20, font_semi, Color(1, 1, 1, 0.8))
	fighter_info_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	fighter_info_lbl.autowrap_mode = TextServer.AUTOWRAP_WORD
	fighter_info_lbl.custom_minimum_size = Vector2(430, 0)
	right.add_child(fighter_info_lbl)
	fighter_stats = VBoxContainer.new()
	right.add_child(fighter_stats)
	_refresh_menu()
	if not Data.seen_howto:
		_show_howto()

func _section(t: String) -> Label:
	return _lbl(t, 22, font_disp, Color(1, 1, 1, 0.5))

func _pick_mode(id: String) -> void:
	Data.mode = id
	_refresh_menu()

func _pick_map(id: String) -> void:
	Data.map = id
	_refresh_menu()

func _pick_diff(id: String) -> void:
	Data.difficulty = id
	_refresh_menu()

func _cycle_fighter(d: int) -> void:
	var i := Data.fighter_ids.find(Data.fighter)
	Data.fighter = Data.fighter_ids[(i + d + Data.fighter_ids.size()) % Data.fighter_ids.size()]
	_set_preview(Data.fighter)
	_refresh_menu()

func _refresh_menu() -> void:
	Data.save_settings()
	for k in mode_buttons:
		_chip_state(mode_buttons[k], k == Data.mode)
	for k in map_buttons:
		_chip_state(map_buttons[k], k == Data.map)
	for k in diff_buttons:
		_chip_state(diff_buttons[k], k == Data.difficulty)
	var bl := screen.find_child("ModeBlurb", true, false) as Label
	if bl:
		bl.text = String(Data.modes[Data.mode]["blurb"])
	var f: Dictionary = Data.fighters[Data.fighter]
	fighter_name_lbl.text = String(f["name"]).to_upper()
	fighter_info_lbl.text = "%s\nSpecial: %s" % [f["blurb"], f["special"]]
	for c in fighter_stats.get_children():
		c.queue_free()
	_stat("HEALTH", float(f["hp"]) / 140.0)
	_stat("SPEED", float(f["speed"]) / 8.5)
	_stat("SIZE", float(f["radius"]) / 0.95)

func _stat(name: String, v: float) -> void:
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 12)
	var l := _lbl(name, 20, font_disp, Color(1, 1, 1, 0.6))
	l.custom_minimum_size = Vector2(90, 0)
	h.add_child(l)
	var b := ProgressBar.new()
	b.show_percentage = false
	b.custom_minimum_size = Vector2(320, 10)
	b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	b.max_value = 1.0
	b.value = clampf(v, 0.05, 1.0)
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(1, 1, 1, 0.1)
	bg.set_corner_radius_all(5)
	var fg := StyleBoxFlat.new()
	fg.bg_color = GOLD
	fg.set_corner_radius_all(5)
	b.add_theme_stylebox_override("background", bg)
	b.add_theme_stylebox_override("fill", fg)
	h.add_child(b)
	fighter_stats.add_child(h)

# ---------------- modal screens ----------------
func _modal(title: String) -> VBoxContainer:
	var o := ColorRect.new()
	o.color = Color(0.02, 0.03, 0.06, 0.86)
	o.set_anchors_preset(Control.PRESET_FULL_RECT)
	o.name = "Modal"
	screen.add_child(o)
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.position = Vector2(-360, -260)
	v.custom_minimum_size = Vector2(720, 0)
	v.add_theme_constant_override("separation", 12)
	o.add_child(v)
	var t := _lbl(title, 64, font_disp, GOLD)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	return v

func _close_modal() -> void:
	var o := screen.find_child("Modal", false, false)
	if o:
		o.queue_free()

func _show_howto() -> void:
	var v := _modal("HOW TO PLAY")
	var lines: Array
	if Data.touch_ui():
		lines = [
			"Left thumb anywhere on the left: move.",
			"Drag on the right side: look around.",
			"TAP the big THROW button for a quick throw at the enemy in front of you.",
			"HOLD it to charge a harder, longer throw. DRAG it to aim yourself, then let go.",
			"Hits to the head and on jumping players do extra damage.",
			"JUMP and SLIDE dodge snowballs. DASH gets you out of trouble. SPECIAL is your fighter's power.",
		]
	else:
		lines = [
			"WASD: move.   Mouse: aim.",
			"Hold left click to charge, release to throw. Charged throws fly further and hit harder.",
			"Hits to the head and on jumping players do extra damage.",
			"Space: jump.   C: slide.   Shift: dash.   E or right click: special.",
			"You carry 5 snowballs. They refill on their own, or grab the glowing pickups.",
			"Esc: pause.",
		]
	for l in lines:
		var lb := _lbl("•  " + l, 24, font_semi, Color.WHITE)
		lb.autowrap_mode = TextServer.AUTOWRAP_WORD
		lb.custom_minimum_size = Vector2(720, 0)
		v.add_child(lb)
	var ok := _big_button("GOT IT", true)
	ok.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	ok.pressed.connect(func():
		Data.seen_howto = true
		Data.save_settings()
		_close_modal())
	v.add_child(ok)

func _show_settings() -> void:
	var v := _modal("SETTINGS")
	v.add_child(_section("NAME"))
	var name_edit := LineEdit.new()
	name_edit.text = Data.player_name
	name_edit.max_length = 14
	name_edit.add_theme_font_override("font", font_ui)
	name_edit.add_theme_font_size_override("font_size", 26)
	name_edit.custom_minimum_size = Vector2(0, 52)
	name_edit.text_changed.connect(func(t: String):
		if t.strip_edges() != "":
			Data.player_name = t.strip_edges())
	v.add_child(name_edit)
	v.add_child(_section("AIM SENSITIVITY"))
	var sens := HSlider.new()
	sens.min_value = 0.3
	sens.max_value = 2.5
	sens.step = 0.05
	sens.value = Data.sensitivity
	sens.custom_minimum_size = Vector2(0, 40)
	sens.value_changed.connect(func(x: float): Data.sensitivity = x)
	v.add_child(sens)
	v.add_child(_section("VOLUME"))
	var vol := HSlider.new()
	vol.min_value = 0.0
	vol.max_value = 1.0
	vol.step = 0.05
	vol.value = Data.volume
	vol.custom_minimum_size = Vector2(0, 40)
	vol.value_changed.connect(func(x: float):
		Data.volume = x
		Sfx.apply_volume())
	v.add_child(vol)
	v.add_child(_section("GRAPHICS"))
	var qrow := HBoxContainer.new()
	qrow.add_theme_constant_override("separation", 10)
	var qb := {}
	for q in ["low", "medium", "high"]:
		var b := _chip(q.to_upper(), 150)
		qb[q] = b
		qrow.add_child(b)
	for q in qb:
		_chip_state(qb[q], q == Data.quality)
		qb[q].pressed.connect(func():
			Data.quality = q
			for k in qb:
				_chip_state(qb[k], k == q)
			_apply_quality())
	v.add_child(qrow)
	var ok := _big_button("DONE", true)
	ok.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	ok.pressed.connect(func():
		Data.save_settings()
		_close_modal())
	v.add_child(ok)

# ---------------- match flow ----------------
func _start_match() -> void:
	Sfx.ui("confirm")
	var map_id := Data.map
	if map_id == "random" or not Data.maps.has(map_id):
		map_id = Data.map_ids[randi() % Data.map_ids.size()]
	if screen:
		screen.queue_free()
		screen = null
	showcase.visible = false
	# only one WorldEnvironment may be active, or the menu's navy backdrop replaces the arena sky
	if showcase_env.get_parent():
		showcase.remove_child(showcase_env)
	preview_cam.clear_current()
	if preview:
		preview.queue_free()
		preview = null
	match_node = Match.new()
	add_child(match_node)
	match_node.left.connect(_on_left)
	match_node.start(Data.mode, map_id, Data.fighter, Data.difficulty)

func play_again() -> void:
	_end_match()
	_start_match()

func _on_left() -> void:
	_end_match()
	_show_menu()

func _end_match() -> void:
	if match_node:
		match_node.queue_free()
		match_node = null
	Engine.time_scale = 1.0

# ---------------- widgets ----------------
func _screen() -> Control:
	if screen:
		screen.queue_free()
	screen = Control.new()
	screen.set_anchors_preset(Control.PRESET_FULL_RECT)
	ui.add_child(screen)
	mode_buttons.clear()
	map_buttons.clear()
	diff_buttons.clear()
	return screen

func _lbl(text: String, size: int, font: Font, col: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_shadow_color", Color(0, 0, 0, 0.5))
	l.add_theme_constant_override("shadow_offset_y", 3)
	return l

func _style(col: Color, radius := 14, border := Color.TRANSPARENT) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radius)
	if border.a > 0.0:
		sb.border_color = border
		sb.set_border_width_all(2)
	sb.content_margin_left = 12
	sb.content_margin_right = 12
	return sb

func _big_button(text: String, primary := false) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(260, 60)
	b.add_theme_font_override("font", font_disp)
	b.add_theme_font_size_override("font_size", 32)
	var base := GOLD if primary else Color(1, 1, 1, 0.1)
	b.add_theme_stylebox_override("normal", _style(base))
	b.add_theme_stylebox_override("hover", _style(base.lightened(0.15)))
	b.add_theme_stylebox_override("pressed", _style(base.darkened(0.1)))
	var fc := INK if primary else Color.WHITE
	for k in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(k, fc)
	b.pressed.connect(func(): Sfx.ui("click", -4.0))
	b.button_down.connect(func(): b.pivot_offset = b.size / 2; b.scale = Vector2(0.96, 0.96))
	b.button_up.connect(func(): b.scale = Vector2.ONE)
	return b

func _chip(text: String, w: int) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(w, 48)
	b.add_theme_font_override("font", font_disp)
	b.add_theme_font_size_override("font_size", 22)
	b.clip_text = true
	b.pressed.connect(func(): Sfx.ui("click", -6.0))
	_chip_state(b, false)
	return b

func _chip_state(b: Button, on: bool) -> void:
	var n := _style(Color(GOLD, 0.95) if on else Color(1, 1, 1, 0.08), 12, GOLD if on else Color(1, 1, 1, 0.2))
	b.add_theme_stylebox_override("normal", n)
	b.add_theme_stylebox_override("hover", _style(Color(GOLD, 0.95) if on else Color(1, 1, 1, 0.16), 12, GOLD))
	b.add_theme_stylebox_override("pressed", n)
	var fc := INK if on else Color.WHITE
	for k in ["font_color", "font_hover_color", "font_pressed_color"]:
		b.add_theme_color_override(k, fc)
