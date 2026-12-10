extends Control
## Main menu: painted background, the painted logo and a stone panel with the actions
## (Continue shows the last played character's portrait and name). Landscape: panel on
## the left over a darkened side; portrait: title on top, panel at the bottom.

const BG := {
	false: "res://assets/ui/bg_menu_landscape.jpg",
	true: "res://assets/ui/bg_menu_portrait.jpg",
}

var _bg: TextureRect
var _shade: TextureRect
var _title_box: VBoxContainer
var _logo: TextureRect
## Logo width on screen (landscape, portrait).
const LOGO_WIDTH := {false: 470.0, true: 620.0}
var _panel: PanelContainer
var _menu: VBoxContainer
var _version: Label
var _settings: SettingsPanel
var _settings_box: CenterContainer
var _update_panel: UpdatePanel
var _update_btn: Button
var _last: Dictionary = {}


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for r in Game.saved_characters():
		if r.get("active", false) or _last.is_empty():
			_last = r

	_bg = TextureRect.new()
	_bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_bg)
	_shade = TextureRect.new()
	_shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_shade.stretch_mode = TextureRect.STRETCH_SCALE
	_shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_shade.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_shade)

	_title_box = VBoxContainer.new()
	_title_box.add_theme_constant_override("separation", 0)
	_title_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_title_box)
	_logo = TextureRect.new()
	_logo.texture = load("res://assets/ui/logo.png")
	_logo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_logo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_logo.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_title_box.add_child(_logo)
	var subtitle := Label.new()
	subtitle.text = "MENU_SUBTITLE"
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	subtitle.add_theme_font_size_override("font_size", 22)
	subtitle.add_theme_color_override("font_color", Color("efe3c6"))
	subtitle.add_theme_color_override("font_outline_color", Color("1a120a"))
	subtitle.add_theme_constant_override("outline_size", 7)
	_title_box.add_child(subtitle)

	_panel = PanelContainer.new()
	_panel.add_theme_stylebox_override("panel", UiSkin.style(&"panel_stone", 26.0))
	add_child(_panel)
	_menu = VBoxContainer.new()
	_menu.custom_minimum_size.x = 380
	_menu.add_theme_constant_override("separation", 10)
	_panel.add_child(_menu)

	var has_save := SaveService.has_save()
	if has_save:
		_menu.add_child(_continue_button())
	var new_game := _button("MENU_NEW_GAME", _on_new_game)
	if not has_save:
		new_game.theme_type_variation = &"ButtonGold"
		new_game.custom_minimum_size.y = 76
	if has_save:
		_button("MENU_CHARACTERS", _open_characters)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	_menu.add_child(row)
	var settings := _button("MENU_SETTINGS", _open_settings, row)
	settings.theme_type_variation = &"ButtonStone"
	_update_btn = _button("MENU_UPDATES", func() -> void: _update_panel.open(), row)
	_update_btn.theme_type_variation = &"ButtonStone"
	if not OS.has_feature("web"):
		var quit := _button("MENU_QUIT", Game.quit)
		quit.theme_type_variation = &"ButtonRed"

	_version = Label.new()
	_version.text = BuildInfo.full_version()
	_version.add_theme_font_size_override("font_size", 14)
	_version.add_theme_color_override("font_color", Color("c9b896"))
	_version.add_theme_color_override("font_outline_color", Color("1a120a"))
	_version.add_theme_constant_override("outline_size", 4)
	_version.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_RIGHT)
	_version.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_version.offset_left = -400
	_version.offset_right = -12
	_version.offset_top = -30
	_version.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	add_child(_version)

	_settings = SettingsPanel.new()
	_settings.hide()
	_settings.closed.connect(_show_menu)
	_settings_box = CenterContainer.new()
	_settings_box.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_settings_box.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_settings_box.add_child(_settings)
	add_child(_settings_box)

	_update_panel = UpdatePanel.new()
	add_child(_update_panel)
	Updater.state_changed.connect(_on_update_state)
	_on_update_state(Updater.state)
	if Updater.state == Updater.State.IDLE:
		Updater.check() # quiet check on startup; the button shows a badge

	ScreenLayout.layout_changed.connect(_apply_layout)
	_apply_layout(ScreenLayout.is_portrait)


func _apply_layout(is_portrait: bool) -> void:
	_bg.texture = load(BG[is_portrait])
	var tex := _logo.texture.get_size()
	var lw: float = LOGO_WIDTH[is_portrait]
	_logo.custom_minimum_size = Vector2(lw, lw * tex.y / tex.x)
	_shade.texture = _shade_texture(is_portrait)
	var ps := _panel.get_combined_minimum_size()
	var ts := _title_box.get_combined_minimum_size()
	if is_portrait:
		_anchor(_title_box, Vector2(0.5, 0.0), Vector2(-ts.x / 2.0, 120))
		_anchor(_panel, Vector2(0.5, 1.0), Vector2(-ps.x / 2.0, -ps.y - 70))
	else:
		# Left column, 7% from the edge: title above the panel, both centred on it.
		var x := 0.07
		var total := ts.y + 16 + ps.y
		var w := maxf(ps.x, ts.x)
		_anchor(_title_box, Vector2(x, 0.5), Vector2((w - ts.x) / 2.0, -total / 2.0))
		_anchor(_panel, Vector2(x, 0.5), Vector2((w - ps.x) / 2.0, -total / 2.0 + ts.y + 16))


