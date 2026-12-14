extends Node
## Loads, applies and saves player settings (user://settings.cfg).

signal changed

const PATH := "user://settings.cfg"
const SECTION := "settings"

var data := GameSettings.new()


func _ready() -> void:
	_load()
	apply()


func apply() -> void:
	TranslationServer.set_locale(data.language)
	ScreenLayout.ui_scale = data.ui_scale
	changed.emit()


func save() -> void:
	var cfg := ConfigFile.new()
	var d := data.to_dict()
	for key: String in d:
		cfg.set_value(SECTION, key, d[key])
	var err := cfg.save(PATH)
	if err != OK:
		Log.warn("Settings save failed: %s" % error_string(err))


## Apply + save in one go (used by the settings UI).
func commit() -> void:
	apply()
	save()


func _load() -> void:
	var cfg := ConfigFile.new()
	if cfg.load(PATH) != OK:
		data.language = "pl" if OS.get_locale_language() == "pl" else "en"
		# Phones start on medium graphics, computers on high.
		data.graphics_quality = "medium" if OS.has_feature("mobile") else "high"
		return
	var d := {}
	for key in cfg.get_section_keys(SECTION):
		d[key] = cfg.get_value(SECTION, key)
	data.from_dict(d)
