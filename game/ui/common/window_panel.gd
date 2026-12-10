class_name WindowPanel
extends Control
## Full-screen blocker with a centered window: title bar + close button + body.
## The game keeps running underneath (it's an MMO-style world).

signal closed

var body: VBoxContainer
var _title: Label
var _panel: PanelContainer


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	var dim := ColorRect.new()
	dim.color = Color(0, 0, 0, 0.35)
	dim.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	dim.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(dim)
	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	margin.mouse_filter = Control.MOUSE_FILTER_IGNORE
	for side in ["left", "right", "top", "bottom"]:
		margin.add_theme_constant_override("margin_" + side, 16)
	add_child(margin)
	var center := CenterContainer.new()
	center.mouse_filter = Control.MOUSE_FILTER_IGNORE
	margin.add_child(center)
	_panel = PanelContainer.new()
	center.add_child(_panel)
	var v := VBoxContainer.new()
	v.size_flags_vertical = Control.SIZE_EXPAND_FILL
	v.add_theme_constant_override("separation", 10)
	_panel.add_child(v)
	var bar := HBoxContainer.new()
	v.add_child(bar)
	_title = Label.new()
	_title.theme_type_variation = &"HeaderLabel"
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	bar.add_child(_title)
	var close_btn := TextureButton.new()
	close_btn.texture_normal = load(UiSkin.DIR + "close_round.png")
	close_btn.ignore_texture_size = true
	close_btn.stretch_mode = TextureButton.STRETCH_KEEP_ASPECT_CENTERED
	close_btn.custom_minimum_size = Vector2(52, 52)
	close_btn.pressed.connect(close)
	bar.add_child(close_btn)
	body = VBoxContainer.new()
	body.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation", 8)
	v.add_child(body)
	hide()


func set_title(text_value: String) -> void:
	_title.text = text_value


## Window body size adapted to orientation (call from subclasses on layout change).
func set_body_size(size_value: Vector2) -> void:
	_panel.custom_minimum_size = size_value


func open() -> void:
	show()


func close() -> void:
	if visible:
		hide()
		closed.emit()


func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause_menu"):
		close()
		get_viewport().set_input_as_handled()
