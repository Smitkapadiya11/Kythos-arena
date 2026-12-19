class_name Sim
extends RefCounted
## Authoritative game rules (pure logic, no rendering). Fixed 30 Hz steps.
## Coordinates: x/z ground plane, yaw 0 = +x, direction (cos yaw, sin yaw).

const TICK := 1.0 / 30.0

class Fighter:
	var id := 0
	var name := ""
	var type := "bolt"
	var team := 0
	var is_bot := false
	var x := 0.0
	var z := 0.0
	var y := 0.0
	var vx := 0.0
	var vz := 0.0
	var vy := 0.0
	var aim := 0.0
	var pitch := 0.2
	var hp := 100.0
	var max_hp := 100.0
	var alive := false
	var respawn_at := 0.0
	var ammo := 5
	var ammo_timer := 0.0
	var charge := 0.0
	var charging := false
	var dash_cd := 0.0
	var dash_time := 0.0
	var slide_time := 0.0
	var slide_cd := 0.0
	var special_cd := 2.0
	var shield := 0.0
	var overcharge_until := 0.0
	var regen_until := 0.0
	var free_charges := 0
	var reveal_until := 0.0
	var spawn_protect_until := 0.0
	var last_hit_by := 0
	var kills := 0
	var deaths := 0
	var streak := 0
	var prev_fire := false
	var prev_special := false
	var prev_dash := false
	var prev_jump := false
	var prev_slide := false
	var aim_tgt := 0
	var radius := 0.7
	var speed := 7.0

class Orb:
	var id := 0
	var owner := 0
	var team := 0
	var x := 0.0
	var y := 0.0
	var z := 0.0
	var vx := 0.0
	var vy := 0.0
	var vz := 0.0
	var dmg := 0.0
	var big := false
	var home := 0

var mode := "tdm"
var map: Dictionary
var time := 0.0
var duration := Data.MATCH_TIME
var fighters: Dictionary = {}   # id -> Fighter
var orbs: Array = []
var pickups: Array = []         # {id, kind, x, z, active, respawn_at}
var walls: Array = []           # {x, z, w, d, h, kind, expires?}
var zones: Array = []
var feed: Array = []
var events: Array = []          # dictionaries {kind, x, z, y, a, b, s}
var team_score := [0, 0]
var over := false
var winner := ""
var next_id := 1
var next_orb := 1
var next_erupt := 20.0
var erupt_warned := false

func _init(mode_id: String, map_id: String) -> void:
	mode = mode_id
	map = Data.maps[map_id]
	for w in map["walls"]:
		walls.append(w.duplicate())
	for zn in map["zones"]:
		zones.append(zn.duplicate())
	var i := 1
	for p in map["pickups"]:
		pickups.append({"id": i, "kind": p["kind"], "x": float(p["x"]), "z": float(p["z"]), "active": true, "respawn_at": 0.0})
		i += 1

var limit: int:
	get: return int(Data.modes[mode]["limit"])

func team_count(t: int) -> int:
	var n := 0
	for f in fighters.values():
		if f.team == t:
			n += 1
	return n

func add_fighter(nm: String, type: String, bot: bool, team := -1) -> Fighter:
	var f := Fighter.new()
	f.id = next_id
	next_id += 1
	var def: Dictionary = Data.fighters[type]
	if team < 0:
		if mode == "tdm":
			team = 0 if team_count(0) <= team_count(1) else 1
		else:
			team = 10 + f.id
	f.name = nm
	f.type = type
	f.team = team
	f.is_bot = bot
	f.max_hp = float(def["hp"])
	f.hp = f.max_hp
	f.radius = float(def["radius"])
	f.speed = float(def["speed"])
	fighters[f.id] = f
	spawn(f)
	return f

func is_enemy(a: Fighter, b: Fighter) -> bool:
	return a.id != b.id and a.team != b.team

static func in_rect(x: float, z: float, r: Dictionary, pad := 0.0) -> bool:
	return absf(x - float(r["x"])) <= float(r["w"]) * 0.5 + pad and absf(z - float(r["z"])) <= float(r["d"]) * 0.5 + pad

