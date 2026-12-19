class_name TouchControls
extends Control
## Mobile controls, built for first-time players:
##  - left half: floating move stick (appears where your thumb lands)
##  - right half: drag anywhere to look
##  - big THROW stick: tap = quick throw at the nearest enemy in front, hold = charge,
##    drag = aim it yourself (a dotted arc shows where it lands), release = throw
##  - JUMP / SLIDE / DASH / SPECIAL buttons around the throw stick

var m: Match
var move_idx := -1
var move_origin := Vector2.ZERO
var move_vec := Vector2.ZERO
var look_idx := -1
var look_last := Vector2.ZERO
var fire_idx := -1
var fire_origin := Vector2.ZERO
var fire_vec := Vector2.ZERO
var fire_started := 0.0
var fire_release_at := -1.0
var aim_manual := false
var btn_idx := {}            # touch index -> button name
var held := {}               # button name -> bool
var buttons := {}            # name -> {c: Vector2, r: float, label: String}
var font: Font
var t := 0.0

const STICK_R := 110.0
const FIRE_DEAD := 26.0
const MIN_HOLD := 0.12

func setup(match_node: Match) -> void:
	m = match_node
	font = load("res://assets/fonts/BebasNeue.woff2")
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	resized.connect(_layout)
	_layout()

func _layout() -> void:
	var s := size if size.x > 0 else get_viewport_rect().size
	var fc := Vector2(s.x - 210, s.y - 190)
	buttons = {
		"fire": {"c": fc, "r": 92.0, "label": "THROW"},
		"jump": {"c": fc + Vector2(-175, 70), "r": 50.0, "label": "JUMP"},
		"slide": {"c": fc + Vector2(-150, -75), "r": 44.0, "label": "SLIDE"},
		"dash": {"c": fc + Vector2(-45, -150), "r": 44.0, "label": "DASH"},
		"special": {"c": fc + Vector2(100, -135), "r": 50.0, "label": "SPECIAL"},
	}

func _hit_button(p: Vector2) -> String:
	for k in buttons:
		var b: Dictionary = buttons[k]
		if p.distance_to(b["c"]) <= float(b["r"]) * 1.25:
			return k
	return ""

func _input(ev: InputEvent) -> void:
	if m == null or m.paused or m.ended:
		_release_all()
		return
	if ev is InputEventScreenTouch:
		var st := ev as InputEventScreenTouch
		var p := st.position
		if st.pressed:
			if p.x < 110 and p.y < 90:
				return  # pause button area
			var b := _hit_button(p)
			if b == "fire" and fire_idx == -1:
				fire_idx = st.index
				fire_origin = buttons["fire"]["c"]
				fire_vec = Vector2.ZERO
				aim_manual = false
				fire_started = t
				fire_release_at = -1.0
				_feedback()
			elif b != "" and b != "fire":
				btn_idx[st.index] = b
				held[b] = true
				_feedback()
			elif p.x < size.x * 0.45 and move_idx == -1:
				move_idx = st.index
				move_origin = p
				move_vec = Vector2.ZERO
			elif look_idx == -1:
				look_idx = st.index
				look_last = p
		else:
			_end_touch(st.index)
		get_viewport().set_input_as_handled()
	elif ev is InputEventScreenDrag:
		var d := ev as InputEventScreenDrag
		if d.index == move_idx:
			var v := d.position - move_origin
			if v.length() > STICK_R:
				# drag the stick base along so the thumb never "falls off"
				move_origin = d.position - v.normalized() * STICK_R
				v = v.normalized() * STICK_R
			move_vec = Vector2(v.x, -v.y) / STICK_R
		elif d.index == look_idx:
			var dl := d.position - look_last
			look_last = d.position
			var s := 0.0055 * Data.sensitivity
			m.look(dl.x * s, dl.y * s * 0.7)
		elif d.index == fire_idx:
			var v := d.position - fire_origin
			if v.length() > FIRE_DEAD:
				aim_manual = true
			fire_vec = Vector2(v.x, -v.y) / 130.0
			if fire_vec.length() > 1.0:
				fire_vec = fire_vec.normalized()
		get_viewport().set_input_as_handled()

