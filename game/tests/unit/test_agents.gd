extends TestCase
## Simulated players: population, detailed gathering on real nodes, save/load,
## and the headless economy run (30 days of game time).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_population_is_complete_and_deterministic() -> void:
	var a := WorldState.create_new(gd, 11)
	var b := WorldState.create_new(gd, 11)
	assert_eq(a.population.agents.size(), _expected_agents())
	var profs := {}
	for ag in a.population.agents:
		profs[ag.profession] = true
	assert_eq(profs.size(), gd.agents["professions"].size(), "every profession present")
	assert_eq(JSON.stringify(a.population.to_dict()), JSON.stringify(b.population.to_dict()))


func test_agents_gather_real_nodes_in_detailed_mode() -> void:
	var w := WorldState.create_new(gd, 5)
	var city: CityDef = gd.cities.values()[0]
	var i := 0
	for shape in ["tree", "rock", "ore"]:
		for n in gd.nodes_by_shape(StringName(shape)):
			for k in 6:
				var ang := TAU * i / 54.0
				w.add_node("t%d" % i, n, city.center + Vector3(cos(ang), 0, sin(ang)) * (20.0 + n.tier * 8.0))
				i += 1
	var start := w.sim_time
	var t := start
	while t < start + 3 * 3600.0:
		t += 1.0
		w.update(t)
	var harvested := 0
	for n: ResourceNodeState in w.nodes.values():
		if n.charges < n.def.charges or n.respawn_at > start:
			harvested += 1
	assert_true(harvested > 0, "agents harvested real nodes (%d)" % harvested)
	var walked := 0
	for a in w.population.agents:
		if a.stats["gathered"] > 0 and a.kind == &"gather":
			walked += 1
	assert_true(walked > 0)


func test_save_and_load_keeps_agents_and_their_orders() -> void:
	var w := WorldState.create_new(gd, 3)
	w.update(86400.0)
	var saved: Dictionary = JSON.parse_string(JSON.stringify(w.to_dict()))
	var loaded := WorldState.new(gd)
	loaded.apply_dict(SaveMigrations.migrate(saved))
	assert_eq(loaded.population.agents.size(), w.population.agents.size())
	var orders_before := 0
	var orders_after := 0
	for i in w.population.agents.size():
		var a := w.population.agents[i]
		var b := loaded.population.agents[i]
		assert_eq(b.wallet.silver, a.wallet.silver)
		assert_eq(b.task, a.task)
		orders_before += w.markets[a.city].book.orders_of(a.id).size()
		orders_after += b.orders.size() # loaded refs = the agent's orders still in the book
		var m: CityMarket = loaded.markets[b.city]
		assert_true(m.accounts.get(b.id) == b.wallet, "market knows the agent's wallet")
	assert_eq(orders_after, orders_before)
	loaded.update(2 * 86400.0) # keeps running after load
	assert_true(loaded.markets.values()[0].totals["trades"] > w.markets.values()[0].totals["trades"])


func test_old_save_gets_a_population() -> void:
	var v2 := {"version": 2, "seed": 3, "sim_time": 100.0, "player": {"name": "A", "position": [0, 0, 0], "inventory": {}, "silver": 50}, "nodes": {}, "markets": {}}
	var w := WorldState.new(gd)
	w.apply_dict(SaveMigrations.migrate(v2))
	assert_eq(w.population.agents.size(), _expected_agents())
	assert_eq(w.player_wallet.silver, 50)


