extends TestCase
## M10c: city contracts on the notice boards.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _world() -> WorldState:
	var w := WorldState.create_new(gd, 4)
	w.population.enabled = false
	w.contracts.refresh(w.sim_time)
	return w


func _first(w: WorldState, city: StringName, type: String) -> Dictionary:
	for c: Dictionary in w.contracts.offers[city]:
		if c["type"] == type:
			return c
	# Force one of that type.
	for i in 40:
		var c := w.contracts._generate(city, w.sim_time)
		if c["type"] == type:
			w.contracts.offers[city].append(c)
			return c
	return {}


func test_boards_fill_with_offers() -> void:
	var w := _world()
	assert_eq(gd.validate(), PackedStringArray())
	for city: StringName in w.markets:
		var list: Array = w.contracts.offers[city]
		assert_eq(list.size(), 4, "%s has offers" % city)
		for c: Dictionary in list:
			assert_true(int(c["reward"]) > 0 and int(c["count"]) > 0)
			if c["type"] == "deliver":
				assert_true(gd.item(c["item"]) != null)
			else:
				assert_true(gd.monsters.has(c["monster"]))
		assert_eq(w.contracts.marker(city, w.player_inventory), "!")
		assert_true(gd.cities[city].stations.has(&"notice_board"))


func test_accept_limit_and_deadline() -> void:
	var w := _world()
	var home := w.home_city()
	var failed: Array = []
	w.contracts.failed.connect(func(c: Dictionary) -> void: failed.append(c["id"]))
	var ids: Array = (w.contracts.offers[home] as Array).map(func(c: Dictionary) -> int: return c["id"])
	for i in 3:
		assert_eq(w.accept_contract(ids[i]), "")
	assert_eq(w.accept_contract(ids[3]), "CONTRACT_ERR_FULL")
	assert_eq(w.contracts.marker(home, null), "", "no free slot, nothing to turn in")
	w.contracts.abandon(ids[0])
	assert_eq(w.contracts.active.size(), 2)
	w.contracts._expire(w.sim_time + 25 * 3600.0)
	assert_eq(failed.size(), 2, "deadline passed")
	assert_true(w.contracts.active.is_empty())


func test_delivery_contract_pays_at_its_city() -> void:
	var w := _world()
	var home := w.home_city()
	var c := _first(w, home, "deliver")
	assert_eq(w.accept_contract(c["id"]), "")
	var item: StringName = c["item"]
	var n := int(c["count"])
	w.player_inventory.set_bonus_slots(30)
	w.player_inventory.capacity = 1e9
	var added := n - w.player_inventory.add(item, n)
	assert_eq(added, n)
	assert_eq(w.contracts.marker(home, w.player_inventory), "?", "something to turn in here")
	var other: StringName = GameData.sorted_ids(w.markets.keys()).filter(func(id: StringName) -> bool: return id != home)[0]
	w.player_position = gd.cities[other].center
	assert_eq(w.turn_in_contract(c["id"])["error"], "CONTRACT_ERR_CITY")
	w.player_position = gd.cities[home].center
	w.player_inventory.remove(item, 1)
	var silver := w.player_wallet.silver
	var r := w.turn_in_contract(c["id"])
	assert_eq(r["delivered"], n - 1)
	assert_eq(r["reward"], 0, "one still missing")
	w.player_inventory.add(item, 1)
	r = w.turn_in_contract(c["id"])
	assert_eq(r["reward"], c["reward"])
	assert_eq(w.player_wallet.silver - silver, int(c["reward"]))
	assert_true(w.contracts.active.is_empty())


func test_hunt_counts_kills_of_its_kind_and_tier() -> void:
	var w := _world()
	var home := w.home_city()
	var c := _first(w, home, "hunt")
	assert_false(c.is_empty(), "hunt offers exist")
	w.accept_contract(c["id"])
	var tier := int(c["tier"])
	w.contracts.on_kill(c["monster"], tier - 1)
	w.contracts.on_kill(&"nothing", tier)
	assert_eq(int(c["progress"]), 0)
	assert_eq(w.turn_in_contract(c["id"])["error"], "CONTRACT_ERR_NOT_DONE")
	for i in int(c["count"]) + 2:
		w.contracts.on_kill(c["monster"], tier + 1)
	assert_eq(int(c["progress"]), int(c["count"]), "stops at the target")
	w.player_position = gd.cities[home].center
	var silver := w.player_wallet.silver
	assert_eq(w.turn_in_contract(c["id"])["reward"], c["reward"])
	assert_eq(w.player_wallet.silver - silver, int(c["reward"]))


func test_residents_take_offers_and_buy_the_goods() -> void:
	var w := _world()
	var home := w.home_city()
	var c := _first(w, home, "deliver")
	for city: StringName in w.contracts.offers:
		w.contracts.offers[city] = []
	w.contracts.offers[home] = [c]
	w.contracts._cfg = gd.contracts.duplicate()
	w.contracts._cfg["resident_take_chance"] = 1.0
	var m := w.market(home)
	m.book.clear()
	w.contracts.refresh(w.sim_time)
	assert_false(w.contracts.offers[home].has(c), "taken")
	assert_eq(w.contracts.offers[home].size(), 4, "board filled again")
	assert_true(w.contracts.log.any(func(e: Dictionary) -> bool: return e["contract"]["id"] == c["id"]))
	var bids := m.book.orders(c["item"], true).filter(func(o: MarketOrder) -> bool: return o.owner == CityMarket.CITY)
	assert_true(bids.size() >= 1, "the resident's purchase is real demand")


func test_contracts_are_saved() -> void:
	var w := _world()
	var home := w.home_city()
	var c := _first(w, home, "hunt")
	w.accept_contract(c["id"])
	w.contracts.on_kill(c["monster"], int(c["tier"]))
	var d := w.contracts.to_dict()
	var b := ContractBoard.new(gd, w.markets, 9)
	b.load_dict(JSON.parse_string(JSON.stringify(d)))
	assert_eq(b.active.size(), 1)
	assert_eq(b.active[0]["monster"], c["monster"])
	assert_eq(int(b.active[0]["progress"]), 1)
	assert_eq(b.offers[home].size(), w.contracts.offers[home].size())
	assert_eq(b.next_id, w.contracts.next_id)
