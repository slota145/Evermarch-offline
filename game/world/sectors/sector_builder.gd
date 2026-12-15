class_name SectorBuilder
extends RefCounted
## Builds one sector's 3D content. `compute()` is pure (heights, colours, decor
## spots) and runs on a worker thread; `build()` turns its result into nodes on the
## main thread: terrain mesh, water, decor (multimeshes) and resource node views.

## Terrain vertex spacing (metres): fine enough for crisp cliff edges.
const STEP := 1.25
## Ground colours are worked out on a coarser grid and blended in between.
const COLOR_STEP := 2.5
## Baked ambient occlusion (G3, `_bake_ao`): distances in terrain steps sampled in
## each direction for the horizon, how dark a hollow / the foot of a wall gets, how far contact shade
## reaches (× the object's radius) and how dark it is next to the object.
const AO_REACH: Array[int] = [1, 2, 4]
const AO_DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1),
	Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]
const AO_HOLLOW := 1.3
const AO_CONTACT_REACH := 2.4
const AO_CONTACT := 0.5
const AO_MIN := 0.35
const AO_CONTACT_MAX_R := 1.8
## Slopes steeper than this turn to rock (cliff faces).
const ROCK_SLOPE := Vector2(0.55, 1.0)
const CLIFF := Color("8f8470")
## Ground under big rock formations and stone / ore deposits.
const ROCKY_GROUND := Color("77736b")
## Tint of the soft ground under clusters of plants.
const SOIL := Color("5a4630")
const MUD := Color("7a6a48")
const ROAD := Color("7d6644")
## Ground detail textures (terrain shader layers), in the order of the weights
## stored per vertex (CUSTOM0 = first four, CUSTOM1 = the rest).
const GROUND_LAYERS: Array[String] = ["grass", "path", "rock", "sand", "clay", "snow", "mud", "moss"]
const LAYER_ROCK := 2
## Water looks by biome (world.json biome "water_look"): the weight goes into one colour
## channel of the water mesh, plain water is what remains.
const WATER_TYPES := {"ice": Color(1, 0, 0), "swamp": Color(0, 1, 0), "oasis": Color(0, 0, 1)}
## Cells per side of a sector's water mesh (types blend across biome borders).
const WATER_GRID := 8
## Height of a cliff wall model (tools/models/gen_rocks.py): one plateau level.
const CLIFF_MODEL_HEIGHT := 3.0
## Grid cells a blocked cliff slope looks around for the plateau it is lifted to
## (cliffs are 3.5 m wide).
const CLIFF_LIFT := 3
## A blocked point lies in a cliff band between two levels when walkable ground near
## it differs by at least CLIFF_BAND_RISE (m) and the point is between the two
## (give or take the margin).
const CLIFF_BAND_RISE := 1.0
const CLIFF_BAND_MARGIN := 0.3
## Height (m) of the collision cylinders of solid decor (trees, boulders).
const SOLID_HEIGHT := 3.0
## Collision box of a cliff wall segment: how far (m) it reaches in front of the
## wall line (the stones) and behind it, and its height.
const WALL_SOLID_FRONT := 0.9
const WALL_SOLID_BACK := 0.6
const WALL_SOLID_HEIGHT := 9.0
## Wall segments: the length of cliff (m) a model covers unscaled, the longest it may
## be stretched to, and the smallest drop that gets one.
const CLIFF_PITCH := 3.75
const CLIFF_MAX_PITCH := 5.0
## Narrow models: the length they cover unscaled, and runs shorter than this use them.
const CLIFF_SMALL_PITCH := 1.25
const CLIFF_SMALL_BELOW := 2.3
## Wall instances of a sector are grouped in this many chunks per side (culling).
const CLIFF_CHUNKS := 4
## A run of wall reaches this far (m) past its ends, so walls close at corners.
const CLIFF_END := 0.1
const CLIFF_MIN_RISE := 1.5
## How far (m) the top edge of a cliff is pulled towards the drop (models expect
## the turf to start STEP - this = 0.75 m behind their face).
const CLIFF_EDGE_SHIFT := 0.5
const WATER := Color(0.22, 0.42, 0.62, 0.82)
const ZONE_MIX := {&"blue": 0.03, &"yellow": 0.06, &"red": 0.08, &"black": 0.32}
const DECOR_MAX := 600
## Bucket size (m) for the rocky ground patches of a chunk.
const PATCH_CELL := 8.0
## Half width (m) of a road's worn band: road-side decor starts here.
const ROAD_EDGE := 2.6
## Decor kinds with at least DECOR_SPLIT_MIN pieces in a chunk are drawn in
## DECOR_CELLS x DECOR_CELLS groups (culled separately).
const DECOR_CELLS := 4
const DECOR_SPLIT_MIN := 40
## Decor meshes are centred: lift each kind so it stands on the ground.
## Decor kinds drawn as several meshes (same transforms).
const DECOR_PARTS := {"oak": ["oak_trunk", "oak_crown"], "dead_tree": ["dead_tree"]}
const DECOR_LIFT := {"oak_trunk": 1.1, "oak_crown": 3.0, "dead_tree": 1.3, "grass": 0.0, "fern": 0.18, "flower": 0.25, "snow_pine": 1.35, "reed": 0.5,
	"cactus": 0.75, "bush": 0.22, "dry_bush": 0.12, "pebble": 0.06}

static var _decor_meshes: Dictionary = {}
## Decor kinds drawn with imported models (data/visuals.json "decor_models"):
## {kind: {models: [path under res://assets/nature/], scale, lift, sway, shadow,
## water, tint}}. Several models split the kind into parts "kind#i". Set before
## the streamer starts; only read afterwards (worker threads).
static var decor_models: Dictionary = {}
## Fence runs along roads (data/visuals.json "fence_runs"); each biome's "fences" in
## world.json says which decor kind and how often. Set before the streamer starts.
static var fence_runs: Dictionary = {}
## Signposts at road junctions and where roads leave cities (data/visuals.json "signposts").
static var signposts: Dictionary = {}
## Props of monster camps (data/visuals.json "camp_looks") and the camps themselves:
## [{monster, pos}], wild ones and those around cities. Set before the streamer starts.
static var camp_looks: Dictionary = {}
static var camps: Array[Dictionary] = []
static var ruin_sites: Dictionary = {} # visuals.json ruin_sites
static var road_wagons: Dictionary = {} # visuals.json road_wagons
## How small decor gathers (visuals.json "decor_layout"): per kind {group: [min, max] pieces
## per spot, spread (m), near: anchor kinds (road, cliff, water, tree, rock), near_share,
## near_dist: [min, max] metres from the anchor's edge}. Kinds without an entry scatter.
static var decor_layout: Dictionary = {}
const MODEL_ROOT := "res://assets/nature/"


## "rock#2" -> "rock".
static func base_kind(part: String) -> String:
	var plain := part.get_slice("@", 0)
	var i := plain.find("#")
	return plain if i < 0 else plain.substr(0, i)


## Pure: everything needed to build sector `s` (safe on a worker thread).
## What the simulation placed in chunk `s` that shapes its looks: big rock formations
## ("sites": x, z, yaw, model, scale) and rocky ground patches ("ground": x, z, radius).
static func chunk_extras(world: WorldState, s: Vector2i) -> Dictionary:
	var trees := PackedVector3Array() # x, trunk radius, z
	var rocks := PackedVector3Array()
	for uid: String in world.chunk_nodes.get(s, PackedStringArray()):
		var st: ResourceNodeState = world.nodes.get(uid)
		if st == null:
			continue
		var kind := String(st.def.id).get_slice("_t", 0)
		if kind == "tree":
			trees.append(Vector3(st.position.x, 0.7, st.position.z))
		elif kind == "rock" or kind == "ore":
			rocks.append(Vector3(st.position.x, 0.9, st.position.z))
	var sites: PackedFloat32Array = world.rock_sites.get(s, PackedFloat32Array())
	for k in range(0, sites.size(), 5):
		rocks.append(Vector3(sites[k], 2.6 * sites[k + 4], sites[k + 1]))
	return {"sites": sites, "ground": world.rock_ground.get(s, PackedFloat32Array()), "trees": trees, "rocks": rocks,
		"soil": world.soil_ground.get(s, PackedFloat32Array())}


## Patches (x, z, radius triples) bucketed by PATCH_CELL cells of the chunk at `origin`.
static func _patch_cells(patches: PackedFloat32Array, origin: Vector2) -> Dictionary:
	var cells := {}
	for k in range(0, patches.size(), 3):
		var r := patches[k + 2]
		for cz in range(maxi(0, int((patches[k + 1] - r - origin.y) / PATCH_CELL)), int((patches[k + 1] + r - origin.y) / PATCH_CELL) + 1):
			for cx in range(maxi(0, int((patches[k] - r - origin.x) / PATCH_CELL)), int((patches[k] + r - origin.x) / PATCH_CELL) + 1):
				var in_cell: PackedInt32Array = cells.get(cz * 1024 + cx, PackedInt32Array())
				in_cell.append(k)
				cells[cz * 1024 + cx] = in_cell
	return cells


## Rocky ground (0-1) at a point from the patches bucketed in `cells` (ragged edges).
static func _patch_weight(map: WorldMap, ground: PackedFloat32Array, cells: Dictionary, origin: Vector2, x: float, z: float) -> float:
	var key := int((z - origin.y) / PATCH_CELL) * 1024 + int((x - origin.x) / PATCH_CELL)
	if not cells.has(key):
		return 0.0
	var best := 0.0
	for k: int in cells[key]:
		var r := ground[k + 2]
		var d := Vector2(x - ground[k], z - ground[k + 1]).length()
		if d < r:
			best = maxf(best, 1.0 - smoothstep(r * 0.45, r, d + map.patch_noise(x * 2.3, z * 2.3) * r * 0.3))
	return best


