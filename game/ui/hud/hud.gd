class_name Hud
extends Control
## In-game HUD in the painted style (assets/ui): portrait ring with name plate and
## framed bars, zone banner, round minimap, stone action bar with skill icons and
## icon buttons. Two layouts: landscape and portrait, switched live.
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
signal skills_pressed
signal contracts_pressed
signal party_pressed

const PAD := 8.0
## Side of the shortcut buttons under the minimap (px).
const SHORTCUT_SIDE := 56.0
const SKILL_SLOTS := 6
## Minimap ring texture: hole centre and radius in texture pixels (minimap_ring.png).
const RING_HOLE_CENTER := Vector2(167, 172)
const RING_HOLE_RADIUS := 99.0
const TEXT_OUTLINE := Color(0.06, 0.04, 0.03)
## Padding of the skill buttons inside the action bar frame (px).
const SKILL_BAR_SIDE := 50.0
const SKILL_BAR_TOP := 20.0
const SKILL_BAR_BOTTOM := 14.0
## Portrait: how far the two stacked bars overlap (px).
const SKILL_BAR_OVERLAP := 16.0


## Circle the minimap is clipped to (clip_children).
class CircleClip extends Control:
	func _draw() -> void:
		draw_circle(size / 2.0, minf(size.x, size.y) / 2.0, Color.WHITE)

var _frame: Control
var _player_panel: HBoxContainer
var _portrait: PortraitFrame
var _name_label: Label
var _hp_bar: HudBar
var _energy_bar: HudBar
## Round minimap: clip circle + ring texture; size set per layout.
var _minimap: Control
var _minimap_clip: Control
var _minimap_ring: TextureRect
var _zone_banner: PanelContainer
var _zone_label: Label
var _zone_sub: Label
## The minimap drawing (world, player, markers); configured by the world scene.
var minimap: Minimap
var _menu_button: Button
## Row of shortcut buttons under the minimap (map, skills, contracts, menu).
var _shortcuts: HBoxContainer
var _skills: GridContainer
var _skill_bar: PanelContainer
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
var _target_bar: HudBar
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
	Settings.changed.connect(func() -> void: _apply_layout(ScreenLayout.is_portrait))
	get_viewport().size_changed.connect(_apply_safe_area)
	_apply_layout(ScreenLayout.is_portrait)
	_update_joystick_visibility()


func set_player_name(n: String) -> void:
	_name_label.text = n


func set_player_portrait(tex: Texture2D) -> void:
	_portrait.portrait = tex


## Party bar under the player panel: one button per member ({id, name, color}).
func set_party(members: Array[Dictionary]) -> void:
	for c in _party_box.get_children():
		c.queue_free()
	for m in members:
		var b := Button.new()
		b.text = str(m["name"])
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_NONE
		b.custom_minimum_size = Vector2(200, 46)
		b.clip_text = true
		b.add_theme_font_size_override("font_size", 16)
		b.add_theme_color_override("font_color", m.get("color", Color.WHITE))
		b.add_theme_color_override("font_outline_color", TEXT_OUTLINE)
		b.add_theme_constant_override("outline_size", 4)
		if m.has("portrait"):
			b.icon = m["portrait"]
			b.expand_icon = true
			b.add_theme_constant_override("icon_max_width", 36)
		var plain := StyleBoxFlat.new()
		plain.bg_color = Color(0.06, 0.04, 0.03, 0.55)
		plain.set_corner_radius_all(23)
		plain.content_margin_left = 5
		plain.content_margin_right = 12
		b.add_theme_stylebox_override("normal", plain)
		var lit := plain.duplicate() as StyleBoxFlat
		lit.bg_color = Color(0.2, 0.15, 0.08, 0.7)
		b.add_theme_stylebox_override("hover", lit)
		b.add_theme_stylebox_override("pressed", lit)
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


## Names of the six skills ("" = empty slot) and their icons (null = name only).
func set_skills(names: Array[String], icons: Array[Texture2D] = []) -> void:
	for i in _skill_buttons.size():
		var b := _skill_buttons[i]
		b.skill_name = names[i] if i < names.size() else ""
		b.icon = icons[i] if i < icons.size() else null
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
		_target_bar.max_value = 1.0
		_target_bar.value = ratio


func set_action_text(key: String) -> void:
	_action_button.text = key


## Zone banner: first line (sector · tier · biome) and the rest (zone) in the zone colour.
func set_zone(text_value: String, color: Color) -> void:
	var lines := text_value.split("\n", true, 1)
	_zone_label.text = lines[0]
	_zone_sub.visible = lines.size() > 1
	if lines.size() > 1:
		_zone_sub.text = lines[1]
	_zone_sub.add_theme_color_override("font_color", color.darkened(0.5))
	_place_zone_banner.call_deferred()


