class_name Hud
extends CanvasLayer
## In-match HUD: score + timer, kill feed, health / shield, ammo pips, ability cooldowns, crosshair,
## hit markers, floating damage numbers, banners, countdown, pause menu and results.

var m: Match
var root: Control
var score_lbl: Label
var timer_lbl: Label
var feed_box: VBoxContainer
var hp_bar: ProgressBar
var shield_bar: ProgressBar
var hp_lbl: Label
var ammo_box: HBoxContainer
var crosshair: Control
var hit_lbl: Label
var center_lbl: Label
var banner_lbl: Label
var banner_sub: Label
var count_lbl: Label
var hurt_rect: ColorRect
var pause_panel: Control
var results_panel: Control
var special_lbl: Label
var dash_lbl: Label
var font_disp: Font
var font_ui: Font
var hurt_v := 0.0
var hit_t := 0.0
var banner_t := 0.0
var count_t := 0.0
var feed_seen := 0

func _lbl(text: String, size: int, disp := false, col := Color.WHITE) -> Label:
	var l := Label.new()
	l.text = text
	l.add_theme_font_override("font", font_disp if disp else font_ui)
	l.add_theme_font_size_override("font_size", size)
	l.add_theme_color_override("font_color", col)
	l.add_theme_color_override("font_outline_color", Color(0, 0, 0, 0.75))
	l.add_theme_constant_override("outline_size", 6 if size > 20 else 4)
	return l

func _panel(col := Color(0.04, 0.06, 0.12, 0.72), radius := 12) -> StyleBoxFlat:
	var sb := StyleBoxFlat.new()
	sb.bg_color = col
	sb.set_corner_radius_all(radius)
	sb.content_margin_left = 14
	sb.content_margin_right = 14
	sb.content_margin_top = 6
	sb.content_margin_bottom = 6
	return sb

