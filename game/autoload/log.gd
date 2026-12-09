extends Node
## Global logger. Prints to stdout and keeps a ring buffer for the dev console.

signal line_logged(line: String, level: Level)

enum Level { DEBUG, INFO, WARN, ERROR }

const MAX_LINES := 200
const LEVEL_TAGS: Array[String] = ["DBG", "INF", "WRN", "ERR"]

var min_level: Level = Level.DEBUG if OS.is_debug_build() else Level.INFO
var lines: PackedStringArray = []


func debug(msg: String) -> void:
	_write(Level.DEBUG, msg)


func info(msg: String) -> void:
	_write(Level.INFO, msg)


func warn(msg: String) -> void:
	_write(Level.WARN, msg)


func error(msg: String) -> void:
	_write(Level.ERROR, msg)


func _write(level: Level, msg: String) -> void:
	if level < min_level:
		return
	var t := Time.get_ticks_msec() / 1000.0
	var line := "[%8.2f] %s %s" % [t, LEVEL_TAGS[level], msg]
	match level:
		Level.ERROR:
			printerr(line)
			push_error(msg)
		Level.WARN:
			print(line)
			push_warning(msg)
		_:
			print(line)
	lines.append(line)
	if lines.size() > MAX_LINES:
		lines = lines.slice(lines.size() - MAX_LINES)
	line_logged.emit(line, level)