## Potion quick slot `index`: name, count left, cooldown (s); empty `label` = no potion set.
func set_potion_state(index: int, label: String, count: int, cooldown: float) -> void:
	var b := _potion_buttons[index]
	var text := "%d\n%s" % [index + 7, tr("HUD_POTION")] if label.is_empty() else (
		"%s\n%.0f s" % [label, ceilf(cooldown)] if cooldown > 0.0 else "%s\n×%d" % [label, count])
	if b.text != text:
		b.text = text
	b.modulate.a = 0.45 if label.is_empty() or count <= 0 or cooldown > 0.0 else 1.0


## Mount button: hidden without a mount; gold while riding; dimmed while mounting.
func set_mount_state(has_mount: bool, mounted: bool, casting: bool) -> void:
	_mount_button.visible = has_mount
	var key := "HUD_DISMOUNT" if mounted or casting else "HUD_MOUNT"
	if _mount_button.tooltip_text != key:
		_mount_button.tooltip_text = key
		_style_icon_button(_mount_button, &"btn_gold" if mounted or casting else &"btn_stone")
	_mount_button.modulate.a = 0.6 if casting else 1.0


func set_load(weight: float, capacity: float) -> void:
	_weight_label.text = "%.0f / %.0f kg" % [weight, capacity]
	_weight_label.add_theme_color_override("font_color", Color("ff8a6a") if weight > capacity else Color("e6dcc4"))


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

	_player_panel = HBoxContainer.new()
	_player_panel.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_player_panel.add_theme_constant_override("separation", 2)
	_portrait = PortraitFrame.new()
	_portrait.custom_minimum_size = Vector2(100, 100)
	_portrait.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_player_panel.add_child(_portrait)
	var pbox := VBoxContainer.new()
	pbox.custom_minimum_size = Vector2(210, 0)
	pbox.add_theme_constant_override("separation", 1)
	pbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_player_panel.add_child(pbox)
	var plate := PanelContainer.new()
	plate.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var plate_style := UiSkin.style(&"name_plate", 0.0, 0.3)
	plate_style.content_margin_left = 12
	plate_style.content_margin_right = 12
	plate_style.content_margin_top = 2
	plate_style.content_margin_bottom = 1
	plate.add_theme_stylebox_override("panel", plate_style)
	pbox.add_child(plate)
	_name_label = Label.new()
	_name_label.add_theme_font_size_override("font_size", 18)
	_name_label.add_theme_color_override("font_color", Color("3a2510"))
	_name_label.clip_text = true
	plate.add_child(_name_label)
	_hp_bar = _make_bar(Color("b8322a"))
	pbox.add_child(_hp_bar)
	_energy_bar = _make_bar(Color("2b74b8"))
	pbox.add_child(_energy_bar)
	var info := HBoxContainer.new()
	info.add_theme_constant_override("separation", 10)
	pbox.add_child(info)
	_weight_label = _outlined_label(15)
	info.add_child(_weight_label)
	_silver_label = _outlined_label(15)
	_silver_label.add_theme_color_override("font_color", Color("e8e8f0"))
	info.add_child(_silver_label)
	_frame.add_child(_player_panel)

	_party_box = VBoxContainer.new()
	_party_box.add_theme_constant_override("separation", 4)
	_frame.add_child(_party_box)

	_minimap = Control.new()
	_minimap.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap_clip = CircleClip.new()
	_minimap_clip.clip_children = CanvasItem.CLIP_CHILDREN_ONLY
	_minimap_clip.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap.add_child(_minimap_clip)
	minimap = Minimap.new()
	minimap.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	minimap.pressed.connect(func() -> void: map_pressed.emit())
	_minimap_clip.add_child(minimap)
	_minimap_ring = TextureRect.new()
	_minimap_ring.texture = load(UiSkin.DIR + "minimap_ring.png")
	_minimap_ring.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_minimap_ring.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_minimap.add_child(_minimap_ring)
	_frame.add_child(_minimap)

	_zone_banner = PanelContainer.new()
	_zone_banner.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var banner_style := UiSkin.style(&"zone_banner", 0.0, 0.42)
	banner_style.content_margin_left = 34
	banner_style.content_margin_right = 34
	banner_style.content_margin_top = 9
	banner_style.content_margin_bottom = 8
	_zone_banner.add_theme_stylebox_override("panel", banner_style)
	var zbox := VBoxContainer.new()
	zbox.add_theme_constant_override("separation", -2)
	zbox.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_zone_banner.add_child(zbox)
	_zone_label = Label.new()
	_zone_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_label.add_theme_font_size_override("font_size", 17)
	_zone_label.add_theme_color_override("font_color", Color("3a2510"))
	zbox.add_child(_zone_label)
	_zone_sub = Label.new()
	_zone_sub.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_zone_sub.add_theme_font_size_override("font_size", 14)
	zbox.add_child(_zone_sub)
	_frame.add_child(_zone_banner)

	_shortcuts = HBoxContainer.new()
	_shortcuts.add_theme_constant_override("separation", 4)
	_shortcuts.alignment = BoxContainer.ALIGNMENT_END
	_shortcuts.add_child(_shortcut("icon_map", "HUD_MAP", map_pressed))
	_shortcuts.add_child(_shortcut("icon_skills", "HUD_SKILLS", skills_pressed))
	_shortcuts.add_child(_shortcut("icon_party", "HUD_PARTY", party_pressed))
	_shortcuts.add_child(_shortcut("icon_contracts", "HUD_CONTRACTS", contracts_pressed))
	_menu_button = _shortcut("icon_menu", "HUD_MENU", menu_pressed)
	_shortcuts.add_child(_menu_button)
	_frame.add_child(_shortcuts)

	_bag_button = _icon_button("icon_bag", 76, "HUD_BAG")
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

	_mount_button = _icon_button("icon_mount", 76, "HUD_MOUNT")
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

	_skill_bar = PanelContainer.new()
	_frame.add_child(_skill_bar)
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
	_skill_bar.add_child(_skills)

	_target_panel = PanelContainer.new()
	_target_panel.theme_type_variation = &"TooltipPanel"
	_target_panel.add_theme_stylebox_override("panel", UiSkin.style(&"tooltip_dark", 10.0, 0.4))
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
	_target_bar.show_percent = true
	tv.add_child(_target_bar)
	var tclose := Button.new()
	tclose.text = "✕"
	tclose.focus_mode = Control.FOCUS_NONE
	tclose.custom_minimum_size = Vector2(44, 44)
	tclose.pressed.connect(func() -> void: target_clear_pressed.emit())
	tbox.add_child(tclose)
	_frame.add_child(_target_panel)

	_action_button = _icon_button("icon_interact", 100, "")
	_action_button.text = "HUD_ACTION"
	_action_button.vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
	_action_button.add_theme_font_size_override("font_size", 15)
	_action_button.add_theme_constant_override("outline_size", 5)
	_action_button.pressed.connect(func() -> void: action_pressed.emit())
	_frame.add_child(_action_button)


