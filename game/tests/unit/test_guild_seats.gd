extends TestCase
## M11b: guild seats: entrance, storehouse, buildings, fast travel.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 4)
	w.population.enabled = false
	w.virtual.enabled = false
	w.guilds.seats.fit_entrances()
	return w


func _founded(w: WorldState, site: Vector3 = Vector3.INF) -> Guild:
	w.player_wallet.add(100000)
	assert_eq(w.guilds.found("Wolf Fangs", "wf", &"dawnhold", w.sim_time, site), "")
	return w.guilds.player_guild()


func _outside(w: WorldState, metres: float = 60.0) -> Vector3:
	var c: CityDef = gd.cities[&"dawnhold"]
	return c.center + Vector3(c.half_size + metres, 0, 3.0)


func _fill(w: WorldState, g: Guild, id: StringName) -> void:
	var ld := w.guilds.seats.level_data(id, w.guilds.seats.level(g, id) + 1)
	for item: StringName in ld["cost"]:
		g.stock[item] = g.stock.get(item, 0) + int(ld["cost"][item])
	g.treasury.add(int(ld["silver"]))


func test_data_is_valid() -> void:
	var seats := _world().guilds.seats
	assert_true(seats.building_ids().size() >= 3)
	for id in seats.building_ids():
		assert_true(seats.max_level(id) >= 1)
		for lvl in range(1, seats.max_level(id) + 1):
			var ld := seats.level_data(id, lvl)
			assert_true(int(ld["silver"]) > 0 and float(ld["hours"]) > 0.0)
			assert_false((ld["cost"] as Dictionary).is_empty())
			for item: StringName in ld["cost"]:
				assert_true(gd.item(item) != null, "%s level %d needs a known item (%s)" % [id, lvl, item])


func test_simulated_guilds_have_entrances_by_their_cities() -> void:
	var w := _world()
	var seen: Array[Vector3] = []
	for g: Guild in w.guilds.guilds.values():
		assert_true(g.has_entrance, "%s has an entrance" % g.id)
		var c: CityDef = gd.cities[g.city]
		assert_false(c.is_inside(g.entrance))
		assert_true(g.entrance.distance_to(c.center) < c.half_size + 60.0)
		for p in seen:
			assert_true(p.distance_to(g.entrance) > 5.0, "entrances do not overlap")
		seen.append(g.entrance)
		assert_true(w.guilds.max_members(g) >= g.members.size(), "the starting hall fits the members")


func test_entrance_is_placed_at_founding_or_later() -> void:
	var w := _world()
	var spot := _outside(w)
	var g := _founded(w, spot)
	assert_true(g.has_entrance, "founded outside a city: the entrance stands there")
	assert_almost_eq(g.entrance.x, spot.x, 0.01)
	# Moving costs silver from the treasury and cannot be done inside a city.
	var seats := w.guilds.seats
	assert_eq(seats.place_entrance(gd.cities[&"dawnhold"].center, w.sim_time), "GUILD_SEAT_ERR_CITY")
	assert_eq(seats.place_entrance(_outside(w, 120.0), w.sim_time), "GUILD_BUILD_ERR_SILVER")
	g.treasury.add(seats.move_cost(g))
	assert_eq(seats.place_entrance(_outside(w, 120.0), w.sim_time), "")
	assert_eq(g.treasury.silver, 0)
	var other: Guild = w.guilds.guilds[&"dawn_wardens"]
	assert_eq(seats.site_error(g, other.entrance + Vector3(2, 0, 0)), "GUILD_SEAT_ERR_NEAR")


func test_founding_in_a_city_leaves_the_entrance_for_later() -> void:
	var w := _world()
	var g := _founded(w, gd.cities[&"dawnhold"].center)
	assert_false(g.has_entrance)
	assert_eq(w.guild_enter(), "GUILD_SEAT_ERR_NO_ENTRANCE")
	assert_eq(w.guilds.seats.place_entrance(_outside(w), w.sim_time), "", "the first placement is free")
	assert_true(g.has_entrance)


