extends TestCase
## M10b: city levels and construction projects (data/town_buildings.json).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _market(id: StringName = &"dawnhold") -> CityMarket:
	return CityMarket.new(gd.cities[id], gd, Wallet.new(0))


func test_cities_start_at_level_one_with_a_project() -> void:
	assert_eq(gd.validate(), PackedStringArray())
	var m := _market()
	var g := m.growth
	assert_eq(g.level(), 1)
	assert_eq(g.max_level(), 5)
	assert_eq(g.current()["id"], &"houses")
	assert_almost_eq(g.progress(), 0.0, 1e-6)
	assert_true(g.price(&"plank_t1") > gd.item(&"plank_t1").value, "pays above base")
	var site: Dictionary = {}
	for lot in gd.cities[&"dawnhold"].lots:
		if bool(lot.get("site", false)):
			site = lot
	assert_eq(site.get("plot"), &"sw_a", "construction site on its plot")
	var r: Rect2 = site["rect"]
	var c := gd.cities[&"dawnhold"].center
	assert_true(gd.cities[&"dawnhold"].nav().is_blocked(c + Vector3(r.get_center().x, 0, r.get_center().y)), "site blocks walking")


func test_player_delivery_pays_and_builds() -> void:
	var w := WorldState.create_new(gd, 3)
	w.population.enabled = false
	var home := w.home_city()
	w.player_position = gd.cities[home].center
	var g := w.market(home).growth
	var grew: Array = []
	w.city_grew.connect(func(id: StringName, p: StringName, lvl: int) -> void: grew.append([id, p, lvl]))
	w.player_inventory.add(&"plank_t1", 50)
	var silver := w.player_wallet.silver
	var left := g.remaining(&"plank_t1")
	assert_true(left < 3000, "residents already delivered during the warm-up: %d" % (3000 - left))
	var r := w.deliver_to_project(&"plank_t1", 50)
	assert_eq(r["error"], "")
	assert_eq(r["delivered"], 50)
	assert_eq(w.player_wallet.silver - silver, g.price(&"plank_t1") * 50)
	assert_eq(w.player_inventory.count_of(&"plank_t1"), 0)
	assert_eq(g.remaining(&"plank_t1"), left - 50)
	assert_eq(w.deliver_to_project(&"bar_t1", 5)["error"], "BUILD_ERR_NOT_NEEDED")
	# Deliver the rest (capped at what is needed).
	var agents_before := w.population.agents.filter(func(a: Agent) -> bool: return a.city == home).size()
	g.delivered[&"plank_t1"] = 3000
	g.delivered[&"block_t1"] = 2990
	w.player_inventory.add(&"block_t1", 30)
	r = w.deliver_to_project(&"block_t1", 30)
	assert_eq(r["delivered"], 10, "only what is still needed")
	assert_eq(g.level(), 2)
	assert_eq(g.current()["id"], &"tavern")
	assert_eq(grew, [[home, &"houses", 2]])
	var agents_after := w.population.agents.filter(func(a: Agent) -> bool: return a.city == home).size()
	assert_eq(agents_after - agents_before, 8, "houses bring residents")
	var houses_lot: Dictionary = gd.cities[home].lots.filter(func(l: Dictionary) -> bool: return l["plot"] == &"sw_a")[0]
	assert_true(bool(houses_lot["built"]) and not bool(houses_lot["site"]))


func test_city_buy_orders_count_as_deliveries() -> void:
	var m := _market()
	var g := m.growth
	g.step(m, 0.0)
	var bids := m.book.orders(&"plank_t1", true).filter(func(o: MarketOrder) -> bool: return o.owner == CityMarket.CITY)
	assert_eq(bids.size(), 1, "the city bids for building goods")
	var seller := Wallet.new(0)
	m.register_account(&"s1", seller)
	var inv := Inventory.new(gd, 30, 1000.0)
	inv.add(&"plank_t1", 100)
	var res := m.sell(&"s1", inv, &"plank_t1", 100, 1, true)
	assert_true(int(res["filled"]) > 0)
	g.step(m, CityGrowth.STEP_SECONDS)
	assert_eq(g.delivered.get(&"plank_t1", 0), int(res["filled"]), "sold goods went to the construction")


func test_effects_fees_regen_and_craft_return() -> void:
	var m := _market()
	var tax := m.sales_tax
	m.growth.built.assign([&"houses", &"tavern", &"warehouse", &"craft_guild"])
	m.apply_growth()
	assert_almost_eq(m.sales_tax, tax * 0.5, 1e-6, "warehouse halves fees")
	assert_almost_eq(m.growth.effect("hp_regen_ooc_mult"), 3.0, 1e-6)
	assert_almost_eq(m.growth.effect("craft_return"), 0.1, 1e-6)
	assert_almost_eq(m.growth.effect("agents"), 8.0, 1e-6)
	assert_eq(m.growth.current().get("kind"), &"upgrade", "all buildings done: workshop upgrades next")
	assert_eq(m.growth.level(), 5)
	assert_eq(Crafting.returned(20, 0.15, 0.0), 3)
	assert_eq(Crafting.returned(20, 0.15, 0.99), 3)
	assert_eq(Crafting.returned(10, 0.15, 0.6), 2)
	var r: RecipeDef = gd.recipes_for_station(&"sawmill")[0]
	var inv := Inventory.new(gd, 30, 10000.0)
	for id: StringName in r.inputs:
		inv.add(id, r.inputs[id] * 10)
	assert_eq(Crafting.craft(inv, r, 10, 0.15, 0.0), "")
	for id: StringName in r.inputs:
		assert_eq(inv.count_of(id), Crafting.returned(r.inputs[id] * 10, 0.15, 0.0), "materials back")


func test_growth_is_saved() -> void:
	var m := _market()
	m.growth.built.assign([&"houses"])
	m.growth.delivered[&"plank_t2"] = 120
	var d := m.to_dict()
	var m2 := _market()
	m2.load_dict(d)
	assert_eq(m2.growth.level(), 2)
	assert_eq(m2.growth.remaining(&"plank_t2"), 880)
	assert_eq(m2.growth.current()["id"], &"tavern")
