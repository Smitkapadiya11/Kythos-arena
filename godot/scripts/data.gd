extends Node
## Game data, tuning constants, ballistics and saved settings. Autoloaded as `Data`.

const HALF := 30.0              # arena is 60 x 60 m
const RESPAWN := 3.0
const AMMO_MAX := 5
const AMMO_REGEN := 0.6
const CHARGE_TIME := 0.65
const DASH_CD := 2.5
const SPECIAL_CD := 8.0
const MATCH_TIME := 300.0
const ORB_GRAVITY := 9.0
const ORB_HIT_R := 0.45
const JUMP_V := 7.2
const BODY_GRAVITY := 22.0
const SLIDE_TIME := 0.65
const SLIDE_CD := 1.1
const HEAD_MULT := 1.5
const AIR_MULT := 1.25
const LAUNCH_Y := 1.6

const TEAM_COLORS := [Color("2ad4ff"), Color("ff3aa8")]
const ME_COLOR := Color("ffd34a")
const ENEMY_COLOR := Color("ff5a4a")

var maps: Dictionary = {}
var fighters: Dictionary = {}
var modes: Dictionary = {}
var fighter_ids: Array = ["bolt", "tanko", "zipp", "mossbot", "pincer", "glimmer"]
var map_ids: Array = ["rustyard", "frostbyte", "neon", "ruins", "magma"]

const BOT_NAMES := ["Frosty", "Ace", "Blitz", "Rio", "Nova", "Kai", "Zara", "Theo", "Milo", "Luna", "Rex", "Piper",
	"Dash", "Storm", "Nina", "Orion", "Remy", "Una", "Toby", "Lux", "Arjun", "Meera", "Kabir", "Isha", "Vikram", "Tara"]

# ---- player settings (saved) ----
var player_name := "Player"
var fighter := "bolt"
var mode := "tdm"
var map := "random"
var difficulty := "normal"
var sensitivity := 1.0
var volume := 0.9
var quality := "high"
var seen_howto := false

func _ready() -> void:
	var f := FileAccess.open("res://data/game_data.json", FileAccess.READ)
	var d: Dictionary = JSON.parse_string(f.get_as_text())
	maps = d["maps"]
	fighters = d["fighters"]
	modes = d["modes"]
	load_settings()
	if player_name == "Player":
		player_name = "Player%d" % (randi() % 900 + 100)

func load_settings() -> void:
	var c := ConfigFile.new()
	if c.load("user://settings.cfg") != OK:
		quality = "low" if is_mobile() else "high"
		return
	player_name = c.get_value("p", "name", player_name)
	fighter = c.get_value("p", "fighter", fighter)
	mode = c.get_value("p", "mode", mode)
	map = c.get_value("p", "map", map)
	difficulty = c.get_value("p", "difficulty", difficulty)
	sensitivity = c.get_value("p", "sens", sensitivity)
	volume = c.get_value("p", "volume", volume)
	quality = c.get_value("p", "quality", "low" if is_mobile() else "high")
	seen_howto = c.get_value("p", "howto", false)

func save_settings() -> void:
	var c := ConfigFile.new()
	c.set_value("p", "name", player_name)
	c.set_value("p", "fighter", fighter)
	c.set_value("p", "mode", mode)
	c.set_value("p", "map", map)
	c.set_value("p", "difficulty", difficulty)
	c.set_value("p", "sens", sensitivity)
	c.set_value("p", "volume", volume)
	c.set_value("p", "quality", quality)
	c.set_value("p", "howto", seen_howto)
	c.save("user://settings.cfg")

func is_mobile() -> bool:
	return OS.has_feature("mobile") or OS.has_feature("web_android") or OS.has_feature("web_ios")

func touch_ui() -> bool:
	return is_mobile() or OS.has_feature("touch_test")

func hex(v) -> Color:
	return Color.hex((int(v) << 8) | 0xff)

# ---- ballistics (same model as the web version) ----
func orb_params(charge: float, over: bool) -> Dictionary:
	var c := clampf(charge, 0.0, 1.0)
	return {"speed": 25.0 + 9.0 * c, "dmg": (34.0 + 22.0 * c) * (2.0 if over else 1.0)}

func launch(charge: float, pitch: float) -> Vector2:
	var sp: float = orb_params(charge, false)["speed"]
	var p := clampf(pitch, -0.3, 0.9)
	return Vector2(sp * cos(p), sp * sin(p) + 1.0)  # (horizontal, vertical)

func throw_range(charge: float, pitch: float) -> Vector2:
	var l := launch(charge, pitch)
	var t := (l.y + sqrt(l.y * l.y + 2.0 * ORB_GRAVITY * LAUNCH_Y)) / ORB_GRAVITY
	return Vector2(l.x * t, t)  # (range, flight time)

func pitch_for(d: float, charge: float) -> float:
	var lo := -0.3
	var hi := 0.75
	if throw_range(charge, hi).x <= d:
		return hi
	if throw_range(charge, lo).x >= d:
		return lo
	for i in 18:
		var mid := (lo + hi) * 0.5
		if throw_range(charge, mid).x < d:
			lo = mid
		else:
			hi = mid
	return (lo + hi) * 0.5

func wrap_angle(a: float) -> float:
	return atan2(sin(a), cos(a))