static func compute(map: WorldMap, zones: ZoneMap, s: Vector2i, decor_colors: Dictionary, seed_value: int, extras: Dictionary = {}) -> Dictionary:
	var rect := map.chunk_rect(s)
	var ground: PackedFloat32Array = extras.get("ground", PackedFloat32Array())
	var sites: PackedFloat32Array = extras.get("sites", PackedFloat32Array())
	var patch_cells := _patch_cells(ground, rect.position)
	var soil: PackedFloat32Array = extras.get("soil", PackedFloat32Array())
	var soil_cells := _patch_cells(soil, rect.position)
	var n := int(map.chunk_size / STEP) + 1
	var heights := PackedFloat32Array()
	var colors := PackedColorArray()
	heights.resize(n * n)
	colors.resize(n * n)
	var water := false
	var wet := PackedByteArray()
	wet.resize(n * n)
	var rocky := PackedFloat32Array()
	rocky.resize(n * n)
	# Sampled with a margin: cliffs are shaped from their neighbourhood below, and
	# neighbouring sectors must agree on the shared edge.
	var m := n + 2 * CLIFF_LIFT
	var ext := PackedFloat32Array()
	var ext_kind := PackedByteArray() # 0 = walkable ground, 1 = blocked (cliff, mountain), 2 = water
	ext.resize(m * m)
	ext_kind.resize(m * m)
	for j in m:
		for i in m:
			var smp := map.sample(rect.position.x + (i - CLIFF_LIFT) * STEP, rect.position.y + (j - CLIFF_LIFT) * STEP)
			ext[j * m + i] = smp.x
			ext_kind[j * m + i] = 2 if smp.z > 0.15 else (1 if smp.y >= 0.5 else 0)
			if i < CLIFF_LIFT or j < CLIFF_LIFT or i >= n + CLIFF_LIFT or j >= n + CLIFF_LIFT:
				continue
			var k := (j - CLIFF_LIFT) * n + i - CLIFF_LIFT
			heights[k] = smp.x
			if smp.z > 0.5:
				water = true
			wet[k] = 1 if smp.z > 0.15 else 0
			rocky[k] = smp.y
	# Cliffs as walls, exactly where the simulation blocks the way (so every wall is a
	# real barrier): ground the player cannot stand on is drawn as a vertical step.
	# Between two walkable levels the step runs down the middle of the blocked band
	# (upper half joins the plateau above, lower half the ground below); a mountain's
	# flank rises as a wall at its foot. Only looks: the simulation keeps its slopes.
	for j in n:
		for i in n:
			if ext_kind[(j + CLIFF_LIFT) * m + i + CLIFF_LIFT] != 1:
				continue
			var h := heights[j * n + i]
			var top := h
			var low := INF
			var high := -INF
			var nearest := INF
			for dj in range(0, 2 * CLIFF_LIFT + 1):
				for di in range(0, 2 * CLIFF_LIFT + 1):
					var e := (j + dj) * m + i + di
					if ext_kind[e] == 2:
						continue
					top = maxf(top, ext[e])
					if ext_kind[e] == 0:
						low = minf(low, ext[e])
						high = maxf(high, ext[e])
						if absf(ext[e] - h) < absf(nearest - h):
							nearest = ext[e]
			var c := (j + CLIFF_LIFT) * m + i + CLIFF_LIFT
			if high - low >= CLIFF_BAND_RISE and h <= high + CLIFF_BAND_MARGIN and h >= low - CLIFF_BAND_MARGIN:
				# Joins the walkable level closest to it in height (with several levels
				# around, not the highest one: that made thin, hollow walls).
				heights[j * n + i] = nearest
				rocky[j * n + i] = 0.0 # the ground of the level it joined, not a rock face
			elif (ext_kind[c - 1] == 0 and ext_kind[c + 1] == 0) or (ext_kind[c - m] == 0 and ext_kind[c + m] == 0):
				pass # a lone blocked point between walkable ground stays a bump, not a spike
			else:
				heights[j * n + i] = top
	var cn := int(map.chunk_size / COLOR_STEP) + 1
	var coarse := PackedColorArray()
	coarse.resize(cn * cn)
	var lc := GROUND_LAYERS.size()
	var coarse_layers := PackedFloat32Array()
	coarse_layers.resize(cn * cn * lc)
	for j in cn:
		for i in cn:
			var x := rect.position.x + i * COLOR_STEP
			var z := rect.position.y + j * COLOR_STEP
			var smp := map.sample(x, z)
			coarse[j * cn + i] = _color(map, zones, x, z, smp)
			_layers(map, x, z, smp, coarse_layers, (j * cn + i) * lc)
	var ratio := COLOR_STEP / STEP
	var layers0 := PackedFloat32Array()
	var layers1 := PackedFloat32Array()
	layers0.resize(n * n * 4)
	layers1.resize(n * n * 4)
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
			var rock := 0.0
			if wet[j * n + i] == 0:
				var h := heights[j * n + i]
				var hx := heights[j * n + mini(i + 1, n - 1)] - heights[j * n + maxi(i - 1, 0)]
				var hz := heights[mini(j + 1, n - 1) * n + i] - heights[maxi(j - 1, 0) * n + i]
				var slope := Vector2(hx, hz).length() / (2.0 * STEP)
				# The top edge of a cliff keeps the plateau's ground up to the drop.
				var low := minf(minf(heights[j * n + mini(i + 1, n - 1)], heights[j * n + maxi(i - 1, 0)]),
					minf(heights[mini(j + 1, n - 1) * n + i], heights[maxi(j - 1, 0) * n + i]))
				var high := maxf(maxf(heights[j * n + mini(i + 1, n - 1)], heights[j * n + maxi(i - 1, 0)]),
					maxf(heights[mini(j + 1, n - 1) * n + i], heights[maxi(j - 1, 0) * n + i]))
				if h - low >= CLIFF_MIN_RISE and high - h < CLIFF_MIN_RISE:
					slope = 0.0
				rock = maxf(smoothstep(ROCK_SLOPE.x, ROCK_SLOPE.y, slope), smoothstep(0.2, 0.6, rocky[j * n + i]))
				if rock > 0.0:
					c = c.lerp(CLIFF.darkened(0.08 * fposmod(h, 3.0)), rock * 0.85)
				if not soil_cells.is_empty():
					# Soft, darker ground under clusters of plants (fiber, herbs).
					var soft := _patch_weight(map, soil, soil_cells, rect.position, rect.position.x + i * STEP, rect.position.y + j * STEP)
					if soft > 0.0:
						c = c.lerp(c.darkened(0.25).lerp(SOIL, 0.35), soft * 0.75)
				if not patch_cells.is_empty():
					# Bare stone under big rocks and deposits.
					var bare := _patch_weight(map, ground, patch_cells, rect.position, rect.position.x + i * STEP, rect.position.y + j * STEP)
					if bare > 0.0:
						c = c.lerp(ROCKY_GROUND, bare * 0.9)
						rock = maxf(rock, bare)
			colors[j * n + i] = c
			var a := (cj * cn + ci) * lc
			var b := a + cn * lc
			var keep := 1.0 - rock * 0.85
			for l in lc:
				var w := lerpf(lerpf(coarse_layers[a + l], coarse_layers[a + lc + l], tx),
					lerpf(coarse_layers[b + l], coarse_layers[b + lc + l], tx), tz) * keep
				if l == LAYER_ROCK:
					w += rock * 0.85
				if l < 4:
					layers0[(j * n + i) * 4 + l] = w
				else:
					layers1[(j * n + i) * 4 + l - 4] = w
	# Decor spots: {type: [Transform3D]}
	var decor := {}
	var biome := map.biome_of_sector(map.sector_of_chunk(s))
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "decor", s.x, s.y])
	var wanted: Dictionary = biome.get("decor", {})
	var solids := PackedFloat32Array() # decor the player bumps into: x, y, z, radius
	var wall_solids := PackedFloat32Array() # cliff wall segments: x, y, z, yaw, length
	var feet: Array[PackedFloat32Array] = []
	var feet_done := false
	var anchors := {"tree": extras.get("trees", PackedVector3Array()), "rock": extras.get("rocks", PackedVector3Array())}
	for kind: String in wanted:
		var model: Dictionary = decor_models.get(kind, {})
		var variants := maxi(1, (model.get("models", []) as Array).size())
		var on_water := bool(model.get("water", false))
		var on_shore := bool(model.get("shore", false))
		var model_scale := float(model.get("scale", 1.0))
		var solid_radius := float(model.get("collide", 0.0))
		var lists: Array = []
		for v in variants:
			lists.append([] as Array[Transform3D])
		var count := mini(int(wanted[kind]), DECOR_MAX)
		# Shore / water spots are rare: more tries, the same count at most.
		var placed := 0
		if bool(model.get("cliff", false)):
			# Cliff rocks: at the feet of cliffs, backs against the wall.
			if not feet_done:
				feet = _cliff_feet(heights, wet, n, rect.position)
				feet_done = true
			var order := range(feet.size())
			for k in order.size(): # seeded shuffle
				var o := rng.randi_range(k, order.size() - 1)
				var tmp: int = order[k]
				order[k] = order[o]
				order[o] = tmp
			for k: int in order:
				if placed >= int(wanted[kind]): # walls have their own, higher limit
					break
				var f := Vector4(feet[k][0], feet[k][1], feet[k][2], feet[k][3])
				var p := Vector3(f.x, 0, f.y)
				# Every cliff of the sector gets a wall, also where another biome reaches in.
				if map.road_distance(Vector2(f.x, f.y)) < 4.0 or map.city_distance(p) < 30.0 or map.city_gap(p) < 2.0:
					continue
				# A wall is a barrier: none on steep ground the player can still walk
				# (ramps), where it would be walked through.
				var back := Vector3(-sin(f.z), 0, -cos(f.z))
				var passable := true
				for q in range(-1, 5):
					if not map.is_walkable(p + back * q * 0.6):
						passable = false
						break
				if passable:
					continue
				# Short runs (corners, steps of diagonal edges) take the narrow, cheap models:
				# the last `cliff_small` of the kind's list.
				var pitch := feet[k][4]
				var big := maxi(1, variants - int(model.get("cliff_small", 0)))
				var small := big < variants and pitch < CLIFF_SMALL_BELOW
				# One wall segment per spot: stretched to the wall's height, no random turn
				# (segments tile side by side).
				var basis := Basis(Vector3.UP, f.z).scaled(Vector3(model_scale * pitch / (CLIFF_SMALL_PITCH if small else CLIFF_PITCH), clampf(f.w / CLIFF_MODEL_HEIGHT, 0.45, 2.4), model_scale))
				var pick := (big + rng.randi() % (variants - big)) if small else rng.randi() % big
				# Walls are many and heavy: kept in CLIFF_CHUNKS x CLIFF_CHUNKS groups per
				# sector, so the ones off screen are culled.
				var cell := map.chunk_size / CLIFF_CHUNKS
				var chunk := clampi(int((f.y - rect.position.y) / cell), 0, CLIFF_CHUNKS - 1) * CLIFF_CHUNKS \
					+ clampi(int((f.x - rect.position.x) / cell), 0, CLIFF_CHUNKS - 1)
				var key := "%s#%d@%d" % [kind, pick, chunk]
				if not decor.has(key):
					decor[key] = [] as Array[Transform3D]
				(decor[key] as Array).append(Transform3D(basis, Vector3(f.x, feet[k][5] - 0.05, f.y)))
				wall_solids.append_array([f.x, feet[k][5], f.y, f.z, pitch])
				placed += 1
			count = 0
		var layout: Dictionary = decor_layout.get(kind, {})
		var group: Array = layout.get("group", [1, 1])
		var spread := float(layout.get("spread", 0.0))
		var near: Array = layout.get("near", [])
		var near_share := float(layout.get("near_share", 1.0))
		var near_dist: Array = layout.get("near_dist", [0.5, 3.0])
		if not near.is_empty() and not feet_done and near.has("cliff"):
			feet = _cliff_feet(heights, wet, n, rect.position)
			feet_done = true
		var centre := Vector2.ZERO
		var left_in_group := 0
		for k in count * (12 if on_water else 6 if on_shore else 3 if not near.is_empty() or group[1] > 1 else 1):
			if placed >= count:
				break
			var x: float
			var z: float
			if left_in_group > 0:
				# The rest of a group: around its centre, denser in the middle.
				left_in_group -= 1
				var a := rng.randf() * TAU
				var d := spread * sqrt(rng.randf())
				x = centre.x + cos(a) * d
				z = centre.y + sin(a) * d
				if not rect.has_point(Vector2(x, z)):
					continue
			else:
				var c := _decor_spot(map, rect, rng, near, near_share, near_dist, anchors, feet)
				x = c.x
				z = c.y
				centre = c
				left_in_group = rng.randi_range(int(group[0]), int(group[1])) - 1
			var p := Vector3(x, 0, z)
			var y := 0.0
			if on_water:
				# Floating (water lilies): open water a bit away from the shore.
				if not _water_around(map, x, z, 2.0) or map.city_distance(p) < 26.0 or map.city_gap(p) < 2.0:
					continue
				y = WorldMap.WATER_LEVEL + 0.02
			else:
				if not map.is_walkable(p) or map.road_distance(Vector2(x, z)) < 2.5 or map.city_distance(p) < 26.0 or map.city_gap(p) < 2.0:
					continue
				if on_shore and not _near_water(map, x, z, 3.0):
					continue
				y = map.height_at(x, z)
			if map.biome_id_at(p) != str(biome.get("id", "")):
				continue # keep decor true to the local biome near borders
			var in_rock := false
			for q in range(0, sites.size(), 5):
				if absf(sites[q] - x) < 6.0 and absf(sites[q + 1] - z) < 6.0:
					in_rock = true
					break
			if in_rock:
				continue
			var sc := rng.randf_range(0.75, 1.3) * model_scale
			var sy := 1.0 if on_water else rng.randf_range(0.85, 1.2)
			var basis := Basis(Vector3.UP, rng.randf() * TAU).scaled(Vector3(sc, sc * sy, sc))
			var v := rng.randi() % variants if variants > 1 else 0
			lists[v].append(Transform3D(basis, Vector3(x, y, z)))
			if solid_radius > 0.0:
				solids.append_array([x, y, z, solid_radius * sc / model_scale])
			placed += 1
		if bool(model.get("cliff", false)):
			continue # stored per chunk above
		if variants == 1:
			decor[kind] = lists[0]
		else:
			for v in variants:
				decor["%s#%d" % [kind, v]] = lists[v]
	# Big rock formations of the simulation (deposits sit around them).
	var site_kind := "big_rock"
	for kind: String in wanted:
		if kind.begins_with("big_rock"):
			site_kind = kind
	var site_model: Dictionary = decor_models.get(site_kind, {})
	var site_variants := maxi(1, (site_model.get("models", []) as Array).size())
	for q in range(0, sites.size(), 5):
		var size := sites[q + 4]
		var y := map.height_at(sites[q], sites[q + 1])
		_add_decor(decor, "%s#%d" % [site_kind, int(sites[q + 3]) % site_variants],
			Transform3D(Basis(Vector3.UP, sites[q + 2]).scaled(Vector3.ONE * size), Vector3(sites[q], y, sites[q + 1])))
		solids.append_array([sites[q], y, sites[q + 1], float(site_model.get("collide", 1.6)) * size])
	var fence_solids := PackedFloat32Array()
	_fences(map, rect, seed_value, decor, fence_solids)
	_signposts(map, rect, seed_value, decor, solids)
	var fires := PackedVector3Array()
	_camp_props(map, rect, seed_value, decor, solids, fence_solids, fires)
	_ruins(map, s, rect, seed_value, decor, solids)
	_wagons(map, rect, seed_value, decor, solids)
	_bake_ao(heights, colors, n, rect.position, solids, [anchors["tree"], anchors["rock"]])
	var water_types := PackedColorArray()
	if water:
		water_types.resize((WATER_GRID + 1) * (WATER_GRID + 1))
		var cell := map.chunk_size / WATER_GRID
		for j in WATER_GRID + 1:
			for i in WATER_GRID + 1:
				var wb := map.biome_at(Vector3(rect.position.x + i * cell, 0, rect.position.y + j * cell))
				water_types[j * (WATER_GRID + 1) + i] = WATER_TYPES.get(str(wb.get("water_look", "")), Color(0, 0, 0))
	var out := {"sector": s, "n": n, "water_types": water_types, "origin": rect.position, "heights": heights, "colors": colors,
		"layers0": layers0, "layers1": layers1, "water": water, "decor": decor, "solids": solids, "wall_solids": wall_solids,
		"fence_solids": fence_solids, "fires": fires}
	_mesh_arrays(out)
	# Plentiful decor in DECOR_CELLS x DECOR_CELLS groups per chunk: the camera sees a
	# small part of a chunk, and a multimesh is culled only as a whole.
	for kind: String in decor.keys():
		var all: Array = decor[kind]
		if kind.contains("@") or all.size() < DECOR_SPLIT_MIN:
			continue
		decor.erase(kind)
		var cell := map.chunk_size / DECOR_CELLS
		for tr: Transform3D in all:
			var g := clampi(int((tr.origin.z - rect.position.y) / cell), 0, DECOR_CELLS - 1) * DECOR_CELLS \
				+ clampi(int((tr.origin.x - rect.position.x) / cell), 0, DECOR_CELLS - 1)
			_add_decor(decor, "%s@%d" % [kind, g], tr)
	# Decor as ready MultiMesh buffers: {part: PackedFloat32Array}.
	var buffers := {}
	for kind: String in decor:
		var list: Array = decor[kind]
		if list.is_empty():
			continue
		var plain := kind.get_slice("@", 0)
		var group := kind.substr(plain.length())
		for part: String in DECOR_PARTS.get(plain, [plain]):
			buffers[part + group] = _decor_buffer(part, list)
	out["decor_buffers"] = buffers
	return out


