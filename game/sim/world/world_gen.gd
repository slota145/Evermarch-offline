class_name WorldGen
extends RefCounted
## Fills the open world, deterministically from the world seed: resource nodes per
## sector (kind by the biome's richness, tier by the sector's tier) and wild
## monster camps (biome monsters of the sector's tier). Run once per world
## start, before saved state is applied (node ids are stable).


static func populate(world: WorldState) -> void:
	var map := world.map
	if map == null or not map.is_valid():
		return
	var cfg: Dictionary = map.cfg
	var rng := RandomNumberGenerator.new()
	var ncfg: Dictionary = cfg.get("nodes", {})
	var ccfg: Dictionary = cfg.get("camps", {})
	world.sector_nodes.clear()
	world.chunk_nodes.clear()
	world.rock_sites.clear()
	world.rock_ground.clear()
	world.soil_ground.clear()
	world.wild_camps.clear()
	for sy in map.sectors.y:
		for sx in map.sectors.x:
			var s := Vector2i(sx, sy)
			rng.seed = hash([world.seed_value, "sector", sx, sy])
			var camps := _place_camps(world, s, rng, ccfg)
			world.wild_camps.append_array(camps)
			_place_nodes(world, s, rng, ncfg, camps)
	_place_game_camps(world, ccfg)


static func _place_nodes(world: WorldState, s: Vector2i, rng: RandomNumberGenerator, ncfg: Dictionary, camps: Array[Dictionary]) -> void:
	var map := world.map
	var biome := map.biome_of_sector(s)
	var rect := map.sector_rect(s)
	var want := int(biome.get("density", 25))
	var rocky: Array = ncfg.get("rock_kinds", [])
	var share := _rock_share(biome.get("nodes", {}), rocky)
	var st := {"sector": s, "taken": [] as Array[Vector3], "uids": PackedStringArray(), "camps": camps, "sites": [] as Array[Vector3]}
	# Stone and ore only by rock: around big formations set in open ground, then along
	# cliffs (top and foot); what the cliffs cannot take goes back to the formations.
	var deposits := roundi(want * share)
	if deposits > 0:
		var per: Array = ncfg.get("formation_nodes", [4, 7])
		var sites := _place_formations(world, s, rng, ncfg, st)
		var at_sites := 0
		for site in sites:
			at_sites += _ring_nodes(world, rng, ncfg, st, site, rng.randi_range(int(per[0]), int(per[1])), rocky)
		var left := deposits - at_sites
		left -= _cliff_nodes(world, rng, ncfg, st, rect, left, rocky)
		var top := int(ncfg.get("formation_max_nodes", 12))
		for site in sites:
			if left <= 0:
				break
			left -= _ring_nodes(world, rng, ncfg, st, site, mini(left, top - int(per[1])), rocky)
	# Everything else in clusters of one kind (D-367); clumped kinds (forest trees)
	# already gather by their clump field and keep single spots.
	var others := want - deposits
	var size: Array = ncfg.get("cluster_size", [4, 10])
	var radius := float(ncfg.get("cluster_radius", 6.0))
	var weights := _kinds(biome.get("nodes", {}), rocky, false)
	var total := 0.0
	for k: String in weights:
		total += float(weights[k])
	var clumped: Dictionary = biome.get("node_clumps", {})
	for kind: String in weights:
		var quota := roundi(others * float(weights[kind]) / total) if total > 0.0 else 0
		var placed := 0
		var attempts := 0
		while placed < quota and attempts < quota * 30:
			attempts += 1
			var pos := Vector3(rng.randf_range(rect.position.x + 1.5, rect.end.x - 1.5), 0, rng.randf_range(rect.position.y + 1.5, rect.end.y - 1.5))
			if _add_node(world, rng, ncfg, st, pos, rocky, false, kind).is_empty():
				continue
			placed += 1
			if clumped.has(kind):
				continue
			var want_here := mini(rng.randi_range(int(size[0]), int(size[1])) - 1, quota - placed)
			var got := 0
			for k in want_here * 6:
				if got >= want_here:
					break
				var ang := rng.randf() * TAU
				var d := radius * sqrt(rng.randf())
				if not _add_node(world, rng, ncfg, st, pos + Vector3(cos(ang) * d, 0, sin(ang) * d), rocky, false, kind).is_empty():
					got += 1
			placed += got
			if kind != "tree":
				_soil(world, pos, radius + 1.5)
	world.sector_nodes[s] = st["uids"]


