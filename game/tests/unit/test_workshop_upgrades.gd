extends TestCase
## M10d: workshop upgrades (unlocked by the craft guild), crafting with time.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _grown(id: StringName = &"dawnhold") -> CityMarket:
	var m := CityMarket.new(gd.cities[id], gd, Wallet.new(0))
	m.growth.built.assign([&"houses", &"tavern", &"warehouse", &"craft_guild"])
	m.growth.apply_to_city()
	return m


func test_upgrades_locked_until_the_guild() -> void:
	var m := CityMarket.new(gd.cities[&"dawnhold"], gd, Wallet.new(0))
	var g := m.growth
	assert_false(g.upgrades_unlocked())
	assert_eq(g.upgradable().size(), 0)
	assert_eq(g.choose_upgrade(&"smelter"), "BUILD_ERR_NOTHING")
	assert_almost_eq(g.time_mult(&"smelter"), 1.0, 1e-6)
	assert_almost_eq(g.craft_return(&"smelter"), 0.0, 1e-6)
	var grown := _grown()
	assert_true(grown.growth.upgrades_unlocked())
	assert_almost_eq(grown.growth.craft_return(&"smelter"), 0.1, 1e-6, "guild return everywhere")
	var p := grown.growth.current()
	assert_eq(p["kind"], &"upgrade")
	assert_eq(p["station"], &"smelter", "first workshop in data order")
	assert_eq(p["level"], 2)


func test_choose_and_complete_an_upgrade() -> void:
	var m := _grown()
	var g := m.growth
	var ups: Array = []
	g.station_upgraded.connect(func(st: StringName, lvl: int) -> void: ups.append([st, lvl]))
	assert_eq(g.choose_upgrade(&"loom"), "")
	assert_eq(g.current()["station"], &"loom")
	var guild_lot: Dictionary = {}
	var loom_lot: Dictionary = {}
	for lot in gd.cities[&"dawnhold"].lots:
		if lot["station"] == &"loom":
			loom_lot = lot
		if lot.get("project") == &"craft_guild":
			guild_lot = lot
	assert_true(bool(loom_lot.get("upgrading", false)), "scaffolding on the loom")
	assert_true(bool(guild_lot.get("board", false)), "delivery board at the guild")
	# Deliveries started: switching is refused.
	var item: StringName = g.current()["cost"].keys()[0]
	g.delivered[item] = 1
	assert_eq(g.choose_upgrade(&"smelter"), "BUILD_ERR_STARTED")
	assert_eq(g.choose_upgrade(&"loom"), "", "same workshop is fine")
	assert_eq(g.delivered.get(item, 0), 1, "delivery kept")
	g.finish_current()
	assert_eq(g.station_level(&"loom"), 2)
	assert_eq(ups, [[&"loom", 2]])
	assert_almost_eq(g.time_mult(&"loom"), 0.75, 1e-6)
	assert_almost_eq(g.craft_return(&"loom"), 0.15, 1e-6)
	assert_false(bool(loom_lot.get("upgrading", false)))
	assert_eq(int(loom_lot.get("level", 1)), 2)
	assert_eq(g.current()["station"], &"smelter", "next upgrade picked by default")
	g.set_station_level(&"loom", 3)
	assert_almost_eq(g.time_mult(&"loom"), 0.5, 1e-6)
	assert_almost_eq(g.craft_return(&"loom"), 0.2, 1e-6)
	assert_false(g.upgradable().has(&"loom"), "max level")


func test_upgrade_levels_are_saved() -> void:
	var m := _grown()
	m.growth.set_station_level(&"tannery", 3)
	assert_eq(m.growth.choose_upgrade(&"sawmill"), "")
	m.growth.delivered[&"plank_t3"] = 7
	var d := m.growth.to_dict()
	var m2 := _grown()
	m2.growth.load_dict(JSON.parse_string(JSON.stringify(d)))
	assert_eq(m2.growth.station_level(&"tannery"), 3)
	assert_eq(m2.growth.current()["station"], &"sawmill")
	assert_eq(m2.growth.delivered.get(&"plank_t3", 0), 7)