func setup(match_node: Match) -> void:
	m = match_node
	font_disp = load("res://assets/fonts/BebasNeue.woff2")
	font_ui = load("res://assets/fonts/Rajdhani-Bold.woff2")
	root = Control.new()
	root.set_anchors_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)
	hurt_rect = ColorRect.new()
	hurt_rect.set_anchors_preset(Control.PRESET_FULL_RECT)
	hurt_rect.color = Color(0.8, 0.05, 0.05, 0.0)
	hurt_rect.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(hurt_rect)
	# top: score + timer
	var top := HBoxContainer.new()
	top.set_anchors_preset(Control.PRESET_CENTER_TOP)
	top.position = Vector2(-160, 12)
	top.custom_minimum_size = Vector2(320, 0)
	top.alignment = BoxContainer.ALIGNMENT_CENTER
	top.add_theme_constant_override("separation", 10)
	root.add_child(top)
	var sp := PanelContainer.new()
	sp.add_theme_stylebox_override("panel", _panel())
	score_lbl = _lbl("0 / 30 0", 34, true)
	sp.add_child(score_lbl)
	top.add_child(sp)
	var tp := PanelContainer.new()
	tp.add_theme_stylebox_override("panel", _panel())
	timer_lbl = _lbl("5:00", 34, true)
	tp.add_child(timer_lbl)
	top.add_child(tp)
	# pause button (top-left)
	var pb := Button.new()
	pb.text = "II"
	pb.add_theme_font_override("font", font_disp)
	pb.add_theme_font_size_override("font_size", 30)
	pb.custom_minimum_size = Vector2(56, 52)
	pb.position = Vector2(14, 12)
	pb.focus_mode = Control.FOCUS_NONE
	pb.pressed.connect(func(): m.set_paused(true))
	root.add_child(pb)
	# kill feed (top-right)
	feed_box = VBoxContainer.new()
	feed_box.set_anchors_preset(Control.PRESET_TOP_RIGHT)
	feed_box.position = Vector2(-380, 14)
	feed_box.custom_minimum_size = Vector2(366, 0)
	feed_box.alignment = BoxContainer.ALIGNMENT_BEGIN
	feed_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(feed_box)
	# bottom: health + ammo
	var bottom := VBoxContainer.new()
	bottom.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
	bottom.position = Vector2(-190, -96)
	bottom.custom_minimum_size = Vector2(380, 0)
	bottom.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(bottom)
	shield_bar = _bar(Color("5ab0ff"), 8)
	bottom.add_child(shield_bar)
	hp_bar = _bar(Color("4cff7a"), 22)
	bottom.add_child(hp_bar)
	hp_lbl = _lbl("100 / 100", 16)
	hp_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hp_lbl.position = Vector2(0, -1)
	hp_lbl.size = Vector2(380, 22)
	hp_bar.add_child(hp_lbl)
	ammo_box = HBoxContainer.new()
	ammo_box.alignment = BoxContainer.ALIGNMENT_CENTER
	ammo_box.add_theme_constant_override("separation", 8)
	for i in Data.AMMO_MAX:
		var pip := Panel.new()
		pip.custom_minimum_size = Vector2(22, 22)
		var sb := StyleBoxFlat.new()
		sb.set_corner_radius_all(11)
		sb.bg_color = Color("f4f8ff")
		sb.border_color = Color("ffd34a")
		sb.set_border_width_all(2)
		pip.add_theme_stylebox_override("panel", sb)
		ammo_box.add_child(pip)
	bottom.add_child(ammo_box)
	# ability readouts (desktop); touch buttons show their own
	if not Data.touch_ui():
		var ab := HBoxContainer.new()
		ab.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
		ab.position = Vector2(-330, -86)
		ab.add_theme_constant_override("separation", 12)
		root.add_child(ab)
		special_lbl = _ability(ab, "SPECIAL  E")
		dash_lbl = _ability(ab, "DASH  SHIFT")
	# crosshair
	crosshair = Control.new()
	crosshair.set_anchors_preset(Control.PRESET_CENTER)
	crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	crosshair.draw.connect(_draw_crosshair)
	root.add_child(crosshair)
	hit_lbl = _lbl("", 30, true, Color("ffd34a"))
	hit_lbl.set_anchors_preset(Control.PRESET_CENTER)
	hit_lbl.position = Vector2(-60, -70)
	hit_lbl.size = Vector2(120, 40)
	hit_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(hit_lbl)
	center_lbl = _lbl("", 44, true)
	center_lbl.set_anchors_preset(Control.PRESET_CENTER)
	center_lbl.position = Vector2(-300, 60)
	center_lbl.size = Vector2(600, 60)
	center_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(center_lbl)
	banner_lbl = _lbl("", 64, true, Color("ffd34a"))
	banner_lbl.set_anchors_preset(Control.PRESET_CENTER_TOP)
	banner_lbl.position = Vector2(-400, 110)
	banner_lbl.size = Vector2(800, 70)
	banner_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(banner_lbl)
	banner_sub = _lbl("", 24)
	banner_sub.set_anchors_preset(Control.PRESET_CENTER_TOP)
	banner_sub.position = Vector2(-400, 176)
	banner_sub.size = Vector2(800, 30)
	banner_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	root.add_child(banner_sub)
	count_lbl = _lbl("", 160, true, Color("ffffff"))
	count_lbl.set_anchors_preset(Control.PRESET_CENTER)
	count_lbl.position = Vector2(-300, -120)
	count_lbl.size = Vector2(600, 200)
	count_lbl.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	count_lbl.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	count_lbl.pivot_offset = Vector2(300, 100)
	root.add_child(count_lbl)
	if not Data.touch_ui():
		var hint := _lbl("Click to aim  ·  WASD move  ·  Hold click: charge, release: throw  ·  Space jump  ·  C slide  ·  Shift dash  ·  E special  ·  Esc pause", 15, false, Color(1, 1, 1, 0.6))
		hint.set_anchors_preset(Control.PRESET_CENTER_BOTTOM)
		hint.position = Vector2(-460, -26)
		hint.size = Vector2(920, 22)
		hint.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		root.add_child(hint)
	_build_pause()

func _bar(col: Color, h: int) -> ProgressBar:
	var b := ProgressBar.new()
	b.custom_minimum_size = Vector2(380, h)
	b.show_percentage = false
	b.max_value = 1.0
	b.value = 1.0
	var bg := StyleBoxFlat.new()
	bg.bg_color = Color(0, 0, 0, 0.55)
	bg.set_corner_radius_all(h / 2)
	var fg := StyleBoxFlat.new()
	fg.bg_color = col
	fg.set_corner_radius_all(h / 2)
	b.add_theme_stylebox_override("background", bg)
	b.add_theme_stylebox_override("fill", fg)
	return b

func _ability(parent: Control, text: String) -> Label:
	var p := PanelContainer.new()
	p.add_theme_stylebox_override("panel", _panel(Color(0.04, 0.06, 0.12, 0.72), 30))
	p.custom_minimum_size = Vector2(150, 54)
	var l := _lbl(text, 20, true)
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	p.add_child(l)
	parent.add_child(p)
	return l

func _draw_crosshair() -> void:
	var c := Color(1, 1, 1, 0.9)
	var locked := m.aim_target != 0
	if locked:
		c = Color("ffd34a")
	var me: Sim.Fighter = m.sim.fighters.get(m.me_id)
	var r := 10.0
	if me and me.charging:
		r = 18.0 - 10.0 * me.charge
	crosshair.draw_circle(Vector2.ZERO, 2.5, c)
	crosshair.draw_arc(Vector2.ZERO, r, 0, TAU, 32, Color(c, 0.85), 2.0, true)
	if locked:
		crosshair.draw_arc(Vector2.ZERO, r + 7.0, 0, TAU, 32, Color(c, 0.5), 2.0, true)