## Share of a biome's nodes that are stone / ore deposits.
static func _rock_share(weights: Dictionary, rocky: Array) -> float:
	var total := 0.0
	var rock := 0.0
	for k: String in weights:
		total += float(weights[k])
		if rocky.has(k):
			rock += float(weights[k])
	return rock / total if total > 0.0 else 0.0


## A biome's node weights narrowed to deposits (`want_rock`) or to everything else.
static func _kinds(weights: Dictionary, rocky: Array, want_rock: bool) -> Dictionary:
	var out := {}
	for k: String in weights:
		if rocky.has(k) == want_rock:
			out[k] = weights[k]
	return out


## One node at `pos` when the spot is free; the kind comes from the local biome,
## deposits (`rock`) or the rest. Returns whether it was placed.
static func _add_node(world: WorldState, rng: RandomNumberGenerator, ncfg: Dictionary, st: Dictionary, pos: Vector3,
		rocky: Array, rock: bool, only: String = "") -> String:
	var map := world.map
	if not _free_spot(world, pos, ncfg):
		return ""
	var taken: Array[Vector3] = st["taken"]
	var spacing := float(ncfg.get("min_spacing", 3.4))
	for o in taken:
		if absf(o.x - pos.x) < spacing and o.distance_to(pos) < spacing:
			return ""
	for c: Dictionary in st["camps"]:
		if (c["pos"] as Vector3).distance_to(pos) < 7.0:
			return ""
	if not rock:
		for site: Vector3 in st["sites"]:
			if Vector2(site.x - pos.x, site.z - pos.z).length() < site.y + 2.0:
				return ""
	var b := map.biome_at(pos)
	var kinds := _kinds(b.get("nodes", {"tree": 1.0}), rocky, rock)
	if kinds.is_empty():
		return ""
	if not only.is_empty() and not kinds.has(only):
		return "" # the cluster's kind does not grow here (another biome reaches in)
	var kind := only if not only.is_empty() else _pick(kinds, rng)
	# Clumped kinds (forest trees) grow in dense groups; glades and winding paths stay open.
	var clumps: Dictionary = b.get("node_clumps", {})
	if clumps.has(kind):
		var cl: Dictionary = clumps[kind]
		if map.clump_noise(pos.x, pos.z, float(cl.get("size", 30.0))) < float(cl.get("open", 0.0)):
			return ""
		if absf(map.clump_noise(pos.x, pos.z, float(cl.get("path_size", 60.0)), 1)) < float(cl.get("path", 0.0)):
			return ""
	var tier := maxi(1, map.tier_at(pos) + _tier_step(ncfg, rng))
	var cap: Dictionary = b.get("node_max_tier", {})
	if cap.has(kind):
		tier = mini(tier, int(cap[kind]))
	var low: Dictionary = b.get("node_t1_share", {})
	if low.has(kind) and rng.randf() < float(low[kind]):
		tier = 1
	var def := _node_def(world.data, kind, tier)
	if def == null:
		return ""
	taken.append(pos)
	var s: Vector2i = st["sector"]
	var uid := "s%d_%d_%d" % [s.x, s.y, taken.size()]
	world.add_node(uid, def, pos)
	var uids: PackedStringArray = st["uids"] # packed arrays are copied out of a Dictionary
	uids.append(uid)
	st["uids"] = uids
	var chunk := map.chunk_at(pos)
	var in_chunk: PackedStringArray = world.chunk_nodes.get(chunk, PackedStringArray())
	in_chunk.append(uid)
	world.chunk_nodes[chunk] = in_chunk
	if rock:
		_rock_ground(world, pos, float(ncfg.get("deposit_ground", 2.4)))
	return kind


## Tier offset of a node from its sector's tier (`nodes.tier_roll`: "-1", "0", "1" weights).
static func _tier_step(ncfg: Dictionary, rng: RandomNumberGenerator) -> int:
	var roll: Dictionary = ncfg.get("tier_roll", {"0": 1.0})
	return int(_pick(roll, rng))


