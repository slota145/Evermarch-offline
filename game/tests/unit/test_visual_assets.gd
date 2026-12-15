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
			var path := str(f).get_slice("#", 0) # "kit.glb#Object" picks one object of a kit
			if not path.begins_with("res://"):
				path = "res://assets/nature/" + path
			assert_true(FileAccess.file_exists(path), "%s: %s" % [kind, f])


func test_biome_fence_kinds_known() -> void:
	var models: Dictionary = _visuals().get("decor_models", {})
	var world: Variant = JSON.parse_string(FileAccess.get_file_as_string("res://data/world.json"))
	var biomes: Dictionary = (world as Dictionary).get("biomes", {})
	assert_true(not biomes.is_empty(), "biomes read")
	for b: String in biomes:
		var fences: Dictionary = (biomes[b] as Dictionary).get("fences", {})
		if not fences.is_empty():
			assert_true(models.has(str(fences.get("kind", ""))), "%s fence kind" % b)
			assert_eq((models[str(fences["kind"])]["models"] as Array).size(), 4, "%s fence: straight, crooked, broken, post" % b)


func test_monster_model_files_and_clips() -> void:
	var models: Dictionary = _visuals().get("monster_models", {})
	assert_true(models.has("wolf") and models.has("deer"))
	for shape: String in models:
		var m: Dictionary = models[shape]
		for f: Variant in m.get("models", []):
			assert_true(FileAccess.file_exists("res://assets/animals/" + str(f)), "%s: %s" % [shape, f])
		var anims: Dictionary = m.get("anims", {})
		if anims.is_empty():
			continue # modelled, not animated yet (animals from tools/models/gen_animals.py)
		var fights := false # game animals that only flee need no attack clip
		for d: Dictionary in GameData.load_from_dir().combat.get("monsters", []):
			if str(d.get("shape", "")) == shape and str(d.get("auto", "")) != "":
				fights = true
		for k: String in ["idle", "walk", "run"] + (["attack"] if fights else []):
			assert_true(anims.has(k), "%s anim %s" % [shape, k])
		if anims.has("alert"): # looped while the player is near: needs the distance
			assert_true(float(m.get("alert_range", 0.0)) > 0.0, "%s alert_range" % shape)
		if anims.has("special"): # played over a cast: needs the moment of its blow
			assert_true(float(m.get("special_strike", 0.0)) > 0.0, "%s special_strike" % shape)


func test_monster_outfit_pieces_exist() -> void:
	var models: Dictionary = _visuals().get("monster_models", {})
	for shape: String in models:
		var outfit: Dictionary = (models[shape] as Dictionary).get("outfit", {})
		if outfit.is_empty():
			continue
		var names: Array = (outfit.get("always", []) as Array).duplicate()
		for choices: Array in (outfit.get("slots", {}) as Dictionary).values():
			assert_true(not choices.is_empty(), "%s: a slot without choices" % shape)
			for choice: Array in choices:
				names.append_array(choice)
		for f: Variant in (models[shape] as Dictionary).get("models", []):
			var scene := (load("res://assets/animals/" + str(f)) as PackedScene).instantiate()
			for n: Variant in names:
				assert_true(scene.find_child(str(n), true, false) is MeshInstance3D, "%s: piece %s in %s" % [shape, n, f])
			scene.free()


func test_mount_models_have_coats_tack_and_clips() -> void:
	var models: Dictionary = _visuals().get("mount_models", {})
	assert_true(models.has("horse"))
	assert_true(models.has("ox"))
	for kind: String in models:
		var m: Dictionary = models[kind]
		var file := "res://assets/animals/" + str(m.get("model", ""))
		assert_true(FileAccess.file_exists(file), "%s: %s" % [kind, file])
		var scene := (load(file) as PackedScene).instantiate()
		var coats: Array = m.get("coats", [])
		assert_eq(coats.size(), 6, "%s: a coat per tier" % kind)
		for n: Variant in coats:
			assert_true(scene.find_child(str(n), true, false) is MeshInstance3D, "%s: coat %s" % [kind, n])
		for tier in range(1, 7):
			var tack := str(m.get("tack", "")) % tier
			assert_true(scene.find_child(tack, true, false) is MeshInstance3D, "%s: tack %s" % [kind, tack])
		var players := scene.find_children("*", "AnimationPlayer", true, false)
		assert_true(not players.is_empty(), "%s: animated" % kind)
		for k: String in ["idle", "walk", "run"]:
			var clip := str((m.get("anims", {}) as Dictionary).get(k, ""))
			assert_true(not players.is_empty() and (players[0] as AnimationPlayer).has_animation(clip), "%s: clip %s" % [kind, k])
		assert_eq((m.get("seat", []) as Array).size(), 2, "%s: seat" % kind)
		scene.free()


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


## G3: every painted building named in "station_models" stands for a known station, its file is
## there and carries the places the game needs (tools/models/gen_buildings.py writes them).
func test_station_models_have_their_places() -> void:
	var gd := GameData.load_from_dir()
	var models: Dictionary = gd.visuals.get("station_models", {})
	assert_true(models.has("armory"), "the forge stands for the armory")
	var projects: Array = gd.town_buildings.get("projects", []).map(func(p: Dictionary) -> String: return str(p.get("id")))
	for station: String in models:
		assert_true(StringName(station) in gd.get_stations() or StringName(station) in GameData.CITY_SERVICES or station in projects,
			"station or growth project %s known" % station)
		var def: Dictionary = models[station]
		var path := BuildingModel.ROOT + str(def.get("model", ""))
		assert_true(FileAccess.file_exists(path), "%s: %s" % [station, path])
		var places := BuildingModel.places(path)
		var anchors: Dictionary = places.get("anchors", {})
		assert_true(anchors.has("door") and anchors.has("sign"), "%s: door and sign anchors" % station)
		var solids: Array = places.get("solids", [])
		assert_true(not solids.is_empty(), "%s: something to walk into" % station)
		var base := str(places.get("base", ""))
		var meshes: PackedStringArray = places.get("meshes", PackedStringArray())
		assert_true(base != "", "%s: the building's own mesh" % station)
		assert_true(meshes.has(base + "_Far") and meshes.has(base + "_Shadow"), "%s: far and shadow meshes (gen_buildings.py)" % station)
		if def.has("light"):
			assert_true(anchors.has("fire"), "%s: a light needs the fire anchor" % station)
		if bool(def.get("smoke", false)):
			assert_true(anchors.has("smoke"), "%s: smoke needs the smoke anchor" % station)
		if anchors.has("door"):
			var door: Vector3 = anchors["door"]
			for box: AABB in solids: # the visitor's place is free and lies before the front (+Z)
				assert_true(not box.has_point(door + Vector3(0.0, 0.1, 0.0)), "%s: the door point is free" % station)
				assert_true(door.z > box.get_center().z, "%s: the door lies before the front" % station)


func test_building_turns_its_front_to_the_lot() -> void:
	for front: Vector3 in [Vector3(0, 0, 1), Vector3(1, 0, 0), Vector3(0, 0, -1), Vector3(-1, 0, 0)]:
		var b := Basis(Vector3.UP, BuildingModel.turn_to(front))
		assert_true((b * Vector3(0, 0, 1)).distance_to(front) < 0.001, "front %s" % front)
