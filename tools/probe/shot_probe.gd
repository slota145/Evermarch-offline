extends Node
var t := 0.0
var step := 0
var PTS: Array = (OS.get_environment("PROBE_PTS")).split(";")
func _ready() -> void:
	if not has_meta("real"):
		var n: Node = load("res://zz_probe.gd").new()
		n.set_meta("real", true)
		n.process_mode = Node.PROCESS_MODE_ALWAYS # menus that pause the game are photographed too
		get_tree().root.add_child.call_deferred(n)
		set_process(false)
		Game.start_new_game.call_deferred()
func _process(d: float) -> void:
	if not has_meta("real") or Game.world == null or Game.world.map == null:
		return
	t += d
	if t < 3.0:
		return
	t = 0.0
	if step > 0:
		get_viewport().get_texture().get_image().save_png(OS.get_environment("PROBE_OUT") + "/cl%d.png" % step)
		print("TRIS ", step, " ", Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME))
	if step >= PTS.size():
		get_tree().quit()
		return
	DevConsole.run("gfx time " + (OS.get_environment("PROBE_TIME") if OS.has_environment("PROBE_TIME") else "12"))
	DevConsole.run(PTS[step])
	step += 1
