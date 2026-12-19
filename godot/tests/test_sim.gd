extends Node
func _ready() -> void:
	await get_tree().process_frame
	var Data_ = get_node_or_null("/root/Data")
	print("Data autoload: ", Data_ != null)
	for mode in ["tdm", "ai"]:
		for map_id in ["rustyard", "magma"]:
			var t0 := Time.get_ticks_msec()
			var g := Sim.new(mode, map_id)
			var brains := {}
			var size: int = int(Data_.modes[mode]["size"])
			for i in size:
				var f := g.add_fighter("b%d" % i, Data_.fighter_ids[i % 6], true)
				brains[f.id] = BotBrain.new(f.id, "normal")
			var throws := 0
			g.duration = 90.0
			while not g.over:
				var inputs := {}
				for id in brains:
					inputs[id] = brains[id].think(g, g.fighters[id], Sim.TICK).duplicate()
				g.events.clear()
				g.step(Sim.TICK, inputs)
				for e in g.events:
					if e["kind"] == "throw": throws += 1
			var top = g.standings()[0]
			print("%s %-10s t=%ds score=%s top=%d throws=%d %dms %s" % [mode, map_id, int(g.time), str(g.team_score), top.kills, throws, Time.get_ticks_msec() - t0, g.winner])
	get_tree().quit()
