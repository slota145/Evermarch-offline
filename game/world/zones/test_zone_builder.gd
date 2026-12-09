class_name TestZoneBuilder
extends RefCounted
## Builds the greybox test zone: ground, a walled town with crafting stations,
## and resource nodes (registered in the WorldState). Higher tiers lie further
## from the town. Deterministic from the world seed. Replaced by sectors in M8.

const SIZE := 120.0
const TOWN_CENTER := Vector3(0, 0, -30)
const TOWN_HALF := 12.0
## City this town belongs to (data/cities.json); its market is the station "market".
const CITY_ID := &"dawnhold"
const NODE_COUNT := 140
const COLOR_GROUND := Color("5d7a4a")
const COLOR_ROCK := Color("85857f")
const COLOR_WALL := Color("77736b")
const STATIONS := {
	&"smelter": [Vector3(-6, 0, -6), Color("a0695a")],
	&"sawmill": [Vector3(6, 0, -6), Color("a08a6a")],
	&"stonemason": [Vector3(-6, 0, 4), Color("9a9a90")],
	&"workbench": [Vector3(6, 0, 4), Color("8a7a5a")],
	&"market": [Vector3(0, 0, -1), Color("c9a24a")],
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
	_build_town(region)
	_place_nodes(region, world)
	region.bake_navigation_mesh(true)
	return region


static func _build_town(region: Node3D) -> void:
	var c := TOWN_CENTER
	var half := TOWN_HALF
	var t := 0.8
	var h := 3.0
	_add_block(region, Vector3(half * 2, h, t), c + Vector3(0, h / 2, -half), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), c + Vector3(-half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), c + Vector3(half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), c + Vector3(-(half + 2.5) / 2, h / 2, half), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), c + Vector3((half + 2.5) / 2, h / 2, half), COLOR_WALL)
	for id: StringName in STATIONS:
		var view := StationView.new()
		view.setup(id, c + (STATIONS[id][0] as Vector3), STATIONS[id][1] as Color)
		region.add_child(view)


static func _place_nodes(region: Node3D, world: WorldState) -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = world.seed_value
	var placed := 0
	var attempts := 0
	var taken: Array[Vector3] = []
	while placed < NODE_COUNT and attempts < NODE_COUNT * 20:
		attempts += 1
		var pos := Vector3(rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3), 0, rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3))
		if absf(pos.x - TOWN_CENTER.x) < TOWN_HALF + 4 and absf(pos.z - TOWN_CENTER.z) < TOWN_HALF + 4:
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
		var dist := pos.distance_to(TOWN_CENTER)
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
