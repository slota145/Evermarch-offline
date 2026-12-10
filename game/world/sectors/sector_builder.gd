class_name SectorBuilder
extends RefCounted
## Builds one sector's 3D content. `compute()` is pure (heights, colours, decor
## spots) and runs on a worker thread; `build()` turns its result into nodes on the
## main thread: terrain mesh, water, decor (multimeshes) and resource node views.

## Terrain vertex spacing (metres): fine enough for crisp cliff edges.
const STEP := 1.25
## Ground colours are worked out on a coarser grid and blended in between.
const COLOR_STEP := 2.5
## Slopes steeper than this turn to rock (cliff faces).
const ROCK_SLOPE := Vector2(0.55, 1.0)
const CLIFF := Color("8f8470")
const MUD := Color("7a6a48")
const ROAD := Color("7d6644")
const WATER := Color(0.22, 0.42, 0.62, 0.82)
const ZONE_MIX := {&"blue": 0.03, &"yellow": 0.06, &"red": 0.08, &"black": 0.32}
const DECOR_MAX := 600
## Decor meshes are centred: lift each kind so it stands on the ground.
## Decor kinds drawn as several meshes (same transforms).
const DECOR_PARTS := {"oak": ["oak_trunk", "oak_crown"], "dead_tree": ["dead_tree"]}
const DECOR_LIFT := {"oak_trunk": 1.1, "oak_crown": 3.0, "dead_tree": 1.3, "grass": 0.0, "fern": 0.18, "flower": 0.25, "snow_pine": 1.35, "reed": 0.5,
	"cactus": 0.75, "bush": 0.22, "dry_bush": 0.12, "pebble": 0.06}

static var _decor_meshes: Dictionary = {}


## Pure: everything needed to build sector `s` (safe on a worker thread).
static func compute(map: WorldMap, zones: ZoneMap, s: Vector2i, decor_colors: Dictionary, seed_value: int) -> Dictionary:
	var rect := map.sector_rect(s)
	var n := int(map.sector_size / STEP) + 1
	var heights := PackedFloat32Array()
	var colors := PackedColorArray()
	heights.resize(n * n)
	colors.resize(n * n)
	var water := false
	var wet := PackedByteArray()
	wet.resize(n * n)
	var rocky := PackedFloat32Array()
	rocky.resize(n * n)
	for j in n:
		for i in n:
			var smp := map.sample(rect.position.x + i * STEP, rect.position.y + j * STEP)
			heights[j * n + i] = smp.x
			if smp.z > 0.5:
				water = true
			wet[j * n + i] = 1 if smp.z > 0.15 else 0
			rocky[j * n + i] = smp.y
	var cn := int(map.sector_size / COLOR_STEP) + 1
	var coarse := PackedColorArray()
	coarse.resize(cn * cn)
	for j in cn:
		for i in cn:
			var x := rect.position.x + i * COLOR_STEP
			var z := rect.position.y + j * COLOR_STEP
			coarse[j * cn + i] = _color(map, zones, x, z, map.sample(x, z))
	var ratio := COLOR_STEP / STEP
	for j in n:
		for i in n:
			var fx := minf(i / ratio, cn - 1.001)
			var fz := minf(j / ratio, cn - 1.001)
			var ci := int(fx)
			var cj := int(fz)
			var tx := fx - ci
			var tz := fz - cj
			var top := coarse[cj * cn + ci].lerp(coarse[cj * cn + ci + 1], tx)
			var bottom := coarse[(cj + 1) * cn + ci].lerp(coarse[(cj + 1) * cn + ci + 1], tx)
			var c := top.lerp(bottom, tz)
			if wet[j * n + i] == 0:
				var h := heights[j * n + i]
				var hx := heights[j * n + mini(i + 1, n - 1)] - heights[j * n + maxi(i - 1, 0)]
				var hz := heights[mini(j + 1, n - 1) * n + i] - heights[maxi(j - 1, 0) * n + i]
				var slope := Vector2(hx, hz).length() / (2.0 * STEP)
				var rock := maxf(smoothstep(ROCK_SLOPE.x, ROCK_SLOPE.y, slope), smoothstep(0.2, 0.6, rocky[j * n + i]))
				if rock > 0.0:
					c = c.lerp(CLIFF.darkened(0.08 * fposmod(h, 3.0)), rock * 0.85)
			colors[j * n + i] = c
	# Decor spots: {type: [Transform3D]}
	var decor := {}
	var biome := map.biome_of_sector(s)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "decor", s.x, s.y])
	var wanted: Dictionary = biome.get("decor", {})
	for kind: String in wanted:
		var list: Array[Transform3D] = []
		var count := mini(int(wanted[kind]), DECOR_MAX)
		for k in count:
			var x := rng.randf_range(rect.position.x, rect.end.x)
			var z := rng.randf_range(rect.position.y, rect.end.y)
			var p := Vector3(x, 0, z)
			if not map.is_walkable(p) or map.road_distance(Vector2(x, z)) < 2.5 or map.city_distance(p) < 26.0:
				continue
			if map.biome_id_at(p) != str(biome.get("id", "")):
				continue # keep decor true to the local biome near borders
			var sc := rng.randf_range(0.75, 1.3)
			var basis := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc * rng.randf_range(0.85, 1.2), sc))
			list.append(Transform3D(basis, Vector3(x, map.height_at(x, z), z)))
		decor[kind] = list
	var out := {"sector": s, "n": n, "origin": rect.position, "heights": heights, "colors": colors,
		"water": water, "decor": decor}
	_mesh_arrays(out)
	# Decor as ready MultiMesh buffers: {part: PackedFloat32Array}.
	var buffers := {}
	for kind: String in decor:
		var list: Array = decor[kind]
		if list.is_empty():
			continue
		for part: String in DECOR_PARTS.get(kind, [kind]):
			buffers[part] = _decor_buffer(part, list)
	out["decor_buffers"] = buffers
	return out


