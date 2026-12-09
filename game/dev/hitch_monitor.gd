class_name HitchMonitor
extends Label
## Developer overlay: catches long frames ("hitches") and shows what was going on:
## frame time, render CPU / GPU time, pipeline (shader) compilations in that frame
## the last combat event and the slowest code sections (Perf; sections nest, e.g.
## "sim: razem" contains "sim: walka", which contains what reacts to the fight). Last few hitches are listed under the FPS line and
## logged to the console. Command: `hitches on|off|clear`.

var min_ms: float = 45.0
const KEEP := 3

const PIPELINES := {
	"mesh": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_MESH,
	"surface": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SURFACE,
	"draw": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_DRAW,
	"spec": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_SPECIALIZATION,
	"canvas": RenderingServer.RENDERING_INFO_PIPELINE_COMPILATIONS_CANVAS,
}

var active: bool = true
var _last_us: int = 0
var _avg_ms: float = 16.0
var _pipelines: Dictionary[String, int] = {}
var _lines: PackedStringArray = []
var _event_text: String = ""
var _event_us: int = 0
var _world: Object


func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_theme_font_size_override("font_size", 13)
	add_theme_color_override("font_color", Color("ffb070"))
	add_theme_color_override("font_outline_color", Color.BLACK)
	add_theme_constant_override("outline_size", 4)
	RenderingServer.viewport_set_measure_render_time(get_viewport().get_viewport_rid(), true)
	_read_pipelines()
	DevConsole.register("hitches", _cmd, "Hitch monitor: long frames with render time and shader compilations", "[on|off|clear]")


func _process(_delta: float) -> void:
	var now := Time.get_ticks_usec()
	_watch_combat()
	var before := _pipelines.duplicate()
	_read_pipelines()
	Perf.enabled = active
	var sections := Perf.take()
	if _last_us == 0:
		_last_us = now
		return
	var ms := (now - _last_us) / 1000.0
	_last_us = now
	if not active:
		return
	if ms > maxf(min_ms, _avg_ms * 2.5):
		_report(ms, before, sections)
	_avg_ms = lerpf(_avg_ms, minf(ms, _avg_ms * 4.0), 0.05)


func _report(ms: float, before: Dictionary, sections: Dictionary[String, int]) -> void:
	var rid := get_viewport().get_viewport_rid()
	var parts: PackedStringArray = []
	var total := 0
	for k: String in PIPELINES:
		var d: int = _pipelines[k] - int(before.get(k, _pipelines[k]))
		if d > 0:
			parts.append("%s %d" % [k, d])
			total += d
	var line := "%d ms (zwykle %d) | render CPU %.0f GPU %.0f | shadery: %s" % [
		roundi(ms), roundi(_avg_ms),
		RenderingServer.viewport_get_measured_render_time_cpu(rid),
		RenderingServer.viewport_get_measured_render_time_gpu(rid),
		", ".join(parts) if total > 0 else "0"]
	var age := (Time.get_ticks_usec() - _event_us) / 1000
	if _event_us > 0 and age < 1500:
		line += " | walka: %s %d ms temu" % [_event_text, age]
	var keys := sections.keys()
	keys.sort_custom(func(a: String, b: String) -> bool: return sections[a] > sections[b])
	var top: PackedStringArray = []
	for k: String in keys.slice(0, 5):
		if sections[k] >= 1000:
			top.append("%s %d" % [k, sections[k] / 1000])
	if not top.is_empty():
		line += "\n   > " + ", ".join(top) + " ms"
	_lines.append(line)
	if _lines.size() > KEEP:
		_lines = _lines.slice(_lines.size() - KEEP)
	text = "\n".join(_lines)
	Log.info("Hitch: " + line)


func _read_pipelines() -> void:
	for k: String in PIPELINES:
		_pipelines[k] = RenderingServer.get_rendering_info(PIPELINES[k])


## Remembers the latest combat event (connects to the current world's combat).
func _watch_combat() -> void:
	var w: Object = Game.world
	if w == _world:
		return
	_world = w
	if w != null:
		Game.world.combat.event.connect(func(e: Dictionary) -> void:
			_event_text = "%s %s" % [e["type"], e.get("skill", "")]
			_event_us = Time.get_ticks_usec())


func _cmd(args: PackedStringArray) -> String:
	var arg := args[0] if args.size() > 0 else ""
	match arg:
		"on":
			active = true
		"off":
			active = false
			Perf.enabled = false
			text = ""
		"clear":
			_lines.clear()
			text = ""
	return "Hitch monitor: %s (%d zapisanych)" % ["on" if active else "off", _lines.size()]
