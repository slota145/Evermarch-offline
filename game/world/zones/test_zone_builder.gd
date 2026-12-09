class_name TestZoneBuilder
extends RefCounted
## Builds the M1 greybox test zone procedurally: ground, "trees", "rocks",
## a walled "town" block and a navigation region baked at runtime.
## Replaced by real sectors in M8.

const SIZE := 120.0
const COLOR_GROUND := Color("5d7a4a")
const COLOR_TREE := Color("3f5f34")
const COLOR_ROCK := Color("85857f")
const COLOR_BUILDING := Color("a08a6a")
const COLOR_WALL := Color("77736b")


## Returns the NavigationRegion3D; obstacles are its children so the bake sees them.
static func build(parent: Node3D, seed_value: int = 1) -> NavigationRegion3D:
	var region := NavigationRegion3D.new()
	region.name = "NavRegion"
	var nav := NavigationMesh.new()
	nav.geometry_parsed_geometry_type = NavigationMesh.PARSED_GEOMETRY_STATIC_COLLIDERS
	nav.agent_radius = 0.6
	nav.agent_height = 2.0
	nav.agent_max_climb = 0.25
	region.navigation_mesh = nav
	parent.add_child(region)

	_add_block(region, Vector3(SIZE, 1.0, SIZE), Vector3(0, -0.5, 0), COLOR_GROUND)

	# Town: square of walls with a gate on the south side and a few houses inside.
	var town_center := Vector3(0, 0, -30)
	var half := 12.0
	var t := 0.8
	var h := 3.0
	_add_block(region, Vector3(half * 2, h, t), town_center + Vector3(0, h / 2, -half), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), town_center + Vector3(-half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(t, h, half * 2), town_center + Vector3(half, h / 2, 0), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), town_center + Vector3(-(half + 2.5) / 2, h / 2, half), COLOR_WALL)
	_add_block(region, Vector3(half - 2.5, h, t), town_center + Vector3((half + 2.5) / 2, h / 2, half), COLOR_WALL)
	for offset: Vector3 in [Vector3(-6, 0, -6), Vector3(6, 0, -6), Vector3(-6, 0, 4), Vector3(6, 0, 4)]:
		_add_block(region, Vector3(4, 3.5, 4), town_center + offset + Vector3(0, 1.75, 0), COLOR_BUILDING)
	# "Market" in the middle: small, walkable around.
	_add_block(region, Vector3(1.5, 1.2, 1.5), town_center + Vector3(0, 0.6, 0), COLOR_ROCK)

	var rng := RandomNumberGenerator.new()
	rng.seed = seed_value
	var placed := 0
	while placed < 140:
		var pos := Vector3(rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3), 0, rng.randf_range(-SIZE / 2 + 3, SIZE / 2 - 3))
		if absf(pos.x - town_center.x) < half + 4 and absf(pos.z - town_center.z) < half + 4:
			continue
		if pos.length() < 6.0: # keep spawn clear
			continue
		if rng.randf() < 0.7:
			var height := rng.randf_range(3.0, 5.5)
			_add_block(region, Vector3(0.7, height, 0.7), pos + Vector3(0, height / 2, 0), COLOR_TREE)
			_add_block(region, Vector3(2.4, 1.6, 2.4), pos + Vector3(0, height, 0), COLOR_TREE.lightened(0.15), false)
		else:
			var s := rng.randf_range(1.0, 2.4)
			_add_block(region, Vector3(s, s * 0.7, s * 1.2), pos + Vector3(0, s * 0.35, 0), COLOR_ROCK)
		placed += 1

	region.bake_navigation_mesh(true)
	return region


static func _add_block(parent: Node3D, size: Vector3, pos: Vector3, color: Color, solid: bool = true) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	if not solid:
		inst.position = pos
		parent.add_child(inst)
		return
	var body := StaticBody3D.new()
	body.position = pos
	var shape := BoxShape3D.new()
	shape.size = size
	var col := CollisionShape3D.new()
	col.shape = shape
	body.add_child(col)
	body.add_child(inst)
	parent.add_child(body)