## Terrain vertices, normals and triangles (pure, worker thread).
static func _mesh_arrays(data: Dictionary) -> void:
	var n: int = data["n"]
	var origin: Vector2 = data["origin"]
	var heights: PackedFloat32Array = data["heights"]
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	verts.resize(n * n)
	normals.resize(n * n)
	for j in n:
		for i in n:
			var k := j * n + i
			verts[k] = Vector3(origin.x + i * STEP, heights[k], origin.y + j * STEP)
			var hl := heights[j * n + maxi(i - 1, 0)]
			var hr := heights[j * n + mini(i + 1, n - 1)]
			var hd := heights[maxi(j - 1, 0) * n + i]
			var hu := heights[mini(j + 1, n - 1) * n + i]
			normals[k] = Vector3(hl - hr, 2.0 * STEP, hd - hu).normalized()
	var idx := PackedInt32Array()
	idx.resize((n - 1) * (n - 1) * 6)
	var w := 0
	for j in n - 1:
		for i in n - 1:
			var a := j * n + i
			var b := a + 1
			var c := a + n
			var d := c + 1
			# Split along the diagonal that follows the terrain (no sawtooth on cliffs).
			if absf(heights[a] - heights[d]) <= absf(heights[b] - heights[c]):
				idx[w] = a
				idx[w + 1] = b
				idx[w + 2] = d
				idx[w + 3] = a
				idx[w + 4] = d
				idx[w + 5] = c
			else:
				idx[w] = a
				idx[w + 1] = b
				idx[w + 2] = c
				idx[w + 3] = b
				idx[w + 4] = d
				idx[w + 5] = c
			w += 6
	data["verts"] = verts
	data["normals"] = normals
	data["idx"] = idx


## MultiMesh transform buffer (12 floats per instance), decor lifted onto the ground.
static func _decor_buffer(kind: String, list: Array) -> PackedFloat32Array:
	var buf := PackedFloat32Array()
	buf.resize(list.size() * 12)
	var lift := float(DECOR_LIFT.get(kind, 0.1))
	for i in list.size():
		var tr: Transform3D = list[i]
		var o := tr.origin + Vector3(0, lift * tr.basis.y.length(), 0)
		var b := tr.basis
		var k := i * 12
		buf[k] = b.x.x
		buf[k + 1] = b.y.x
		buf[k + 2] = b.z.x
		buf[k + 3] = o.x
		buf[k + 4] = b.x.y
		buf[k + 5] = b.y.y
		buf[k + 6] = b.z.y
		buf[k + 7] = o.y
		buf[k + 8] = b.x.z
		buf[k + 9] = b.y.z
		buf[k + 10] = b.z.z
		buf[k + 11] = o.z
	return buf


