extends Node
var t := 0.0
var step := 0
var frames := 0
var cpu := 0.0
var gpu := 0.0
var PTS: Array = (OS.get_environment("PROBE_PTS")).split(";")
func _ready() -> void:
	if not has_meta("real"):
		var n: Node = load("res://zz_probe.gd").new()
		n.set_meta("real", true)
		n.process_mode = Node.PROCESS_MODE_ALWAYS # menus that pause the game are photographed too
		get_tree().root.add_child.call_deferred(n)
		set_process(false)
		Game.start_new_game.call_deferred()
	else:
		RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
func _process(d: float) -> void:
	if not has_meta("real") or Game.world == null or Game.world.map == null:
		return
	t += d
	frames += 1
	if frames > 2:
		# Render time of the frames after the scene settled (software Vulkan: compare runs, not absolute values).
		var rid := get_viewport().get_viewport_rid()
		cpu += RenderingServer.viewport_get_measured_render_time_cpu(rid)
		gpu += RenderingServer.viewport_get_measured_render_time_gpu(rid)
	if t < 3.0 or frames < 5:
		return
	if step > 0:
		get_viewport().get_texture().get_image().save_png(OS.get_environment("PROBE_OUT") + "/cl%d.png" % step)
		var n := float(frames - 2)
		print("TRIS ", step, " ", Performance.get_monitor(Performance.RENDER_TOTAL_PRIMITIVES_IN_FRAME),
			"  render ms: cpu %.1f gpu %.1f (%d frames)" % [cpu / n, gpu / n, frames - 2])
	t = 0.0
	frames = 0
	cpu = 0.0
	gpu = 0.0
	if step >= PTS.size():
		get_tree().quit()
		return
	DevConsole.run("gfx time " + (OS.get_environment("PROBE_TIME") if OS.has_environment("PROBE_TIME") else "12"))
	for c: String in OS.get_environment("PROBE_PRE").split(";", false):
		DevConsole.run(c)
	for c: String in str(PTS[step]).split("|", false): # "tp 0 0|tpnode tree_t1": several commands, one shot
		print("CMD ", step + 1, " ", c, " -> ", DevConsole.run(c))
	step += 1
