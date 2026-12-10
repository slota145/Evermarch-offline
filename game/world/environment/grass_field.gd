class_name GrassField
extends Node3D
## Dense grass around the player (G1): square chunks of grass clumps (one MultiMesh
## each, so they are culled per chunk) within `radius`, built a few per frame as the
## player walks and freed behind. Density and colour per biome (data/visuals.json).

const SHADER := preload("res://world/environment/grass.gdshader")

var map: WorldMap
var focus: Node3D
var radius: float = 30.0
var chunk: float = 10.0
var chunks_per_frame: int = 2
var biomes: Dictionary = {} # biome id -> {grass, grass_color}
var seed_value: int = 1
var enabled: bool = true:
	set(v):
		enabled = v
		visible = v
		if not v:
			clear()

var _chunks: Dictionary = {} # Vector2i -> MultiMeshInstance3D (or null when empty)
var _material: ShaderMaterial
var _mesh: ArrayMesh


func setup(m: WorldMap, player: Node3D, vis: Dictionary, seed_v: int) -> void:
	map = m
	focus = player
	seed_value = seed_v
	var g: Dictionary = vis.get("grass", {})
	radius = float(g.get("radius", 30.0))
	chunk = float(g.get("chunk", 10.0))
	chunks_per_frame = int(g.get("chunks_per_frame", 2))
	biomes = vis.get("biomes", {})
	_material = ShaderMaterial.new()
	_material.shader = SHADER
	_material.set_shader_parameter("wind", float(g.get("wind", 0.12)))
	_material.set_shader_parameter("field_radius", radius)
	_mesh = clump_mesh()


func clear() -> void:
	for c: Variant in _chunks.values():
		if c:
			(c as Node).queue_free()
	_chunks.clear()


func _process(_delta: float) -> void:
	if not enabled or map == null or focus == null:
		return
	var p0 := Perf.now()
	var pos := focus.global_position
	_material.set_shader_parameter("field_center", pos)
	var center := Vector2i(floori(pos.x / chunk), floori(pos.z / chunk))
	var reach := ceili(radius / chunk)
	# Free chunks that are out of reach.
	for key: Vector2i in _chunks.keys():
		if absi(key.x - center.x) > reach + 1 or absi(key.y - center.y) > reach + 1:
			if _chunks[key]:
				(_chunks[key] as Node).queue_free()
			_chunks.erase(key)
	# Build the nearest missing ones first.
	var missing: Array[Vector2i] = []
	for dz in range(-reach, reach + 1):
		for dx in range(-reach, reach + 1):
			var key := center + Vector2i(dx, dz)
			if not _chunks.has(key) and _chunk_dist(key, pos) < radius:
				missing.append(key)
	missing.sort_custom(func(a: Vector2i, b: Vector2i) -> bool: return _chunk_dist(a, pos) < _chunk_dist(b, pos))
	for i in mini(chunks_per_frame, missing.size()):
		_chunks[missing[i]] = _build_chunk(missing[i])
	Perf.add("trawa", p0)


func _chunk_dist(key: Vector2i, pos: Vector3) -> float:
	var rect := Rect2(Vector2(key) * chunk, Vector2(chunk, chunk))
	var q := Vector2(clampf(pos.x, rect.position.x, rect.end.x), clampf(pos.z, rect.position.y, rect.end.y))
	return q.distance_to(Vector2(pos.x, pos.z))


func _build_chunk(key: Vector2i) -> MultiMeshInstance3D:
	var origin := Vector2(key) * chunk
	var mid := origin + Vector2(chunk, chunk) * 0.5
	var b: Dictionary = biomes.get(map.biome_id_at(Vector3(mid.x, 0, mid.y)), {})
	var density := float(b.get("grass", 0.0))
	if density <= 0.0 or map.city_distance(Vector3(mid.x, 0, mid.y)) < 30.0:
		return null
	var base := Color.from_string(str(b.get("grass_color", "6f9a46")), Color.OLIVE_DRAB)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "grass", key.x, key.y])
	var count := int(density * chunk * chunk / 100.0)
	var xforms: Array[Transform3D] = []
	var colors: Array[Color] = []
	for i in count:
		var x := origin.x + rng.randf() * chunk
		var z := origin.y + rng.randf() * chunk
		var smp := map.sample(x, z)
		if smp.y > 0.25 or smp.z > 0.12:
			continue # rock, cliff or wet ground
		if map.road_distance(Vector2(x, z)) < 2.6 or map.city_distance(Vector3(x, 0, z)) < 36.0:
			continue
		var sc := rng.randf_range(0.7, 1.35)
		var basis := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc * rng.randf_range(0.8, 1.25), sc))
		xforms.append(Transform3D(basis, Vector3(x, smp.x, z)))
		var c := base.lerp(base.lightened(0.25), clampf(map.patch_noise(x, z) * 0.8 + 0.5, 0.0, 1.0))
		colors.append(c.darkened(rng.randf() * 0.12))
	if xforms.is_empty():
		return null
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.use_colors = true
	mm.mesh = _mesh
	mm.instance_count = xforms.size()
	for i in xforms.size():
		mm.set_instance_transform(i, xforms[i])
		mm.set_instance_color(i, colors[i])
	var inst := MultiMeshInstance3D.new()
	inst.multimesh = mm
	inst.material_override = _material
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(inst)
	return inst


## A clump of 5 thin blades (one triangle each); UV.y = 0 at the root, 1 at the tip.
static func clump_mesh(height: float = 0.45) -> ArrayMesh:
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 5:
		var a := TAU * i / 5.0 + rng.randf() * 0.6
		var r := rng.randf_range(0.02, 0.12)
		var root := Vector3(cos(a) * r, 0, sin(a) * r)
		var side := Vector3(-sin(a), 0, cos(a)) * rng.randf_range(0.035, 0.05)
		var lean := Vector3(cos(a), 0, sin(a)) * rng.randf_range(0.05, 0.16)
		var h := height * rng.randf_range(0.65, 1.1)
		verts.append_array([root - side, root + side, root + lean + Vector3(0, h, 0)])
		uvs.append_array([Vector2(0, 0), Vector2(1, 0), Vector2(0.5, 1)])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	var normals := PackedVector3Array()
	normals.resize(verts.size())
	normals.fill(Vector3.UP)
	arrays[Mesh.ARRAY_NORMAL] = normals
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	return mesh