static func _color(map: WorldMap, zones: ZoneMap, x: float, z: float, smp: Vector3) -> Color:
	var p := Vector3(x, 0, z)
	var b := map.biome_at(p)
	var g1 := Color.from_string(str(b.get("ground", "6a8a4a")), Color.DARK_OLIVE_GREEN)
	var g2 := Color.from_string(str(b.get("ground2", "6a8a4a")), g1)
	var c := g1.lerp(g2, clampf(map.patch_noise(x, z) * 0.8 + 0.5, 0.0, 1.0))
	c = c.lightened(clampf(smp.x / 40.0, 0.0, 0.2)) # higher plateaus a bit brighter
	if smp.z > 0.15:
		c = c.lerp(MUD, smoothstep(0.15, 0.5, smp.z))
	var rd := map.road_distance(Vector2(x, z))
	if rd < 3.2:
		c = c.lerp(ROAD, 1.0 - smoothstep(1.4, 3.2, rd))
	if zones:
		var zone := zones.zone_at(p)
		var mix: float = ZONE_MIX.get(zone, 0.1)
		for d: Vector2 in [Vector2(2.5, 0), Vector2(-2.5, 0), Vector2(0, 2.5), Vector2(0, -2.5)]:
			if zones.zone_at(Vector3(x + d.x, 0, z + d.y)) != zone:
				mix = maxf(mix, 0.5) # border line
				break
		c = c.lerp(zones.color(zone), mix)
	return c


## Main thread: nodes for a computed sector (added under `parent`).
## Terrain, water and decor of a sector. Resource node views are added separately
## (add_node_views), a few per frame by the streamer.
static func build(data: Dictionary, world: WorldState, decor_colors: Dictionary) -> Node3D:
	var root := Node3D.new()
	var s: Vector2i = data["sector"]
	root.name = "Sector_%s" % WorldMap.sector_name(s)
	if not data.has("verts"):
		_mesh_arrays(data)
	root.add_child(_terrain(data))
	if data["water"]:
		root.add_child(_water(world.map.sector_rect(s)))
	var buffers: Dictionary = data.get("decor_buffers", {})
	for part: String in buffers:
		root.add_child(_multimesh(part, buffers[part], decor_colors))
	return root


## Adds views for up to `limit` of `uids` starting at `from`; returns the next index.
static func add_node_views(root: Node3D, world: WorldState, uids: PackedStringArray, from: int, limit: int) -> int:
	var i := from
	while i < uids.size() and i < from + limit:
		var st: ResourceNodeState = world.nodes.get(uids[i])
		i += 1
		if st == null:
			continue
		var view := ResourceNodeView.new()
		view.setup(st)
		root.add_child(view)
	return i


static func _terrain(data: Dictionary) -> MeshInstance3D:
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = data["verts"]
	arrays[Mesh.ARRAY_NORMAL] = data["normals"]
	arrays[Mesh.ARRAY_COLOR] = data["colors"]
	arrays[Mesh.ARRAY_INDEX] = data["idx"]
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, _terrain_material())
	var inst := MeshInstance3D.new()
	inst.name = "Terrain"
	inst.mesh = mesh
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return inst


static var _terrain_mat: ShaderMaterial
static var _water_mat: ShaderMaterial
## Wind sway per decor part (data/visuals.json "wind"); set by the streamer.
static var wind: Dictionary = {}
## Local height that stays still when a decor mesh sways (meshes are centred).
const DECOR_PIVOT := {"oak_crown": -1.2, "bush": -0.4, "fern": -0.2, "reed": -0.55, "flower": -0.5, "snow_pine": -1.4}


static var _uv_origin := Vector2.ZERO


## Moves the shaders' texture origin near the player (see EnvTextures.origin_for).
static func set_uv_origin(o: Vector2) -> void:
	if o == _uv_origin and _terrain_mat != null:
		return
	_uv_origin = o
	_terrain_material().set_shader_parameter("uv_origin", o)
	if _water_mat:
		_water_mat.set_shader_parameter("uv_origin", o)


static func _terrain_material() -> ShaderMaterial:
	if _terrain_mat == null:
		_terrain_mat = ShaderMaterial.new()
		_terrain_mat.shader = preload("res://world/environment/terrain.gdshader")
		_terrain_mat.set_shader_parameter("noise_tex", EnvTextures.noise())
	return _terrain_mat


static func _water(rect: Rect2) -> MeshInstance3D:
	if _water_mat == null:
		_water_mat = ShaderMaterial.new()
		_water_mat.shader = preload("res://world/environment/water.gdshader")
		_water_mat.set_shader_parameter("noise_tex", EnvTextures.noise())
		_water_mat.set_shader_parameter("normal_tex", EnvTextures.normal())
		_water_mat.set_shader_parameter("uv_origin", _uv_origin)
	var plane := PlaneMesh.new()
	plane.size = rect.size
	plane.material = _water_mat
	var inst := MeshInstance3D.new()
	inst.name = "Water"
	inst.mesh = plane
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	inst.position = Vector3(rect.get_center().x, WorldMap.WATER_LEVEL, rect.get_center().y)
	return inst


