class_name Hud
extends Control
## In-game HUD (greybox). Two layouts: landscape and portrait, switched live.
## Root ignores input; only real widgets catch touches, everything else reaches the world.

signal menu_pressed
signal skill_pressed(slot: int)
## Skill button dragged to aim (slot 1–6, offset in screen axes, length 0–1).
signal skill_aim_changed(slot: int, screen: Vector2, cancel: bool, active: bool)
signal skill_aimed(slot: int, screen: Vector2)
signal target_clear_pressed
signal action_pressed
signal bag_pressed
signal party_member_pressed(id: StringName)
signal map_pressed
signal mount_pressed
signal potion_pressed(index: int)

const PAD := 8.0
const SKILL_SLOTS := 6

var _frame: Control
var _player_panel: PanelContainer
var _name_label: Label
var _hp_bar: ProgressBar
var _energy_bar: ProgressBar
var _minimap: PanelContainer
var _zone_label: Label
## The minimap drawing (world, player, markers); configured by the world scene.
var minimap: Minimap
var _menu_button: Button
var _skills: GridContainer
var _action_button: Button
var _joystick: VirtualJoystick
var _bag_button: Button
var _mount_button: Button
var _potion_box: VBoxContainer
var _potion_buttons: Array[Button] = []
var _weight_label: Label
var _silver_label: Label
var _party_box: VBoxContainer
var _skill_buttons: Array[SkillButton] = []
var _target_panel: PanelContainer
var _target_name: Label
var _target_bar: ProgressBar
var _progress: ProgressBar
## Mounting cast bar (with a label), above the gathering bar.
var _cast_bar: ProgressBar
var _toast: Label
var _toast_tween: Tween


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


## Party bar under the player panel: one button per member ({id, name, color}).
func set_party(members: Array[Dictionary]) -> void:
	for c in _party_box.get_children():
		c.queue_free()
	for m in members:
		var b := Button.new()
		b.text = "● " + str(m["name"])
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(220, 44)
		b.add_theme_font_size_override("font_size", 16)
		b.add_theme_color_override("font_color", m.get("color", Color.WHITE))
		var id: StringName = m["id"]
		b.pressed.connect(func() -> void: party_member_pressed.emit(id))
		_party_box.add_child(b)
	_place_party_box.call_deferred()


func _place_party_box() -> void:
	_place(_party_box, Vector2(0, 0), Vector2(0, 0), Vector2(0, _player_panel.get_combined_minimum_size().y + PAD))


func set_health(value: float, max_value: float) -> void:
	_hp_bar.max_value = max_value
	_hp_bar.value = value


func set_energy(value: float, max_value: float) -> void:
	_energy_bar.max_value = max_value
	_energy_bar.value = value


## Names of the six skills ("" = empty slot).
func set_skills(names: Array[String]) -> void:
	for i in _skill_buttons.size():
		var b := _skill_buttons[i]
		b.skill_name = names[i] if i < names.size() else ""
		b.empty = b.skill_name.is_empty()
		b.queue_redraw()


func set_skill_state(i: int, ratio: float, left: float, usable: bool) -> void:
	if i < _skill_buttons.size():
		_skill_buttons[i].set_state(ratio, left, usable)


## Selected enemy: name and health (hidden when `ratio` < 0).
func set_target(text_value: String, ratio: float) -> void:
	_target_panel.visible = ratio >= 0.0
	if ratio >= 0.0:
		_target_name.text = text_value
		_target_bar.value = ratio * 100.0


func set_action_text(key: String) -> void:
	_action_button.text = key


## Minimap frame: current sector / zone text, border in the zone colour.
func set_zone(text_value: String, color: Color) -> void:
	_zone_label.text = text_value
	var sb := StyleBoxFlat.new()
	sb.bg_color = Color(0.08, 0.1, 0.09, 0.9)
	sb.border_color = color.lightened(0.3)
	sb.set_border_width_all(3)
	sb.set_corner_radius_all(6)
	_minimap.add_theme_stylebox_override("panel", sb)


## Potion quick slot `index`: name, count left, cooldown (s); empty `label` = no potion set.
func set_potion_state(index: int, label: String, count: int, cooldown: float) -> void:
	var b := _potion_buttons[index]
	var text := "%d\n%s" % [index + 7, tr("HUD_POTION")] if label.is_empty() else (
		"%s\n%.0f s" % [label, ceilf(cooldown)] if cooldown > 0.0 else "%s\n×%d" % [label, count])
	if b.text != text:
		b.text = text
	b.modulate.a = 0.45 if label.is_empty() or count <= 0 or cooldown > 0.0 else 1.0