## Ambient occlusion baked into the terrain (G3), in the vertex colours' alpha (1 =
## open, lower = darker): hollows and the feet of cliffs from the height field,
## and soft contact shade around trunks, rocks, deposits and props (`solids`: x, y, z,
## radius; `anchors`: x, radius, z). The terrain shader applies it (AO, uniform ao_strength).
static func _bake_ao(data_heights: PackedFloat32Array, colors: PackedColorArray, n: int, origin: Vector2,
		solids: PackedFloat32Array, anchors: Array) -> void:
	var ao := PackedFloat32Array()
	ao.resize(n * n)
	ao.fill(1.0)
	# Horizon in 8 directions on every second vertex (the rest interpolated): how high
	# the ground around rises, seen from here.
	for j in range(0, n, 2):
		for i in range(0, n, 2):
			var k := j * n + i
			var h := data_heights[k]
			var sum := 0.0
			for o: Vector2i in AO_DIRS:
				var top := 0.0
				var diag := 1.4142 if o.x != 0 and o.y != 0 else 1.0
				for d: int in AO_REACH:
					var ii := clampi(i + o.x * d, 0, n - 1)
					var jj := clampi(j + o.y * d, 0, n - 1)
					var rise := data_heights[jj * n + ii] - h
					if rise > 0.0:
						var run := float(d) * STEP * diag
						top = maxf(top, rise / sqrt(rise * rise + run * run)) # sine of the horizon angle
				sum += top
			ao[k] = 1.0 - AO_HOLLOW * sum / AO_DIRS.size()
	for j in n:
		for i in n:
			if i % 2 == 0 and j % 2 == 0:
				continue
			var i0 := i - i % 2
			var j0 := j - j % 2
			var i1 := mini(i0 + 2, n - 1) if i % 2 == 1 else i0
			var j1 := mini(j0 + 2, n - 1) if j % 2 == 1 else j0
			ao[j * n + i] = (ao[j0 * n + i0] + ao[j0 * n + i1] + ao[j1 * n + i0] + ao[j1 * n + i1]) * 0.25
	var spots: Array[Vector4] = []
	for q in range(0, solids.size(), 4):
		spots.append(Vector4(solids[q], solids[q + 1], solids[q + 2], solids[q + 3]))
	for list: PackedVector3Array in anchors:
		for a: Vector3 in list:
			spots.append(Vector4(a.x, 0.0, a.z, a.y))
	for s: Vector4 in spots:
		var r := minf(s.w, AO_CONTACT_MAX_R)
		var reach := r * AO_CONTACT_REACH + 0.6
		var i0 := maxi(0, int(floor((s.x - reach - origin.x) / STEP)))
		var i1 := mini(n - 1, int(ceil((s.x + reach - origin.x) / STEP)))
		var j0 := maxi(0, int(floor((s.z - reach - origin.y) / STEP)))
		var j1 := mini(n - 1, int(ceil((s.z + reach - origin.y) / STEP)))
		for j in range(j0, j1 + 1):
			for i in range(i0, i1 + 1):
				var dist := Vector2(origin.x + i * STEP - s.x, origin.y + j * STEP - s.z).length()
				if dist < reach:
					ao[j * n + i] *= lerpf(1.0 - AO_CONTACT, 1.0, smoothstep(r * 0.5, reach, dist))
	for k in n * n:
		colors[k].a = maxf(ao[k], AO_MIN)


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
			# The top edge of a cliff moves towards the drop: the face gets steep enough
			# to hide behind the wall models, and the turf reaches the rock's edge.
			# Not on the sector's border (neighbours must agree on shared vertices).
			if i > 0 and j > 0 and i < n - 1 and j < n - 1:
				var low := heights[k] - CLIFF_MIN_RISE
				verts[k].x += CLIFF_EDGE_SHIFT * (float(heights[k + 1] < low) - float(heights[k - 1] < low))
				verts[k].z += CLIFF_EDGE_SHIFT * (float(heights[k + n] < low) - float(heights[k - n] < low))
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
	var model: Dictionary = decor_models.get(base_kind(kind), {})
	var lift := float(model.get("lift", 0.0)) if not model.is_empty() else float(DECOR_LIFT.get(kind.get_slice("@", 0), 0.1))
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