## The headless economy run: 30 days in fast-forward. The market must stay alive
## and bounded (no crash to zero, no runaway prices or money).
func test_economy_30_days() -> void:
	var w := WorldState.create_new(gd, 1)
	var m: CityMarket = w.markets.values()[0]
	var started := Time.get_ticks_msec()
	w.update(29 * 86400.0)
	var trades_before: int = m.totals["trades"]
	var gathered_before: int = w.population.totals["gathered"]
	var crafted_before: int = w.population.totals["crafted"]
	w.update(30 * 86400.0)
	print("    30 days in %d ms; trades %d, agents' silver %d, hauled %d" % [Time.get_ticks_msec() - started, m.totals["trades"], w.population.total_silver(), w.population.totals["hauled"]])
	assert_true(m.totals["trades"] - trades_before > 200, "trading on the last day")
	assert_true(w.population.totals["gathered"] > gathered_before, "gathering on the last day")
	assert_true(w.population.totals["crafted"] > crafted_before, "crafting on the last day")
	var traded_items := 0
	for id: StringName in gd.items:
		var h := m.history_of(id)
		var avg := h.average(w.sim_time, 3 * 86400.0)
		if avg <= 0.0:
			continue
		traded_items += 1
		var city: CityDef = gd.cities.values()[0]
		var ratio := avg / city.base_price(gd.item(id))
		assert_true(ratio > 0.1 and ratio < 6.5, "%s price ratio %.2f" % [id, ratio])
	assert_true(traded_items >= 12, "items traded in the last 3 days: %d" % traded_items)
	var city0: CityDef = gd.cities.values()[0]
	for id in [&"log_t1", &"stone_t1", &"ore_t1"]:
		var avg1 := m.history_of(id).average(w.sim_time, 3 * 86400.0)
		assert_true(avg1 / city0.base_price(gd.item(id)) > 0.3, "%s doesn't crash to the floor (%.2f)" % [id, avg1 / city0.base_price(gd.item(id))])
	for a in w.population.agents:
		assert_true(a.wallet.silver >= 0)
	var per_agent := w.population.total_silver() / w.population.agents.size()
	assert_true(per_agent < 500000, "money stays bounded (%d per agent)" % per_agent)
	assert_true(m.book.size() < 1000, "book size %d" % m.book.size())


func _expected_agents() -> int:
	var n := 0
	for c: CityDef in gd.cities.values():
		n += c.agents if c.agents >= 0 else int(gd.agents["per_city"])
	return n


## D-370: a simulated player whose trade has not paid for days moves to the trade
## that pays best in its city; the last member of a trade stays.
func test_poor_trade_switches_to_the_best_paying_one() -> void:
	var w := WorldState.create_new(gd, 2)
	var pop := w.population
	pop._cfg["career_switch_chance"] = 1.0
	pop._cfg["career_keep_share"] = 0.0
	var city: StringName = pop.agents[0].city
	var t := 10.0 * 86400.0
	var weavers: Array[Agent] = []
	for a in pop.agents:
		if a.city != city or a.owned:
			continue
		a.stats["career_day"] = 0
		a.stats["income"] = 5000 if a.profession == &"hunter" else 400
		if a.profession == &"weaver":
			a.stats["income"] = 0
			weavers.append(a)
	assert_true(weavers.size() >= 2, "city has weavers")
	var m: CityMarket = w.markets[city]
	for a in weavers:
		pop._consider_career(a, m, t)
	var left := weavers.filter(func(a: Agent) -> bool: return a.profession == &"weaver").size()
	assert_eq(left, 1, "the last weaver stays")
	var moved: Agent = weavers.filter(func(a: Agent) -> bool: return a.profession != &"weaver")[0]
	assert_eq(moved.profession, &"hunter")
	assert_eq(moved.kind, &"hunt")
	assert_true(moved.inventory.count_of(StringName("%s_t%d" % [moved.tool_type, moved.tier])) == 1, "got a knife")
	# Not again within a few days.
	moved.stats["income"] = 0
	assert_false(pop._consider_career(moved, m, t + 3600.0))