func update_hud(dt: float) -> void:
	var s := m.sim
	var me: Sim.Fighter = s.fighters.get(m.me_id)
	if me == null:
		return
	if s.mode == "tdm":
		score_lbl.text = "%d   /%d   %d" % [s.team_score[0], s.limit, s.team_score[1]]
		score_lbl.add_theme_color_override("font_color", Color.WHITE)
	else:
		var lead: int = s.standings()[0].kills
		score_lbl.text = "YOU %d   LEAD %d / %d" % [me.kills, lead, s.limit]
	var left := maxf(0.0, s.duration - s.time)
	timer_lbl.text = "%d:%02d" % [int(left) / 60, int(left) % 60]
	timer_lbl.add_theme_color_override("font_color", Color("ff6a5a") if left < 30.0 else Color.WHITE)
	hp_bar.value = me.hp / me.max_hp
	shield_bar.value = me.shield / 50.0
	shield_bar.visible = me.shield > 0.0
	hp_lbl.text = "%d / %d" % [ceili(me.hp), int(me.max_hp)]
	for i in ammo_box.get_child_count():
		(ammo_box.get_child(i) as Control).modulate = Color(1, 1, 1, 1.0 if i < me.ammo else 0.18)
	if special_lbl:
		special_lbl.text = "SPECIAL  E" if me.special_cd <= 0.0 else "SPECIAL  %d" % ceili(me.special_cd)
		special_lbl.modulate = Color(1, 1, 1, 1.0 if me.special_cd <= 0.0 else 0.5)
		dash_lbl.text = "DASH  SHIFT" if me.dash_cd <= 0.0 else "DASH  %.1f" % me.dash_cd
		dash_lbl.modulate = Color(1, 1, 1, 1.0 if me.dash_cd <= 0.0 else 0.5)
	if not me.alive:
		center_lbl.text = "RESPAWNING IN %d" % ceili(maxf(0.0, me.respawn_at - s.time))
	elif s.time < me.spawn_protect_until:
		center_lbl.text = "PROTECTED"
	else:
		center_lbl.text = ""
	crosshair.visible = me.alive
	crosshair.queue_redraw()
	# kill feed
	if s.feed.size() != feed_seen:
		for c in feed_box.get_children():
			c.queue_free()
		for it in s.feed.slice(maxi(0, s.feed.size() - 5)):
			var row := PanelContainer.new()
			row.add_theme_stylebox_override("panel", _panel(Color(0.04, 0.06, 0.12, 0.6), 8))
			var l := _lbl("%s  ✦  %s" % [it["killer"], it["victim"]], 18)
			l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			if it["killer"] == Data.player_name:
				l.add_theme_color_override("font_color", Data.ME_COLOR)
			elif it["victim"] == Data.player_name:
				l.add_theme_color_override("font_color", Color("ff8a7a"))
			row.add_child(l)
			feed_box.add_child(row)
		feed_seen = s.feed.size()
	# timers
	hurt_v = maxf(0.0, hurt_v - dt * 1.5)
	var low := 0.0 if me.hp / me.max_hp > 0.3 or not me.alive else 0.18 + 0.08 * sin(s.time * 6.0)
	hurt_rect.color.a = maxf(hurt_v * 0.35, low)
	hit_t -= dt
	if hit_t <= 0.0:
		hit_lbl.text = ""
	banner_t -= dt
	if banner_t <= 0.0:
		banner_lbl.text = ""
		banner_sub.text = ""
	count_t -= dt
	if count_t <= 0.0:
		count_lbl.text = ""
	else:
		count_lbl.scale = Vector2.ONE * (1.0 + maxf(0.0, count_t - 0.6) * 0.8)

func hurt() -> void:
	hurt_v = 1.0

func hitmarker(head: bool) -> void:
	hit_lbl.text = "HEADSHOT" if head else "✕"
	hit_lbl.add_theme_font_size_override("font_size", 26 if head else 40)
	hit_t = 0.35

func damage_number(world_pos: Vector3, dmg: int, head: bool) -> void:
	var l := Label3D.new()
	l.text = str(dmg)
	l.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	l.no_depth_test = true
	l.fixed_size = true
	l.pixel_size = 0.0016 if head else 0.0012
	l.font_size = 48
	l.outline_size = 12
	l.font = font_disp
	l.modulate = Color("ffd34a") if head else Color.WHITE
	m.add_child(l)
	l.global_position = world_pos + Vector3(randf_range(-0.3, 0.3), 0, randf_range(-0.3, 0.3))
	var tw := l.create_tween()
	tw.set_parallel(true)
	tw.tween_property(l, "global_position:y", world_pos.y + 1.1, 0.8).set_ease(Tween.EASE_OUT).set_trans(Tween.TRANS_CUBIC)
	tw.tween_property(l, "modulate:a", 0.0, 0.8).set_delay(0.35)
	tw.chain().tween_callback(l.queue_free)

