class_name BotBrain
extends RefCounted
## Bot AI: target selection that spreads bots out, orb dodging (strafe / jump / slide / dash),
## A* navigation (Godot AStarGrid2D) around cover, retreat to cover when hurt, leading throws with human-like error.

const DIFF := {
	"easy": {"react": 0.6, "aim_err": 0.22, "dodge": 0.15, "lead": 0.2, "special": 0.2},
	"normal": {"react": 0.38, "aim_err": 0.16, "dodge": 0.5, "lead": 0.55, "special": 0.6},
	"hard": {"react": 0.2, "aim_err": 0.08, "dodge": 0.8, "lead": 0.85, "special": 1.0},
}

var id := 0
var diff := "normal"
var focus_id := 0
var target := 0
var think_timer := 0.0
var strafe := 1.0
var strafe_timer := 0.0
var want_charge := 0.0
var holding := false
var dodge := Vector2.ZERO
var dodge_timer := 0.0
var aim_jitter := 0.0
var path: PackedVector2Array = PackedVector2Array()
var path_goal := Vector2.ZERO
var path_timer := 0.0
var retreat_until := 0.0
var out := {"mx": 0.0, "mz": 0.0, "aim": 0.0, "pitch": 0.2, "fire": false, "dash": false, "special": false, "jump": false, "slide": false, "tgt": 0}

static var claims: Dictionary = {}   # bot id -> target id (shared, so bots spread out)

func _init(bot_id: int, difficulty: String) -> void:
	id = bot_id
	diff = difficulty

# ---------- navigation grid (shared per sim) ----------
static var _nav_sim: Sim = null
static var _grid: AStarGrid2D = null

static func nav(g: Sim) -> AStarGrid2D:
	if _nav_sim == g and _grid:
		return _grid
	var a := AStarGrid2D.new()
	a.region = Rect2i(0, 0, 60, 60)
	a.cell_size = Vector2(1, 1)
	a.diagonal_mode = AStarGrid2D.DIAGONAL_MODE_ONLY_IF_NO_OBSTACLES
	a.default_compute_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	a.default_estimate_heuristic = AStarGrid2D.HEURISTIC_OCTILE
	a.update()
	for cx in 60:
		for cz in 60:
			var x := cx - 29.5
			var z := cz - 29.5
			if g.blocked(x, z, 0.75):
				a.set_point_solid(Vector2i(cx, cz), true)
			elif g.in_zone(x, z, "lava") != null:
				a.set_point_weight_scale(Vector2i(cx, cz), 8.0)
	_nav_sim = g
	_grid = a
	return a

static func cell(x: float, z: float) -> Vector2i:
	return Vector2i(clampi(int(floor(x + 30.0)), 0, 59), clampi(int(floor(z + 30.0)), 0, 59))

func find_path(g: Sim, from: Vector2, to: Vector2) -> PackedVector2Array:
	var a := nav(g)
	var c0 := cell(from.x, from.y)
	var c1 := cell(to.x, to.y)
	if a.is_point_solid(c1):
		# nearest open cell to the goal
		for r in range(1, 5):
			var found := false
			for dx in range(-r, r + 1):
				for dz in range(-r, r + 1):
					var c := Vector2i(clampi(c1.x + dx, 0, 59), clampi(c1.y + dz, 0, 59))
					if not a.is_point_solid(c):
						c1 = c
						found = true
						break
				if found:
					break
			if found:
				break
	if a.is_point_solid(c0) or a.is_point_solid(c1):
		return PackedVector2Array()
	var ids := a.get_id_path(c0, c1)
	var pts := PackedVector2Array()
	for c in ids:
		pts.append(Vector2(c.x - 29.5, c.y - 29.5))
	# string pulling: drop waypoints we can walk straight past
	var out_pts := PackedVector2Array()
	var i := 0
	var cur := from
	while i < pts.size():
		var j := pts.size() - 1
		while j > i and not walkable(g, cur, pts[j]):
			j -= 1
		out_pts.append(pts[j])
		cur = pts[j]
		i = j + 1
	return out_pts

func walkable(g: Sim, a: Vector2, b: Vector2) -> bool:
	var d := a.distance_to(b)
	var n := int(ceil(d / 0.5))
	for k in range(1, n + 1):
		var p := a.lerp(b, float(k) / n)
		if g.blocked(p.x, p.y, 0.7):
			return false
	return true

func find_cover(g: Sim, me: Sim.Fighter, threat: Sim.Fighter):
	var best = null
	var best_d := 1e9
	for k in 40:
		var ang := randf() * TAU
		var r := randf_range(2.0, 10.0)
		var x := me.x + cos(ang) * r
		var z := me.z + sin(ang) * r
		if g.blocked(x, z, 0.8) or g.in_zone(x, z, "lava") != null:
			continue
		if g.line_clear(x, z, threat.x, threat.z):
			continue
		var d := r + Vector2(x - threat.x, z - threat.z).length() * -0.15
		if d < best_d:
			best_d = d
			best = Vector2(x, z)
	return best

