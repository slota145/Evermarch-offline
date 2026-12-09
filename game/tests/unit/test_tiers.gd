extends TestCase
## Tiers T1..T6: item chains from the generator, new resources and stations, game animals.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_every_chain_reaches_tier_six() -> void:
	for id in [&"log_t6", &"fiber_t6", &"herb_t6", &"hide_t6", &"plank_t6", &"cloth_t6", &"leather_t6",
			&"sickle_t6", &"sword_t6", &"plate_chest_t6", &"leather_feet_t6", &"cloth_head_t6"]:
		assert_true(gd.items.has(id), "item %s" % id)
	assert_eq(gd.items[&"sickle_t1"].tool_type, &"sickle")
	assert_true(gd.nodes.has(&"fiber_t6") and gd.nodes.has(&"herb_t1"))
	assert_eq(gd.nodes[&"herb_t4"].tool_type, &"sickle")


func test_values_grow_with_tier() -> void:
	for chain in ["log", "ore", "fiber", "herb", "hide", "plank", "bar", "cloth", "leather", "axe", "sword", "plate_chest"]:
		for t in range(2, GameData.MAX_TIER + 1):
			var lo: ItemDef = gd.items[StringName("%s_t%d" % [chain, t - 1])]
			var hi: ItemDef = gd.items[StringName("%s_t%d" % [chain, t])]
			assert_true(hi.value > lo.value * 2.0, "%s T%d worth more than T%d" % [chain, t, t - 1])


func test_new_stations_refine_fiber_and_hide() -> void:
	var cloth: RecipeDef = gd.recipes[&"cloth_t2"]
	assert_eq(cloth.station, &"loom")
	var leather: RecipeDef = gd.recipes[&"leather_t3"]
	assert_eq(leather.station, &"tannery")
	assert_eq(leather.inputs.get(&"hide_t3"), 2)
	assert_eq(leather.inputs.get(&"leather_t2"), 1)
	var jacket: RecipeDef = gd.recipes[&"leather_chest_t1"]
	assert_eq(jacket.inputs.keys(), [&"leather_t1"], "leather armor is made of tanned leather")
	var stations: Array = gd.rules["stations"]
	assert_true(stations.has("loom") and stations.has("tannery"))
	var city: CityDef = gd.cities.values()[0]
	assert_true(city.stations.has(&"loom") and city.stations.has(&"tannery"))
	assert_eq(city.gather_distance.size(), GameData.MAX_TIER)


func test_monster_min_tier_and_mastery_levels() -> void:
	assert_eq(gd.monsters[&"bear"].min_tier, 4)
	assert_eq(gd.monsters[&"bandit_warrior"].min_tier, 5)
	assert_eq(gd.monsters[&"wolf"].min_tier, 1)
	assert_true(gd.monsters[&"deer"].flee)
	assert_eq(Mastery.required_level(gd, 6), 90)


func test_deer_flees_inside_its_leash_and_never_bites() -> void:
	var w := WorldState.create_new(gd, 1, {"name": "A"})
	w.population.enabled = false
	var home := w.player_position + Vector3(10, 0, 0)
	w.monsters.spawn_list([{"monster": &"deer", "tier": 1, "pos": home, "count": 1}], w.sim_time)
	var deer: Combatant = w.monsters.monsters[-1]["unit"]
	var def: MonsterDef = w.monsters.monsters[-1]["def"]
	w.player_position = deer.position + Vector3(-2, 0, 0)
	deer.target = w.player_unit.id # as if hit
	var hp := w.player_unit.hp
	var t := w.sim_time
	var max_off := 0.0
	for i in 80:
		t += 0.1
		w.update(t)
		max_off = maxf(max_off, Vector3(deer.position.x - home.x, 0, deer.position.z - home.z).length())
	var gap := Vector3(deer.position.x - w.player_position.x, 0, deer.position.z - w.player_position.z).length()
	assert_true(gap > 6.0, "ran away (%.1f m)" % gap)
	assert_true(max_off <= def.leash + 3.0, "stays near its home")
	assert_eq(w.player_unit.hp, hp, "game animals do not attack")
	assert_true(deer.alive)
