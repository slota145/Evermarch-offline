class_name CharacterPreview
extends Control
## Flat greybox silhouette of a character (creator / character list).

var color: Color = Color("3d6fb6"):
	set(v):
		color = v
		queue_redraw()
var height_scale: float = 1.0:
	set(v):
		height_scale = v
		queue_redraw()
var build_scale: float = 1.0:
	set(v):
		build_scale = v
		queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _draw() -> void:
	var s := size
	var unit := minf(s.x / 1.2, s.y / 2.4)
	var h := 1.8 * height_scale * unit
	var r := 0.4 * build_scale * unit
	var base := Vector2(s.x / 2.0, s.y - 4.0)
	draw_line(base + Vector2(-r * 1.4, 0), base + Vector2(r * 1.4, 0), Color(0, 0, 0, 0.35), 4.0)
	# Capsule: two circles + rectangle.
	var top := base - Vector2(0, h - r)
	var bottom := base - Vector2(0, r)
	draw_rect(Rect2(top.x - r, top.y, r * 2.0, bottom.y - top.y), color)
	draw_circle(top, r, color)
	draw_circle(bottom, r, color)
	# "Nose" like the 3D greybox.
	var nose := Vector2(base.x + r * 0.2, base.y - h * 0.78)
	draw_rect(Rect2(nose - Vector2(r * 0.3, r * 0.25), Vector2(r * 0.9, r * 0.5)), Color("f0d080"))
