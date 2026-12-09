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
	assert_eq(m.bounds, Rect2(-320, -320, 640, 640))
	var home: CityDef = gd.cities[&"dawnhold"]
	assert_eq(m.sector_at(home.center), Vector2i(4, 3))
	assert_eq(WorldMap.sector_name(Vector2i(4, 3)), "E4")
	assert_eq(m.biome_of_sector(Vector2i(4, 3)).get("id"), "glade")
	assert_eq(m.biome_of_sector(Vector2i(0, 0)).get("id"), "snow")
	assert_eq(m.biome_of_sector(Vector2i(0, 4)).get("id"), "desert")
	assert_eq(m.biome_of_sector(Vector2i(7, 4)).get("id"), "swamp")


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
	assert_false(a.is_walkable(Vector3(-318, 0, 0)), "mountains rim the world")
	assert_false(a.is_walkable(Vector3(400, 0, 0)), "outside")


func test_route_goes_around_water_and_through_the_gate() -> void:
	var m := WorldMap.new(gd, 1)
	# Find a lake in the swamp and two open points on its sides.
	var lake := Vector3.ZERO
	for z in range(60, 300, 4):
		for x in range(160, 300, 4):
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
	var gate := home.center + home.gate
	assert_true(out[1].distance_to(gate) < 4.0, "leaves through the gate")


func test_world_gen_places_nodes_by_biome_and_distance() -> void:
	var w := _generated()
	assert_true(w.nodes.size() > 1200, "nodes: %d" % w.nodes.size())
	assert_eq(w.sector_nodes.size(), 64)
	var near_tiers := 0.0
	var near := 0
	var far_tiers := 0.0
	var far := 0
	for n: ResourceNodeState in w.nodes.values():
		assert_true(w.map.is_walkable(n.position), "node on open ground")
		var d := w.map.city_distance(n.position)
		if d < 70.0:
			near_tiers += n.def.tier
			near += 1
		elif d > 200.0:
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
	assert_true(float(trees["snow"]) / total["snow"] < 0.25)
	# Same seed, same nodes (saves rely on stable ids).
	var w2 := _generated()
	assert_eq(w2.nodes.keys(), w.nodes.keys())
	assert_eq(w2.nodes["s0_0_1"].position, w.nodes["s0_0_1"].position)


func test_wild_camps_spawn_far_out_and_sleep_without_anyone_near() -> void:
	var w := _generated()
	assert_true(w.wild_camps.size() > 40)
	for c in w.wild_camps:
		assert_true(w.map.city_distance(c["pos"]) >= 85.0)
	var far: Combatant = null
	for m in w.monsters.monsters:
		if w.map.city_distance(m["home"]) > 250.0:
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