## Cliff walls of a sector, read from its height grid (after slopes were lifted, a
## cliff is a drop between two neighbouring grid points): [x, z, yaw, rise, pitch, base].
## Every straight run of drop gets segments that cover it end to end (and a bit past,
## so walls meet at corners); `yaw` turns a model's back (-Z) to the
## wall, `rise` is the wall's height (m), `pitch` is the length of wall (m) the segment covers,
## `base` is the drawn ground's height at its foot.
static func _cliff_feet(heights: PackedFloat32Array, wet: PackedByteArray, n: int, origin: Vector2) -> Array[PackedFloat32Array]:
	var out: Array[PackedFloat32Array] = []
	const DIRS: Array[Vector2i] = [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1)]
	for d in DIRS:
		var up := d.y * n + d.x
		var yaw := atan2(-float(d.x), -float(d.y))
		# Grid lines the wall may run along. A border line belongs to the sector that
		# holds the wall's high side; a border cell to the sector it starts in.
		var first := 0 if d.x + d.y > 0 else 1
		for line in range(first, first + n - 1):
			var start := -1
			var level := 0
			var rise := INF
			var base := INF
			for t in range(0, n): # one past the end closes the last run
				var here := 0
				var r := 0.0
				if t < n - 1:
					var k := (t * n + line) if d.x != 0 else (line * n + t)
					r = heights[k + up] - heights[k]
					if r >= CLIFF_MIN_RISE and (wet.is_empty() or wet[k] == 0):
						here = maxi(1, roundi(r / 0.75)) # a run keeps one height: its wall never stands taller than the drop
				if here != level:
					if level != 0:
						var length := (t - start) * STEP + 2.0 * CLIFF_END
						var count := ceili(length / CLIFF_MAX_PITCH)
						var pitch := length / count
						for q in count:
							var along := (start - 0.5) * STEP - CLIFF_END + pitch * (q + 0.5)
							var px := origin.x + (line * STEP if d.x != 0 else along)
							var pz := origin.y + (along if d.x != 0 else line * STEP)
							out.append(PackedFloat32Array([px, pz, yaw, rise, pitch, base]))
					start = t
					level = here
					rise = INF
					base = INF
				if here != 0:
					rise = minf(rise, r)
					base = minf(base, heights[(t * n + line) if d.x != 0 else (line * n + t)])
	return out


## Ground texture weights at a point, written to `out[at ..]` (GROUND_LAYERS order):
## the biome's two layers in patches, then mud near water and the road on top.
static func _layers(map: WorldMap, x: float, z: float, smp: Vector3, out: PackedFloat32Array, at: int) -> void:
	var b := map.biome_at(Vector3(x, 0, z))
	var names: Array = b.get("layers", ["grass", "grass"])
	var bounds: Array = b.get("layer_mix", [0.3, 0.7])
	var t := smoothstep(float(bounds[0]), float(bounds[1]), clampf(map.patch_noise(x, z) * 0.8 + 0.5, 0.0, 1.0))
	var lc := GROUND_LAYERS.size()
	for l in lc:
		out[at + l] = 0.0
	out[at + maxi(GROUND_LAYERS.find(str(names[0])), 0)] += 1.0 - t
	out[at + maxi(GROUND_LAYERS.find(str(names[1])), 0)] += t
	var mud := smoothstep(0.15, 0.5, smp.z) if smp.z > 0.15 else 0.0
	var rd := map.road_distance(Vector2(x, z))
	var road := 1.0 - smoothstep(1.4, 3.2, rd) if rd < 3.2 else 0.0
	if mud > 0.0 or road > 0.0:
		var keep := (1.0 - mud) * (1.0 - road)
		for l in lc:
			out[at + l] *= keep
		out[at + GROUND_LAYERS.find("mud")] += mud * (1.0 - road)
		out[at + GROUND_LAYERS.find("path")] += road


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
	root.name = "Chunk_%d_%d" % [s.x, s.y]
	if not data.has("verts"):
		_mesh_arrays(data)
	root.add_child(_terrain(data))
	if data["water"]:
		root.add_child(_water(world.map.chunk_rect(s), data.get("water_types", PackedColorArray())))
	var buffers: Dictionary = data.get("decor_buffers", {})
	for part: String in buffers:
		root.add_child(_multimesh(part.get_slice("@", 0), buffers[part], decor_colors)) # "kind#variant@chunk"
	var solids: PackedFloat32Array = data.get("solids", PackedFloat32Array())
	var wall_solids: PackedFloat32Array = data.get("wall_solids", PackedFloat32Array())
	var fence_solids: PackedFloat32Array = data.get("fence_solids", PackedFloat32Array())
	if not solids.is_empty() or not wall_solids.is_empty() or not fence_solids.is_empty():
		root.add_child(_solids(solids, wall_solids, fence_solids))
	for p: Vector3 in data.get("fires", PackedVector3Array()):
		var fire := TorchFire.new()
		root.add_child(fire)
		fire.setup(0, false, FIRE_DRAW_DISTANCE, FIRE_SIZE)
		fire.position = p
	return root


## One static body for all solid things of a sector the player bumps into: upright
## cylinders for decor (tree trunks, boulders, cacti) and a box per cliff wall segment
## (the stones of a wall stand in front of the ground the simulation blocks).
## Shapes without nodes: there are hundreds.
static func _solids(solids: PackedFloat32Array, wall_solids: PackedFloat32Array,
		fence_solids: PackedFloat32Array = PackedFloat32Array()) -> StaticBody3D:
	var body := StaticBody3D.new()
	body.name = "DecorSolids"
	body.collision_layer = PhysicsLayers.WORLD
	body.collision_mask = 0
	var shapes := {} # radius (cm) -> CylinderShape3D, -length (cm) -> BoxShape3D
	for i in range(0, solids.size(), 4):
		var key := maxi(5, roundi(solids[i + 3] * 20.0) * 5)
		if not shapes.has(key):
			var shape := CylinderShape3D.new()
			shape.radius = key * 0.01
			shape.height = SOLID_HEIGHT
			shapes[key] = shape
		var owner := body.create_shape_owner(body)
		body.shape_owner_add_shape(owner, shapes[key])
		body.shape_owner_set_transform(owner, Transform3D(Basis.IDENTITY, Vector3(solids[i], solids[i + 1] + SOLID_HEIGHT * 0.5 - 0.5, solids[i + 2])))
	var depth := WALL_SOLID_FRONT + WALL_SOLID_BACK
	for i in range(0, wall_solids.size(), 5):
		var key := -maxi(25, ceili(wall_solids[i + 4] * 4.0) * 25)
		if not shapes.has(key):
			var box := BoxShape3D.new()
			box.size = Vector3(-key * 0.01 + 0.3, WALL_SOLID_HEIGHT, depth)
			shapes[key] = box
		var basis := Basis(Vector3.UP, wall_solids[i + 3])
		var centre := Vector3(wall_solids[i], wall_solids[i + 1] + WALL_SOLID_HEIGHT * 0.5 - 1.0, wall_solids[i + 2]) \
			+ basis.z * (WALL_SOLID_FRONT - depth * 0.5)
		var owner := body.create_shape_owner(body)
		body.shape_owner_add_shape(owner, shapes[key])
		body.shape_owner_set_transform(owner, Transform3D(basis, centre))
	# Fence pieces: a thin box along each piece (x, y, z, yaw, length).
	for i in range(0, fence_solids.size(), 5):
		var key := -100000 - roundi(fence_solids[i + 4] * 10.0)
		if not shapes.has(key):
			var fbox := BoxShape3D.new()
			fbox.size = Vector3(fence_solids[i + 4], FENCE_SOLID_HEIGHT, FENCE_SOLID_DEPTH)
			shapes[key] = fbox
		var owner := body.create_shape_owner(body)
		body.shape_owner_add_shape(owner, shapes[key])
		body.shape_owner_set_transform(owner, Transform3D(Basis(Vector3.UP, fence_solids[i + 3]),
			Vector3(fence_solids[i], fence_solids[i + 1] + FENCE_SOLID_HEIGHT * 0.5 - 0.3, fence_solids[i + 2])))
	return body


const FENCE_SOLID_HEIGHT := 1.6
const SIGN_MAX_TURN := PI * 0.25
const FENCE_SOLID_DEPTH := 0.35


