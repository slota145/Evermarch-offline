extends TestCase

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _generated(seed_value: int = 3) -> WorldState:
	var w := WorldState.create_new(gd, seed_value)
	w.population.enabled = false
	w.generate_world()
	return w


func test_sectors_names_and_biomes() -> void:
	var m := WorldMap.new(gd, 1)
	assert_eq(m.sectors, Vector2i(8, 8))
	var home: CityDef = gd.cities[&"dawnhold"]
	var home_pos := home.center
	assert_eq(m.bounds, Rect2(-800, -2110, 2560, 2560))
	assert_eq(m.chunks, Vector2i(16, 16), "a sector is 2 x 2 chunks")
	assert_eq(m.sector_of_chunk(m.chunk_at(home_pos)), Vector2i(2, 6))
	assert_eq(m.sector_at(home.center), Vector2i(2, 6), "the town sits in the middle of its sector")
	assert_eq(m.sector_rect(Vector2i(2, 6)).get_center(), Vector2(home.center.x, home.center.z))
	assert_eq(WorldMap.sector_name(Vector2i(2, 6)), "C7")
	assert_eq(m.biome_of_sector(Vector2i(2, 6)).get("id"), "glade")
	# Six cities in a ring, each in its own biome.
	var seen := {}
	for c: CityDef in gd.cities.values():
		seen[m.biome_id_at(c.center)] = true
	assert_eq(seen.size(), 6)
	assert_eq(m.biome_of_sector(Vector2i(0, 0)).get("id"), "snow")
	assert_eq(m.biome_of_sector(Vector2i(7, 7)).get("id"), "desert")
	assert_eq(m.biome_of_sector(Vector2i(7, 3)).get("id"), "swamp")


func test_sector_tiers_grow_from_the_town_and_set_the_zone() -> void:
	var m := WorldMap.new(gd, 1)
	var zones := ZoneMap.new(gd)
	zones.map = m
	assert_eq(m.tier_of_sector(Vector2i(2, 6)), 1, "home sector")
	assert_eq(m.tier_of_sector(Vector2i(3, 3)), 6, "the heart of the world is the most dangerous")
	var seen := {}
	for sy in m.sectors.y:
		for sx in m.sectors.x:
			var t := m.tier_of_sector(Vector2i(sx, sy))
			seen[t] = true
			assert_true(t >= 1 and t <= 6)
			if sx + 1 < m.sectors.x:
				assert_true(absi(t - m.tier_of_sector(Vector2i(sx + 1, sy))) <= 2, "gentle steps")
			if absi(sx - 2) + absi(sy - 6) == 1:
				assert_true(t <= 2, "safe around the town")
			elif maxi(absi(sx - 2), absi(sy - 6)) == 1:
				assert_true(t <= 3, "safe around the town")
	for t in range(1, 7):
		assert_true(seen.has(t), "tier %d somewhere" % t)
	assert_eq(zones.zone_of_tier(1), ZoneMap.BLUE)
	assert_eq(zones.zone_of_tier(2), ZoneMap.BLUE)
	assert_eq(zones.zone_of_tier(3), ZoneMap.YELLOW)
	assert_eq(zones.zone_of_tier(4), ZoneMap.YELLOW)
	assert_eq(zones.zone_of_tier(5), ZoneMap.RED)
	assert_eq(zones.zone_of_tier(6), ZoneMap.BLACK)
	for sy in m.sectors.y:
		for sx in m.sectors.x:
			var c := m.sector_rect(Vector2i(sx, sy)).get_center()
			assert_eq(zones.zone_at(Vector3(c.x, 0, c.y)), zones.zone_of_tier(m.tier_of_sector(Vector2i(sx, sy))))
	assert_eq(zones.zone_at(gd.cities[&"dawnhold"].center), ZoneMap.BLUE)
	# Tiers are drawn by hand (world.json tier_map): the same in every world.
	var other := WorldMap.new(gd, 2)
	for sy in m.sectors.y:
		for sx in m.sectors.x:
			assert_eq(other.tier_of_sector(Vector2i(sx, sy)), m.tier_of_sector(Vector2i(sx, sy)))


