class_name TownBuilder
extends RefCounted
## Greybox city from its layout (data/town_layouts.json): walls with gates and
## towers, paved streets and plaza, station buildings and empty plots.
## The ground under it is the (flattened) terrain.

const COLOR_WALL := Color("77736b")
const COLOR_TOWER := Color("6c685f")
const COLOR_PAVING := Color("7f7767")
const COLOR_PLOT := Color("8a7556")
const COLOR_POST := Color("5e4a32")
const WALL_H := 4.0
const WALL_T := 1.0
const STATION_COLORS := {
	&"smelter": Color("a0695a"),
	&"sawmill": Color("a08a6a"),
	&"stonemason": Color("9a9a90"),
	&"workbench": Color("8a7a5a"),
	&"market": Color("c9a24a"),
	&"bank": Color("8c8aa8"),
	&"armory": Color("7a4a4a"),
	&"loom": Color("b0a070"),
	&"tannery": Color("8a6040"),
	&"stable": Color("6a5034"),
	&"alchemy": Color("6a8a5a"),
}
const STATION_HEIGHT := {&"market": 2.6, &"stable": 3.6, &"bank": 5.5}


static func build(parent: Node3D, city: CityDef) -> void:
	var root := Node3D.new()
	root.name = "Town_%s" % city.id
	parent.add_child(root)
	_build_walls(root, city)
	_build_paving(root, city)
	if city.lots.is_empty(): # old-style city: stations as small houses
		for id: StringName in city.stations:
			var p := city.station_pos(id)
			_add_station(root, id, p, Rect2(Vector2(p.x - 2, p.z - 4), Vector2(4, 4)))
		return
	for lot in city.lots:
		var r: Rect2 = lot["rect"]
		var world_rect := Rect2(r.position + Vector2(city.center.x, city.center.z), r.size)
		if lot["station"] != &"":
			_add_station(root, lot["station"], city.center + (lot["door"] as Vector3), world_rect)
		else:
			_add_plot(root, world_rect)


static func _build_walls(root: Node3D, city: CityDef) -> void:
	var c := city.center
	var h := city.half_size
	var gap := city.gate_width / 2.0
	# One side at a time: wall pieces between the gates on that side.
	for side in 4:
		var axis := Vector3(1, 0, 0) if side < 2 else Vector3(0, 0, 1) # direction along the wall
		var normal := Vector3(0, 0, -1 if side == 0 else 1) if side < 2 else Vector3(-1 if side == 2 else 1, 0, 0)
		var cuts: Array[float] = []
		for g in city.gates:
			if (g * normal).length() > h - 0.5 and g.dot(normal) > 0:
				cuts.append(g.dot(axis))
		cuts.sort()
		var start := -h - WALL_T / 2.0
		var pieces: Array[Vector2] = []
		for cut in cuts:
			pieces.append(Vector2(start, cut - gap))
			start = cut + gap
		pieces.append(Vector2(start, h + WALL_T / 2.0))
		for p in pieces:
			var length := p.y - p.x
			if length <= 0.1:
				continue
			var mid := axis * ((p.x + p.y) / 2.0) + normal * h
			var size := axis * length + normal.abs() * WALL_T + Vector3(0, WALL_H, 0)
			_add_block(root, size.abs(), c + mid + Vector3(0, WALL_H / 2, 0), COLOR_WALL)
		for cut in cuts: # gate towers
			for s in [-1.0, 1.0]:
				var pos: Vector3 = axis * (cut + s * (gap + 1.0)) + normal * h
				_add_block(root, Vector3(2.2, WALL_H + 1.6, 2.2), c + pos + Vector3(0, (WALL_H + 1.6) / 2, 0), COLOR_TOWER)
	for corner in [Vector3(-h, 0, -h), Vector3(h, 0, -h), Vector3(-h, 0, h), Vector3(h, 0, h)]:
		_add_block(root, Vector3(3.2, WALL_H + 2.4, 3.2), c + corner + Vector3(0, (WALL_H + 2.4) / 2, 0), COLOR_TOWER)


## Streets from every gate to the centre and the plaza (flat slabs, no collision).
static func _build_paving(root: Node3D, city: CityDef) -> void:
	var w := city.street_width
	if w <= 0.0:
		return
	var mat := StandardMaterial3D.new()
	mat.albedo_color = COLOR_PAVING
	for g in city.gates:
		var length := g.length()
		var dir := g / maxf(0.01, length)
		var size := Vector3(absf(dir.x) * length + absf(dir.z) * w, 0.06, absf(dir.z) * length + absf(dir.x) * w)
		_add_slab(root, size, city.center + g / 2.0, mat)
	if city.plaza > 0.0:
		_add_slab(root, Vector3(city.plaza * 2, 0.06, city.plaza * 2), city.center, mat)


static func _add_station(root: Node3D, id: StringName, door: Vector3, rect: Rect2) -> void:
	var view := StationView.new()
	view.setup(id, door, STATION_COLORS.get(id, Color.GRAY), rect, float(STATION_HEIGHT.get(id, 4.5)))
	root.add_child(view)


## An empty lot: a patch of bare earth with corner posts (built on as the city grows).
static func _add_plot(root: Node3D, rect: Rect2) -> void:
	var mat := StandardMaterial3D.new()
	mat.albedo_color = COLOR_PLOT
	var mid := rect.get_center()
	_add_slab(root, Vector3(rect.size.x - 0.4, 0.05, rect.size.y - 0.4), Vector3(mid.x, 0, mid.y), mat)
	var post := StandardMaterial3D.new()
	post.albedo_color = COLOR_POST
	for corner in [rect.position, Vector2(rect.end.x, rect.position.y), Vector2(rect.position.x, rect.end.y), rect.end]:
		var c: Vector2 = corner.move_toward(mid, 0.4)
		var mesh := BoxMesh.new()
		mesh.size = Vector3(0.25, 1.0, 0.25)
		mesh.material = post
		var inst := MeshInstance3D.new()
		inst.mesh = mesh
		inst.position = Vector3(c.x, 0.5, c.y)
		root.add_child(inst)


static func _add_slab(root: Node3D, size: Vector3, pos: Vector3, mat: Material) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos + Vector3(0, size.y / 2.0 - 0.02, 0)
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	root.add_child(inst)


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