## Fence runs along the roads of sector `rect` (pure, worker thread). Every straight
## stretch of road is cut into blocks of `block` metres; a seeded roll per block (not
## per sector, so neighbours agree) decides whether a run of `run` pieces stands there,
## on which side and how far in. Pieces are 2 m with a post at their start; a lone post
## closes the run. The kind's model list: straight, crooked, broken piece, lone post.
## A run is dropped whole when any post would stand off walkable ground, near water or
## a city, on another road, or the ground under a piece is too steep.
static func _fences(map: WorldMap, rect: Rect2, seed_value: int, decor: Dictionary, fence_solids: PackedFloat32Array) -> void:
	if fence_runs.is_empty():
		return
	var block := float(fence_runs.get("block", 40.0))
	var run: Array = fence_runs.get("run", [3, 7])
	var offset := float(fence_runs.get("offset", 3.8))
	var crooked := float(fence_runs.get("crooked", 0.2))
	var broken := float(fence_runs.get("broken", 0.1))
	var city_clear := float(fence_runs.get("city_clear", 34.0))
	var max_step := float(fence_runs.get("max_step", 0.7))
	var pitch := 2.0
	var area := rect.grow(block)
	var rng := RandomNumberGenerator.new()
	var roads := map.roads()
	for ri in roads.size():
		var line := roads[ri]
		for si in line.size() - 1:
			var a := line[si]
			var b := line[si + 1]
			var seg := Rect2(a, Vector2.ZERO).expand(b)
			if not seg.intersects(area):
				continue
			var length := a.distance_to(b)
			var dir := (b - a) / length
			for bi in int(length / block):
				rng.seed = hash([seed_value, "fence", ri, si, bi])
				var mid := a + dir * (bi + 0.5) * block
				var cfg: Dictionary = map.biome_at(Vector3(mid.x, 0, mid.y)).get("fences", {})
				if rng.randf() >= float(cfg.get("chance", 0.0)):
					continue
				var kind := str(cfg.get("kind", "fence"))
				var pieces := rng.randi_range(int(run[0]), int(run[1]))
				var side := 1.0 if rng.randf() < 0.5 else -1.0
				var off := offset + rng.randf_range(-0.3, 0.6)
				var start := bi * block + rng.randf_range(1.0, maxf(1.0, block - pieces * pitch - 1.0))
				var normal := Vector2(-dir.y, dir.x) * side
				var posts: Array[Vector3] = []
				var ok := true
				for k in pieces + 1:
					var q := a + dir * (start + k * pitch) + normal * off
					var p := Vector3(q.x, 0, q.y)
					if not map.is_walkable(p) or _near_water(map, q.x, q.y, 2.0) or map.city_distance(p) < city_clear \
							or map.road_distance(q) < off - 0.6 or _in_camp(q):
						ok = false
						break
					p.y = map.height_at(q.x, q.y)
					if not posts.is_empty() and absf(p.y - posts[-1].y) > max_step:
						ok = false
						break
					posts.append(p)
				if not ok:
					continue
				# Rails face the road (model +Z): walk the run from the end whose order makes
				# +Z point back to the road.
				var forward := Vector3(dir.x, 0, dir.y)
				if forward.cross(Vector3.UP).dot(Vector3(-normal.x, 0, -normal.y)) < 0.0:
					posts.reverse()
				for k in pieces:
					var p0 := posts[k]
					var p1 := posts[k + 1]
					var centre := (p0 + p1) * 0.5
					var pick := 0
					var roll := rng.randf()
					if roll < broken:
						pick = 2
					elif roll < broken + crooked:
						pick = 1
					if not rect.has_point(Vector2(centre.x, centre.z)):
						continue
					var half := (p1 - p0) * 0.5
					var flat := Vector3(half.x, 0, half.z)
					var basis := Basis(half, Vector3.UP, flat.cross(Vector3.UP).normalized())
					_add_decor(decor, "%s#%d" % [kind, pick], Transform3D(basis, centre - Vector3(0, 0.05, 0)))
					fence_solids.append_array([centre.x, centre.y, centre.z, atan2(-flat.z, flat.x), flat.length() * 2.0])
				var last := posts[pieces]
				if rect.has_point(Vector2(last.x, last.z)):
					_add_decor(decor, "%s#3" % kind, Transform3D(Basis(Vector3.UP, rng.randf() * 0.3), last - Vector3(0, 0.05, 0)))


## Signposts (pure, worker thread), from the road lines alone so every sector agrees:
## a crossroads sign (three arrows) beside each junction, in the widest gap between the
## roads, boards facing the junction; where a road leaves a city (`city_out` m from its
## centre) a one-board sign on one side, arrow pointing away from the city, and a lantern
## post on the other side, its arm over the road. The kind's models: single, single
## tilted, crossroads, lantern. Each biome may name its own kind (world.json "signs").
static func _signposts(map: WorldMap, rect: Rect2, seed_value: int, decor: Dictionary, solids: PackedFloat32Array) -> void:
	if signposts.is_empty():
		return
	var roads := map.roads()
	var offset := float(signposts.get("offset", 3.7))
	var gap := float(signposts.get("junction_offset", 4.6))
	var city_out := float(signposts.get("city_out", 44.0))
	var radius := float(signposts.get("collide", 0.22))
	var rng := RandomNumberGenerator.new()
	for ri in roads.size():
		var line := roads[ri]
		for end in [0, line.size() - 1]:
			var e: Vector2 = line[end]
			var next: Vector2 = line[1] if end == 0 else line[line.size() - 2]
			var forward := (next - e).normalized()
			rng.seed = hash([seed_value, "sign", ri, end])
			# A junction: the end lies on another road.
			var dirs: Array[Vector2] = [forward]
			for rj in roads.size():
				if rj == ri:
					continue
				var other := roads[rj]
				for k in other.size() - 1:
					var c := Geometry2D.get_closest_point_to_segment(e, other[k], other[k + 1])
					if c.distance_to(e) > 1.0:
						continue
					for v: Vector2 in [other[k], other[k + 1]]:
						if v.distance_to(e) > 1.0:
							dirs.append((v - e).normalized())
			if dirs.size() > 1:
				if ri > 0 and _junction_seen(roads, ri, e):
					continue # one sign per junction: the first road ending there places it
				var angles: Array[float] = []
				for d in dirs:
					angles.append(atan2(d.y, d.x))
				angles.sort()
				var best := 0.0
				var at := 0.0
				for k in angles.size():
					var a0 := angles[k]
					var a1 := angles[(k + 1) % angles.size()] + (TAU if k == angles.size() - 1 else 0.0)
					if a1 - a0 > best:
						best = a1 - a0
						at = (a0 + a1) * 0.5
				var out := Vector2(cos(at), sin(at))
				_place_sign(map, rect, decor, solids, radius, e + out * gap, Vector2(-out.y, out.x), 2) # boards face the junction
				continue
			# A city exit: walk out along the road to `city_out` from the city.
			if map.city_distance(Vector3(e.x, 0, e.y)) > city_out:
				continue
			var pts := line if end == 0 else _reversed(line)
			var q := Vector2.INF
			for k in pts.size() - 1:
				var dir := (pts[k + 1] - pts[k]).normalized()
				var t := 0.0
				while t < pts[k].distance_to(pts[k + 1]) and q == Vector2.INF:
					var c := pts[k] + dir * t
					if map.city_distance(Vector3(c.x, 0, c.y)) >= city_out:
						q = c
						forward = dir
					t += 1.0
				if q != Vector2.INF:
					break
			if q == Vector2.INF:
				continue
			# The boards' front (left of `forward`) looks at the road, the arrow away from the
			# city; the lantern opposite, its arm reaching over the road.
			var left := Vector2(-forward.y, forward.x)
			_place_sign(map, rect, decor, solids, radius, q - left * offset, forward, rng.randi() % 2)
			_place_sign(map, rect, decor, solids, radius, q + left * offset, -left, 3)


## One signpost of model `pick` at `q`: model X (the arrow) along `forward`, so the front
## of the boards (model +Z) looks to the left of `forward`.
static func _place_sign(map: WorldMap, rect: Rect2, decor: Dictionary, solids: PackedFloat32Array, radius: float,
		q: Vector2, forward: Vector2, pick: int) -> void:
	if not rect.has_point(q):
		return
	var p := Vector3(q.x, 0, q.y)
	if not map.is_walkable(p):
		return
	p.y = map.height_at(q.x, q.y) - 0.04
	if pick <= 2:
		# Boards read only face-on and the camera looks north: keep them within
		# SIGN_MAX_TURN of east-west, arrows still pointing east or west as asked.
		var a := atan2(forward.y, forward.x)
		var base := 0.0 if absf(a) <= PI * 0.5 else PI
		a = base + clampf(wrapf(a - base, -PI, PI), -SIGN_MAX_TURN, SIGN_MAX_TURN)
		forward = Vector2(cos(a), sin(a))
	var x := Vector3(forward.x, 0, forward.y).normalized()
	var z := x.cross(Vector3.UP)
	var kind := str(map.biome_at(p).get("signs", "signpost"))
	_add_decor(decor, "%s#%d" % [kind, pick], Transform3D(Basis(x, Vector3.UP, z), p))
	solids.append_array([p.x, p.y, p.z, radius])


static func _reversed(line: PackedVector2Array) -> PackedVector2Array:
	var out := line.duplicate()
	out.reverse()
	return out


## True when road `ri`'s junction at `e` is also an end of an earlier road.
static func _junction_seen(roads: Array[PackedVector2Array], ri: int, e: Vector2) -> bool:
	for rj in ri:
		var line := roads[rj]
		if line[0].distance_to(e) < 1.0 or line[line.size() - 1].distance_to(e) < 1.0:
			return true
	return false


const FIRE_SIZE := 3.2
const FIRE_DRAW_DISTANCE := 70.0


## Props of the monster camps in `rect` (pure, worker thread). camp_looks.monsters names a
## layout per monster; a layout has `pieces` ({kind, model, r: [min, max] m from the camp,
## count: [min, max], face: "center" (model +Z towards the camp) / "out" / "random",
## collide: radius, fire: [x, y, z] offset of a flame}) and an optional `wall` ring
## ({kind, models, end, r, arc (degrees), banner}): palisade segments on a circle, open
## on one side, an end piece at both ends and a banner by the opening. Seeded per camp,
## so every sector agrees; pieces off walkable ground are left out. In snow the kind
## "<kind>_snow" is used when it exists.
const CAMP_ROAD_CLEAR := 2.6 # camp props and palisades keep off roads (m)