## Marks soft ground under a cluster of plants (fiber, herbs) for the terrain.
static func _soil(world: WorldState, pos: Vector3, radius: float) -> void:
	var map := world.map
	var a := map.chunk_at(pos - Vector3(radius, 0, radius))
	var b := map.chunk_at(pos + Vector3(radius, 0, radius))
	for cy in range(a.y, b.y + 1):
		for cx in range(a.x, b.x + 1):
			var c := Vector2i(cx, cy)
			var list: PackedFloat32Array = world.soil_ground.get(c, PackedFloat32Array())
			list.append_array([pos.x, pos.z, radius])
			world.soil_ground[c] = list


## Big rock formations of a rock-rich sector: open ground away from cliffs, roads,
## cities and each other. Returns Vector3(x, footprint radius, z) per site.
static func _place_formations(world: WorldState, s: Vector2i, rng: RandomNumberGenerator, ncfg: Dictionary, st: Dictionary) -> Array[Vector3]:
	var map := world.map
	var sites: Array[Vector3] = st["sites"]
	var radii: Array = ncfg.get("formation_radius", [])
	var top := int(ncfg.get("formations_per_sector", 0))
	if radii.is_empty() or top <= 0:
		return sites
	var rect := map.sector_rect(s).grow(-float(ncfg.get("formation_edge", 14.0)))
	var gap := float(ncfg.get("formation_spacing", 46.0))
	var clear := ceili(float(ncfg.get("formation_cliff_gap", 20.0)) / WorldMap.CELL)
	var scales: Array = ncfg.get("formation_scale", [1.4, 1.9])
	var rocky: Array = ncfg.get("rock_kinds", [])
	for attempt in top * 6:
		if sites.size() >= top:
			break
		var pos := Vector3(rng.randf_range(rect.position.x, rect.end.x), 0, rng.randf_range(rect.position.y, rect.end.y))
		if not _free_spot(world, pos, ncfg) or map.road_distance(Vector2(pos.x, pos.z)) < 9.0 or map.city_distance(pos) < 60.0:
			continue
		if _kinds(map.biome_at(pos).get("nodes", {}), rocky, true).is_empty():
			continue
		var close := false
		for o in sites:
			if Vector2(o.x - pos.x, o.z - pos.z).length() < gap:
				close = true
				break
		for c: Dictionary in st["camps"]:
			if (c["pos"] as Vector3).distance_to(pos) < 14.0:
				close = true
		if close:
			continue
		var cell := map.cell_of(pos)
		var open := true
		for dy in range(-clear, clear + 1):
			for dx in range(-clear, clear + 1):
				if dx * dx + dy * dy <= clear * clear and map.cell_solid(cell + Vector2i(dx, dy)):
					open = false
					break
			if not open:
				break
		if not open:
			continue
		var model := rng.randi() % radii.size()
		var size := rng.randf_range(float(scales[0]), float(scales[1]))
		var r := float(radii[model]) * size
		sites.append(Vector3(pos.x, r, pos.z))
		var chunk := map.chunk_at(pos)
		var list: PackedFloat32Array = world.rock_sites.get(chunk, PackedFloat32Array())
		list.append_array([pos.x, pos.z, rng.randf() * TAU, model, size])
		world.rock_sites[chunk] = list
		_rock_ground(world, pos, r + float(ncfg.get("formation_ground", 3.6)))
	return sites


## Up to `count` deposits around a formation; returns how many were placed.
static func _ring_nodes(world: WorldState, rng: RandomNumberGenerator, ncfg: Dictionary, st: Dictionary, site: Vector3,
		count: int, rocky: Array) -> int:
	var placed := 0
	var kind := ""
	for attempt in count * 8:
		if placed >= count:
			break
		var a := rng.randf() * TAU
		var d := site.y + rng.randf_range(0.7, 2.6)
		var got := _add_node(world, rng, ncfg, st, Vector3(site.x + cos(a) * d, 0, site.z + sin(a) * d), rocky, true, kind)
		if not got.is_empty():
			kind = got # one vein per formation
			placed += 1
	return placed