static func seg_hits_rect(x1: float, z1: float, x2: float, z2: float, r: Dictionary, pad := 0.0) -> bool:
	var min_x := float(r["x"]) - float(r["w"]) * 0.5 - pad
	var max_x := float(r["x"]) + float(r["w"]) * 0.5 + pad
	var min_z := float(r["z"]) - float(r["d"]) * 0.5 - pad
	var max_z := float(r["z"]) + float(r["d"]) * 0.5 + pad
	var t0 := 0.0
	var t1 := 1.0
	var dx := x2 - x1
	var dz := z2 - z1
	for pq in [[-dx, x1 - min_x], [dx, max_x - x1], [-dz, z1 - min_z], [dz, max_z - z1]]:
		var p: float = pq[0]
		var q: float = pq[1]
		if p == 0.0:
			if q < 0.0:
				return false
			continue
		var t := q / p
		if p < 0.0:
			if t > t1:
				return false
			if t > t0:
				t0 = t
		else:
			if t < t0:
				return false
			if t < t1:
				t1 = t
	return true

func blocked(x: float, z: float, rad: float, y := 0.0) -> bool:
	if absf(x) > Data.HALF - rad or absf(z) > Data.HALF - rad:
		return true
	for w in walls:
		if float(w["h"]) > y + 0.05 and in_rect(x, z, w, rad):
			return true
	return false

func floor_at(x: float, z: float, rad: float, y: float) -> float:
	var f := 0.0
	for w in walls:
		var h := float(w["h"])
		if h <= y + 0.05 and h > f and in_rect(x, z, w, rad * 0.6):
			f = h
	return f

func in_zone(x: float, z: float, kind: String):
	for zn in zones:
		if zn["kind"] == kind and in_rect(x, z, zn):
			return zn
	return null

func hidden(f: Fighter) -> bool:
	return time > f.reveal_until and in_zone(f.x, f.z, "bush") != null

func line_clear(ax: float, az: float, bx: float, bz: float) -> bool:
	for w in walls:
		if float(w["h"]) >= 2.0 and seg_hits_rect(ax, az, bx, bz, w):
			return false
	return true

func spawn(f: Fighter) -> void:
	var best := Vector3(0, 0, -INF)
	for i in 30:
		var x: float
		var z: float
		if mode == "tdm":
			x = (-1.0 if f.team == 0 else 1.0) * randf_range(20, 27)
			z = randf_range(-24, 24)
		else:
			x = randf_range(-26, 26)
			z = randf_range(-26, 26)
		if blocked(x, z, f.radius + 0.3) or in_zone(x, z, "lava") != null:
			continue
		var min_d := 60.0
		for o in fighters.values():
			if o == f or not o.alive or not is_enemy(f, o):
				continue
			min_d = minf(min_d, Vector2(o.x - x, o.z - z).length())
		var score := min_d + randf() * 3.0
		if score > best.z:
			best = Vector3(x, z, score)
	f.x = best.x; f.z = best.y; f.vx = 0; f.vz = 0; f.y = 0; f.vy = 0; f.slide_time = 0
	f.hp = f.max_hp; f.alive = true; f.ammo = Data.AMMO_MAX; f.charge = 0; f.charging = false
	f.shield = 0; f.overcharge_until = 0; f.regen_until = 0; f.free_charges = 0; f.last_hit_by = 0
	f.spawn_protect_until = time + 2.5
	f.aim = atan2(-f.z, -f.x)
	emit({"kind": "spawn", "x": f.x, "z": f.z, "a": f.id})

func emit(e: Dictionary) -> void:
	events.append(e)

## inputs: id -> Dictionary {mx, mz, aim, pitch, fire, dash, special, jump, slide, tgt}
func step(dt: float, inputs: Dictionary) -> void:
	if over:
		return
	time += dt
	walls = walls.filter(func(w): return not w.has("expires") or float(w["expires"]) > time)
	for f in fighters.values():
		update_fighter(f, inputs.get(f.id), dt)
	update_orbs(dt)
	update_pickups()
	update_hazards(dt)
	feed = feed.filter(func(it): return time - float(it["t"]) < 6.0)
	check_end()