static func _camp_props(map: WorldMap, rect: Rect2, seed_value: int, decor: Dictionary, solids: PackedFloat32Array,
		box_solids: PackedFloat32Array, fires: PackedVector3Array) -> void:
	if camp_looks.is_empty() or camps.is_empty():
		return
	var looks: Dictionary = camp_looks.get("monsters", {})
	var layouts: Dictionary = camp_looks.get("layouts", {})
	var area := rect.grow(20.0)
	var rng := RandomNumberGenerator.new()
	for camp: Dictionary in camps:
		var c: Vector3 = camp["pos"]
		if not area.has_point(Vector2(c.x, c.z)):
			continue
		var layout: Dictionary = layouts.get(str(looks.get(str(camp["monster"]), "")), {})
		if layout.is_empty():
			continue
		rng.seed = hash([seed_value, "camp", roundi(c.x), roundi(c.z)])
		var snow := str(map.biome_at(c).get("id", "")) == "snow"
		_scatter_pieces(map, rect, rng, c, layout.get("pieces", []), "", decor, solids, fires, snow)
		var wall: Dictionary = layout.get("wall", {})
		if wall.is_empty():
			continue
		var wr := float(wall.get("r", 11.0))
		var arc := deg_to_rad(float(wall.get("arc", 250.0)))
		var pitch := float(wall.get("pitch", 3.0))
		var steps := int(arc * wr / pitch)
		var open_at := rng.randf() * TAU # middle of the opening
		# A camp by a road opens towards it.
		var best_road := INF
		for k in 16:
			var a := TAU * k / 16.0
			var rd := map.road_distance(Vector2(c.x + cos(a) * wr, c.z + sin(a) * wr))
			if rd < best_road and rd < wr:
				best_road = rd
				open_at = a
		var models: Array = wall.get("models", [0])
		var kind := str(wall.get("kind", "palisade"))
		for k in steps + 1:
			var a := open_at + (TAU - arc) * 0.5 + (k + 0.5) * pitch / wr
			var q := c + Vector3(cos(a), 0, sin(a)) * wr
			var pick := int(wall.get("end", 0)) if k == 0 or k == steps else int(models[rng.randi() % models.size()])
			if not map.is_walkable(q) or map.road_distance(Vector2(q.x, q.z)) < CAMP_ROAD_CLEAR:
				continue
			# Segments run along the circle, braces (model -Z) inside.
			var outward := Vector2(cos(a), sin(a))
			var turn_w := atan2(outward.x, outward.y) # a box turned like the segment covers it
			_camp_piece(map, rect, decor, solids, fires, {"kind": kind, "model": pick}, q, turn_w, snow)
			if rect.has_point(Vector2(q.x, q.z)):
				box_solids.append_array([q.x, map.height_at(q.x, q.z), q.z, turn_w, pitch if pick != int(wall.get("end", 0)) else pitch * 0.4])
		if wall.has("banner"):
			var b := c + Vector3(cos(open_at + (TAU - arc) * 0.5 - 0.12), 0, sin(open_at + (TAU - arc) * 0.5 - 0.12)) * (wr - 0.5)
			if map.is_walkable(b):
				_camp_piece(map, rect, decor, solids, fires, {"kind": kind, "model": int(wall["banner"]), "collide": 0.25}, b, rng.randf() * TAU, snow)


## Pieces of a camp or ruin site round c (see visuals.json camp_looks / ruin_sites): a few tries
## each for a free walkable spot off roads, not on top of another piece. `kind` fills pieces without one.
static func _scatter_pieces(map: WorldMap, rect: Rect2, rng: RandomNumberGenerator, c: Vector3, pieces: Array,
		kind: String, decor: Dictionary, solids: PackedFloat32Array, fires: PackedVector3Array, snow: bool) -> void:
	var taken: Array[Vector3] = []
	for piece: Dictionary in pieces:
		var counts: Array = piece.get("count", [1, 1])
		var r: Array = piece.get("r", [0, 0])
		var room := float(piece.get("room", float(piece.get("collide", 0.5)) + 0.8))
		for k in rng.randi_range(int(counts[0]), int(counts[1])):
			var spot := Vector3.INF
			for attempt in 8:
				var a := rng.randf() * TAU
				var d := rng.randf_range(float(r[0]), float(r[1]))
				var q := c + Vector3(cos(a), 0, sin(a)) * d
				var free := map.is_walkable(q) and map.road_distance(Vector2(q.x, q.z)) > CAMP_ROAD_CLEAR
				for t in taken:
					if Vector2(t.x - q.x, t.z - q.z).length() < room + t.y:
						free = false
						break
				if free:
					spot = q
					break
			var turn := rng.randf() * TAU
			if spot == Vector3.INF:
				continue
			taken.append(Vector3(spot.x, room, spot.z))
			var face := str(piece.get("face", "random"))
			var to_c := Vector2(c.x - spot.x, c.z - spot.z)
			if face == "view":
				# Front (+Z) towards the camera, at most 45 degrees off: walls seen edge-on are lines.
				turn = rng.randf_range(-PI * 0.25, PI * 0.25)
			elif face != "random" and to_c.length() > 0.1:
				# Model +Z towards the centre ("out": away), a little off.
				var z := to_c.normalized() * (1.0 if face == "center" else -1.0)
				turn = atan2(z.x, z.y) + rng.randf_range(-0.25, 0.25)
			var p := piece
			if not piece.has("kind"):
				p = piece.duplicate()
				p["kind"] = kind
			_camp_piece(map, rect, decor, solids, fires, p, spot, turn, snow)


## Wagons left on the roadside (visuals.json road_wagons; chance per biome in world.json "wagons"): one
## seeded roll per `block` m of road; a wagon along the road `offset` m off it, sometimes with extras by it.
static func _wagons(map: WorldMap, rect: Rect2, seed_value: int, decor: Dictionary, solids: PackedFloat32Array) -> void:
	for spot: Dictionary in wagon_spots(map, rect, seed_value):
		_camp_piece(map, rect, decor, solids, PackedVector3Array(), spot["piece"], spot["pos"], spot["turn"], spot["snow"])


## Pure: the roadside wagons and their extras whose rolls fall near rect ({piece, pos, turn, snow};
## the dev command tpwagon finds wagons with it).
static func wagon_spots(map: WorldMap, rect: Rect2, seed_value: int) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	if road_wagons.is_empty():
		return out
	var block := float(road_wagons.get("block", 90.0))
	var offset := float(road_wagons.get("offset", 5.6))
	var city_clear := float(road_wagons.get("city_clear", 50.0))
	var looks: Array = road_wagons.get("wagons", [])
	var extras: Array = road_wagons.get("extras", [])
	if looks.is_empty():
		return out
	# Candidates from a wider area, so a wagon near the edge sees the same neighbours in both sectors.
	var area := rect.grow(10.0)
	var wide := rect.grow(30.0)
	var placed: Array[Vector2] = []
	var rng := RandomNumberGenerator.new()
	var roads := map.roads()
	for ri in roads.size():
		var line := roads[ri]
		for si in line.size() - 1:
			var a := line[si]
			var b := line[si + 1]
			if not Rect2(a, Vector2.ZERO).expand(b).intersects(wide):
				continue
			var length := a.distance_to(b)
			var dir := (b - a) / length
			for bi in int(length / block):
				rng.seed = hash([seed_value, "wagon", ri, si, bi])
				var along := (bi + rng.randf_range(0.2, 0.8)) * block
				var side := 1.0 if rng.randf() < 0.5 else -1.0
				var normal := Vector2(-dir.y, dir.x) * side
				var q := a + dir * along + normal * (offset + rng.randf_range(-0.2, 0.5))
				var p := Vector3(q.x, 0, q.y)
				var cfg: Dictionary = map.biome_at(p).get("wagons", {})
				if rng.randf() >= float(cfg.get("chance", 0.0)) or not wide.has_point(q):
					continue
				if not map.is_walkable(p) or _near_water(map, q.x, q.y, 3.0) or map.city_distance(p) < city_clear \
						or map.road_distance(q) < offset - 1.0 or _in_camp(q, 6.0) or _near_road_bend(roads, q, 14.0):
					continue
				var crowded := false
				for o in placed: # roads sharing a track would stack wagons
					if o.distance_squared_to(q) < 144.0:
						crowded = true
				if crowded:
					continue
				placed.append(q)
				if not area.has_point(q):
					continue
				var snow := str(map.biome_at(p).get("id", "")) == "snow"
				var kind := str(cfg.get("kind", "wagon"))
				var look: Dictionary = looks[rng.randi() % looks.size()].duplicate()
				look["kind"] = kind
				# Along the road (model +Z is its length), either way round, a little askew.
				var turn := atan2(dir.x, dir.y) + (PI if rng.randf() < 0.5 else 0.0) + rng.randf_range(-0.15, 0.15)
				out.append({"piece": look, "pos": p, "turn": turn, "snow": snow})
				for extra: Dictionary in extras:
					if rng.randf() >= float(extra.get("chance", 0.0)):
						continue
					var e := extra.duplicate()
					e["kind"] = kind
					var at := q + dir * rng.randf_range(2.4, 3.2) * (1.0 if rng.randf() < 0.5 else -1.0) \
							+ normal * rng.randf_range(0.3, 1.2)
					var ep := Vector3(at.x, 0, at.y)
					if map.is_walkable(ep) and map.road_distance(at) > offset - 1.0:
						out.append({"piece": e, "pos": ep, "turn": rng.randf() * TAU, "snow": snow})
	return out


## True near a road's corner or end (junctions too): wagons of two stretches could meet there.
static func _near_road_bend(roads: Array[PackedVector2Array], q: Vector2, r: float) -> bool:
	for line in roads:
		for v in line:
			if v.distance_squared_to(q) < r * r:
				return true
	return false


## Centre of the ruin site of sector s, or Vector3.INF (pure: the dev command finds sites with it).
## Sites stay inside their sector, so neighbouring sectors need not know about them.
static func ruin_site(map: WorldMap, s: Vector2i, seed_value: int) -> Vector3:
	if ruin_sites.is_empty():
		return Vector3.INF
	var rect := map.chunk_rect(s)
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "ruins", s.x, s.y])
	var centre := rect.get_center()
	var ruins: Dictionary = map.biome_at(Vector3(centre.x, 0, centre.y)).get("ruins", {})
	if ruins.is_empty() or rng.randf() >= float(ruins.get("chance", 0.0)):
		return Vector3.INF
	var inset := float(ruin_sites.get("inset", 20.0))
	for attempt in 12:
		var q := Vector3(rng.randf_range(rect.position.x + inset, rect.end.x - inset), 0,
				rng.randf_range(rect.position.y + inset, rect.end.y - inset))
		if not map.is_walkable(q) or map.road_distance(Vector2(q.x, q.z)) < float(ruin_sites.get("road_clear", 12.0)) \
				or map.city_distance(q) < float(ruin_sites.get("city_clear", 70.0)) or _in_camp(Vector2(q.x, q.z), 14.0) \
				or _near_water(map, q.x, q.z, 6.0):
			continue
		q.y = map.height_at(q.x, q.z)
		return q
	return Vector3.INF