## Up to `count` deposits on walkable ground right by a cliff or mountain flank.
static func _cliff_nodes(world: WorldState, rng: RandomNumberGenerator, ncfg: Dictionary, st: Dictionary, rect: Rect2,
		count: int, rocky: Array) -> int:
	if count <= 0:
		return 0
	var map := world.map
	var c0 := map.cell_of(Vector3(rect.position.x + 1.5, 0, rect.position.y + 1.5))
	var c1 := map.cell_of(Vector3(rect.end.x - 1.5, 0, rect.end.y - 1.5))
	var edge: Array[Vector2i] = []
	for y in range(c0.y, c1.y + 1):
		var before := map.cell_solid(Vector2i(c0.x - 1, y))
		var here := map.cell_solid(Vector2i(c0.x, y))
		for x in range(c0.x, c1.x + 1):
			var after := map.cell_solid(Vector2i(x + 1, y))
			if not here and (before or after or map.cell_solid(Vector2i(x, y - 1)) or map.cell_solid(Vector2i(x, y + 1))):
				edge.append(Vector2i(x, y))
			before = here
			here = after
	var reach := float(ncfg.get("cliff_reach", 4.5))
	var size: Array = ncfg.get("cluster_size", [4, 10])
	var edge_set := {}
	for c in edge:
		edge_set[c] = true
	var placed := 0
	for k in edge.size(): # seeded shuffle
		if placed >= count:
			break
		var o := rng.randi_range(k, edge.size() - 1)
		var cell := edge[o]
		edge[o] = edge[k]
		var pos := Vector3(map.bounds.position.x + (cell.x + rng.randf()) * WorldMap.CELL, 0,
			map.bounds.position.y + (cell.y + rng.randf()) * WorldMap.CELL)
		if not rect.has_point(Vector2(pos.x, pos.z)) or not map.rock_within(pos, reach):
			continue
		var kind := _add_node(world, rng, ncfg, st, pos, rocky, true)
		if kind.is_empty():
			continue
		placed += 1
		# A short run of the same deposit along the wall.
		var run := mini(rng.randi_range(int(size[0]), int(size[1])) - 1, count - placed)
		var got := 0
		for tries in run * 8:
			if got >= run:
				break
			var near := cell + Vector2i(rng.randi_range(-4, 4), rng.randi_range(-4, 4))
			if not edge_set.has(near):
				continue
			var q := Vector3(map.bounds.position.x + (near.x + rng.randf()) * WorldMap.CELL, 0,
				map.bounds.position.y + (near.y + rng.randf()) * WorldMap.CELL)
			if rect.has_point(Vector2(q.x, q.z)) and map.rock_within(q, reach) \
					and not _add_node(world, rng, ncfg, st, q, rocky, true, kind).is_empty():
				got += 1
		placed += got
	return placed


## Marks rocky ground around a point in every chunk the patch reaches.
static func _rock_ground(world: WorldState, pos: Vector3, radius: float) -> void:
	var map := world.map
	var a := map.chunk_at(pos - Vector3(radius, 0, radius))
	var b := map.chunk_at(pos + Vector3(radius, 0, radius))
	for cy in range(a.y, b.y + 1):
		for cx in range(a.x, b.x + 1):
			var c := Vector2i(cx, cy)
			var list: PackedFloat32Array = world.rock_ground.get(c, PackedFloat32Array())
			list.append_array([pos.x, pos.z, radius])
			world.rock_ground[c] = list


## Highest defined node tier of `kind` not above `tier` (at least tier 1).
static func _node_def(data: GameData, kind: String, tier: int) -> NodeDef:
	for t in range(maxi(1, tier), 0, -1):
		var def: NodeDef = data.nodes.get(StringName("%s_t%d" % [kind, t]))
		if def:
			return def
	return null