func _make_bar(color: Color) -> HudBar:
	var bar := HudBar.new()
	bar.color = color
	return bar


func _outlined_label(font_size: int) -> Label:
	var l := Label.new()
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_outline_color", TEXT_OUTLINE)
	l.add_theme_constant_override("outline_size", 5)
	return l


## Square stone button with a painted icon (assets/ui/<icon>.png).
func _icon_button(icon_name: String, side: float, tooltip: String) -> Button:
	var b := Button.new()
	b.icon = load(UiSkin.DIR + icon_name + ".png")
	b.expand_icon = true
	b.icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	b.tooltip_text = tooltip
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(side, side)
	_style_icon_button(b, &"btn_stone")
	return b


## Small stone shortcut button that emits `sig` when pressed.
func _shortcut(icon_name: String, tooltip: String, sig: Signal) -> Button:
	var b := _icon_button(icon_name, SHORTCUT_SIDE, tooltip)
	b.pressed.connect(func() -> void: sig.emit())
	return b


func _style_icon_button(b: Button, element: StringName) -> void:
	var pad := 11.0
	b.add_theme_stylebox_override("normal", UiSkin.style(element, pad, 0.3))
	b.add_theme_stylebox_override("hover", UiSkin.style(element, pad, 0.3, Color(1.15, 1.15, 1.15)))
	b.add_theme_stylebox_override("pressed", UiSkin.style(element, pad + 1.0, 0.3, Color(0.78, 0.78, 0.78)))
	b.add_theme_stylebox_override("hover_pressed", UiSkin.style(element, pad + 1.0, 0.3, Color(0.78, 0.78, 0.78)))