func banner(text: String, sub: String) -> void:
	banner_lbl.text = text
	banner_sub.text = sub
	banner_t = 1.6
	banner_lbl.scale = Vector2(1.25, 1.25)
	banner_lbl.pivot_offset = Vector2(400, 35)
	var tw := create_tween()
	tw.tween_property(banner_lbl, "scale", Vector2.ONE, 0.18).set_trans(Tween.TRANS_BACK).set_ease(Tween.EASE_OUT)

func big_count(t: String) -> void:
	count_lbl.text = t
	count_t = 0.95
	count_lbl.add_theme_color_override("font_color", Color("ffd34a") if t == "GO!" else Color.WHITE)

func on_event(_e: Dictionary) -> void:
	pass

# ---------- pause + results ----------
func _menu_button(text: String, primary := false) -> Button:
	var b := Button.new()
	b.text = text
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(280, 64)
	b.add_theme_font_override("font", font_disp)
	b.add_theme_font_size_override("font_size", 32)
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color("ffc23a") if primary else Color(1, 1, 1, 0.1)
	sb.set_corner_radius_all(14)
	b.add_theme_stylebox_override("normal", sb)
	var sh := sb.duplicate() as StyleBoxFlat
	sh.bg_color = sb.bg_color.lightened(0.15)
	b.add_theme_stylebox_override("hover", sh)
	b.add_theme_stylebox_override("pressed", sh)
	b.add_theme_color_override("font_color", Color("1a1206") if primary else Color.WHITE)
	b.add_theme_color_override("font_hover_color", Color("1a1206") if primary else Color.WHITE)
	b.pressed.connect(func(): Sfx.ui("click", -4.0))
	return b

func _overlay() -> Control:
	var o := ColorRect.new()
	o.color = Color(0.02, 0.03, 0.06, 0.72)
	o.set_anchors_preset(Control.PRESET_FULL_RECT)
	o.visible = false
	root.add_child(o)
	return o

func _build_pause() -> void:
	pause_panel = _overlay()
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.position = Vector2(-140, -150)
	v.add_theme_constant_override("separation", 14)
	pause_panel.add_child(v)
	var t := _lbl("PAUSED", 56, true)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var r := _menu_button("RESUME", true)
	r.pressed.connect(func(): m.set_paused(false))
	v.add_child(r)
	var l := _menu_button("LEAVE MATCH")
	l.pressed.connect(func(): m.leave())
	v.add_child(l)

func show_pause(p: bool) -> void:
	pause_panel.visible = p

func show_results(won: bool) -> void:
	results_panel = _overlay()
	results_panel.visible = true
	var v := VBoxContainer.new()
	v.set_anchors_preset(Control.PRESET_CENTER)
	v.position = Vector2(-260, -250)
	v.custom_minimum_size = Vector2(520, 0)
	v.add_theme_constant_override("separation", 10)
	results_panel.add_child(v)
	var s := m.sim
	var title := "DRAW" if s.winner == "Draw" else ("VICTORY" if won else "DEFEAT")
	var t := _lbl(title, 96, true, Color("ffd34a") if won else Color.WHITE)
	t.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(t)
	var w := _lbl(s.winner, 26)
	w.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	v.add_child(w)
	var grid := GridContainer.new()
	grid.columns = 3
	grid.add_theme_constant_override("h_separation", 40)
	for h in ["PLAYER", "KO", "DEATHS"]:
		grid.add_child(_lbl(h, 20, true, Color(1, 1, 1, 0.6)))
	for f in s.standings().slice(0, 8):
		var col := Data.ME_COLOR if f.id == m.me_id else Color.WHITE
		grid.add_child(_lbl(f.name, 22, false, col))
		grid.add_child(_lbl(str(f.kills), 22, false, col))
		grid.add_child(_lbl(str(f.deaths), 22, false, col))
	v.add_child(grid)
	var h := HBoxContainer.new()
	h.add_theme_constant_override("separation", 14)
	h.alignment = BoxContainer.ALIGNMENT_CENTER
	var again := _menu_button("PLAY AGAIN", true)
	again.custom_minimum_size = Vector2(240, 64)
	again.pressed.connect(func(): get_tree().call_group("main", "play_again"))
	var menu := _menu_button("MENU")
	menu.custom_minimum_size = Vector2(240, 64)
	menu.pressed.connect(func(): m.leave())
	h.add_child(again)
	h.add_child(menu)
	v.add_child(h)
