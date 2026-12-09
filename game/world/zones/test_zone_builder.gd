class_name TestZoneBuilder
extends RefCounted
## Builds the greybox test zone: ground, a walled town with crafting stations,
## and resource nodes (registered in the WorldState). Higher tiers lie further
## from the town. Deterministic from the world seed. Replaced by sectors in M8.

const SIZE := 120.0
## City this town belongs to (data/cities.json): its layout (center, size, gate,
## station positions) comes from the data, so the simulation knows it too.
const CITY_ID := &"dawnhold"
const NODE_COUNT := 140
const COLOR_GROUND := Color("5d7a4a")
const COLOR_ROCK := Color("85857f")
const COLOR_WALL := Color("77736b")
const STATION_COLORS := {
	&"smelter": Color("a0695a"),
	&"sawmill": Color("a08a6a"),
	&"stonemason": Color("9a9a90"),
	&"workbench": Color("8a7a5a"),
	&"market": Color("c9a24a"),
	&"armory": Color("7a4a4a"),
}


## Returns the NavigationRegion3D (already baking). Views are its children so the bake sees them.
static func build(parent: Node3D, world: WorldState) -> NavigationRegion3D:
	var region := NavigationRegion3D.new()
	region.name = "NavRegion"
	var nav := NavigationMesh.new()
	nav.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nav.geometry_collision_mask = PhysicsLayers.WORLD
	nav.agent_radius = 0.6
	nav.agent_height = 2.0
	nav.agent_max_climb = 0.25
	region.navigation_mesh = nav
	parent.add_child(region)

	_add_block(region, Vector3(SIZE, 1.0, SIZE), Vector3(0, -0.5, 0), COLOR_GROUND)
	parent.add_child(_zone_overlay(world))
	var city: CityDef = world.data.cities[CITY_ID]
	_build_town(region, city)
	_place_nodes(region, world, city)
	region.bake_navigation_mesh(true)
	return region


## Ground tint of the danger zones (1 texel per metre, darker edges at borders).
static func _zone_overlay(world: WorldState) -> MeshInstance3D:
	var n := int(SIZE)
	var img := Image.create(n, n, false, Image.FORMAT_RGBA8)
	var alpha := {&"blue": 0.10, &"yellow": 0.16, &"red": 0.22, &"black": 0.62}
	var zone_grid: Array[StringName] = []
	zone_grid.resize(n * n)
	for j in n:
		for i in n:
			zone_grid[j * n + i] = world.zones.zone_at(Vector3(-SIZE / 2 + i + 0.5, 0, -SIZE / 2 + j + 0.5))
	for j in n:
		for i in n:
			var z := zone_grid[j * n + i]
			var c := world.zones.color(z)
			var a: float = alpha.get(z, 0.15)
			for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]:
				var x := i + d.x
				var y := j + d.y
				if x >= 0 and y >= 0 and x < n and y < n and zone_grid[y * n + x] != z:
					a = maxf(a, 0.5) # border line
			img.set_pixel(i, j, Color(c.r, c.g, c.b, a))
	var mat := StandardMaterial3D.new()
	mat.albedo_texture = ImageTexture.create_from_image(img)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR
	var plane := PlaneMesh.new()
	plane.size = Vector2(SIZE, SIZE)
	plane.material = mat
	var inst := MeshInstance3D.new()
	inst.name = "ZoneOverlay"
	inst.mesh = plane
	inst.position.y = 0.02
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return inst


static func _build_town(region: Node3D, city: CityDef) -> void:
	var c := city.center
	var half := city.half_size
	var t := 0.8
	var h := 3.0
	_add_block(region, Vector3(half * 2, h, t), c + Vector3(0, h / 2, -half), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), c + Vector3(-half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), c + Vector3(half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), c + Vector3(-(half + 2.5) / 2, h / 2, half), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), c + Vector3((half + 2.5) / 2, h / 2, half), COLOR_WALL)
	for id: StringName in city.stations:
		var view := StationView.new()
		view.setup(id, city.station_pos(id), STATION_COLORS.get(id, Color.GRAY))
		region.add_child(view)


static func _place_nodes(region: Node3D, world: WorldState, city: CityDef) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = world.seed_value
	var placed := 0
	var attempts := 0
	var taken: Array[Vector3] = []
	while placed < NODE_COUNT and attempts < NODE_COUNT * 20:
		attempts += 1
		var pos := Vector3(rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3), 0, rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3))
		if absf(pos.x - city.center.x) < city.half_size + 4 and absf(pos.z - city.center.z) < city.half_size + 4:
			continue
		if pos.length() < 6.0: # keep spawn clear
			continue
		var too_close := false
		for other in taken:
			if other.distance_to(pos) < 3.2:
				too_close = true
				break
		if too_close:
			continue
		taken.append(pos)
		var roll := rng.randf()
		var kind := "tree" if roll < 0.55 else ("rock" if roll < 0.8 else "ore")
		var dist := pos.distance_to(city.center)
		var tier := 1 if dist < 32 else (2 if dist < 52 else 3)
		if rng.randf() < 0.2: # some variety
			tier = clampi(tier + (1 if rng.randf() < 0.5 else -1), 1, 3)
		var def: NodeDef = world.data.nodes.get(StringName("%s_t%d" % [kind, tier]))
		if def == null:
			continue
		var state := world.add_node("n%d" % placed, def, pos)
		var view := ResourceNodeView.new()
		view.setup(state)
		region.add_child(view)
		placed += 1


static func _add_block(parent: Node3D, size: Vector3, pos: Vector3, color: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	var body := StaticBody3D.new()
	body.position = pos
	body.collision_layer = PhysicsLayers.WORLD
	var shape := BoxShape3D.new()
	shape.size = size
	var col := CollisionShape3D.new()
	col.shape = shape
	body.add_child(col)
	body.add_child(inst)
	parent.add_child(body)