static func _ruins(map: WorldMap, s: Vector2i, rect: Rect2, seed_value: int, decor: Dictionary,
		solids: PackedFloat32Array) -> void:
	var c := ruin_site(map, s, seed_value)
	if c == Vector3.INF:
		return
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "ruin_layout", s.x, s.y])
	var biome := map.biome_at(c)
	var layout := ruin_layout(str(biome.get("id", "")), rng)
	if layout.is_empty():
		return
	var kind := str(biome.get("ruins", {}).get("kind", "ruin"))
	_scatter_pieces(map, rect, rng, c, layout.get("pieces", []), kind, decor, solids, PackedVector3Array(), false)


## The layout of a ruin site in a biome, drawn with `rng`: one of visuals.json ruin_sites
## layouts. A layout with "biomes" stands only in those; "weight" (default 1) makes it
## that many times as likely as a plain one (stone circles on the highlands).
static func ruin_layout(biome_id: String, rng: RandomNumberGenerator) -> Dictionary:
	var pool: Array[Dictionary] = []
	for l: Dictionary in ruin_sites.get("layouts", []):
		if l.has("biomes") and not (l["biomes"] as Array).has(biome_id):
			continue
		for k in maxi(1, int(l.get("weight", 1))):
			pool.append(l)
	return pool[rng.randi() % pool.size()] if not pool.is_empty() else {}


## Name of the layout of sector s's ruin site ("" without a site): for the dev command.
static func ruin_layout_name(map: WorldMap, s: Vector2i, seed_value: int) -> String:
	var c := ruin_site(map, s, seed_value)
	if c == Vector3.INF:
		return ""
	var rng := RandomNumberGenerator.new()
	rng.seed = hash([seed_value, "ruin_layout", s.x, s.y])
	return str(ruin_layout(str(map.biome_at(c).get("id", "")), rng).get("name", "?"))


## True when a point lies inside a walled camp (road fences keep out).
static func _in_camp(q: Vector2, margin: float = 3.0) -> bool:
	if camps.is_empty():
		return false
	var looks: Dictionary = camp_looks.get("monsters", {})
	var layouts: Dictionary = camp_looks.get("layouts", {})
	for camp: Dictionary in camps:
		var c: Vector3 = camp["pos"]
		if absf(c.x - q.x) > 30.0 or absf(c.z - q.y) > 30.0:
			continue
		var layout: Dictionary = layouts.get(str(looks.get(str(camp["monster"]), "")), {})
		var reach := float(layout.get("wall", {}).get("r", 6.0)) + margin
		if Vector2(c.x, c.z).distance_to(q) < reach:
			return true
	return false


static func _camp_piece(map: WorldMap, rect: Rect2, decor: Dictionary, solids: PackedFloat32Array, fires: PackedVector3Array,
		piece: Dictionary, q: Vector3, turn: float, snow: bool) -> void:
	if not rect.has_point(Vector2(q.x, q.z)):
		return
	var kind := str(piece.get("kind", ""))
	if snow and decor_models.has(kind + "_snow"):
		kind += "_snow"
	var p := Vector3(q.x, map.height_at(q.x, q.z) - 0.05, q.z)
	var basis := Basis(Vector3.UP, turn)
	_add_decor(decor, "%s#%d" % [kind, int(piece.get("model", 0))], Transform3D(basis.scaled(Vector3.ONE * float(piece.get("scale", 1.0))), p))
	var scale := float(piece.get("scale", 1.0))
	var radius := float(piece.get("collide", 0.0))
	if radius > 0.0:
		solids.append_array([p.x, p.y, p.z, radius * scale])
	for o: Array in piece.get("solids", []): # [x, z, radius] in the model's own space (walls, arches)
		var w := p + basis * (Vector3(float(o[0]), 0, float(o[1])) * scale)
		solids.append_array([w.x, p.y, w.z, float(o[2]) * scale])
	if piece.has("fire"):
		var f: Array = piece["fire"]
		fires.append(p + basis * Vector3(float(f[0]), float(f[1]), float(f[2])))


## A spot for a decor piece (or the centre of its group): with `near_share` chance next
## to one of the `near` anchors (road edge, cliff foot, shore, tree trunk, rock), otherwise
## anywhere in the chunk. Shores are checked by the caller (`shore` decor).
static func _decor_spot(map: WorldMap, rect: Rect2, rng: RandomNumberGenerator, near: Array, near_share: float,
		near_dist: Array, anchors: Dictionary, feet: Array[PackedFloat32Array]) -> Vector2:
	var anywhere := Vector2(rng.randf_range(rect.position.x, rect.end.x), rng.randf_range(rect.position.y, rect.end.y))
	if near.is_empty() or rng.randf() >= near_share:
		return anywhere
	var d := rng.randf_range(float(near_dist[0]), float(near_dist[1]))
	var anchor := str(near[rng.randi() % near.size()])
	match anchor:
		"road":
			# Walk from a random point to the nearest road and stop at its edge.
			var rd := map.road_distance(anywhere)
			if rd > 40.0:
				return anywhere
			var e := 0.5
			var g := Vector2(map.road_distance(anywhere + Vector2(e, 0)) - rd, map.road_distance(anywhere + Vector2(0, e)) - rd)
			if g.length() < 0.001:
				return anywhere
			return anywhere - g.normalized() * (rd - ROAD_EDGE - d)
		"cliff":
			if feet.is_empty():
				return anywhere
			var f: PackedFloat32Array = feet[rng.randi() % feet.size()]
			var along := rng.randf_range(-0.5, 0.5) * f[4]
			var side := Vector2(cos(f[2]), -sin(f[2]))
			return Vector2(f[0], f[1]) + Vector2(sin(f[2]), cos(f[2])) * (d + 0.6) + side * along
		"tree", "rock":
			var list: PackedVector3Array = anchors.get(anchor, PackedVector3Array())
			if list.is_empty():
				return anywhere
			var q := list[rng.randi() % list.size()]
			var a := rng.randf() * TAU
			return Vector2(q.x, q.z) + Vector2(cos(a), sin(a)) * (q.y + d)
		"water":
			return anywhere # shore decor finds water by trying more spots
	return anywhere


static func _add_decor(decor: Dictionary, key: String, tr: Transform3D) -> void:
	if not decor.has(key):
		decor[key] = [] as Array[Transform3D]
	(decor[key] as Array).append(tr)


## Adds views for up to `limit` of `uids` starting at `from`; returns the next index.
static func add_node_views(root: Node3D, world: WorldState, uids: PackedStringArray, from: int, limit: int) -> int:
	var i := from
	while i < uids.size() and i < from + limit:
		var st: ResourceNodeState = world.nodes.get(uids[i])
		i += 1
		if st == null:
			continue
		var view := ResourceNodeView.new()
		view.biome = world.map.biome_id_at(st.position) if world.map != null else ""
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
	var flags := 0
	if data.has("layers0"):
		arrays[Mesh.ARRAY_CUSTOM0] = data["layers0"]
		arrays[Mesh.ARRAY_CUSTOM1] = data["layers1"]
		# Float weights: the Compatibility renderer drops the alpha of 8-bit custom data.
		flags = (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT) \
			| (Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM1_SHIFT)
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, flags)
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


## Metres covered by one ground detail tile (grass, path...); divides EnvTextures.PERIOD.
static func set_ground_tile(metres: float) -> void:
	_terrain_material().set_shader_parameter("ground_tile", metres)


static func ground_tile() -> float:
	return float(_terrain_material().get_shader_parameter("ground_tile"))


static func _terrain_material() -> ShaderMaterial:
	if _terrain_mat == null:
		_terrain_mat = ShaderMaterial.new()
		_terrain_mat.shader = preload("res://world/environment/terrain.gdshader")
		_terrain_mat.set_shader_parameter("noise_tex", EnvTextures.noise())
		_terrain_mat.set_shader_parameter("ground_tex", EnvTextures.ground(GROUND_LAYERS))
	return _terrain_mat


static var _ground_detail := true
static var _ground_ao := true


## Dev: baked terrain AO on/off (`gfx ao`). Returns the new state.
static func toggle_ground_ao() -> bool:
	_ground_ao = not _ground_ao
	_terrain_material().set_shader_parameter("ao_strength", 1.0 if _ground_ao else 0.0)
	return _ground_ao


## Dev: ground detail textures on/off (`gfx ground`). Returns the new state.
static func toggle_ground_detail() -> bool:
	_ground_detail = not _ground_detail
	_terrain_material().set_shader_parameter("detail_strength", 1.0 if _ground_detail else 0.0)
	return _ground_detail