func test_building_needs_goods_silver_and_time() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	var seats := w.guilds.seats
	assert_eq(w.guilds.max_members(g), 12)
	assert_eq(seats.build_error(g, &"hall"), "GUILD_BUILD_ERR_GOODS")
	assert_eq(seats.build_error(g, &"quarters"), "GUILD_BUILD_ERR_HALL", "nothing outgrows the hall")
	var ld := seats.level_data(&"hall", 1)
	for item: StringName in ld["cost"]:
		g.stock[item] = int(ld["cost"][item])
	assert_eq(seats.build_error(g, &"hall"), "GUILD_BUILD_ERR_SILVER")
	assert_eq(w.guilds.deposit(int(ld["silver"]) + 500, w.sim_time), "")
	assert_eq(seats.start_build(&"hall", w.sim_time), "")
	assert_eq(g.treasury.silver, 500, "the silver is spent")
	assert_true(g.stock.is_empty(), "the goods are used up")
	assert_true(w.guilds.player_balance(g) <= 500, "what was built cannot be withdrawn")
	assert_eq(seats.level(g, &"hall"), 0)
	assert_eq(seats.start_build(&"hall", w.sim_time), "GUILD_BUILD_ERR_BUSY")
	seats.update(w.sim_time + float(ld["hours"]) * 3600.0 - 10.0)
	assert_eq(seats.level(g, &"hall"), 0, "still under construction")
	seats.update(w.sim_time + float(ld["hours"]) * 3600.0 + 1.0)
	assert_eq(seats.level(g, &"hall"), 1)
	assert_eq(w.guilds.max_members(g), 16)
	assert_almost_eq(seats.renown(g), float(gd.guild_buildings["renown_per_level"]), 0.001, "a level adds renown")
	assert_eq(seats.build_error(g, &"quarters"), "GUILD_BUILD_ERR_GOODS")


func test_player_gives_only_what_is_needed() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	var seats := w.guilds.seats
	var want := seats.wanted(g)
	assert_eq(want.get(&"plank_t1", 0), int(seats.level_data(&"hall", 1)["cost"][&"plank_t1"]))
	assert_false(want.has(&"cloth_t1"), "quarters wait for the hall")
	w.player_inventory.add(&"plank_t1", 60)
	w.player_inventory.add(&"log_t1", 20)
	assert_eq(seats.donate(w.player_inventory, &"log_t1", 20, w.sim_time), 0)
	assert_eq(seats.donate(w.player_inventory, &"plank_t1", 999, w.sim_time), 60)
	assert_eq(w.player_inventory.count_of(&"plank_t1"), 0)
	assert_eq(g.stock[&"plank_t1"], 60)
	assert_eq(seats.wanted(g)[&"plank_t1"], want[&"plank_t1"] - 60)
	assert_eq(g.contribution(Guild.PLAYER), 60 * gd.item(&"plank_t1").value)
	assert_eq(w.guilds.player_balance(g), 0, "goods do not become silver to withdraw")


func test_members_give_a_share_of_what_they_sell() -> void:
	var w := _world()
	var g: Guild = w.guilds.guilds[&"dawn_wardens"]
	var seats := w.guilds.seats
	var a: Agent = w.population.by_id[g.sorted_members()[2]]
	var item: StringName = seats.wanted(g).keys()[0]
	var lack: int = seats.wanted(g)[item]
	a.inventory.add(item, 100)
	var given := 0
	for i in 20:
		given += seats.agent_gift(a, item, 100 - given)
	assert_true(given > 0 and given < 100, "a share, not everything (%d)" % given)
	assert_eq(g.stock.get(item, 0), given)
	assert_eq(seats.wanted(g).get(item, 0), lack - given)
	assert_eq(a.inventory.count_of(item), 100 - given)
	assert_true(g.contribution(a.id) >= given * gd.item(item).value)
	var loner: Agent = null
	for x in w.population.agents:
		if not x.owned and w.guilds.guild_of(x.id) == null:
			loner = x
			break
	loner.inventory.add(item, 50)
	assert_eq(seats.agent_gift(loner, item, 50), 0, "guildless players give nothing")


