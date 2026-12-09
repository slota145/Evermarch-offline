class_name PauseMenu
extends OverlayMenu
## In-game menu. Pauses the game tree while open (offline game, so that's fair).

signal characters_pressed

var _settings: SettingsPanel
var _pk_button: Button
## World whose settings (PK) the menu changes; set by the game world.
var world: WorldState


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	var title := Label.new()
	title.text = "PAUSE_TITLE"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 36)
	content.add_child(title)
	add_button("PAUSE_RESUME", close)
	add_button("PAUSE_CHARACTERS", func() -> void: characters_pressed.emit())
	_pk_button = add_button("", _cycle_pk)
	add_button("MENU_SETTINGS", _open_settings)
	add_button("PAUSE_MAIN_MENU", _to_main_menu)
	_settings = SettingsPanel.new()
	_settings.hide()
	_settings.closed.connect(func() -> void: content.show())
	add_centered(_settings)
	hide()


func open() -> void:
	_update_pk()
	show()
	content.show()
	_settings.hide()
	get_tree().paused = true


func close() -> void:
	hide()
	get_tree().paused = false


func toggle() -> void:
	if visible:
		close()
	else:
		open()


func _unhandled_input(event: InputEvent) -> void:
	if visible and event.is_action_pressed("pause_menu"):
		if _settings.visible:
			_settings.hide()
			content.show()
		else:
			close()
		get_viewport().set_input_as_handled()


## World setting "outlaws (PK)": full -> player excluded -> off.
func _cycle_pk() -> void:
	if world == null:
		return
	var modes := WorldState.PK_MODES
	world.pk_mode = modes[(modes.find(world.pk_mode) + 1) % modes.size()]
	_update_pk()


func _update_pk() -> void:
	_pk_button.visible = world != null
	if world:
		_pk_button.text = tr("PK_BUTTON") % tr("PK_MODE_" + String(world.pk_mode).to_upper())


func _open_settings() -> void:
	content.hide()
	_settings.show()


func _to_main_menu() -> void:
	get_tree().paused = false
	Game.save_now()
	Game.goto_main_menu()