func test_plateaus_have_cliffs_and_every_large_one_a_ramp() -> void:
	var m := WorldMap.new(gd, 1)
	# Snowy north: several levels stacked; glades by the town: mostly flat.
	var high := 0
	var levels := {}
	var snow := m.sector_rect(Vector2i(0, 0))
	for i in 400:
		var x := snow.position.x + 20.0 + (i % 20) * 6.0
		var z := snow.position.y + 20.0 + (i / 20) * 6.0
		var h := m.height_at(x, z)
		levels[int(floorf(m._eval(x, z).w))] = true
		if h > 5.5:
			high += 1
	assert_true(levels.size() >= 3, "stacked plateaus in the mountains: %s" % [levels.keys()])
	assert_true(high > 20)
	# Find a cliff: two points 4 m apart, one level apart, not walkable between.
	var cliff_found := false
	var ramp_found := false
	var r := m.sector_rect(Vector2i(2, 1))
	for i in 4000:
		var x := r.position.x + float(i % 80) * 2.0
		var z := r.position.y + float(i / 80) * 3.2
		var a := m._eval(x, z)
		var b := m._eval(x + 4.0, z)
		if floorf(a.w) == floorf(b.w) or a.y >= 0.5 or b.y >= 0.5 or a.z >= 0.5 or b.z >= 0.5:
			continue
		var blocked := false
		for k in 9:
			if not m.is_walkable(Vector3(x + k * 0.5, 0, z)):
				blocked = true
		if blocked:
			cliff_found = true
		else:
			ramp_found = true
	assert_true(cliff_found, "cliffs between levels")
	assert_true(ramp_found, "ramps between levels")
	# Open ground on the path grid is reachable from the town.
	var home: CityDef = gd.cities[&"dawnhold"]
	var start := home.center + Vector3(0, 0, home.half_size + 4.0)
	var checked := 0
	for i in 30:
		var p := Vector3(-500 + (i * 157) % 1150, 0, -530 + (i * 311) % 1150)
		if not m.cell_open(p):
			continue
		var route := m.route(start, p)
		assert_true(route[route.size() - 1].distance_to(p) < 0.01)
		for k in route.size() - 1:
			assert_true(m._line_clear(route[k], route[k + 1]) or k == 0, "route stays on open ground")
		checked += 1
	assert_true(checked > 10)


func test_terrain_is_deterministic_and_flat_in_town() -> void:
	var a := WorldMap.new(gd, 5)
	var b := WorldMap.new(gd, 5)
	var c := WorldMap.new(gd, 6)
	assert_almost_eq(a.height_at(120, 77), b.height_at(120, 77), 1e-6)
	var differs := false
	for i in 20:
		if absf(a.height_at(i * 13.0, 40) - c.height_at(i * 13.0, 40)) > 0.01:
			differs = true
	assert_true(differs, "another seed, other hills")
	var home: CityDef = gd.cities[&"dawnhold"]
	assert_almost_eq(a.height_at(home.center.x + 5, home.center.z), 0.0, 1e-4, "town is flat")
	assert_true(a.is_walkable(WorldState.SPAWN))
	assert_false(a.is_walkable(Vector3(-797, 0, -1000)), "mountains rim the world")
	assert_false(a.is_walkable(Vector3(2000, 0, 0)), "outside")



func test_city_gap_measures_the_square_of_the_walls() -> void:
	var m := WorldMap.new(gd, 5)
	var home: CityDef = gd.cities[&"dawnhold"]
	var corner := home.center + Vector3(home.half_size - 4.0, 0, home.half_size - 4.0)
	assert_true(m.city_distance(corner) > 26.0, "a corner lot is far from the centre")
	assert_almost_eq(m.city_gap(corner), -4.0, 1e-4, "but inside the walls")
	assert_almost_eq(m.city_gap(home.center + Vector3(home.half_size + 10.0, 0, 3.0)), 10.0, 1e-4)


