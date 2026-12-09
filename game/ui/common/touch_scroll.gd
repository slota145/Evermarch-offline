class_name TouchScroll
extends Node
## Finger-drag scrolling for a ScrollContainer (or a RichTextLabel), also when the drag starts on a
## button inside it (buttons stop touch events before they reach the container,
## so Godot's own touch scrolling only works on the gaps between them).
## Once the finger has moved DRAG_START pixels the pressed button is released
## off-screen, so it does not fire when the finger is lifted.

const DRAG_START := 14.0
const OFF_SCREEN := Vector2(-100000, -100000)

var _scroll: Control
var _index: int = -1
var _start: Vector2
var _dragging: bool = false


## Adds touch scrolling to `scroll`: a ScrollContainer (its own touch dragging is
## turned off) or a RichTextLabel.
static func attach(scroll: Control) -> void:
	var t := TouchScroll.new()
	t._scroll = scroll
	if scroll is ScrollContainer:
		(scroll as ScrollContainer).scroll_deadzone = 100000
	scroll.add_child(t)


func _input(event: InputEvent) -> void:
	if event is InputEventScreenTouch:
		var touch := event as InputEventScreenTouch
		if touch.pressed:
			if _index == -1 and _contains(touch.position):
				_index = touch.index
				_start = touch.position
				_dragging = false
		elif touch.index == _index:
			_index = -1
			_dragging = false
	elif event is InputEventScreenDrag:
		var drag := event as InputEventScreenDrag
		if drag.index != _index:
			return
		if not _dragging:
			if drag.position.distance_to(_start) < DRAG_START:
				return
			_dragging = true
			_cancel_press()
		if _scroll is RichTextLabel:
			(_scroll as RichTextLabel).get_v_scroll_bar().value -= drag.relative.y
			return
		var sc := _scroll as ScrollContainer
		if sc.vertical_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED:
			sc.scroll_vertical -= roundi(drag.relative.y)
		if sc.horizontal_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED:
			sc.scroll_horizontal -= roundi(drag.relative.x)


## True when `pos` (viewport coordinates) lies on the visible container.
func _contains(pos: Vector2) -> bool:
	if not _scroll.is_visible_in_tree():
		return false
	var local := _scroll.get_global_transform_with_canvas().affine_inverse() * pos
	return Rect2(Vector2.ZERO, _scroll.size).has_point(local)


## Moves the (emulated) mouse off-screen and releases it: the button that got the
## press sees the release outside itself and does not emit `pressed`.
func _cancel_press() -> void:
	var motion := InputEventMouseMotion.new()
	motion.position = OFF_SCREEN
	motion.global_position = OFF_SCREEN
	motion.button_mask = MOUSE_BUTTON_MASK_LEFT
	Input.parse_input_event(motion)
	var release := InputEventMouseButton.new()
	release.button_index = MOUSE_BUTTON_LEFT
	release.pressed = false
	release.position = OFF_SCREEN
	release.global_position = OFF_SCREEN
	Input.parse_input_event(release)
