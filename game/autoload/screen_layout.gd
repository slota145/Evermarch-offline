extends Node
## Handles portrait/landscape. Keeps the UI at a consistent size in both
## orientations by swapping the base content size, and tells the UI to switch layout.

signal layout_changed(is_portrait: bool)

const BASE_LANDSCAPE := Vector2i(1280, 720)
const BASE_PORTRAIT := Vector2i(720, 1280)

var is_portrait: bool = false
## User-facing UI scale multiplier (settings menu later).
var ui_scale: float = 1.0:
	set(value):
		ui_scale = clampf(value, 0.5, 2.0)
		_apply()

var _initialized := false


func _ready() -> void:
	get_window().size_changed.connect(_apply)
	_apply()


func _apply() -> void:
	var window := get_window()
	var size := window.size
	var portrait := size.y > size.x
	window.content_scale_size = BASE_PORTRAIT if portrait else BASE_LANDSCAPE
	window.content_scale_factor = ui_scale
	if portrait != is_portrait or not _initialized:
		is_portrait = portrait
		_initialized = true
		Log.debug("Layout: %s (%dx%d)" % ["portrait" if portrait else "landscape", size.x, size.y])
		layout_changed.emit(is_portrait)


## Safe area (notch, rounded corners) in window pixels.
func safe_area() -> Rect2i:
	# On desktop the "safe area" is the screen minus taskbars, not window-relative.
	if not OS.has_feature("mobile"):
		return Rect2i(Vector2i.ZERO, get_window().size)
	var area := DisplayServer.get_display_safe_area()
	if area.size == Vector2i.ZERO:
		return Rect2i(Vector2i.ZERO, get_window().size)
	return area