func update_fighter(f: Fighter, inp, dt: float) -> void:
	if not f.alive:
		if time >= f.respawn_at:
			spawn(f)
		return
	var input: Dictionary = inp if inp != null else {"mx": 0.0, "mz": 0.0, "aim": f.aim, "pitch": f.pitch, "fire": false, "dash": false, "special": false}
	f.aim = float(input["aim"])
	f.pitch = clampf(float(input["pitch"]), -0.3, 0.9)
	f.aim_tgt = int(input.get("tgt", 0))
	f.special_cd = maxf(0.0, f.special_cd - dt)
	if f.ammo < Data.AMMO_MAX:
		f.ammo_timer += dt
		if f.ammo_timer >= Data.AMMO_REGEN:
			f.ammo += 1
			f.ammo_timer = 0
	else:
		f.ammo_timer = 0
	if time < f.regen_until:
		f.hp = minf(f.max_hp, f.hp + (35.0 / 3.0) * dt)
	physics(f, input, dt)
	if input["special"] and not f.prev_special and f.special_cd <= 0.0:
		use_special(f)
	if input["fire"]:
		if f.ammo >= 1:
			f.charging = true
			f.charge = 1.0 if f.free_charges > 0 else minf(1.0, f.charge + dt / Data.CHARGE_TIME)
	elif f.prev_fire and f.charging:
		throw_orb(f, f.aim, 1.0 if f.free_charges > 0 else f.charge, true)
		if f.free_charges > 0:
			f.free_charges -= 1
		f.charging = false
		f.charge = 0
	else:
		f.charging = false
		f.charge = 0
	f.prev_fire = input["fire"]
	f.prev_special = input["special"]

func physics(f: Fighter, input: Dictionary, dt: float) -> void:
	f.dash_cd = maxf(0.0, f.dash_cd - dt)
	var mx := float(input["mx"])
	var mz := float(input["mz"])
	var l := Vector2(mx, mz).length()
	if l > 1.0:
		mx /= l; mz /= l
	var spd := f.speed * (0.75 if f.charging else 1.0)
	var tx := mx * spd
	var tz := mz * spd
	var fl := floor_at(f.x, f.z, f.radius, f.y)
	var grounded := f.y <= fl + 0.01
	var ice := in_zone(f.x, f.z, "ice") != null
	var grip := 2.5 if not grounded else (1.6 if ice else 14.0)
	f.slide_cd = maxf(0.0, f.slide_cd - dt)
	var jump: bool = input.get("jump", false)
	var slide: bool = input.get("slide", false)
	if jump and not f.prev_jump and grounded and f.slide_time <= 0.0:
		f.vy = Data.JUMP_V
		emit({"kind": "jump", "x": f.x, "z": f.z, "a": f.id})
	if slide and not f.prev_slide and grounded and f.slide_cd <= 0.0 and f.dash_time <= 0.0:
		var dl := Vector2(mx, mz).length()
		var ax := mx / dl if dl > 0.2 else cos(f.aim)
		var az := mz / dl if dl > 0.2 else sin(f.aim)
		var sp := maxf(f.speed * 1.55, Vector2(f.vx, f.vz).length())
		f.vx = ax * sp; f.vz = az * sp; f.slide_time = Data.SLIDE_TIME; f.slide_cd = Data.SLIDE_CD
		emit({"kind": "slide", "x": f.x, "z": f.z, "a": f.id})
	f.vy -= Data.BODY_GRAVITY * dt
	f.y += f.vy * dt
	if f.y <= fl:
		f.y = fl
		f.vy = maxf(0.0, f.vy)
	if f.slide_time > 0.0:
		f.slide_time -= dt
		var k := exp(-1.6 * dt)
		f.vx *= k; f.vz *= k
	elif f.dash_time > 0.0:
		f.dash_time -= dt
	else:
		var k2 := minf(1.0, grip * dt)
		f.vx += (tx - f.vx) * k2
		f.vz += (tz - f.vz) * k2
	if input["dash"] and not f.prev_dash and f.dash_cd <= 0.0:
		var dl2 := Vector2(mx, mz).length()
		var ax2 := mx / dl2 if dl2 > 0.2 else cos(f.aim)
		var az2 := mz / dl2 if dl2 > 0.2 else sin(f.aim)
		f.vx = ax2 * 22.0; f.vz = az2 * 22.0; f.dash_time = 0.16; f.dash_cd = Data.DASH_CD
		emit({"kind": "dash", "x": f.x, "z": f.z, "a": f.id})
	var px := 0.0
	var pz := 0.0
	var conv = in_zone(f.x, f.z, "conveyor")
	if conv != null:
		px = float(conv.get("px", 0.0)); pz = float(conv.get("pz", 0.0))
	move_fighter(f, (f.vx + px) * dt, (f.vz + pz) * dt)
	f.prev_dash = input["dash"]
	f.prev_jump = jump
	f.prev_slide = slide

