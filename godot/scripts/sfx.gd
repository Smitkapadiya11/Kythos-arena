extends Node
## Sound engine: sample banks with random variations + pitch jitter, pooled 3D voices with distance
## attenuation and air absorption, UI voices, a voice cap and per-sound cooldowns. Autoloaded as `Sfx`.

const MANIFEST := {
	"step_snow": 5, "step_concrete": 5, "step_grass": 5, "step_metal": 5, "step_rock": 5,
	"land": 3, "whoosh": 4, "throw_big": 2, "snow_hit": 5, "body_hit": 4, "splat": 5, "headshot": 1, "hitmark": 1,
	"death": 2, "pickup": 1, "dash": 2, "click": 1, "hover": 1, "confirm": 1,
	"vo_go": 1, "vo_ready": 1, "vo_1": 1, "vo_2": 1, "vo_3": 1, "vo_victory": 1, "vo_defeat": 1, "vo_draw": 1,
	"vo_double": 1, "vo_triple": 1, "vo_unstoppable": 1, "vo_hurry": 1, "vo_timeover": 1,
}
var banks: Dictionary = {}
var pool3d: Array[AudioStreamPlayer3D] = []
var pool2d: Array[AudioStreamPlayer] = []
var last_played: Dictionary = {}
var ambience: AudioStreamPlayer

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	for name in MANIFEST:
		var n: int = MANIFEST[name]
		var list: Array = []
		for i in n:
			var p := "res://assets/sfx/%s.ogg" % name if n == 1 else "res://assets/sfx/%s_%d.ogg" % [name, i]
			if ResourceLoader.exists(p):
				list.append(load(p))
		if list.size() > 0:
			banks[name] = list
	for i in 28:
		var a := AudioStreamPlayer3D.new()
		a.unit_size = 4.0
		a.max_distance = 60.0
		a.attenuation_model = AudioStreamPlayer3D.ATTENUATION_INVERSE_DISTANCE
		a.attenuation_filter_cutoff_hz = 6000.0
		a.attenuation_filter_db = -18.0
		a.panning_strength = 0.9
		add_child(a)
		pool3d.append(a)
	for i in 10:
		var b := AudioStreamPlayer.new()
		add_child(b)
		pool2d.append(b)
	apply_volume()

func apply_volume() -> void:
	var v := clampf(Data.volume, 0.0, 1.0)
	AudioServer.set_bus_volume_db(0, linear_to_db(maxf(v, 0.0001)))

func _cool(name: String, ms: int) -> bool:
	var now := Time.get_ticks_msec()
	if ms > 0 and now - int(last_played.get(name, -100000)) < ms:
		return false
	last_played[name] = now
	return true

## Positional sound. Returns false when the bank is missing.
func at(name: String, pos: Vector3, vol_db := 0.0, jitter := 0.08, cooldown := 0) -> bool:
	if not banks.has(name):
		return false
	if not _cool(name, cooldown):
		return true
	var cam := get_viewport().get_camera_3d()
	if cam and cam.global_position.distance_to(pos) > 60.0:
		return true
	var player: AudioStreamPlayer3D = null
	for p in pool3d:
		if not p.playing:
			player = p
			break
	if player == null:
		return true  # voice cap reached: drop it
	var list: Array = banks[name]
	player.stream = list[randi() % list.size()]
	player.volume_db = vol_db
	player.pitch_scale = 1.0 + randf_range(-jitter, jitter)
	player.global_position = pos
	player.play()
	return true

## Non-positional (UI / feedback / announcer).
func ui(name: String, vol_db := 0.0, jitter := 0.03, cooldown := 0) -> bool:
	if not banks.has(name):
		return false
	if not _cool(name, cooldown):
		return true
	for p in pool2d:
		if not p.playing:
			var list: Array = banks[name]
			p.stream = list[randi() % list.size()]
			p.volume_db = vol_db
			p.pitch_scale = 1.0 + randf_range(-jitter, jitter)
			p.play()
			return true
	return true

func announce(key: String) -> void:
	ui("vo_" + key, 2.0, 0.0)

func step(surface: String, pos: Vector3, mine: bool) -> void:
	at("step_" + surface, pos, -9.0 if mine else -6.0, 0.12)

# ---- procedural ambience bed (wind / hum) so maps are never dead quiet ----
func start_ambience(map_id: String) -> void:
	stop_ambience()
	var gen := AudioStreamGenerator.new()
	gen.mix_rate = 11025.0
	gen.buffer_length = 0.5
	ambience = AudioStreamPlayer.new()
	ambience.stream = gen
	ambience.volume_db = -20.0
	add_child(ambience)
	ambience.play()
	_amb_map = map_id
	_amb_state = [0.0, 0.0, 0.0]

var _amb_map := ""
var _amb_state := [0.0, 0.0, 0.0]
var _amb_t := 0.0

func stop_ambience() -> void:
	if ambience:
		ambience.queue_free()
		ambience = null

func _process(delta: float) -> void:
	if ambience == null:
		return
	var pb := ambience.get_stream_playback() as AudioStreamGeneratorPlayback
	if pb == null:
		return
	var cut := 0.02
	var amp := 0.25
	match _amb_map:
		"magma": cut = 0.008; amp = 0.5
		"neon": cut = 0.012; amp = 0.22
		"ruins": cut = 0.03; amp = 0.18
		"frostbyte": cut = 0.025; amp = 0.3
	var n := pb.get_frames_available()
	for i in n:
		_amb_t += 1.0 / 11025.0
		var gust := 0.6 + 0.4 * sin(_amb_t * 0.4) * sin(_amb_t * 0.13 + 1.0)
		var w := randf() * 2.0 - 1.0
		_amb_state[0] += (w - _amb_state[0]) * cut
		_amb_state[1] += (_amb_state[0] - _amb_state[1]) * cut * 2.0
		var s: float = _amb_state[1] * amp * 6.0 * gust
		pb.push_frame(Vector2(s, s * 0.9 + _amb_state[0] * 0.1 * amp))