static func _free_spot(world: WorldState, pos: Vector3, ncfg: Dictionary) -> bool:
	var map := world.map
	if not map.is_walkable(pos) or not map.cell_open(pos):
		return false
	if map.road_distance(Vector2(pos.x, pos.z)) < float(ncfg.get("road_margin", 3.0)):
		return false
	var margin := float(ncfg.get("city_margin", 5.0))
	for c: CityDef in world.data.cities.values():
		if absf(pos.x - c.center.x) < c.half_size + margin and absf(pos.z - c.center.z) < c.half_size + margin:
			return false
		for gi in c.gates.size():
			if pos.distance_to(c.gate_point(gi, 4.0)) < 6.0:
				return false
	return Vector2(pos.x - WorldState.SPAWN.x, pos.z - WorldState.SPAWN.z).length() > 6.0


static func _place_camps(world: WorldState, s: Vector2i, rng: RandomNumberGenerator, ccfg: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var biome := world.map.biome_of_sector(s)
	var per: Array = ccfg.get("per_sector", [1, 2])
	_add_camps(world, s, rng, ccfg, biome.get("monsters", {}), rng.randi_range(int(per[0]), int(per[1])), out)
	return out


## Extra camps of game only (hides), so hunting doesn't bring more bandits (D-380).
## A pass of its own after all sectors, with its own random stream: node layouts and
## the indices of the older camps stay as they were in existing saves.
static func _place_game_camps(world: WorldState, ccfg: Dictionary) -> void:
	var map := world.map
	var rng := RandomNumberGenerator.new()
	for sy in map.sectors.y:
		for sx in map.sectors.x:
			var s := Vector2i(sx, sy)
			var biome := map.biome_of_sector(s)
			var game: Array = biome.get("game_camps", [0, 0])
			if int(game[1]) <= 0:
				continue
			rng.seed = hash([world.seed_value, "game", sx, sy])
			var rect := map.sector_rect(s)
			var near: Array[Dictionary] = []
			for c: Dictionary in world.wild_camps:
				if rect.has_point(Vector2((c["pos"] as Vector3).x, (c["pos"] as Vector3).z)):
					near.append(c)
			var before := near.size()
			_add_camps(world, s, rng, ccfg, biome.get("game", {}), rng.randi_range(int(game[0]), int(game[1])), near)
			world.wild_camps.append_array(near.slice(before))


## Places up to `count` more camps of the `monsters` weights into `out` (spaced apart).
static func _add_camps(world: WorldState, s: Vector2i, rng: RandomNumberGenerator, ccfg: Dictionary, monsters: Dictionary, count: int, out: Array[Dictionary]) -> void:
	if monsters.is_empty() or count <= 0:
		return
	var map := world.map
	var rect := map.sector_rect(s).grow(-12.0)
	var want := out.size() + count
	var top := int(ccfg.get("max_tier", GameData.MAX_TIER))
	var counts: Array = ccfg.get("count", [2, 4])
	var attempts := 0
	while out.size() < want and attempts < 60:
		attempts += 1
		var pos := Vector3(rng.randf_range(rect.position.x, rect.end.x), 0, rng.randf_range(rect.position.y, rect.end.y))
		var dist := map.city_distance(pos)
		if dist < float(ccfg.get("min_city_distance", 85.0)) or not map.is_walkable(pos) or not map.cell_open(pos):
			continue
		if map.road_distance(Vector2(pos.x, pos.z)) < 10.0:
			continue
		var close := false
		for c in out:
			if (c["pos"] as Vector3).distance_to(pos) < 30.0:
				close = true
		if close:
			continue
		var tier := clampi(map.tier_at(pos), 1, top)
		var allowed := {}
		for k: String in monsters:
			var def: MonsterDef = world.data.monsters.get(StringName(k))
			if def and def.min_tier <= tier:
				allowed[k] = monsters[k]
		if allowed.is_empty():
			continue
		var monster := StringName(_pick(allowed, rng))
		out.append({"monster": monster, "tier": tier, "pos": pos, "count": rng.randi_range(int(counts[0]), int(counts[1])), "wild": true})


static func _pick(weights: Dictionary, rng: RandomNumberGenerator) -> String:
	var total := 0.0
	for k: String in weights:
		total += float(weights[k])
	var r := rng.randf() * total
	for k: String in weights:
		r -= float(weights[k])
		if r <= 0.0:
			return k
	return str(weights.keys()[0])
