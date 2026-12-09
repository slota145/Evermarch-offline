extends Node
## Reads and writes world saves (JSON in user://saves/). Writes go to a temp
## file first and are then renamed, so a crash mid-write can't corrupt the save.

const SAVE_DIR := "user://saves"
const SLOT := "world_1"


func save_path() -> String:
	return SAVE_DIR.path_join(SLOT + ".json")


func has_save() -> bool:
	return FileAccess.file_exists(save_path())


func save_world(world: WorldState) -> bool:
	DirAccess.make_dir_recursive_absolute(SAVE_DIR)
	var tmp := save_path() + ".tmp"
	var f := FileAccess.open(tmp, FileAccess.WRITE)
	if f == null:
		Log.error("Save failed: %s" % error_string(FileAccess.get_open_error()))
		return false
	f.store_string(JSON.stringify(world.to_dict(), "\t"))
	f.close()
	var err := DirAccess.rename_absolute(tmp, save_path())
	if err != OK:
		Log.error("Save rename failed: %s" % error_string(err))
		return false
	Log.debug("World saved (t=%.0f)" % world.sim_time)
	return true


## Returns the migrated save dictionary, or {} if missing/unusable.
func load_save() -> Dictionary:
	if not has_save():
		return {}
	var parsed: Variant = JSON.parse_string(FileAccess.get_file_as_string(save_path()))
	if not parsed is Dictionary:
		Log.error("Save file is corrupt")
		return {}
	var migrated := SaveMigrations.migrate(parsed)
	if migrated.is_empty():
		Log.error("Save version %s cannot be loaded" % (parsed as Dictionary).get("version"))
	return migrated


func delete_save() -> void:
	if has_save():
		DirAccess.remove_absolute(save_path())
		Log.info("Save deleted")