## Places `c` at its minimum size, top-left at `offset` from anchor point `a`.
func _anchor(c: Control, a: Vector2, offset: Vector2) -> void:
	var s := c.get_combined_minimum_size()
	c.anchor_left = a.x
	c.anchor_right = a.x
	c.anchor_top = a.y
	c.anchor_bottom = a.y
	c.offset_left = offset.x
	c.offset_top = offset.y
	c.offset_right = offset.x + s.x
	c.offset_bottom = offset.y + s.y


## Darkening behind the menu: from the left edge (landscape) or the bottom (portrait),
## plus a light band behind the title in portrait.
func _shade_texture(is_portrait: bool) -> Texture2D:
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.45, 0.75, 1.0])
	var dark := Color(0.05, 0.035, 0.02)
	g.colors = PackedColorArray([Color(dark, 0.82), Color(dark, 0.55), Color(dark, 0.12), Color(dark, 0.0)])
	var t := GradientTexture2D.new()
	t.gradient = g
	t.width = 256
	t.height = 256
	if is_portrait:
		g.offsets = PackedFloat32Array([0.0, 0.18, 0.4, 0.55, 1.0])
		g.colors = PackedColorArray([Color(dark, 0.55), Color(dark, 0.0), Color(dark, 0.0), Color(dark, 0.45), Color(dark, 0.85)])
		t.fill_from = Vector2(0, 0)
		t.fill_to = Vector2(0, 1)
	else:
		t.fill_from = Vector2(0, 0)
		t.fill_to = Vector2(1, 0)
	return t


## Gold "Continue" button with the last played character's portrait and name.
func _continue_button() -> Button:
	var b := Button.new()
	b.theme_type_variation = &"ButtonGold"
	b.custom_minimum_size.y = 84
	b.pressed.connect(func() -> void: Game.continue_game())
	var h := HBoxContainer.new()
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	h.add_theme_constant_override("separation", 12)
	b.add_child(h)
	h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	h.offset_left = 16
	h.offset_right = -16
	var face := PortraitFrame.new()
	face.portrait = Data.portrait(int(_last.get("portrait", 1)))
	face.custom_minimum_size = Vector2(64, 64)
	face.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(face)
	var v := VBoxContainer.new()
	v.mouse_filter = Control.MOUSE_FILTER_IGNORE
	v.alignment = BoxContainer.ALIGNMENT_CENTER
	v.add_theme_constant_override("separation", -4)
	v.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(v)
	var l := Label.new()
	l.text = "MENU_CONTINUE"
	l.add_theme_font_size_override("font_size", 26)
	l.add_theme_color_override("font_outline_color", Color(0.08, 0.05, 0.03))
	l.add_theme_constant_override("outline_size", 6)
	v.add_child(l)
	if not _last.is_empty():
		var n := Label.new()
		n.text = str(_last.get("name", ""))
		n.add_theme_font_size_override("font_size", 17)
		n.add_theme_color_override("font_color", Color("f3e6c8"))
		n.add_theme_color_override("font_outline_color", Color(0.08, 0.05, 0.03))
		n.add_theme_constant_override("outline_size", 4)
		n.clip_text = true
		v.add_child(n)
	return b


func _on_update_state(s: Updater.State) -> void:
	var available := s == Updater.State.AVAILABLE or s == Updater.State.READY
	_update_btn.text = tr("MENU_UPDATES") + ("  ●" if available else "")
	if available:
		_update_btn.add_theme_color_override("font_color", Color("ffd36a"))
	else:
		_update_btn.remove_theme_color_override("font_color")


func _button(key: String, cb: Callable, parent: Control = null) -> Button:
	var b := Button.new()
	b.text = key
	b.custom_minimum_size.y = 62
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.pressed.connect(cb)
	(parent if parent else _menu).add_child(b)
	return b


func _hide_menu() -> void:
	_panel.hide()
	_title_box.hide()


func _show_menu() -> void:
	_panel.show()
	_title_box.show()


func _on_new_game() -> void:
	if not SaveService.has_save():
		_open_creator()
		return
	var confirm := OverlayMenu.new()
	add_child(confirm)
	var l := Label.new()
	l.text = "MENU_OVERWRITE_SAVE"
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	confirm.content.add_child(l)
	confirm.add_button("COMMON_YES", func() -> void:
		confirm.queue_free()
		_open_creator())
	confirm.add_button("COMMON_NO", confirm.queue_free)


## New world: create the first character (character screen in creator mode).
func _open_creator() -> void:
	var screen := CharacterScreen.new()
	screen.setup([] as Array[Dictionary], _max_slots(), true)
	screen.create_requested.connect(func(look: Dictionary) -> void: Game.start_new_game(look))
	screen.closed.connect(_show_menu)
	_hide_menu()
	add_child(screen)


func _open_characters() -> void:
	var screen := CharacterScreen.new()
	screen.setup(Game.saved_characters(), _max_slots(), false)
	screen.play_requested.connect(func(id: StringName) -> void: Game.continue_game(id))
	screen.create_requested.connect(func(look: Dictionary) -> void: Game.continue_game(&"", look))
	screen.closed.connect(_show_menu)
	_hide_menu()
	add_child(screen)


func _max_slots() -> int:
	return int(Data.gd.rules.get("characters", {}).get("max_slots", 4))


func _open_settings() -> void:
	_hide_menu()
	_settings.show()
