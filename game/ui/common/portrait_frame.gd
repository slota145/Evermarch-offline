class_name PortraitFrame
extends Control
## A character portrait inside the painted iron ring (assets/ui/portrait_ring.png).
## The portrait fills the ring's hole; the ring is drawn over its edge.

const RING := preload("res://assets/ui/portrait_ring.png")
## Radius of the ring's hole relative to half the ring's width.
const HOLE := 0.68

var portrait: Texture2D:
	set(v):
		portrait = v
		queue_redraw()
var show_ring: bool = true:
	set(v):
		show_ring = v
		queue_redraw()


func _init() -> void:
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func _draw() -> void:
	var side := minf(size.x, size.y)
	var c := size / 2.0
	if portrait:
		var r := side / 2.0 * (HOLE + 0.04 if show_ring else 1.0)
		draw_texture_rect(portrait, Rect2(c - Vector2(r, r), Vector2(r, r) * 2.0), false)
	if show_ring:
		draw_texture_rect(RING, Rect2(c - Vector2(side, side) / 2.0, Vector2(side, side)), false)