func test_route_goes_around_water_and_through_the_gate() -> void:
	var m := WorldMap.new(gd, 1)
	# Find a lake in the swamp and two open points on its sides.
	var lake := Vector3.ZERO
	for z in range(-110, 370, 4):
		for x in range(400, 700, 4):
			if m.is_water(x, z) and m.is_water(x + 6, z) and m.is_water(x - 6, z):
				lake = Vector3(x, 0, z)
				break
		if lake != Vector3.ZERO:
			break
	assert_ne(lake, Vector3.ZERO, "the swamp has lakes")
	var a := lake + Vector3(-1, 0, 0)
	var b := lake + Vector3(1, 0, 0)
	while not m.cell_open(a):
		a.x -= 2.0
	while not m.cell_open(b):
		b.x += 2.0
	var r := m.route(a, b)
	assert_true(r.size() > 2, "bends around")
	for i in r.size() - 1:
		for k in 10:
			var p := r[i].lerp(r[i + 1], k / 10.0)
			assert_false(m.is_water(p.x, p.z), "never swims")
	var home: CityDef = gd.cities[&"dawnhold"]
	var out := m.route(home.center, Vector3(100, 0, -30))
	var gate := home.gate_point(home.best_gate(home.center, Vector3(100, 0, -30)), 0.0)
	assert_eq(gate, home.center + Vector3(home.half_size, 0, 0), "the east gate is closest")
	var through := false
	for q in out:
		through = through or q.distance_to(gate) < 4.0
	assert_true(through, "leaves through the gate")


func test_resources_grow_in_clusters_of_one_kind() -> void:
	var w := _generated()
	var lonely := 0
	var plants := 0
	var offsets := {}
	for n: ResourceNodeState in w.nodes.values():
		var kind := String(n.def.id).get_slice("_t", 0)
		var b := w.map.biome_at(n.position)
		if not (n.def.tier == 1 and (b.get("node_t1_share", {}).has(kind) or b.get("node_max_tier", {}).has(kind))):
			var o := n.def.tier - maxi(1, mini(w.map.tier_at(n.position), GameData.MAX_TIER))
			offsets[o] = int(offsets.get(o, 0)) + 1
		if kind != "fiber" and kind != "herb":
			continue
		plants += 1
		var mates := 0
		for uid: String in w.chunk_nodes.get(w.map.chunk_at(n.position), PackedStringArray()):
			var m: ResourceNodeState = w.nodes[uid]
			if m != n and m.def.id.begins_with(kind) and m.position.distance_to(n.position) < 13.0:
				mates += 1
		if mates == 0:
			lonely += 1
	assert_true(plants > 1000, "plants: %d" % plants)
	assert_true(lonely < plants * 0.1, "plants grow with others of their kind: %d lonely of %d" % [lonely, plants])
	# Mostly the sector's tier or one below, rarely one above (D-367).
	var up := int(offsets.get(1, 0))
	var same := int(offsets.get(0, 0))
	var down := int(offsets.get(-1, 0))
	assert_true(up > 0 and up * 3 < same and up * 3 < down + same, "tiers: %s" % offsets)


func test_stone_and_ore_lie_only_by_cliffs_and_big_rocks() -> void:
	var w := _generated()
	var sites: Array[Vector2] = []
	for list: PackedFloat32Array in w.rock_sites.values():
		for k in range(0, list.size(), 5):
			var at := Vector3(list[k], 0, list[k + 1])
			sites.append(Vector2(at.x, at.z))
			assert_true(w.map.is_walkable(at), "a formation stands on open ground")
			assert_false(w.map.rock_within(at, 12.0), "formations fill ground away from cliffs")
			assert_true(w.map.road_distance(Vector2(at.x, at.z)) > 8.0 and w.map.city_distance(at) > 55.0, "clear of roads and cities")
	assert_true(sites.size() >= 20, "formations: %d" % sites.size())
	var deposits := 0
	var loose := 0
	var by_site := 0
	for n: ResourceNodeState in w.nodes.values():
		var kind := String(n.def.id).get_slice("_t", 0)
		var p := Vector2(n.position.x, n.position.z)
		var at_site := false
		for s in sites:
			if s.distance_to(p) < 9.0:
				at_site = true
				break
		if kind != "rock" and kind != "ore":
			assert_false(at_site and sites.any(func(s: Vector2) -> bool: return s.distance_to(p) < 3.0), "nothing grows inside a formation")
			continue
		deposits += 1
		if at_site:
			by_site += 1
		elif not w.map.rock_within(n.position, 4.5): # the generator's own reach (world.json cliff_reach)
			loose += 1
	assert_true(deposits > 3000, "deposits: %d" % deposits)
	assert_eq(loose, 0, "every deposit is by a cliff or a big rock")
	assert_true(by_site >= sites.size() * 3, "formations carry deposits: %d" % by_site)
	assert_true(w.rock_ground.size() > 50, "rocky ground is marked for the terrain")


