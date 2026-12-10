extends Control
## Main menu: New game / Continue / Settings / Exit.

var _menu: VBoxContainer
var _settings: SettingsPanel
var _update_panel: UpdatePanel
var _update_btn: Button


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var bg := ColorRect.new()
	bg.color = Color("221a14")
	bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(bg)

	var center := CenterContainer.new()
	center.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	add_child(center)

	_menu = VBoxContainer.new()
	_menu.custom_minimum_size.x = 380
	_menu.add_theme_constant_override("separation", 14)
	center.add_child(_menu)

	var title := Label.new()
	title.text = "EVERMARCH"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 64)
	title.add_theme_color_override("font_color", Color("e8c36a"))
	title.add_theme_color_override("font_outline_color", Color("1a120a"))
	title.add_theme_constant_override("outline_size", 12)
	_menu.add_child(title)

	var subtitle := Label.new()
	subtitle.text = "MENU_SUBTITLE"
	subtitle.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	subtitle.add_theme_color_override("font_color", Color("c9b896"))
	_menu.add_child(subtitle)

	var spacer := Control.new()
	spacer.custom_minimum_size.y = 24
	_menu.add_child(spacer)

	var new_game := _button("MENU_NEW_GAME", _on_new_game)
	var cont := _button("MENU_CONTINUE", func() -> void: Game.continue_game())
	cont.disabled = not SaveService.has_save()
	# The main action is the gold button: continue when there is a save.
	(new_game if cont.disabled else cont).theme_type_variation = &"ButtonGold"
	var chars := _button("MENU_CHARACTERS", _open_characters)
	chars.disabled = not SaveService.has_save()
	_button("MENU_SETTINGS", _open_settings)
	_update_btn = _button("MENU_UPDATES", func() -> void: _update_panel.open())
	if not OS.has_feature("web"):
		_button("MENU_QUIT", Game.quit)

	var version := Label.new()
	version.text = BuildInfo.full_version()
	version.add_theme_font_size_override("font_size", 14)
	version.add_theme_color_override("font_color", Color("7a6e5c"))
	version.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
	version.offset_left = 12
	version.offset_top = -32
	add_child(version)

	_settings = SettingsPanel.new()
	_settings.hide()
	_settings.closed.connect(func() -> void: _menu.show())
	var sc := CenterContainer.new()
	sc.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	sc.mouse_filter = Control.MOUSE_FILTER_IGNORE
	sc.add_child(_settings)
	add_child(sc)

	_update_panel = UpdatePanel.new()
	add_child(_update_panel)
	Updater.state_changed.connect(_on_update_state)
	_on_update_state(Updater.state)
	if Updater.state == Updater.State.IDLE:
		Updater.check() # quiet check on startup; the button shows a badge


func _on_update_state(s: Updater.State) -> void:
	var available := s == Updater.State.AVAILABLE or s == Updater.State.READY
	_update_btn.text = tr("MENU_UPDATES") + ("  ●" if available else "")
	if available:
		_update_btn.add_theme_color_override("font_color", Color("ffd36a"))
	else:
		_update_btn.remove_theme_color_override("font_color")


func _button(key: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = key
	b.custom_minimum_size.y = 64
	b.pressed.connect(cb)
	_menu.add_child(b)
	return b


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
	screen.closed.connect(func() -> void: _menu.show())
	_menu.hide()
	add_child(screen)


func _open_characters() -> void:
	var screen := CharacterScreen.new()
	screen.setup(Game.saved_characters(), _max_slots(), false)
	screen.play_requested.connect(func(id: StringName) -> void: Game.continue_game(id))
	screen.create_requested.connect(func(look: Dictionary) -> void: Game.continue_game(&"", look))
	screen.closed.connect(func() -> void: _menu.show())
	_menu.hide()
	add_child(screen)


func _max_slots() -> int:
	return int(Data.gd.rules.get("characters", {}).get("max_slots", 4))


func _open_settings() -> void:
	_menu.hide()
	_settings.show()