func _end_touch(idx: int) -> void:
	if idx == move_idx:
		move_idx = -1
		move_vec = Vector2.ZERO
	elif idx == look_idx:
		look_idx = -1
	elif idx == fire_idx:
		fire_idx = -1
		# a quick tap still needs the throw held for a few ticks so the sim registers it
		fire_release_at = maxf(t, fire_started + MIN_HOLD)
	elif btn_idx.has(idx):
		held[btn_idx[idx]] = false
		btn_idx.erase(idx)

func _release_all() -> void:
	move_idx = -1
	look_idx = -1
	fire_idx = -1
	move_vec = Vector2.ZERO
	fire_release_at = -1.0
	btn_idx.clear()
	held.clear()

func _feedback() -> void:
	if Data.is_mobile():
		Input.vibrate_handheld(18)

func _process(dt: float) -> void:
	t += dt
	if fire_release_at >= 0.0 and t >= fire_release_at + 0.05:
		fire_release_at = -1.0
		aim_manual = false
		fire_vec = Vector2.ZERO
	queue_redraw()

# ---------- API used by Match ----------
func move_vector() -> Vector2:
	return move_vec

func looking() -> bool:
	return look_idx != -1

func fire_down() -> bool:
	return fire_idx != -1 or (fire_release_at >= 0.0 and t < fire_release_at)

func aim_active() -> bool:
	return fire_idx != -1 or fire_release_at >= 0.0

func aim_vector() -> Vector2:
	return fire_vec

func btn(name: String) -> bool:
	return held.get(name, false)

# ---------- drawing ----------
func _draw() -> void:
	if m == null:
		return
	var me: Sim.Fighter = m.sim.fighters.get(m.me_id)
	# move stick
	if move_idx != -1:
		draw_circle(move_origin, STICK_R, Color(1, 1, 1, 0.10))
		draw_arc(move_origin, STICK_R, 0, TAU, 48, Color(1, 1, 1, 0.35), 3.0, true)
		draw_circle(move_origin + Vector2(move_vec.x, -move_vec.y) * STICK_R, 46.0, Color(1, 1, 1, 0.55))
	else:
		var hint := Vector2(200, size.y - 190)
		draw_arc(hint, STICK_R * 0.8, 0, TAU, 48, Color(1, 1, 1, 0.18), 3.0, true)
		draw_string(font, hint + Vector2(-34, 8), "MOVE", HORIZONTAL_ALIGNMENT_CENTER, 68, 26, Color(1, 1, 1, 0.35))
	for k in buttons:
		var b: Dictionary = buttons[k]
		var c: Vector2 = b["c"]
		var r: float = b["r"]
		var ready := true
		var cd_txt := ""
		if me:
			if k == "special" and me.special_cd > 0.0:
				ready = false
				cd_txt = str(ceili(me.special_cd))
			elif k == "dash" and me.dash_cd > 0.0:
				ready = false
				cd_txt = "%.1f" % me.dash_cd
			elif k == "fire" and me.ammo <= 0:
				ready = false
				cd_txt = "RELOAD"
		var pressed: bool = (k == "fire" and fire_idx != -1) or held.get(k, false)
		var base := Color("ffc23a") if k == "fire" else (Color("8a5cff") if k == "special" else Color(1, 1, 1))
		var a := 0.55 if pressed else (0.32 if ready else 0.14)
		draw_circle(c, r, Color(base, a))
		draw_arc(c, r, 0, TAU, 48, Color(base, 0.9 if ready else 0.4), 3.0, true)
		if k == "fire" and me and me.charging:
			draw_arc(c, r + 8, -PI / 2, -PI / 2 + TAU * me.charge, 48, Color("ffd34a"), 6.0, true)
		if k == "fire" and fire_idx != -1:
			draw_circle(c + Vector2(fire_vec.x, -fire_vec.y) * r, 34.0, Color(1, 1, 1, 0.8))
		var label: String = cd_txt if cd_txt != "" else String(b["label"])
		var fs := 34 if k == "fire" else 22
		draw_string(font, c + Vector2(-r, fs * 0.35), label, HORIZONTAL_ALIGNMENT_CENTER, r * 2.0, fs, Color(1, 1, 1, 0.95 if ready else 0.6))
	# ammo count on the throw button
	if me:
		var fc: Vector2 = buttons["fire"]["c"]
		draw_string(font, fc + Vector2(-40, 64), "%d / %d" % [me.ammo, Data.AMMO_MAX], HORIZONTAL_ALIGNMENT_CENTER, 80, 22, Color(1, 1, 1, 0.85))