func test_world_gen_places_nodes_by_biome_and_distance() -> void:
	var w := _generated()
	assert_true(w.nodes.size() > 1200, "nodes: %d" % w.nodes.size())
	assert_eq(w.sector_nodes.size(), 64)
	var listed := 0
	for uids: PackedStringArray in w.sector_nodes.values():
		listed += uids.size()
	assert_eq(listed, w.nodes.size(), "every node is listed with its sector")
	assert_true(w.chunk_nodes.size() >= 250, "chunks list their nodes: %d" % w.chunk_nodes.size())
	var near_tiers := 0.0
	var near := 0
	var far_tiers := 0.0
	var far := 0
	for n: ResourceNodeState in w.nodes.values():
		assert_true(w.map.is_walkable(n.position), "node on open ground")
		var t := w.map.tier_at(n.position)
		var b := w.map.biome_at(n.position)
		var kind := String(n.def.id).get_slice("_t", 0)
		if n.def.tier == 1 and (b.get("node_t1_share", {}).has(kind) or b.get("node_max_tier", {}).has(kind)):
			continue # the biome's own T1 tree look (D-352)
		assert_true(absi(n.def.tier - mini(t, GameData.MAX_TIER)) <= 1, "node tier follows the sector tier")
		if t == 1:
			near_tiers += n.def.tier
			near += 1
		elif t >= 3:
			far_tiers += n.def.tier
			far += 1
	assert_true(near > 0 and far > 0)
	assert_true(near_tiers / near < 1.5 and far_tiers / far > 2.5, "higher tiers further out")
	# Snowy mountains are rich in ore, forests in trees.
	var trees := {"snow": 0, "forest": 0}
	var total := {"snow": 0, "forest": 0}
	for n: ResourceNodeState in w.nodes.values():
		var b := w.map.biome_id_at(n.position)
		if total.has(b):
			total[b] += 1
			if n.def.shape == &"tree":
				trees[b] += 1
	assert_true(float(trees["forest"]) / total["forest"] > 0.5)
	# Every tree in the world is a node (no decorative ones), so snow has some too.
	assert_true(float(trees["snow"]) / total["snow"] < 0.35)
	# Same seed, same nodes (saves rely on stable ids).
	var w2 := _generated()
	assert_eq(w2.nodes.keys(), w.nodes.keys())
	assert_eq(w2.nodes["s0_0_1"].position, w.nodes["s0_0_1"].position)


func test_wild_camps_spawn_far_out_and_sleep_without_anyone_near() -> void:
	var w := _generated()
	assert_true(w.wild_camps.size() > 150)
	for c in w.wild_camps:
		assert_true(w.map.city_distance(c["pos"]) >= 90.0)
		assert_eq(int(c["tier"]), mini(w.map.tier_at(c["pos"]), GameData.MAX_TIER))
		assert_true(gd.monsters[c["monster"]].min_tier <= int(c["tier"]), "no bears below their tier")
	var far: Combatant = null
	for m in w.monsters.monsters:
		if w.map.city_distance(m["home"]) > 250.0 and not m["def"].flee:
			far = m["unit"]
			break
	var before := far.position
	var t := w.sim_time
	for i in 100:
		t += 0.1
		w.update(t)
	assert_eq(far.position, before, "asleep")
	w.player_position = far.position + Vector3(3, 0.1, 0)
	for i in 30:
		t += 0.1
		w.update(t)
		w.player_position = far.position + Vector3(3, 0.1, 0)
	assert_true(w.player_unit.hp < w.player_unit.max_hp, "wakes up and attacks")


