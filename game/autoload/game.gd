extends Node
## Top-level game flow: main menu <-> world, and ownership of the active WorldState.

const MAIN_MENU := "res://ui/main_menu/main_menu.tscn"
const GAME_WORLD := "res://world/game_world.tscn"

## The world being played (null in the main menu).
var world: WorldState
## Saved data to apply once the world scene has placed its nodes ({} for a new game).
var pending_save: Dictionary = {}


func goto_main_menu() -> void:
	world = null
	GameClock.paused = false
	_change(MAIN_MENU)


func start_new_game() -> void:
	world = WorldState.create_new(Data.gd, 1)
	pending_save = {}
	_start()


func continue_game() -> void:
	var saved := SaveService.load_save()
	if saved.is_empty():
		start_new_game()
		return
	world = WorldState.new(Data.gd)
	world.seed_value = int(saved.get("seed", 1))
	pending_save = saved
	_start()


func save_now() -> void:
	if world:
		world.sim_time = GameClock.sim_time
		SaveService.save_world(world)


func quit() -> void:
	save_now()
	Settings.save()
	get_tree().quit()


func _start() -> void:
	GameClock.reset()
	GameClock.paused = false
	_change(GAME_WORLD)


func _change(path: String) -> void:
	Log.info("Scene -> %s" % path)
	var err := get_tree().change_scene_to_file(path)
	if err != OK:
		Log.error("Cannot load scene %s: %s" % [path, error_string(err)])


func _notification(what: int) -> void:
	# Android: app sent to background or being closed -> save.
	if what == NOTIFICATION_APPLICATION_PAUSED or what == NOTIFICATION_WM_CLOSE_REQUEST:
		save_now()
