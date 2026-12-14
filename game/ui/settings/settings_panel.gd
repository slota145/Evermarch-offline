class_name SettingsPanel
extends PanelContainer
## Settings window, used from the main menu and the pause menu.
## Changes apply immediately and are saved.

signal closed

var _language: OptionButton
var _ui_scale: HSlider
var _pitch: HSlider
var _joystick: OptionButton
var _fx: OptionButton
var _gfx: OptionButton
var _ui_scale_value: Label
var _minimap: HSlider
var _minimap_value: Label
var _pitch_value: Label


func _ready() -> void:
	custom_minimum_size = Vector2(520, 0)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 14)
	add_child(box)

	var title := Label.new()
	title.text = "SETTINGS_TITLE"
	title.add_theme_font_size_override("font_size", 30)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	box.add_child(title)

	_language = OptionButton.new()
	_language.add_item("Polski")
	_language.add_item("English")
	_language.item_selected.connect(_on_language)
	box.add_child(_row("SETTINGS_LANGUAGE", _language))

	_ui_scale_value = Label.new()
	_ui_scale = _slider(GameSettings.UI_SCALE_MIN, GameSettings.UI_SCALE_MAX, 0.05)
	_ui_scale.drag_ended.connect(func(_c: bool) -> void: _on_ui_scale())
	_ui_scale.value_changed.connect(func(v: float) -> void: _ui_scale_value.text = "%d%%" % roundi(v * 100))
	box.add_child(_row("SETTINGS_UI_SCALE", _ui_scale, _ui_scale_value))

	_minimap_value = Label.new()
	_minimap = _slider(GameSettings.MINIMAP_SCALE_MIN, GameSettings.MINIMAP_SCALE_MAX, 0.05)
	_minimap.value_changed.connect(_on_minimap)
	box.add_child(_row("SETTINGS_MINIMAP_SIZE", _minimap, _minimap_value))

	_pitch_value = Label.new()
	_pitch = _slider(GameSettings.PITCH_MIN, GameSettings.PITCH_MAX, 1.0)
	_pitch.value_changed.connect(_on_pitch)
	box.add_child(_row("SETTINGS_CAMERA_ANGLE", _pitch, _pitch_value))

	_joystick = OptionButton.new()
	_joystick.add_item("SETTINGS_JOYSTICK_AUTO")
	_joystick.add_item("SETTINGS_JOYSTICK_ON")
	_joystick.add_item("SETTINGS_JOYSTICK_OFF")
	_joystick.item_selected.connect(_on_joystick)
	box.add_child(_row("SETTINGS_JOYSTICK", _joystick))
	_fx = OptionButton.new()
	_fx.add_item("SETTINGS_FX_HIGH")
	_fx.add_item("SETTINGS_FX_LOW")
	_fx.item_selected.connect(func(i: int) -> void:
		Settings.data.fx_quality = ["high", "low"][i]
		Settings.commit())
	box.add_child(_row("SETTINGS_FX", _fx))
	_gfx = OptionButton.new()
	for q in GameSettings.GRAPHICS_QUALITIES:
		_gfx.add_item("SETTINGS_GFX_" + q.to_upper())
	_gfx.item_selected.connect(func(i: int) -> void:
		Settings.data.graphics_quality = GameSettings.GRAPHICS_QUALITIES[i]
		Settings.commit())
	box.add_child(_row("SETTINGS_GFX", _gfx))

	var close := Button.new()
	close.text = "COMMON_CLOSE"
	close.custom_minimum_size.y = 56
	close.pressed.connect(_on_close)
	box.add_child(close)

	visibility_changed.connect(_sync_from_settings)
	_sync_from_settings()


func _row(label_key: String, control: Control, value_label: Label = null) -> Control:
	var row := HBoxContainer.new()
	var l := Label.new()
	l.text = label_key
	l.custom_minimum_size.x = 200
	row.add_child(l)
	control.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	control.custom_minimum_size.y = 48
	row.add_child(control)
	if value_label:
		value_label.custom_minimum_size.x = 64
		value_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		row.add_child(value_label)
	return row


func _slider(min_v: float, max_v: float, step_v: float) -> HSlider:
	var s := HSlider.new()
	s.min_value = min_v
	s.max_value = max_v
	s.step = step_v
	return s


func _sync_from_settings() -> void:
	if not is_visible_in_tree():
		return
	var d := Settings.data
	_language.select(GameSettings.LANGUAGES.find(d.language))
	_ui_scale.set_value_no_signal(d.ui_scale)
	_ui_scale_value.text = "%d%%" % roundi(d.ui_scale * 100)
	_minimap.set_value_no_signal(d.minimap_scale)
	_minimap_value.text = "%d%%" % roundi(d.minimap_scale * 100)
	_pitch.set_value_no_signal(d.camera_pitch)
	_pitch_value.text = "%d°" % roundi(d.camera_pitch)
	_joystick.select(["auto", "on", "off"].find(d.joystick_mode))
	_fx.select(["high", "low"].find(d.fx_quality))
	_gfx.select(GameSettings.GRAPHICS_QUALITIES.find(d.graphics_quality))


func _on_language(index: int) -> void:
	Settings.data.language = GameSettings.LANGUAGES[index]
	Settings.commit()


func _on_ui_scale() -> void:
	Settings.data.ui_scale = _ui_scale.value
	Settings.commit()


func _on_minimap(v: float) -> void:
	_minimap_value.text = "%d%%" % roundi(v * 100)
	Settings.data.minimap_scale = v
	Settings.commit()


func _on_pitch(v: float) -> void:
	_pitch_value.text = "%d°" % roundi(v)
	Settings.data.camera_pitch = v
	Settings.commit()


func _on_joystick(index: int) -> void:
	Settings.data.joystick_mode = ["auto", "on", "off"][index]
	Settings.commit()


func _on_close() -> void:
	hide()
	closed.emit()
