extends Node
## Top-level game flow: switching between main menu and the world.

const MAIN_MENU := "res://ui/main_menu/main_menu.tscn"
const GAME_WORLD := "res://world/game_world.tscn"


func goto_main_menu() -> void:
	GameClock.paused = false
	_change(MAIN_MENU)


func start_new_game() -> void:
	GameClock.reset()
	GameClock.paused = false
	_change(GAME_WORLD)


func quit() -> void:
	Settings.save()
	get_tree().quit()


func _change(path: String) -> void:
	Log.info("Scene -> %s" % path)
	var err := get_tree().change_scene_to_file(path)
	if err != OK:
		Log.error("Cannot load scene %s: %s" % [path, error_string(err)])