func _apply_layout(is_portrait: bool) -> void:
	_place(_player_panel, Vector2(0, 0), Vector2(0, 0), Vector2(0, 0))
	_place_party_box()
	_skill_bar.add_theme_stylebox_override("panel", _skill_bar_style(is_portrait))
	if is_portrait:
		_size_minimap(190.0 * Settings.data.minimap_scale)
		_skills.columns = 3
		# Joystick: bottom-left 55% x 35%.
		_set_anchor_rect(_joystick, Rect2(0, 0.65, 0.55, 0.35))
	else:
		_size_minimap(250.0 * Settings.data.minimap_scale)
		_skills.columns = 6
		_set_anchor_rect(_joystick, Rect2(0, 0.45, 0.4, 0.55))
	_place(_minimap, Vector2(1, 0), Vector2(1, 0), Vector2(-_minimap.custom_minimum_size.x, 0))
	_place(_shortcuts, Vector2(1, 0), Vector2(1, 0), Vector2(-_shortcuts.get_combined_minimum_size().x, _minimap.custom_minimum_size.y + 2.0))
	_place(_action_button, Vector2(1, 1), Vector2(1, 1), Vector2(-100, -100))
	_place_zone_banner()
	var skills_size := _skill_bar.get_combined_minimum_size()
	if is_portrait:
		_place(_skill_bar, Vector2(1, 1), Vector2(1, 1), Vector2(-skills_size.x, -100 - PAD - skills_size.y))
		_place(_bag_button, Vector2(1, 1), Vector2(1, 1), Vector2(-100 - PAD - 76, -76))
		_place(_mount_button, Vector2(1, 1), Vector2(1, 1), Vector2(-100 - 2 * PAD - 2 * 76, -76))
		_place(_potion_box, Vector2(1, 1), Vector2(1, 1), Vector2(-skills_size.x - PAD - 76, -96 - PAD - 122))
		_place(_progress, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -96 - 2 * PAD - skills_size.y - 40))
		_place(_cast_bar, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -96 - 3 * PAD - skills_size.y - 74))
	else:
		_place(_skill_bar, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-skills_size.x / 2, -skills_size.y))
		_place(_bag_button, Vector2(1, 1), Vector2(1, 1), Vector2(-100 - PAD - 76, -76))
		_place(_mount_button, Vector2(1, 1), Vector2(1, 1), Vector2(-100 - 2 * PAD - 2 * 76, -76))
		_place(_potion_box, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(skills_size.x / 2 + PAD, -122))
		_place(_progress, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -skills_size.y - PAD - 30))
		_place(_cast_bar, Vector2(0.5, 1), Vector2(0.5, 1), Vector2(-140, -skills_size.y - 2 * PAD - 64))
	_place_target_panel()
	_toast.anchor_left = 0.0
	_toast.anchor_right = 1.0
	_toast.anchor_top = 0.3
	_toast.anchor_bottom = 0.3
	_toast.offset_left = 0
	_toast.offset_right = 0
	_apply_safe_area()


## Ring around the minimap `side` px wide; the map fills the ring's hole.
func _size_minimap(side: float) -> void:
	var tex_size := _minimap_ring.texture.get_size()
	var k := side / tex_size.x
	var ring_size := tex_size * k
	_minimap.custom_minimum_size = ring_size
	_minimap_ring.position = Vector2.ZERO
	_minimap_ring.size = ring_size
	var r := (RING_HOLE_RADIUS + 3.0) * k
	_minimap_clip.position = RING_HOLE_CENTER * k - Vector2(r, r)
	_minimap_clip.size = Vector2(r, r) * 2.0


## Banner at the top centre; in portrait (narrow) below the player panel and minimap.
func _place_zone_banner() -> void:
	_zone_banner.reset_size()
	var w := _zone_banner.get_combined_minimum_size().x
	var y := 0.0
	if ScreenLayout.is_portrait:
		var right_h := _minimap.custom_minimum_size.y + 2.0 + _shortcuts.get_combined_minimum_size().y
		y = maxf(_player_panel.get_combined_minimum_size().y, right_h) + PAD
	_place(_zone_banner, Vector2(0.5, 0), Vector2(0.5, 0), Vector2(-w / 2.0, y))
	_place_target_panel()


func _place_target_panel() -> void:
	var y := _zone_banner.offset_top + _zone_banner.get_combined_minimum_size().y + PAD
	_place(_target_panel, Vector2(0.5, 0), Vector2(0.5, 0), Vector2(-_target_panel.get_combined_minimum_size().x / 2.0, y))


## Forged iron bar behind the skills: one bar per row of buttons (landscape one long
## row, portrait two rows of three), each scaled to its row so the curled ends keep
## their shape.
func _skill_bar_style(is_portrait: bool) -> StyleBox:
	var sb := UiSkin.style(&"actionbar_frame", 0.0)
	sb.fit_height = true
	sb.rows = 2 if is_portrait else 1
	# Portrait: the lower bar is upside down (diamond at the bottom) and tucked
	# under the upper one, so the pair reads as one frame.
	sb.flip_alternate = true
	sb.row_overlap = SKILL_BAR_OVERLAP if is_portrait else 0.0
	sb.content_margin_left = SKILL_BAR_SIDE
	sb.content_margin_right = SKILL_BAR_SIDE
	sb.content_margin_top = SKILL_BAR_TOP
	sb.content_margin_bottom = SKILL_BAR_TOP if is_portrait else SKILL_BAR_BOTTOM
	# Between the rows: the plain edges of both bars, minus the overlap.
	_skills.add_theme_constant_override("v_separation", int(2.0 * SKILL_BAR_BOTTOM - SKILL_BAR_OVERLAP))
	return sb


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