static func _multimesh(kind: String, buffer: PackedFloat32Array, decor_colors: Dictionary) -> MultiMeshInstance3D:
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	mm.mesh = _decor_mesh(kind, Color.from_string(str(decor_colors.get(kind, "6a8a4a")), Color.OLIVE_DRAB))
	mm.instance_count = buffer.size() / 12
	mm.buffer = buffer
	var inst := MultiMeshInstance3D.new()
	inst.name = "Decor_" + kind
	inst.multimesh = mm
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF if kind in ["grass", "flower", "pebble", "fern", "reed", "oak_trunk"] else GeometryInstance3D.SHADOW_CASTING_SETTING_ON
	# No visibility range: it applies to the whole multimesh (a 160 m sector), so
	# decor would pop in and out as a block; far sectors are unloaded anyway.
	return inst


## Shared greybox meshes for decor kinds.
static func _decor_mesh(kind: String, color: Color) -> Mesh:
	if _decor_meshes.has(kind):
		return _decor_meshes[kind]
	if kind == "grass":
		var gm := ShaderMaterial.new()
		gm.shader = preload("res://world/environment/grass.gdshader")
		gm.set_shader_parameter("use_instance_color", false)
		gm.set_shader_parameter("fallback_color", color)
		gm.set_shader_parameter("wind", float(wind.get("grass", 0.12)))
		var clump := GrassField.clump_mesh(0.55)
		clump.surface_set_material(0, gm)
		_decor_meshes[kind] = clump
		return clump
	var mat: Material
	if DECOR_PIVOT.has(kind):
		var sm := ShaderMaterial.new()
		sm.shader = preload("res://world/environment/decor.gdshader")
		sm.set_shader_parameter("albedo", color)
		sm.set_shader_parameter("sway", float(wind.get(kind, 0.05)))
		sm.set_shader_parameter("pivot_y", float(DECOR_PIVOT[kind]))
		mat = sm
	else:
		var st := StandardMaterial3D.new()
		st.albedo_color = color
		st.roughness = 1.0
		mat = st
	var mesh: PrimitiveMesh
	match kind:
		"fern":
			var m := PrismMesh.new()
			m.size = Vector3(0.6, 0.4, 0.5)
			mesh = m
		"bush", "dry_bush":
			var m := SphereMesh.new()
			m.radius = 0.55 if kind == "bush" else 0.4
			m.height = 0.8 if kind == "bush" else 0.55
			m.radial_segments = 8
			m.rings = 4
			mesh = m
		"flower":
			var m := SphereMesh.new()
			m.radius = 0.09
			m.height = 0.18
			m.radial_segments = 6
			m.rings = 3
			mesh = m
		"oak_trunk", "dead_tree":
			var m := CylinderMesh.new()
			m.top_radius = 0.18 if kind == "oak_trunk" else 0.1
			m.bottom_radius = 0.28 if kind == "oak_trunk" else 0.18
			m.height = 2.2 if kind == "oak_trunk" else 2.6
			m.radial_segments = 6
			m.rings = 1
			mesh = m
		"oak_crown":
			var m := SphereMesh.new()
			m.radius = 1.5
			m.height = 2.4
			m.radial_segments = 8
			m.rings = 4
			mesh = m
		"pebble":
			var m := BoxMesh.new()
			m.size = Vector3(0.5, 0.25, 0.4)
			mesh = m
		"snow_pine":
			var m := CylinderMesh.new()
			m.top_radius = 0.0
			m.bottom_radius = 0.9
			m.height = 2.8
			m.radial_segments = 6
			mesh = m
		"reed":
			var m := CylinderMesh.new()
			m.top_radius = 0.03
			m.bottom_radius = 0.05
			m.height = 1.1
			m.radial_segments = 4
			mesh = m
		"cactus":
			var m := CapsuleMesh.new()
			m.radius = 0.25
			m.height = 1.6
			m.radial_segments = 6
			mesh = m
		_:
			var m := BoxMesh.new()
			m.size = Vector3(0.3, 0.3, 0.3)
			mesh = m
	mesh.material = mat
	_decor_meshes[kind] = mesh
	return mesh
