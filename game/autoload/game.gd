extends Node
## Top-level game flow: main menu <-> world, and ownership of the active WorldState.

const MAIN_MENU := "res://ui/main_menu/main_menu.tscn"
const GAME_WORLD := "res://world/game_world.tscn"

## The world being played (null in the main menu).
var world: WorldState
## Saved data to apply once the world scene has placed its nodes ({} for a new game).
var pending_save: Dictionary = {}
## After loading: switch to this character / create a character with this look.
var pending_character: StringName = &""
var pending_new_look: Dictionary = {}


func _ready() -> void:
	WorldMap.cache_dir = "user://cache" # path grids of the open world


func goto_main_menu() -> void:
	world = null
	GameClock.paused = false
	_change(MAIN_MENU)


## New world with a first character (`look` from the creator).
func start_new_game(look: Dictionary = {}) -> void:
	world = WorldState.create_new(Data.gd, 1, look)
	pending_save = {}
	_start()


## Loads the saved world; optionally plays `character` or creates a new one (`new_look`).
func continue_game(character: StringName = &"", new_look: Dictionary = {}) -> void:
	var saved := SaveService.load_save()
	if saved.is_empty():
		start_new_game(new_look)
		return
	pending_character = character
	pending_new_look = new_look
	world = WorldState.new(Data.gd)
	world.seed_value = int(saved.get("seed", 1))
	pending_save = saved
	_start()


## Rows for the main menu character list (reads the save without loading the world).
func saved_characters() -> Array[Dictionary]:
	var saved := SaveService.load_save()
	return WorldState.summaries_from_save(saved) if not saved.is_empty() else ([] as Array[Dictionary])


## In game: switch to another character (save, then reload the world as that one).
func switch_character(id: StringName) -> void:
	if world == null:
		return
	get_tree().paused = false
	save_now()
	continue_game(id)


## In game: create a character and play it right away.
func create_character(look: Dictionary) -> void:
	if world == null:
		return
	get_tree().paused = false
	save_now()
	continue_game(&"", look)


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