func test_player_crafting_takes_time() -> void:
	var w := WorldState.create_new(gd, 3)
	w.population.enabled = false
	var home := w.home_city()
	var city: CityDef = gd.cities[home]
	var r: RecipeDef = gd.recipes_for_station(&"smelter")[0]
	w.player_position = city.station_pos(&"smelter")
	w.player_inventory.clear()
	for id: StringName in r.inputs:
		w.player_inventory.add(id, r.inputs[id] * 3)
	var out: StringName = r.outputs.keys()[0]
	var before := w.player_inventory.count_of(out)
	var done: Array = []
	w.crafted.connect(func(id: StringName, n: int, _b: int) -> void: done.append(n))
	var stopped: Array = []
	w.craft_stopped.connect(func(reason: String) -> void: stopped.append(reason))
	var t := w.sim_time
	var fee := w.station_fee(r.id)
	assert_true(fee > 0, "the station charges a fee")
	var silver := w.player_wallet.silver
	w.player_wallet.silver = 0
	assert_eq(w.start_craft(r.id, 3, t), "CRAFT_ERR_NO_FEE")
	w.player_wallet.silver = silver
	assert_eq(w.start_craft(r.id, 3, t), "")
	w.update(t + r.time * 0.5)
	assert_eq(w.player_inventory.count_of(out), before, "nothing before the batch time")
	assert_true(w.craft_fraction(t + r.time * 0.5) > 0.4)
	w.update(t + r.time * 1.01)
	assert_eq(done.size(), 1)
	w.update(t + r.time * 3.01)
	assert_eq(done.size(), 3)
	assert_eq(w.player_inventory.count_of(out), before + r.outputs[out] * 3)
	assert_eq(stopped, [""], "finished")
	assert_true(w.craft_job.is_empty())
	assert_eq(w.player_wallet.silver, silver - fee * 3, "paid the fee per batch")


func test_upgraded_workshop_is_faster_and_walking_away_stops() -> void:
	var w := WorldState.create_new(gd, 3)
	w.population.enabled = false
	var home := w.home_city()
	var city: CityDef = gd.cities[home]
	var g := w.market(home).growth
	g.built.assign([&"houses", &"tavern", &"warehouse", &"craft_guild"])
	g.set_station_level(&"smelter", 3)
	var r: RecipeDef = gd.recipes_for_station(&"smelter")[0]
	w.player_position = city.station_pos(&"smelter")
	assert_almost_eq(w.workshop_time_mult(&"smelter"), 0.5, 1e-6)
	assert_almost_eq(w.workshop_return(&"smelter"), 0.2, 1e-6)
	for id: StringName in r.inputs:
		w.player_inventory.add(id, r.inputs[id] * 4)
	var t := w.sim_time
	assert_eq(w.start_craft(r.id, 4, t), "")
	assert_almost_eq(float(w.craft_job["batch"]), maxf(0.2, r.time * 0.5), 1e-6)
	var stopped: Array = []
	w.craft_stopped.connect(func(reason: String) -> void: stopped.append(reason))
	w.player_position = city.center + Vector3(0, 0, 20)
	w.update(t + 0.1)
	assert_eq(stopped, ["CRAFT_STOPPED_AWAY"])
	assert_true(w.craft_job.is_empty())


func test_agents_craft_faster_and_get_returns_in_upgraded_workshops() -> void:
	var w := WorldState.create_new(gd, 3)
	var home := w.home_city()
	var g := w.market(home).growth
	var r: RecipeDef = gd.recipes_for_station(&"smelter")[0]
	var a: Agent = w.population.agents.filter(func(x: Agent) -> bool: return x.city == home)[0]
	var durations: Array[float] = []
	for lvl in [1, 3]:
		if lvl == 3:
			g.built.assign([&"houses", &"tavern", &"warehouse", &"craft_guild"])
			g.set_station_level(&"smelter", 3)
		a.inventory.clear()
		for id: StringName in r.inputs:
			a.inventory.add(id, r.inputs[id] * 10)
		a.plan_recipe = r.id
		w.population._start_craft(a, 100.0)
		assert_eq(a.task, &"craft")
		durations.append(a.busy_until - 100.0)
	assert_almost_eq(durations[1], durations[0] * 0.5, 0.01, "level 3 halves the time")
	w.population._finish_craft(a, 200.0)
	var back := 0
	for id: StringName in r.inputs:
		back += a.inventory.count_of(id)
	assert_true(back >= floori(r.inputs.values()[0] * 10 * 0.2) , "20%% of inputs back: %d" % back)