func move_fighter(f: Fighter, dx: float, dz: float) -> void:
	var nx := f.x + dx
	if not blocked(nx, f.z, f.radius, f.y):
		f.x = nx
	else:
		f.vx = 0
	var nz := f.z + dz
	if not blocked(f.x, nz, f.radius, f.y):
		f.z = nz
	else:
		f.vz = 0
	if blocked(f.x, f.z, f.radius):
		for a in 16:
			var ang := a / 16.0 * TAU
			var d := 0.5
			while d < 4.0:
				var x := f.x + cos(ang) * d
				var z := f.z + sin(ang) * d
				if not blocked(x, z, f.radius):
					f.x = x; f.z = z
					return
				d += 0.5

func home_for(f: Fighter) -> int:
	if f.aim_tgt == 0 or f.is_bot:
		return 0
	var t: Fighter = fighters.get(f.aim_tgt)
	if t and t.alive and is_enemy(f, t) and Vector2(t.x - f.x, t.z - f.z).length() < 40.0:
		return t.id
	return 0

## Light aim-assist magnetism: a locked throw bends a little toward its target (still dodgeable).
func steer(o: Orb, dt: float) -> void:
	var t: Fighter = fighters.get(o.home)
	if t == null or not t.alive:
		o.home = 0
		return
	var hs := maxf(0.01, Vector2(o.vx, o.vz).length())
	var d0 := Vector2(t.x - o.x, t.z - o.z).length()
	if d0 < 0.4:
		return
	var eta := d0 / hs
	var tx := t.x + t.vx * eta * 0.5 - o.x
	var tz := t.z + t.vz * eta * 0.5 - o.z
	var cur := atan2(o.vz, o.vx)
	var diff := Data.wrap_angle(atan2(tz, tx) - cur)
	if absf(diff) > 0.25:
		o.home = 0
		return
	var a := cur + clampf(diff, -0.35 * dt, 0.35 * dt)
	o.vx = cos(a) * hs; o.vz = sin(a) * hs
	var vy_req := (t.y + 1.15 - o.y) / maxf(0.08, eta) + 0.5 * Data.ORB_GRAVITY * eta
	o.vy += (vy_req - o.vy) * minf(1.0, 0.6 * dt)

func throw_orb(f: Fighter, ang: float, charge: float, use_ammo: bool) -> void:
	if use_ammo:
		if f.ammo < 1:
			return
		f.ammo -= 1
	var over_c := time < f.overcharge_until
	var p := Data.orb_params(charge, over_c)
	var l := Data.launch(charge, f.pitch)
	var cx := cos(ang)
	var cz := sin(ang)
	var o := Orb.new()
	o.id = next_orb
	next_orb += 1
	o.owner = f.id
	o.team = f.team
	o.x = f.x + cx * (f.radius + 0.3)
	o.y = Data.LAUNCH_Y + f.y
	o.z = f.z + cz * (f.radius + 0.3)
	o.vx = cx * l.x; o.vy = l.y; o.vz = cz * l.x
	o.dmg = p["dmg"]
	o.big = charge > 0.95 or over_c
	o.home = home_for(f)
	orbs.append(o)
	f.reveal_until = time + 1.5
	f.spawn_protect_until = 0
	emit({"kind": "throw", "x": f.x, "z": f.z, "a": f.id, "s": "big" if charge > 0.95 else ""})

