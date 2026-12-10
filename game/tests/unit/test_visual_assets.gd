extends TestCase
## G1: every CC0 model named in data/visuals.json exists, and every decor kind a
## biome asks for has a look (model or greybox).


func _visuals() -> Dictionary:
	return GameData.load_from_dir().visuals


func test_decor_model_files_exist() -> void:
	var models: Dictionary = _visuals().get("decor_models", {})
	assert_true(models.size() > 5, "decor models listed")
	for kind: String in models:
		var m: Dictionary = models[kind]
		if str(m.get("mesh", "")) != "":
			continue
		var files: Array = m.get("models", [])
		assert_true(files.size() > 0, "%s has models" % kind)
		for f: Variant in files:
			assert_true(FileAccess.file_exists("res://assets/nature/" + str(f)), "%s: %s" % [kind, f])


func test_monster_model_files_and_clips() -> void:
	var models: Dictionary = _visuals().get("monster_models", {})
	assert_true(models.has("wolf") and models.has("deer"))
	for shape: String in models:
		var m: Dictionary = models[shape]
		for f: Variant in m.get("models", []):
			assert_true(FileAccess.file_exists("res://assets/animals/" + str(f)), "%s: %s" % [shape, f])
		var anims: Dictionary = m.get("anims", {})
		for k: String in ["idle", "walk", "run", "attack"]:
			assert_true(anims.has(k), "%s anim %s" % [shape, k])


func test_biome_decor_kinds_known() -> void:
	var gd := GameData.load_from_dir()
	var models: Dictionary = gd.visuals.get("decor_models", {})
	var greybox := ["grass", "dry_bush"]
	for b: Dictionary in (gd.world.get("biomes", {}) as Dictionary).values():
		for kind: String in (b.get("decor", {}) as Dictionary):
			assert_true(models.has(kind) or kind in greybox, "decor kind %s has a look" % kind)


func test_biome_ground_layers_known() -> void:
	var gd := GameData.load_from_dir()
	for layer: String in SectorBuilder.GROUND_LAYERS:
		assert_true(FileAccess.file_exists("res://assets/terrain/%s.png" % layer), "ground texture %s" % layer)
	for b: Dictionary in (gd.world.get("biomes", {}) as Dictionary).values():
		var layers: Array = b.get("layers", [])
		assert_eq(layers.size(), 2, "biome has two ground layers")
		for layer: Variant in layers:
			assert_true(str(layer) in SectorBuilder.GROUND_LAYERS, "ground layer %s known" % layer)