# ---------- decision making ----------
func can_see(g: Sim, a: Sim.Fighter, b: Sim.Fighter) -> bool:
	if g.hidden(b) and Vector2(a.x - b.x, a.z - b.z).length() > 4.0:
		return false
	return g.line_clear(a.x, a.z, b.x, b.z)

func pick_target(g: Sim, me: Sim.Fighter):
	var best = null
	var best_score := INF
	var hunters := {}
	for bid in claims:
		var tid: int = claims[bid]
		if bid != me.id and g.fighters.has(bid) and g.fighters[bid].alive:
			hunters[tid] = int(hunters.get(tid, 0)) + 1
	for o in g.fighters.values():
		if not o.alive or not g.is_enemy(me, o):
			continue
		var d := Vector2(o.x - me.x, o.z - me.z).length()
		var score := d
		if not can_see(g, me, o):
			score += 25.0
		score -= (1.0 - o.hp / o.max_hp) * 8.0
		var revenge: bool = o.id == me.last_hit_by
		if revenge:
			score -= 8.0
		if o.id == focus_id:
			score -= 6.0
		if o.id == target:
			score -= 4.0
		var h: int = hunters.get(o.id, 0)
		score += h * 10.0 + (40.0 if h >= 2 else 0.0)
		if not o.is_bot and not revenge and o.id != focus_id:
			score += 5.0
		if g.time < o.spawn_protect_until:
			score += 30.0
		if score < best_score:
			best_score = score
			best = o
	return best

func steer_dir(g: Sim, me: Sim.Fighter, d: Vector2) -> Vector2:
	if d.length() < 0.01:
		return Vector2.ZERO
	d = d.normalized()
	var base := atan2(d.y, d.x)
	for off in [0.0, 0.5, -0.5, 1.0, -1.0, 1.6, -1.6, 2.4, -2.4]:
		var a: float = base + off * strafe
		var px := me.x + cos(a) * 1.8
		var pz := me.z + sin(a) * 1.8
		if not g.blocked(px, pz, me.radius) and g.in_zone(px, pz, "lava") == null:
			return Vector2(cos(a), sin(a))
	return d