## Mount button: hidden without a mount; "get on" / "get off"; dimmed while mounting.
func set_mount_state(has_mount: bool, mounted: bool, casting: bool) -> void:
	_mount_button.visible = has_mount
	var key := "HUD_DISMOUNT" if mounted or casting else "HUD_MOUNT"
	if _mount_button.text != key:
		_mount_button.text = key
	_mount_button.modulate.a = 0.6 if casting else 1.0


func set_load(weight: float, capacity: float) -> void:
	_weight_label.text = "%.0f / %.0f kg" % [weight, capacity]
	_weight_label.add_theme_color_override("font_color", Color("ff8a6a") if weight > capacity else Color("dddddd"))


func set_silver(amount: int) -> void:
	_silver_label.text = tr("HUD_SILVER") % amount


## Mounting cast: bar with "Mounting…" while `active`.
func set_cast(ratio: float, active: bool) -> void:
	if _cast_bar.visible != active:
		_cast_bar.visible = active
	if active:
		_cast_bar.value = ratio * 100.0


func set_progress(ratio: float, active: bool) -> void:
	_progress.visible = active
	_progress.value = ratio * 100.0


func show_toast(text_value: String) -> void:
	_toast.text = text_value
	_toast.modulate.a = 1.0
	if _toast_tween:
		_toast_tween.kill()
	_toast_tween = create_tween()
	_toast_tween.tween_interval(1.8)
	_toast_tween.tween_property(_toast, "modulate:a", 0.0, 0.6)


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
	_weight_label = Label.new()
	_weight_label.add_theme_font_size_override("font_size", 16)
	pbox.add_child(_weight_label)
	_silver_label = Label.new()
	_silver_label.add_theme_font_size_override("font_size", 16)
	_silver_label.add_theme_color_override("font_color", Color("e8e8f0"))
	pbox.add_child(_silver_label)
	_frame.add_child(_player_panel)

	_party_box = VBoxContainer.new()
	_party_box.add_theme_constant_override("separation", 4)
	_frame.add_child(_party_box)

	_minimap = PanelContainer.new()
	_minimap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var stack := Control.new()
	stack.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap.add_child(stack)
	minimap = Minimap.new()
	minimap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	minimap.pressed.connect(func() -> void: map_pressed.emit())
	stack.add_child(minimap)
	_zone_label = Label.new()
	_zone_label.text = "HUD_MAP"
	_zone_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_zone_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_label.vertical_alignment = VERTICAL_ALIGNMENT_BOTTOM
	_zone_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_zone_label.add_theme_font_size_override("font_size", 13)
	_zone_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_zone_label.add_theme_constant_override("outline_size", 5)
	_zone_label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_zone_label.offset_bottom = -2
	stack.add_child(_zone_label)
	_frame.add_child(_minimap)

	_menu_button = Button.new()
	_menu_button.text = "☰"
	_menu_button.focus_mode = Control.FOCUS_NONE
	_menu_button.custom_minimum_size = Vector2(56, 56)
	_menu_button.pressed.connect(func() -> void: menu_pressed.emit())
	_frame.add_child(_menu_button)

	_bag_button = Button.new()
	_bag_button.text = "HUD_BAG"
	_bag_button.focus_mode = Control.FOCUS_NONE
	_bag_button.custom_minimum_size = Vector2(96, 56)
	_bag_button.pressed.connect(func() -> void: bag_pressed.emit())
	_frame.add_child(_bag_button)

	_potion_box = VBoxContainer.new()
	_potion_box.add_theme_constant_override("separation", 6)
	for i in 2:
		var pb := Button.new()
		pb.focus_mode = Control.FOCUS_NONE
		pb.custom_minimum_size = Vector2(76, 58)
		pb.clip_text = true
		pb.add_theme_font_size_override("font_size", 13)
		pb.pressed.connect(func() -> void: potion_pressed.emit(i))
		_potion_box.add_child(pb)
		_potion_buttons.append(pb)
	_frame.add_child(_potion_box)

	_mount_button = Button.new()
	_mount_button.text = "HUD_MOUNT"
	_mount_button.focus_mode = Control.FOCUS_NONE
	_mount_button.custom_minimum_size = Vector2(96, 56)
	_mount_button.visible = false
	_mount_button.pressed.connect(func() -> void: mount_pressed.emit())
	_frame.add_child(_mount_button)

	_progress = ProgressBar.new()
	_progress.show_percentage = false
	_progress.custom_minimum_size = Vector2(280, 22)
	var pfill := StyleBoxFlat.new()
	pfill.bg_color = Color("e0b84a")
	_progress.add_theme_stylebox_override("fill", pfill)
	_progress.visible = false
	_progress.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.add_child(_progress)

	_cast_bar = ProgressBar.new()
	_cast_bar.show_percentage = false
	_cast_bar.custom_minimum_size = Vector2(280, 26)
	var cfill := StyleBoxFlat.new()
	cfill.bg_color = Color("8fb4e0")
	_cast_bar.add_theme_stylebox_override("fill", cfill)
	_cast_bar.visible = false
	_cast_bar.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var clabel := Label.new()
	clabel.text = "HUD_MOUNTING"
	clabel.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	clabel.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	clabel.add_theme_font_size_override("font_size", 15)
	clabel.add_theme_color_override("font_outline_color", Color.BLACK)
	clabel.add_theme_constant_override("outline_size", 4)
	clabel.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_cast_bar.add_child(clabel)
	_frame.add_child(_cast_bar)

	_toast = Label.new()
	_toast.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_toast.add_theme_color_override("font_outline_color", Color.BLACK)
	_toast.add_theme_constant_override("outline_size", 6)
	_toast.modulate.a = 0.0
	_toast.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.add_child(_toast)

	_skills = GridContainer.new()
	_skills.add_theme_constant_override("h_separation", 6)
	_skills.add_theme_constant_override("v_separation", 6)
	for i in SKILL_SLOTS:
		var b := SkillButton.new()
		b.index = i
		b.tapped.connect(func(idx: int) -> void: skill_pressed.emit(idx + 1))
		b.aim_changed.connect(func(idx: int, at: Vector2, cancel: bool, active: bool) -> void: skill_aim_changed.emit(idx + 1, at, cancel, active))
		b.aimed.connect(func(idx: int, at: Vector2) -> void: skill_aimed.emit(idx + 1, at))
		_skills.add_child(b)
		_skill_buttons.append(b)
	_frame.add_child(_skills)

	_target_panel = PanelContainer.new()
	_target_panel.visible = false
	var tbox := HBoxContainer.new()
	_target_panel.add_child(tbox)
	var tv := VBoxContainer.new()
	tv.custom_minimum_size.x = 200
	tbox.add_child(tv)
	_target_name = Label.new()
	_target_name.add_theme_font_size_override("font_size", 16)
	_target_name.add_theme_color_override("font_color", Color("ffb0a0"))
	tv.add_child(_target_name)
	_target_bar = _make_bar(Color("d04030"))
	tv.add_child(_target_bar)
	var tclose := Button.new()
	tclose.text = "✕"
	tclose.focus_mode = Control.FOCUS_NONE
	tclose.custom_minimum_size = Vector2(44, 44)
	tclose.pressed.connect(func() -> void: target_clear_pressed.emit())
	tbox.add_child(tclose)
	_frame.add_child(_target_panel)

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
	_place_party_box()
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
		_place(_bag_button, Vector2(1, 1), Vector2(1, 1), Vector2(-96 - PAD - 96, -96 + 40))
		_place(_mount_button, Vector2(1, 1), Vector2(1, 1), Vector2(-3 * 96 - 2 * PAD, -96 + 40))
		_place(_potion_box, Vector2(1, 1), Vector2(1, 1), Vector2(-skills_size.x - PAD - 76, -96 - PAD - 122))
		_place(_progress, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -96 - 2 * PAD - skills_size.y - 40))
		_place(_cast_bar, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -96 - 3 * PAD - skills_size.y - 74))
	else:
		_place(_skills, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-skills_size.x / 2, -skills_size.y))
		_place(_bag_button, Vector2(1, 1), Vector2(1, 1), Vector2(-96 - PAD - 96, -56))
		_place(_mount_button, Vector2(1, 1), Vector2(1, 1), Vector2(-3 * 96 - 2 * PAD, -56))
		_place(_potion_box, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(skills_size.x / 2 + PAD, -122))
		_place(_progress, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -skills_size.y - PAD - 30))
		_place(_cast_bar, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -skills_size.y - 2 * PAD - 64))
	_place(_target_panel, Vector2(0.5, 0), Vector2(0.5, 0), Vector2(-130, 44 if is_portrait else 40))
	_toast.anchor_left = 0.0
	_toast.anchor_right = 1.0
	_toast.anchor_top = 0.3
	_toast.anchor_bottom = 0.3
	_toast.offset_left = 0
	_toast.offset_right = 0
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
