extends Node
## Version and build metadata.
## Version comes from project settings (application/config/version).
## CI writes res://build_info.json with the build number and commit hash.

const BUILD_FILE := "res://build_info.json"

var version: SemVer
var build_number: int = 0
var commit: String = "local"
var channel: String = "dev"


func _ready() -> void:
	version = SemVer.parse(str(ProjectSettings.get_setting("application/config/version", "0.0.0")))
	_load_build_file()
	Log.info("Evermarch %s" % full_version())


func _load_build_file() -> void:
	if not FileAccess.file_exists(BUILD_FILE):
		return
	var data: Variant = JSON.parse_string(FileAccess.get_file_as_string(BUILD_FILE))
	if data is Dictionary:
		var d: Dictionary = data
		build_number = int(d.get("build", 0))
		commit = str(d.get("commit", commit))
		channel = str(d.get("channel", channel))


func full_version() -> String:
	var s := "v%s" % version
	if build_number > 0:
		s += "+%d" % build_number
	s += " (%s, %s)" % [commit.left(7), channel]
	return s
