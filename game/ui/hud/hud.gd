class_name Hud
extends Control
## In-game HUD (greybox). Two layouts: landscape and portrait, switched live.
## Root ignores input; only real widgets catch touches, everything else reaches the world.

signal menu_pressed
signal skill_pressed(slot: int)
signal action_pressed

const PAD := 8.0
const SKILL_SLOTS := 6

var _frame: Control
var _player_panel: PanelContainer
var _name_label: Label
var _hp_bar: ProgressBar
var _energy_bar: ProgressBar
var _minimap: PanelContainer
var _menu_button: Button
var _skills: GridContainer
var _action_button: Button
var _joystick: VirtualJoystick


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	_build()
	ScreenLayout.layout_changed.connect(_apply_layout)
	Settings.changed.connect(_update_joystick_visibility)
	get_viewport().size_changed.connect(_apply_safe_area)
	_apply_layout(ScreenLayout.is_portrait)
	_update_joystick_visibility()


func set_player_name(n: String) -> void:
	_name_label.text = n


func set_health(value: float, max_value: float) -> void:
	_hp_bar.max_value = max_value
	_hp_bar.value = value


func _build() -> void:
	_frame = Control.new()
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(_frame)

	# Engine's touch joystick (Godot 4.7+): drives the move_* input actions directly.
	# Added first so other widgets are drawn (and hit-tested) above it.
	_joystick = VirtualJoystick.new()
	_joystick.joystick_mode = VirtualJoystick.JOYSTICK_DYNAMIC
	_joystick.joystick_size = 150.0
	_joystick.tip_size = 64.0
	_joystick.deadzone_ratio = 0.1
	_joystick.initial_offset_ratio = Vector2(0.35, 0.65)
	_joystick.action_up = &"move_forward"
	_joystick.action_down = &"move_back"
	_joystick.action_left = &"move_left"
	_joystick.action_right = &"move_right"
	_frame.add_child(_joystick)

	_player_panel = PanelContainer.new()
	_player_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var pbox := VBoxContainer.new()
	pbox.custom_minimum_size = Vector2(220, 0)
	_player_panel.add_child(pbox)
	_name_label = Label.new()
	_name_label.add_theme_font_size_override("font_size", 18)
	pbox.add_child(_name_label)
	_hp_bar = _make_bar(Color("c0392b"))
	pbox.add_child(_hp_bar)
	_energy_bar = _make_bar(Color("2e86c1"))
	pbox.add_child(_energy_bar)
	_frame.add_child(_player_panel)

	_minimap = PanelContainer.new()
	_minimap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var map_label := Label.new()
	map_label.text = "HUD_MAP"
	map_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	map_label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_minimap.add_child(map_label)
	_frame.add_child(_minimap)

	_menu_button = Button.new()
	_menu_button.text = "☰"
	_menu_button.focus_mode = Control.FOCUS_NONE
	_menu_button.custom_minimum_size = Vector2(56, 56)
	_menu_button.pressed.connect(func() -> void: menu_pressed.emit())
	_frame.add_child(_menu_button)

	_skills = GridContainer.new()
	_skills.add_theme_constant_override("h_separation", 6)
	_skills.add_theme_constant_override("v_separation", 6)
	for i in SKILL_SLOTS:
		var b := Button.new()
		b.text = str(i + 1)
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(64, 64)
		b.pressed.connect(func() -> void: skill_pressed.emit(i + 1))
		_skills.add_child(b)
	_frame.add_child(_skills)

	_action_button = Button.new()
	_action_button.text = "HUD_ACTION"
	_action_button.focus_mode = Control.FOCUS_NONE
	_action_button.custom_minimum_size = Vector2(96, 96)
	_action_button.pressed.connect(func() -> void: action_pressed.emit())
	_frame.add_child(_action_button)


func _make_bar(color: Color) -> ProgressBar:
	var bar := ProgressBar.new()
	bar.show_percentage = false
	bar.custom_minimum_size = Vector2(0, 14)
	bar.value = 100
	var fill := StyleBoxFlat.new()
	fill.bg_color = color
	bar.add_theme_stylebox_override("fill", fill)
	return bar


func _apply_layout(is_portrait: bool) -> void:
	_place(_player_panel, Vector2(0, 0), Vector2(0, 0), Vector2(0, 0))
	if is_portrait:
		_minimap.custom_minimum_size = Vector2(140, 140)
		_skills.columns = 3
		# Joystick: bottom-left 55% x 35%.
		_set_anchor_rect(_joystick, Rect2(0, 0.65, 0.55, 0.35))
	else:
		_minimap.custom_minimum_size = Vector2(180, 180)
		_skills.columns = 6
		_set_anchor_rect(_joystick, Rect2(0, 0.45, 0.4, 0.55))
	_place(_minimap, Vector2(1, 0), Vector2(1, 0), Vector2(-_minimap.custom_minimum_size.x, 0))
	_place(_menu_button, Vector2(1, 0), Vector2(1, 0), Vector2(-56, _minimap.custom_minimum_size.y + PAD))
	_place(_action_button, Vector2(1, 1), Vector2(1, 1), Vector2(-96, -96))
	var skills_size := _skills.get_combined_minimum_size()
	if is_portrait:
		_place(_skills, Vector2(1, 1), Vector2(1, 1), Vector2(-skills_size.x, -96 - PAD - skills_size.y))
	else:
		_place(_skills, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-skills_size.x / 2, -skills_size.y))
	_apply_safe_area()


## Anchors a control at `anchor` with its top-left at `offset` from that anchor.
func _place(c: Control, anchor_tl: Vector2, anchor_br: Vector2, offset: Vector2) -> void:
	c.anchor_left = anchor_tl.x
	c.anchor_top = anchor_tl.y
	c.anchor_right = anchor_br.x
	c.anchor_bottom = anchor_br.y
	var s := c.get_combined_minimum_size()
	c.offset_left = offset.x
	c.offset_top = offset.y
	c.offset_right = offset.x + s.x
	c.offset_bottom = offset.y + s.y


func _set_anchor_rect(c: Control, r: Rect2) -> void:
	c.anchor_left = r.position.x
	c.anchor_top = r.position.y
	c.anchor_right = r.end.x
	c.anchor_bottom = r.end.y
	c.offset_left = 0
	c.offset_top = 0
	c.offset_right = 0
	c.offset_bottom = 0


func _apply_safe_area() -> void:
	# Convert the display safe area (window pixels) into canvas units.
	var window := get_window()
	var canvas_size := get_viewport_rect().size
	var scale := canvas_size / Vector2(window.size)
	var safe := ScreenLayout.safe_area()
	var left := safe.position.x * scale.x
	var top := safe.position.y * scale.y
	var right := (window.size.x - safe.end.x) * scale.x
	var bottom := (window.size.y - safe.end.y) * scale.y
	_frame.offset_left = maxf(left, 0) + PAD
	_frame.offset_top = maxf(top, 0) + PAD
	_frame.offset_right = -maxf(right, 0) - PAD
	_frame.offset_bottom = -maxf(bottom, 0) - PAD


func _update_joystick_visibility() -> void:
	_joystick.visible = GameInput.is_touch_ui_enabled()
