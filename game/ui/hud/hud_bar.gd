class_name HudBar
extends Control
## A value bar in the painted iron frame (assets/ui/bar_frame.png): the frame with its
## dark slot, then the coloured fill inside the rim and optionally "value / max" written over it.

## Frame thickness in texture pixels (the fill starts inside it).
const INSET := Vector2(22, 19)
const FRAME_SCALE := UiSkin.BAR_SCALE

var color := Color("c0392b"):
	set(v):
		color = v
		queue_redraw()
var max_value: float = 100.0:
	set(v):
		if not is_equal_approx(v, max_value):
			max_value = v
			queue_redraw()
var value: float = 100.0:
	set(v):
		if not is_equal_approx(v, value):
			value = v
			queue_redraw()
var show_text: bool = true
## Write "45%" instead of "value / max" (bars fed a 0..1 ratio, e.g. the target).
var show_percent: bool = false
var font_size: int = 13

var _frame: StyleBox


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	custom_minimum_size = Vector2(0, 24)


func _ready() -> void:
	_frame = UiSkin.style(&"bar_frame", 0.0, FRAME_SCALE)


func _draw() -> void:
	var r := Rect2(Vector2.ZERO, size)
	var inner := r.grow_individual(-INSET.x * FRAME_SCALE, -INSET.y * FRAME_SCALE, -INSET.x * FRAME_SCALE, -INSET.y * FRAME_SCALE)
	# The frame texture is opaque (iron rim + dark slot), so it goes under the fill.
	if _frame:
		draw_style_box(_frame, r)
	else:
		draw_rect(inner, Color(0.07, 0.06, 0.05, 0.9))
	var ratio := clampf(value / maxf(max_value, 0.001), 0.0, 1.0)
	if ratio > 0.0:
		var fill := Rect2(inner.position, Vector2(inner.size.x * ratio, inner.size.y))
		draw_rect(fill, color)
		# Soft highlight on the upper half.
		draw_rect(Rect2(fill.position, Vector2(fill.size.x, fill.size.y * 0.4)), Color(1, 1, 1, 0.16))
	if show_text and max_value > 0.0:
		var font := get_theme_default_font()
		var t := "%d%%" % roundi(ratio * 100.0) if show_percent else "%d / %d" % [roundi(value), roundi(max_value)]
		var y := size.y / 2.0 + font_size * 0.36
		draw_string_outline(font, Vector2(0, y), t, HORIZONTAL_ALIGNMENT_CENTER, size.x, font_size, 4, Color(0, 0, 0, 0.85))
		draw_string(font, Vector2(0, y), t, HORIZONTAL_ALIGNMENT_CENTER, size.x, font_size, Color("f4ead2"))