func use_special(f: Fighter) -> void:
	f.special_cd = Data.SPECIAL_CD
	var cx := cos(f.aim)
	var cz := sin(f.aim)
	emit({"kind": "special", "x": f.x, "z": f.z, "a": f.id, "s": f.type})
	match f.type:
		"bolt":
			for off in [-0.2, 0.0, 0.2]:
				throw_orb(f, f.aim + off, 0.6, false)
		"tanko":
			var along := absf(cx) > absf(cz)
			walls.append({"x": f.x + cx * 2.4, "z": f.z + cz * 2.4, "w": 1.0 if along else 3.4, "d": 3.4 if along else 1.0,
				"h": 2.2, "kind": "temp", "expires": time + 6.0})
		"zipp":
			var bx := f.x
			var bz := f.z
			var d := 0.5
			while d <= 7.0:
				var x := f.x + cx * d
				var z := f.z + cz * d
				if blocked(x, z, f.radius):
					break
				bx = x; bz = z
				d += 0.5
			f.x = bx; f.z = bz
		"mossbot":
			f.regen_until = time + 3.0
		"pincer":
			for o in fighters.values():
				if not o.alive or not is_enemy(f, o):
					continue
				var dx: float = o.x - f.x
				var dz: float = o.z - f.z
				var dd := Vector2(dx, dz).length()
				if dd < 6.0 and dd > 0.01:
					o.vx = dx / dd * 16.0; o.vz = dz / dd * 16.0; o.dash_time = 0.2
					damage(o, f, 25.0)
		"glimmer":
			f.free_charges = 3

func body_top(f: Fighter) -> float:
	return 1.0 if f.slide_time > 0.0 else 2.0

func update_orbs(dt: float) -> void:
	var keep: Array = []
	for o in orbs:
		o.vy -= Data.ORB_GRAVITY * dt
		if o.home != 0:
			steer(o, dt)
		o.x += o.vx * dt; o.y += o.vy * dt; o.z += o.vz * dt
		var hit := false
		for f in fighters.values():
			if not f.alive or f.id == o.owner or f.team == o.team:
				continue
			var rel: float = o.y - f.y
			if rel > -0.3 and rel < body_top(f) + 0.2 and Vector2(f.x - o.x, f.z - o.z).length() < f.radius + Data.ORB_HIT_R:
				var head: bool = f.slide_time <= 0.0 and rel > 1.5
				var air: bool = f.y - floor_at(f.x, f.z, f.radius, f.y) > 0.35
				o.dmg *= (Data.HEAD_MULT if head else 1.0) * (Data.AIR_MULT if air else 1.0)
				var tag := ("head air" if air else "head") if head else ("air" if air else "")
				var sp := maxf(0.01, Vector2(o.vx, o.vz).length())
				f.vx += o.vx / sp * 4.0; f.vz += o.vz / sp * 4.0
				emit({"kind": "hit", "x": o.x, "z": o.z, "y": o.y, "a": o.owner, "b": f.id, "s": "%d %s" % [roundi(o.dmg), tag]})
				damage(f, fighters.get(o.owner), o.dmg)
				hit = true
				break
		if hit:
			continue
		if o.y <= 0.0 or absf(o.x) > Data.HALF or absf(o.z) > Data.HALF:
			emit({"kind": "splash", "x": o.x, "z": o.z, "y": maxf(0.0, o.y), "s": "big" if o.big else ""})
			continue
		var wall_hit := false
		for w in walls:
			if o.y < float(w["h"]) and in_rect(o.x, o.z, w, 0.15):
				emit({"kind": "splash", "x": o.x, "z": o.z, "y": maxf(0.0, o.y), "s": "big" if o.big else ""})
				wall_hit = true
				break
		if not wall_hit:
			keep.append(o)
	orbs = keep

