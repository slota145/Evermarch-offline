class_name OverlayMenu
extends Control
## Full-screen dimmed overlay with a centered column of content.
## Blocks input to whatever is below it. Base for pause menu and dialogs.

var content: VBoxContainer
var _center: CenterContainer


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.55)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dim)
	_center = CenterContainer.new()
	_center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_center)
	content = VBoxContainer.new()
	content.add_theme_constant_override("separation", 12)
	content.custom_minimum_size.x = 360
	_center.add_child(content)


func add_button(text_key: String, callback: Callable) -> Button:
	var b := Button.new()
	b.text = text_key
	b.custom_minimum_size.y = 60
	b.pressed.connect(callback)
	content.add_child(b)
	return b


## Puts an extra full-size panel (e.g. settings) on top, centered.
func add_centered(panel: Control) -> void:
	var c := CenterContainer.new()
	c.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	c.mouse_filter = Control.MOUSE_FILTER_IGNORE
	c.add_child(panel)
	add_child(c)
