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
	world.wild_camps.clear()
	for sy in map.sectors.y:
		for sx in map.sectors.x:
			var s := Vector2i(sx, sy)
			rng.seed = hash([world.seed_value, "sector", sx, sy])
			var camps := _place_camps(world, s, rng, ccfg)
			world.wild_camps.append_array(camps)
			_place_nodes(world, s, rng, ncfg, camps)


static func _place_nodes(world: WorldState, s: Vector2i, rng: RandomNumberGenerator, ncfg: Dictionary, camps: Array[Dictionary]) -> void:
	var map := world.map
	var biome := map.biome_of_sector(s)
	var rect := map.sector_rect(s)
	var want := int(biome.get("density", 25))
	var spacing := float(ncfg.get("min_spacing", 3.4))
	var variety := float(ncfg.get("tier_variety", 0.2))
	var taken: Array[Vector3] = []
	var uids := PackedStringArray()
	var attempts := 0
	while taken.size() < want and attempts < want * 12:
		attempts += 1
		var pos := Vector3(rng.randf_range(rect.position.x + 1.5, rect.end.x - 1.5), 0, rng.randf_range(rect.position.y + 1.5, rect.end.y - 1.5))
		if not _free_spot(world, pos, ncfg):
			continue
		var close := false
		for o in taken:
			if o.distance_to(pos) < spacing:
				close = true
				break
		for c in camps:
			if (c["pos"] as Vector3).distance_to(pos) < 7.0:
				close = true
		if close:
			continue
		var b := map.biome_at(pos)
		var kind := _pick(b.get("nodes", {"tree": 1.0}), rng)
		var tier := map.tier_at(pos)
		if rng.randf() < variety:
			tier += 1 if rng.randf() < 0.5 else -1
		var cap: Dictionary = b.get("node_max_tier", {})
		if cap.has(kind):
			tier = mini(tier, int(cap[kind]))
		var low: Dictionary = b.get("node_t1_share", {})
		if low.has(kind) and rng.randf() < float(low[kind]):
			tier = 1
		var def := _node_def(world.data, kind, tier)
		if def == null:
			continue
		taken.append(pos)
		var uid := "s%d_%d_%d" % [s.x, s.y, taken.size()]
		world.add_node(uid, def, pos)
		uids.append(uid)
		var chunk := map.chunk_at(pos)
		var in_chunk: PackedStringArray = world.chunk_nodes.get(chunk, PackedStringArray())
		in_chunk.append(uid)
		world.chunk_nodes[chunk] = in_chunk
	world.sector_nodes[s] = uids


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
	var map := world.map
	var biome := map.biome_of_sector(s)
	var monsters: Dictionary = biome.get("monsters", {})
	if monsters.is_empty():
		return out
	var rect := map.sector_rect(s).grow(-12.0)
	var per: Array = ccfg.get("per_sector", [1, 2])
	var want := rng.randi_range(int(per[0]), int(per[1]))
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
	return out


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