func think(g: Sim, me: Sim.Fighter, dt: float) -> Dictionary:
	var p: Dictionary = DIFF[diff]
	out["dash"] = false; out["jump"] = false; out["slide"] = false; out["special"] = false
	if not me.alive:
		out["fire"] = false
		holding = false
		return out
	think_timer -= dt
	strafe_timer -= dt
	dodge_timer -= dt
	if strafe_timer <= 0.0:
		strafe = 1.0 if randf() < 0.5 else -1.0
		strafe_timer = 0.8 + randf() * 1.6
	if think_timer <= 0.0:
		think_timer = p["react"]
		var t = pick_target(g, me)
		target = t.id if t else 0
		claims[me.id] = target
		aim_jitter = (randf() * 2.0 - 1.0) * float(p["aim_err"])
	var tgt: Sim.Fighter = g.fighters.get(target) if target != 0 else null

	# dodge incoming orbs
	if dodge_timer <= 0.0:
		for o in g.orbs:
			if o.team == me.team:
				continue
			var rx: float = me.x - o.x
			var rz: float = me.z - o.z
			var sp2: float = o.vx * o.vx + o.vz * o.vz
			var tc: float = (rx * o.vx + rz * o.vz) / maxf(sp2, 0.01)
			if tc < 0.0 or tc > 0.6:
				continue
			var cx: float = o.x + o.vx * tc - me.x
			var cz: float = o.z + o.vz * tc - me.z
			if Vector2(cx, cz).length() < 1.6 and randf() < float(p["dodge"]):
				var sp := sqrt(sp2)
				var perp := Vector2(-o.vz / sp, o.vx / sp)
				if perp.x * cx + perp.y * cz > 0.0:
					perp = -perp
				dodge = perp
				dodge_timer = 0.35
				if tc < 0.3:
					var roll := randf()
					if o.y > 1.1 and me.slide_cd <= 0.0 and roll < float(p["dodge"]) * 0.35:
						out["slide"] = true
					elif o.y < 0.9 and roll < float(p["dodge"]) * 0.35:
						out["jump"] = true
					elif me.dash_cd <= 0.0 and roll < float(p["dodge"]) * 0.6:
						out["dash"] = true
				break

	# movement goal
	var goal := Vector2.ZERO
	var low_hp := me.hp < me.max_hp * 0.4
	var pickup = null
	var pk_dist := 99.0
	for pk in g.pickups:
		if not pk["active"] or (pk["kind"] == "repair" and not low_hp):
			continue
		var dd := Vector2(pk["x"] - me.x, pk["z"] - me.z).length()
		if dd < pk_dist:
			pk_dist = dd
			pickup = pk
	if dodge_timer > 0.0:
		goal = dodge
	elif pickup and (pk_dist < 7.0 or (low_hp and pickup["kind"] == "repair" and pk_dist < 25.0)):
		goal = Vector2(pickup["x"] - me.x, pickup["z"] - me.z)
	elif tgt:
		var dv := Vector2(tgt.x - me.x, tgt.z - me.z)
		var d := dv.length()
		var pref := 18.0 if low_hp else 12.0
		var n := dv / maxf(d, 0.01)
		var radial := 1.0 if d > pref + 3.0 else (-1.0 if d < pref - 3.0 else 0.0)
		goal = n * radial + Vector2(-n.y, n.x) * strafe * 0.9
		if not can_see(g, me, tgt):
			goal = n
	else:
		goal = Vector2(-me.x, -me.z)

	var nav_goal = null
	if dodge_timer <= 0.0:
		if tgt and low_hp and can_see(g, me, tgt) and Vector2(tgt.x - me.x, tgt.z - me.z).length() < 14.0 and g.time > retreat_until - 4.0:
			var c = find_cover(g, me, tgt)
			if c != null:
				nav_goal = c
				retreat_until = g.time + 3.0
		elif g.time < retreat_until and path.size() > 0:
			nav_goal = path_goal
		elif pickup and low_hp and pickup["kind"] == "repair" and pk_dist >= 7.0:
			nav_goal = Vector2(pickup["x"], pickup["z"])
		elif tgt and not can_see(g, me, tgt):
			nav_goal = Vector2(tgt.x, tgt.z)
	if nav_goal != null:
		path_timer -= dt
		var moved: bool = (nav_goal as Vector2).distance_to(path_goal) > 2.5
		if path_timer <= 0.0 or moved or path.size() == 0:
			path = find_path(g, Vector2(me.x, me.z), nav_goal)
			path_goal = nav_goal
			path_timer = 0.5 + randf() * 0.3
		while path.size() > 1 and path[0].distance_to(Vector2(me.x, me.z)) < 1.0:
			path.remove_at(0)
		if path.size() > 0:
			goal = path[0] - Vector2(me.x, me.z)
	else:
		path = PackedVector2Array()
	var mv := steer_dir(g, me, goal)
	out["mx"] = mv.x
	out["mz"] = mv.y

	# aim + throw
	if tgt and tgt.alive:
		var d := Vector2(tgt.x - me.x, tgt.z - me.z).length()
		var visible := can_see(g, me, tgt)
		var need := clampf((d - 12.0) / 16.0, 0.0, 1.0)
		if not holding and visible and me.ammo >= 1 and d < 34.0:
			holding = true
			want_charge = minf(1.0, need + randf() * 0.15)
		var c := 1.0 if me.free_charges > 0 else me.charge
		var pitch0 := Data.pitch_for(d, c)
		var tf := d / Data.launch(c, pitch0).x
		var lx := tgt.x + tgt.vx * tf * float(p["lead"])
		var lz := tgt.z + tgt.vz * tf * float(p["lead"])
		var ld := Vector2(lx - me.x, lz - me.z).length()
		var tsp := Vector2(tgt.vx, tgt.vz).length()
		var err := aim_jitter * (1.0 + tsp / 7.0 + d / 30.0) * (1.0 if tgt.is_bot else 1.3)
		out["pitch"] = Data.pitch_for(ld, c) + err * 0.6
		out["aim"] = atan2(lz - me.z, lx - me.x) + err
		if holding:
			out["fire"] = true
			if me.charging and (me.charge >= want_charge or me.free_charges > 0):
				out["fire"] = false
				holding = false
			if not visible:
				out["fire"] = false
				holding = false
		else:
			out["fire"] = false
		if me.special_cd <= 0.0 and randf() < float(p["special"]) * dt * 3.0:
			match me.type:
				"bolt": out["special"] = visible and d < 20.0
				"tanko": out["special"] = visible and d < 22.0 and me.hp < me.max_hp * 0.7
				"zipp": out["special"] = low_hp or (d > 16.0 and visible)
				"mossbot": out["special"] = me.hp < me.max_hp * 0.6
				"pincer": out["special"] = d < 5.5
				"glimmer": out["special"] = visible and d < 24.0
	else:
		out["fire"] = false
		holding = false
		if Vector2(out["mx"], out["mz"]).length() > 0.1:
			out["aim"] = atan2(out["mz"], out["mx"])
	return out