func test_saved_node_state_survives_with_generated_world() -> void:
	var w := _generated()
	var uid: String = w.nodes.keys()[10]
	w.nodes[uid].harvest(w.sim_time)
	var left: int = w.nodes[uid].charges
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.seed_value = int(saved["seed"])
	loaded.generate_world()
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.nodes[uid].charges, left)
	assert_eq(loaded.wild_camps.size(), w.wild_camps.size())


## D-368: off screen, gatherers walk to where their resource really grows, and a city's
## gatherers are mostly of the kinds that grow nearby.
func test_gatherers_follow_the_biomes_of_their_city() -> void:
	var w := _generated(1)
	var pop := w.population
	var ore1: NodeDef = null
	var tree1: NodeDef = null
	for n in gd.nodes_by_shape(&"tree"):
		if n.tier == 1:
			tree1 = n
	for n in gd.nodes_by_shape(&"ore"):
		if n.tier == 1:
			ore1 = n
	# Thornwood stands in the forest, Stonewatch in the highlands.
	assert_true(pop.gather_reach(&"thornwood", ore1) > 3.0 * pop.gather_reach(&"thornwood", tree1), "ore is far from the forest city")
	assert_true(pop.gather_reach(&"stonewatch", tree1) > pop.gather_reach(&"stonewatch", ore1), "ore is near the highland city")
	assert_true(pop.shape_is_local(&"thornwood", &"tree") and not pop.shape_is_local(&"thornwood", &"ore"))
	var no_tool := 0
	var gatherers := 0
	for cid: StringName in gd.cities:
		var local := 0
		var far := 0
		for a in pop.agents:
			if a.city != cid or a.kind != &"gather":
				continue
			if pop.shape_is_local(cid, a.node_shape):
				local += 1
			else:
				far += 1
			var tools := 0
			for t in range(1, 7):
				tools += a.inventory.count_of(StringName("%s_t%d" % [a.tool_type, t]))
			if tools == 0: # a tool may have broken during the warm-up
				no_tool += 1
			gatherers += 1
		assert_true(local > 0 and far * 3 <= local, "%s: %d local / %d far gatherers" % [cid, local, far])
	assert_true(no_tool * 10 <= gatherers, "gatherers with a tool for their trade: %d of %d" % [gatherers - no_tool, gatherers])


## D-381: extra camps of game in every biome, after the older camps, without moving nodes.
func test_game_camps_add_hides_everywhere_without_moving_the_old_world() -> void:
	var w := _generated()
	var biomes := {}
	var hides := 0
	for c in w.wild_camps:
		var def: MonsterDef = gd.monsters[c["monster"]]
		if not def.loot.is_empty() and bool(def.loot[0].get("skin", false)):
			hides += 1
			biomes[w.map.biome_of_sector(w.map.sector_at(c["pos"])).get("id", "")] = true
	assert_eq(biomes.size(), w.map.cfg["biomes"].size(), "game lives in every biome: %s" % [biomes.keys()])
	# Without the game pass the old camps and all nodes are exactly as before.
	var old := WorldState.create_new(gd, w.seed_value)
	old.map = WorldMap.new(gd, w.seed_value)
	old.map._biomes = old.map._biomes.duplicate(true) # don't touch the shared game data
	for b: Dictionary in old.map._biomes.values():
		b["game_camps"] = [0, 0]
	WorldGen.populate(old)
	assert_true(w.wild_camps.size() > old.wild_camps.size() + 50, "%d > %d" % [w.wild_camps.size(), old.wild_camps.size()])
	for i in old.wild_camps.size():
		assert_eq(w.wild_camps[i]["pos"], old.wild_camps[i]["pos"])
	assert_eq(w.nodes.keys(), old.nodes.keys())
	assert_eq(w.nodes["s0_0_1"].position, old.nodes["s0_0_1"].position)