## D-371: gatherers keep raw goods rather than sell them for next to nothing, and a
## poor gatherer still lists what the order fee allows.
func test_gatherer_keeps_a_floor_and_lists_what_it_can_afford() -> void:
	var w := WorldState.create_new(gd, 2)
	var pop := w.population
	var a: Agent = null
	for x in pop.agents:
		if x.profession == &"miner" and not x.owned:
			a = x
			break
	var m: CityMarket = w.markets[a.city]
	var base := gd.cities[a.city].base_price(gd.item(&"ore_t2"))
	for oid: int in a.orders.keys():
		m.cancel_order(a.id, oid, a.inventory)
	a.orders.clear()
	a.inventory.clear()
	a.inventory.add(&"ore_t2", 40)
	m.npc_order(true, &"ore_t2", maxi(1, roundi(base * 0.2)), 40, 3600.0, w.sim_time)
	a.beliefs[&"ore_t2"] = base * 0.2
	a.wallet.silver = 100000
	pop._dispose(a, m, &"ore_t2", 40, w.sim_time)
	assert_eq(a.inventory.count_of(&"ore_t2"), 0, "listed")
	for o: MarketOrder in a.orders.values():
		assert_true(o.price >= roundi(base * 0.5) - 1, "asks at least half the base price (%d)" % o.price)
	assert_eq(m.book.best_buy(&"ore_t2"), maxi(1, roundi(base * 0.2)), "the cheap bid was not taken")
	# A poor gatherer lists part of a valuable bag instead of nothing.
	var b: Agent = null
	for x in pop.agents:
		if x.kind == &"gather" and x != a and not x.owned:
			b = x
			break
	var bm: CityMarket = w.markets[b.city]
	for oid: int in b.orders.keys():
		bm.cancel_order(b.id, oid, b.inventory)
	b.orders.clear()
	b.inventory.clear()
	b.inventory.add(&"log_t4", 100)
	b.wallet.silver = 300
	pop._dispose(b, bm, &"log_t4", 100, w.sim_time)
	var listed := 100 - b.inventory.count_of(&"log_t4")
	assert_true(listed > 0 and listed < 100, "listed %d of 100" % listed)
	assert_true(b.wallet.silver >= 0)


func test_crafter_sells_no_cheaper_than_its_inputs_and_skips_a_glut() -> void:
	var w := WorldState.create_new(gd, 3)
	var pop := w.population
	var a: Agent = null
	for x in pop.agents:
		if x.profession == &"toolsmith" and not x.owned:
			a = x
			break
	var m: CityMarket = w.markets[a.city]
	for oid: int in a.orders.keys():
		m.cancel_order(a.id, oid, a.inventory)
	a.orders.clear()
	a.inventory.clear()
	a.wallet.silver = 100000
	a.beliefs[&"plank_t1"] = 100.0
	a.beliefs[&"bar_t1"] = 150.0
	a.beliefs[&"pickaxe_t1"] = 50.0
	var cost := pop._input_cost(a, m, &"pickaxe_t1")
	var fee := 0
	for r: RecipeDef in gd.recipes.values():
		if r.outputs.has(&"pickaxe_t1"):
			fee = m.station_fee_for(r)
	assert_true(fee > 0, "the workshop fee counts as a cost")
	assert_almost_eq(cost, 3 * pop._belief(a, m, &"plank_t1") + 2 * pop._belief(a, m, &"bar_t1") + fee, 20.0) # beliefs drift a little on each read
	a.inventory.add(&"pickaxe_t1", 3)
	pop._dispose(a, m, &"pickaxe_t1", 3, w.sim_time)
	assert_false(a.orders.is_empty(), "listed")
	for o: MarketOrder in a.orders.values():
		assert_true(o.price >= floori(cost), "asks at least the input cost (%d < %d)" % [o.price, cost])
	# A big unsold stock of one product: the crafter makes something else.
	a.wallet.silver = 1000
	a.inventory.add(&"pickaxe_t1", 30)
	for i in 20:
		var r := pop._choose_recipe(a, m)
		assert_true(r == null or not r.outputs.has(&"pickaxe_t1"), "no more pickaxes while 33 are unsold")
