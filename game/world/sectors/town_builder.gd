class_name TownBuilder
extends RefCounted
## Greybox city: walls with a gate and the crafting stations (positions from
## data/cities.json). The ground under it is the (flattened) terrain.

const COLOR_WALL := Color("77736b")
const STATION_COLORS := {
	&"smelter": Color("a0695a"),
	&"sawmill": Color("a08a6a"),
	&"stonemason": Color("9a9a90"),
	&"workbench": Color("8a7a5a"),
	&"market": Color("c9a24a"),
	&"armory": Color("7a4a4a"),
	&"loom": Color("b0a070"),
	&"tannery": Color("8a6040"),
	&"stable": Color("6a5034"),
	&"alchemy": Color("6a8a5a"),
}


static func build(parent: Node3D, city: CityDef) -> void:
	var root := Node3D.new()
	root.name = "Town_%s" % city.id
	parent.add_child(root)
	var c := city.center
	var half := city.half_size
	var t := 0.8
	var h := 3.0
	_add_block(root, Vector3(half * 2, h, t), c + Vector3(0, h / 2, -half), COLOR_WALL)
	_add_block(root, Vector3(t, h, half * 2), c + Vector3(-half, h / 2, 0), COLOR_WALL)
	_add_block(root, Vector3(t, h, half * 2), c + Vector3(half, h / 2, 0), COLOR_WALL)
	_add_block(root, Vector3(half - 2.5, h, t), c + Vector3(-(half + 2.5) / 2, h / 2, half), COLOR_WALL)
	_add_block(root, Vector3(half - 2.5, h, t), c + Vector3((half + 2.5) / 2, h / 2, half), COLOR_WALL)
	for id: StringName in city.stations:
		var view := StationView.new()
		view.setup(id, city.station_pos(id), STATION_COLORS.get(id, Color.GRAY))
		root.add_child(view)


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