func test_simulated_guilds_build_on_their_own() -> void:
	var w := _world()
	var g: Guild = w.guilds.guilds[&"golden_sheaf"]
	var seats := w.guilds.seats
	var before := seats.built_levels(g)
	var target: StringName = &""
	for id in seats.building_ids():
		if seats.build_error(g, id) == "GUILD_BUILD_ERR_GOODS":
			target = id
			break
	assert_ne(target, &"")
	_fill(w, g, target)
	var t := (floorf(w.sim_time / 86400.0) + 1.0) * 86400.0 + 5.0
	w.guilds.update(t)
	assert_eq(g.build.get("id", &""), target, "the master started the level")
	w.guilds.update(t + 100.0 * 3600.0)
	assert_eq(seats.built_levels(g), before + 1)


func test_travel_costs_by_cargo_and_has_a_cooldown() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	var seats := w.guilds.seats
	w.player_wallet.silver = 100000
	var far := g.entrance + Vector3(800, 0, 0)
	w.player_position = far
	assert_eq(seats.travel_fee(g, far, w.player_inventory), 0, "a light bag travels free")
	w.player_inventory.add(&"plank_t1", 100)
	var fee := seats.travel_fee(g, far, w.player_inventory)
	assert_true(fee > 0)
	assert_true(seats.travel_fee(g, g.entrance + Vector3(400, 0, 0), w.player_inventory) < fee, "shorter is cheaper")
	w.player_inventory.add(&"plank_t3", 50)
	assert_true(seats.travel_fee(g, far, w.player_inventory) > fee * 2, "valuable cargo costs more")
	fee = seats.travel_fee(g, far, w.player_inventory)
	assert_eq(w.guild_travel(w.sim_time), "")
	assert_eq(w.player_wallet.silver, 100000 - fee)
	assert_true(w.player_position.distance_to(g.entrance) < 6.0, "the player stands at the entrance")
	w.player_position = far
	assert_eq(w.guild_travel(w.sim_time + 60.0), "GUILD_TRAVEL_ERR_WAIT")
	assert_eq(w.guild_travel(w.sim_time + seats.travel_cooldown(g) + 1.0), "")
	# The waygate shortens the wait and the fee.
	g.levels[&"waygate"] = 1
	assert_true(seats.travel_cooldown(g) < 600.0)
	assert_true(seats.travel_fee(g, far, w.player_inventory) < fee)


func test_entering_hides_the_player() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	w.player_position = g.entrance + Vector3(30, 0, 0)
	assert_eq(w.guild_enter(), "GUILD_SEAT_ERR_FAR")
	w.player_position = g.entrance + Vector3(1, 0, 1)
	assert_eq(w.guild_enter(), "")
	assert_true(w.in_hall and w.player_unit.hidden)
	assert_eq(w.guild_travel(w.sim_time), "GUILD_TRAVEL_ERR_INSIDE")
	w.guild_leave()
	assert_false(w.in_hall or w.player_unit.hidden)


func test_quarters_make_guild_members_cheaper() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	assert_almost_eq(w.guilds.party_wage_mult(), 0.5, 0.001)
	g.levels[&"hall"] = 1
	g.levels[&"quarters"] = 1
	assert_almost_eq(w.guilds.party_wage_mult(), 0.4, 0.001)
	assert_almost_eq(w.guilds.seats.effect(g, "seat_regen_mult"), 3.0, 0.001)


func test_save_keeps_the_seat() -> void:
	var w := _world()
	var g := _founded(w, _outside(w))
	g.stock[&"plank_t1"] = 77
	g.levels[&"hall"] = 2
	g.build = {"id": &"quarters", "level": 1, "until": w.sim_time + 500.0}
	w.guilds.seats.travel_ready_at = w.sim_time + 123.0
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var w2 := WorldState.create_new(gd, 4)
	w2.apply_dict(saved)
	var g2 := w2.guilds.player_guild()
	assert_true(g2 != null)
	assert_true(g2.has_entrance)
	assert_almost_eq(g2.entrance.x, g.entrance.x, 0.01)
	assert_eq(g2.stock[&"plank_t1"], 77)
	assert_eq(w2.guilds.seats.level(g2, &"hall"), 2)
	assert_eq(g2.build["id"], &"quarters")
	assert_almost_eq(w2.guilds.seats.travel_ready_at, w.sim_time + 123.0, 0.01)
	for sg: Guild in w2.guilds.guilds.values():
		assert_true(sg.has_entrance)