func damage(f: Fighter, by, amount: float, cause := "") -> void:
	if not f.alive or time < f.spawn_protect_until:
		return
	if f.shield > 0.0:
		var a := minf(f.shield, amount)
		f.shield -= a
		amount -= a
	f.hp -= amount
	if by:
		f.last_hit_by = by.id
	if f.hp <= 0.0:
		kill(f, by, cause)

func kill(f: Fighter, by, cause: String) -> void:
	f.alive = false; f.hp = 0; f.deaths += 1; f.streak = 0
	f.respawn_at = time + Data.RESPAWN
	f.charging = false; f.charge = 0
	var killer = by
	if killer == null and f.last_hit_by != 0:
		killer = fighters.get(f.last_hit_by)
	var note := ""
	if killer and killer.id != f.id:
		killer.kills += 1
		killer.streak += 1
		if killer.streak == 3:
			note = "on a roll"
		if killer.streak == 5:
			note = "unstoppable"
		if mode == "tdm":
			team_score[killer.team] += 1
	feed.append({"t": time, "killer": killer.name if killer else (cause if cause != "" else "the arena"), "victim": f.name,
		"k_team": killer.team if killer else -1, "v_team": f.team, "note": note})
	emit({"kind": "kill", "x": f.x, "z": f.z, "a": killer.id if killer else 0, "b": f.id})

func update_pickups() -> void:
	for p in pickups:
		if not p["active"]:
			if time >= float(p["respawn_at"]):
				p["active"] = true
			continue
		for f in fighters.values():
			if not f.alive or Vector2(f.x - p["x"], f.z - p["z"]).length() > 1.3:
				continue
			if p["kind"] == "repair":
				if f.hp >= f.max_hp:
					continue
				f.hp = minf(f.max_hp, f.hp + 40.0)
			if p["kind"] == "overcharge":
				f.overcharge_until = time + 8.0
			if p["kind"] == "shield":
				f.shield = 50.0
			p["active"] = false
			p["respawn_at"] = time + 15.0
			emit({"kind": "pickup", "x": p["x"], "z": p["z"], "a": f.id, "s": p["kind"]})
			break

func update_hazards(dt: float) -> void:
	for f in fighters.values():
		if not f.alive:
			continue
		if in_zone(f.x, f.z, "lava") != null:
			if f.shield > 0.0:
				f.shield = maxf(0.0, f.shield - 20.0 * dt)
			else:
				f.hp -= 20.0 * dt
				if f.hp <= 0.0:
					kill(f, fighters.get(f.last_hit_by) if f.last_hit_by else null, "lava")
	if map.has("erupts") and map["erupts"] != null:
		if not erupt_warned and time >= next_erupt - 1.5:
			erupt_warned = true
			for v in map["erupts"]:
				emit({"kind": "erupt", "x": v["x"], "z": v["z"], "s": "warn"})
		if time >= next_erupt:
			next_erupt += 20.0
			erupt_warned = false
			for v in map["erupts"]:
				emit({"kind": "erupt", "x": v["x"], "z": v["z"], "s": "boom"})
				for f in fighters.values():
					if f.alive and Vector2(f.x - v["x"], f.z - v["z"]).length() < 3.5:
						damage(f, fighters.get(f.last_hit_by) if f.last_hit_by else null, 40.0, "a lava vent")

func standings() -> Array:
	var arr := fighters.values()
	arr.sort_custom(func(a, b): return a.kills > b.kills or (a.kills == b.kills and a.deaths < b.deaths))
	return arr

func check_end() -> void:
	var done := time >= duration
	if mode == "tdm":
		if team_score[0] >= limit or team_score[1] >= limit:
			done = true
	else:
		for f in fighters.values():
			if f.kills >= limit:
				done = true
	if not done:
		return
	over = true
	if mode == "tdm":
		var a: int = team_score[0]
		var b: int = team_score[1]
		winner = "Draw" if a == b else ("Cyan team wins" if a > b else "Magenta team wins")
	else:
		var top = standings()[0] if fighters.size() > 0 else null
		winner = ("%s wins" % top.name) if top else "Draw"
