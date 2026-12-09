class_name SkillButton
extends Control
## Touch-friendly skill button. Tap = use with auto-aim. Press and drag = aim
## manually: the skill aims where the finger is (the HUD reports the finger's
## viewport position); release to cast, release over the button to cancel. Shows the skill name, a cooldown shade and the key number.

signal tapped(index: int)
## `screen`: finger position in viewport coordinates; `active` false = aiming ended.
## `cancel`: the finger is back over the button (releasing there cancels).
signal aim_changed(index: int, screen: Vector2, cancel: bool, active: bool)
signal aimed(index: int, screen: Vector2)

const DRAG_START := 18.0
const DRAG_RANGE := 150.0

var index: int = 0
var skill_name: String = ""
var cooldown_ratio: float = 0.0
var cooldown_left: float = 0.0
var usable: bool = true
var empty: bool = false

var _pressed: bool = false
var _aiming: bool = false
var _start := Vector2.ZERO
var _offset := Vector2.ZERO
var _font: Font


func _init() -> void:
	custom_minimum_size = Vector2(72, 72)
	mouse_filter = Control.MOUSE_FILTER_STOP
	focus_mode = Control.FOCUS_NONE


func _ready() -> void:
	_font = get_theme_default_font()


func set_state(ratio: float, left: float, can_use: bool) -> void:
	if absf(ratio - cooldown_ratio) > 0.01 or can_use != usable or (left > 0.0) != (cooldown_left > 0.0):
		cooldown_ratio = ratio
		cooldown_left = left
		usable = can_use
		queue_redraw()
	elif absf(left - cooldown_left) > 0.1:
		cooldown_left = left
		queue_redraw()


func _gui_input(event: InputEvent) -> void:
	var pos := Vector2.ZERO
	var pressed_now := false
	var released := false
	var moved := false
	if event is InputEventScreenTouch:
		pos = event.position
		pressed_now = event.pressed
		released = not event.pressed
	elif event is InputEventScreenDrag:
		pos = event.position
		moved = true
	elif event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and event.device != InputEvent.DEVICE_ID_EMULATION:
		pos = event.position
		pressed_now = event.pressed
		released = not event.pressed
	elif event is InputEventMouseMotion and event.device != InputEvent.DEVICE_ID_EMULATION and _pressed:
		pos = event.position
		moved = true
	else:
		return
	accept_event()
	if pressed_now:
		_pressed = true
		_aiming = false
		_start = pos
	elif moved and _pressed:
		var d := pos - _start
		if not _aiming and d.length() > DRAG_START:
			_aiming = true
		if _aiming:
			_offset = d / DRAG_RANGE
			if _offset.length() > 1.0:
				_offset = _offset.normalized()
			aim_changed.emit(index, _to_screen(pos), _over(pos), true)
			queue_redraw()
	elif released and _pressed:
		_pressed = false
		if _aiming:
			_aiming = false
			aim_changed.emit(index, _to_screen(pos), true, false)
			if not _over(pos):
				aimed.emit(index, _to_screen(pos))
		elif Rect2(Vector2.ZERO, size).has_point(pos):
			tapped.emit(index)
		queue_redraw()


func _to_screen(local: Vector2) -> Vector2:
	return get_global_transform_with_canvas() * local


func _over(local: Vector2) -> bool:
	return Rect2(Vector2.ZERO, size).grow(6.0).has_point(local)


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	var bg := Color(0.18, 0.22, 0.2, 0.88) if not empty else Color(0.12, 0.12, 0.12, 0.6)
	if _pressed:
		bg = bg.lightened(0.15)
	draw_rect(r, bg)
	draw_rect(r, Color(1, 1, 1, 0.25), false, 2.0)
	if cooldown_ratio > 0.0:
		draw_rect(Rect2(0, size.y * (1.0 - cooldown_ratio), size.x, size.y * cooldown_ratio), Color(0, 0, 0, 0.6))
	if not usable and cooldown_ratio <= 0.0 and not empty:
		draw_rect(r, Color(0.1, 0.2, 0.6, 0.45)) # not enough energy
	if _font == null:
		return
	draw_string(_font, Vector2(5, 17), str(index + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color(1, 1, 1, 0.6))
	var text := skill_name if cooldown_left <= 0.0 else "%.0f" % ceilf(cooldown_left)
	var fs := 13 if cooldown_left <= 0.0 else 26
	var lines := _wrap(text, fs)
	var y := size.y / 2.0 - (lines.size() - 1) * (fs + 2) / 2.0 + fs / 2.0
	for l in lines:
		draw_string(_font, Vector2(3, y), l, HORIZONTAL_ALIGNMENT_CENTER, size.x - 6, fs, Color.WHITE)
		y += fs + 2
	if _aiming:
		var c := size / 2.0
		draw_circle(c + _offset * size.x * 0.45, 7.0, Color("ffd36a"))


func _wrap(text: String, fs: int) -> PackedStringArray:
	var out := PackedStringArray()
	var line := ""
	for word in text.split(" "):
		var test := word if line.is_empty() else line + " " + word
		if _font.get_string_size(test, HORIZONTAL_ALIGNMENT_LEFT, -1, fs).x > size.x - 8 and not line.is_empty():
			out.append(line)
			line = word
		else:
			line = test
	if not line.is_empty():
		out.append(line)
	return out