static func _water(rect: Rect2, types: PackedColorArray) -> MeshInstance3D:
	if _water_mat == null:
		_water_mat = ShaderMaterial.new()
		_water_mat.shader = preload("res://world/environment/water.gdshader")
		_water_mat.set_shader_parameter("noise_tex", EnvTextures.noise())
		_water_mat.set_shader_parameter("normal_tex", EnvTextures.normal())
		_water_mat.set_shader_parameter("detail_tex", preload("res://assets/terrain/water_detail.png"))
		_water_mat.set_shader_parameter("uv_origin", _uv_origin)
	# A coarse grid in world coordinates; vertex colours carry the water type.
	var g := WATER_GRID + 1
	var verts := PackedVector3Array()
	var normals := PackedVector3Array()
	var colors := PackedColorArray()
	var tangents := PackedFloat32Array()
	var idx := PackedInt32Array()
	for j in g:
		for i in g:
			verts.append(Vector3(rect.position.x + rect.size.x * i / WATER_GRID, WorldMap.WATER_LEVEL,
				rect.position.y + rect.size.y * j / WATER_GRID))
			normals.append(Vector3.UP)
			tangents.append_array([1.0, 0.0, 0.0, 1.0])
			colors.append(types[j * g + i] if types.size() == g * g else Color(0, 0, 0))
	for j in WATER_GRID:
		for i in WATER_GRID:
			var a := j * g + i
			idx.append_array([a, a + 1, a + g + 1, a, a + g + 1, a + g])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_NORMAL] = normals
	arrays[Mesh.ARRAY_TANGENT] = tangents
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays)
	mesh.surface_set_material(0, _water_mat)
	var inst := MeshInstance3D.new()
	inst.name = "Water"
	inst.mesh = mesh
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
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
	var model: Dictionary = decor_models.get(base_kind(kind), {})
	var shadow := bool(model.get("shadow", false)) if not model.is_empty() else not kind in ["grass", "flower", "pebble", "fern", "reed", "oak_trunk"]
	inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if shadow else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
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
	var base := base_kind(kind)
	if decor_models.has(base):
		var idx := int(kind.substr(base.length() + 1)) if kind != base else 0
		var model: Dictionary = decor_models[base]
		if str(model.get("mesh", "")) == "cattail":
			_decor_meshes[kind] = _cattail_mesh(float(model.get("sway", 0.05)))
		else:
			_decor_meshes[kind] = _model_mesh(model, idx)
		return _decor_meshes[kind]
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


## Water at the point and `r` metres around it (open water, away from the shore).
static func _water_around(map: WorldMap, x: float, z: float, r: float) -> bool:
	if not map.is_water(x, z):
		return false
	for d: Vector2 in [Vector2(r, 0), Vector2(-r, 0), Vector2(0, r), Vector2(0, -r)]:
		if not map.is_water(x + d.x, z + d.y):
			return false
	return true


## Some water within `r` metres (shore plants).
static func _near_water(map: WorldMap, x: float, z: float, r: float) -> bool:
	for k in 8:
		var a := TAU * k / 8.0
		if map.is_water(x + cos(a) * r, z + sin(a) * r):
			return true
	return false


## Mesh of an imported decor model (.obj mesh or the first mesh of a glTF scene),
## its materials swapped for the decor shader (sway, no shine).
static func _model_mesh(model: Dictionary, idx: int) -> Mesh:
	var paths: Array = model.get("models", [])
	# "file.glb" under MODEL_ROOT, or "res://...glb"; "#Name" picks one mesh of a kit.
	var path := str(paths[clampi(idx, 0, paths.size() - 1)])
	var node_name := path.get_slice("#", 1) if path.contains("#") else ""
	path = path.get_slice("#", 0)
	var res: Resource = load(path if path.begins_with("res://") else MODEL_ROOT + path)
	var mesh: Mesh = res as Mesh
	# OBJ colours (.mtl Kd) are linear, Godot reads them as sRGB: brighten back.
	var linear_colors := mesh != null
	if res is PackedScene:
		var root := (res as PackedScene).instantiate()
		var named := root.find_child(node_name, true, false) if node_name != "" else null
		var mi := _first_mesh(named if named else root)
		mesh = mi.mesh if mi else null
		root.free()
	if mesh == null:
		push_warning("decor model missing: %s" % str(paths))
		return BoxMesh.new()
	# A copy per kind: kinds share files (forest and snow pines) with other tint / sway.
	mesh = mesh.duplicate() as Mesh
	var tint := Color.from_string(str(model.get("tint", "ffffff")), Color.WHITE)
	for i in mesh.get_surface_count():
		mesh.surface_set_material(i, _model_material(mesh.surface_get_material(i), tint, float(model.get("sway", 0.0)), linear_colors))
		(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("snow", float(model.get("snow", 0.0)))
		if mesh.surface_get_material(i).resource_name == "Glow": # lit from inside (lantern glass)
			(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("glow", float(model.get("glow", 0.0)))
		(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("see_through", bool(model.get("see_through", false)))
		if bool(model.get("cliff", false)): # lit like the terrain it joins
			(mesh.surface_get_material(i) as ShaderMaterial).shader = preload("res://world/environment/cliff_model.gdshader")
		if bool(model.get("vertex_colors", false)): # painted models from tools/models
			(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("use_vertex_color", true)
			(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("vertex_srgb", true)
			(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("tint2",
				Color.from_string(str(model.get("cap_tint", "ffffff")), Color.WHITE))
			(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("hide_cap", not bool(model.get("cap", true)))
			if model.has("cap_layer"): # the turf edge carries the ground texture
				(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("use_cap_tex", true)
				(mesh.surface_get_material(i) as ShaderMaterial).set_shader_parameter("cap_tex",
					load("res://assets/terrain/%s.png" % str(model["cap_layer"])))
	return mesh


## Meshes of a decor_models kind for single views (resource nodes): one per file in
## `list` ("models" or "stumps"), with the kind's materials. Cached.
static func model_meshes(kind: String, list: String = "models") -> Array[Mesh]:
	var key := "%s@%s" % [kind, list]
	if not _model_sets.has(key):
		var meshes: Array[Mesh] = []
		var model: Dictionary = (decor_models.get(kind, {}) as Dictionary).duplicate()
		model["models"] = model.get(list, [])
		for i in (model["models"] as Array).size():
			meshes.append(_model_mesh(model, i))
		_model_sets[key] = meshes
	return _model_sets[key]


static var _model_sets: Dictionary = {}


static func _first_mesh(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D:
		return n
	for c in n.get_children():
		var m := _first_mesh(c)
		if m:
			return m
	return null


static func _model_material(src: Material, tint: Color, sway: float, linear_colors: bool) -> ShaderMaterial:
	var sm := ShaderMaterial.new()
	sm.shader = preload("res://world/environment/decor_model.gdshader")
	if src != null:
		sm.resource_name = src.resource_name # e.g. "Glow": surfaces a view lights up
	var c := tint
	if src is BaseMaterial3D:
		var b := src as BaseMaterial3D
		c *= b.albedo_color.linear_to_srgb() if linear_colors else b.albedo_color
		if b.albedo_texture:
			sm.set_shader_parameter("albedo_tex", b.albedo_texture)
			sm.set_shader_parameter("use_tex", true)
		sm.set_shader_parameter("use_vertex_color", b.vertex_color_use_as_albedo)
		if b.transparency != BaseMaterial3D.TRANSPARENCY_DISABLED:
			# At least 0.45: half-transparent leaf edges blurred by mipmaps looked like
			# dark blotches on phones.
			var cut := b.alpha_scissor_threshold if b.transparency == BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR else 0.5
			sm.set_shader_parameter("alpha_cut", maxf(cut, 0.45))
			# Leaves take no shadows: on phones (coarse shadow maps) a crown shading
			# itself showed as black blotches. Trees still cast shadows.
			sm.shader = preload("res://world/environment/leaf_model.gdshader")
	sm.set_shader_parameter("tint", c)
	sm.set_shader_parameter("sway", sway)
	return sm


## A clump of cattails: stalks with brown heads and long leaves (vertex colours).
static func _cattail_mesh(sway: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	var stalk := Color("6f8a3c").srgb_to_linear()
	var leaf_low := Color("4f6a2c").srgb_to_linear()
	var leaf_top := Color("9aae58").srgb_to_linear()
	var head := Color("5a3a22").srgb_to_linear()
	for k in 5: # stalks with heads
		var base := Vector3(rng.randf_range(-0.25, 0.25), 0, rng.randf_range(-0.25, 0.25))
		var h := rng.randf_range(0.95, 1.4)
		var lean := Vector3(rng.randf_range(-0.08, 0.08), 0, rng.randf_range(-0.08, 0.08))
		var top := base + Vector3(0, h, 0) + lean
		_blade(st, base, top + Vector3(0, 0.12, 0), 0.018, 0.008, stalk, stalk)
		_prism(st, base.lerp(top, 0.78), top, 0.045, head)
	for k in 7: # leaves
		var a := rng.randf() * TAU
		var base := Vector3(rng.randf_range(-0.2, 0.2), 0, rng.randf_range(-0.2, 0.2))
		var out := Vector3(cos(a), 0, sin(a)) * rng.randf_range(0.2, 0.4)
		var top := base + out + Vector3(0, rng.randf_range(0.8, 1.2), 0)
		_blade(st, base, top, 0.05, 0.0, leaf_low, leaf_top)
	var mesh := st.commit()
	var sm := ShaderMaterial.new()
	sm.shader = preload("res://world/environment/decor_model.gdshader")
	sm.set_shader_parameter("use_vertex_color", true)
	sm.set_shader_parameter("sway", sway)
	mesh.surface_set_material(0, sm)
	return mesh


## A flat tapering blade from `a` to `b`, facing the camera from above.
static func _blade(st: SurfaceTool, a: Vector3, b: Vector3, w0: float, w1: float, c0: Color, c1: Color) -> void:
	var dir := (b - a).normalized()
	var side := dir.cross(Vector3(0.3, 0.2, 1.0)).normalized()
	var pts := [a - side * w0, a + side * w0, b + side * w1, b - side * w1]
	var cols := [c0, c0, c1, c1]
	for i: int in [0, 1, 2, 0, 2, 3]:
		st.set_color(cols[i])
		st.set_normal(Vector3.UP)
		st.add_vertex(pts[i])


## A six-sided prism (cattail head) from `a` to `b`.
static func _prism(st: SurfaceTool, a: Vector3, b: Vector3, r: float, c: Color) -> void:
	for i in 6:
		var a0 := TAU * i / 6.0
		var a1 := TAU * (i + 1) / 6.0
		var d0 := Vector3(cos(a0), 0, sin(a0))
		var d1 := Vector3(cos(a1), 0, sin(a1))
		var n := (d0 + d1).normalized()
		var quad := [a + d0 * r, a + d1 * r, b + d1 * r, b + d0 * r]
		for j: int in [0, 1, 2, 0, 2, 3]:
			st.set_color(c)
			st.set_normal(n)
			st.add_vertex(quad[j])
		st.set_color(c) # top cap
		st.set_normal(Vector3.UP)
		st.add_vertex(b)
		st.add_vertex(b + d0 * r)
		st.add_vertex(b + d1 * r)
