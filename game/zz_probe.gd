extends Node
var shots := [["E3", Vector2.ZERO], ["MAP", Vector2.ZERO]]
var i := 0
var t := 0.0
var gw: Node
func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var root := get_tree().root
	get_parent().remove_child.call_deferred(self)
	root.add_child.call_deferred(self)
	get_tree().current_scene = null
	await get_tree().process_frame
	await get_tree().process_frame
	var t0 := Time.get_ticks_msec()
	Game.start_new_game({"name": "Probe"})
	await get_tree().process_frame
	print("start ms ", Time.get_ticks_msec() - t0)
	_next()
func _next() -> void:
	if i >= shots.size():
		get_tree().quit()
		return
	var s: Array = shots[i]
	if s[0] == "MAP":
		print(DevConsole.run("worldmap"))
	elif s[0] != "D4":
		print(DevConsole.run("tpsector " + s[0]))
	else:
		print(DevConsole.run("tp %d %d" % [s[1].x, s[1].y]))
	t = 0.0
func _process(delta: float) -> void:
	if i >= shots.size():
		return
	t += delta
	if t > 2.5:
		var rig := get_tree().root.find_children("*", "CameraRig", true, false)
		if not rig.is_empty() and OS.get_environment("FAR") != "":
			rig[0].distance = float(OS.get_environment("FAR"))
			rig[0]._target_distance = float(OS.get_environment("FAR"))
	if t > 3.0:
		var img := get_viewport().get_texture().get_image()
		img.save_png("/tmp/claude-0/s/662882425931/scratchpad/shots/p_%s.png" % shots[i][0])
		print(DevConsole.run("sector"))
		i += 1
		_next()
