extends TestCase
## M8c: merchants buy cheap in one city and sell to bids in another.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _merchant(w: WorldState) -> Agent:
	for a in w.population.agents:
		if a.kind == &"haul" and a.city == w.home_city():
			return a
	return null


func test_every_city_has_merchants_with_pack_ox() -> void:
	var w := WorldState.create_new(gd, 2)
	for id: StringName in w.markets:
		assert_true(w.population.agents.any(func(a: Agent) -> bool: return a.kind == &"haul" and a.city == id), "merchant in %s" % id)
	var a := _merchant(w)
	assert_true(a.inventory.total_capacity() > a.inventory.capacity, "pack ox")
	for m: CityMarket in w.markets.values():
		assert_true(m.accounts.has(a.id), "account in every city")


func test_merchant_carries_cheap_goods_to_a_city_that_pays_more() -> void:
	var w := WorldState.create_new(gd, 2)
	w.population.enabled = false
	var a := _merchant(w)
	var home := w.market(a.city)
	var other_id: StringName = GameData.sorted_ids(w.markets.keys()).filter(func(id: StringName) -> bool: return id != a.city)[0]
	var other := w.market(other_id)
	for m: CityMarket in w.markets.values():
		m.book.clear()
	a.inventory.clear()
	a.orders.clear()
	a.wallet.silver = 100000
	var seller := Wallet.new(100000)
	home.register_account(&"s", seller)
	var src := Inventory.new(gd, 30, 10000.0)
	src.add(&"bar_t2", 100)
	home.sell(&"s", src, &"bar_t2", 100, 300, false)
	var buyer := Wallet.new(1000000)
	other.register_account(&"b", buyer)
	other.buy(&"b", Inventory.new(gd, 30, 10000.0), &"bar_t2", 100, 520, false)
	var t := w.sim_time
	w.population._start_caravan(a, t)
	assert_eq(a.task, &"caravan")
	assert_eq(StringName(a.task_info), other_id)
	assert_true(a.inventory.count_of(&"bar_t2") > 0, "loaded")
	var silver_before := a.wallet.silver
	w.population._caravan_arrive(a, a.busy_until)
	assert_eq(a.inventory.count_of(&"bar_t2"), 0, "sold in the other city")
	assert_true(a.wallet.silver > silver_before, "earned")
	assert_eq(a.task, &"caravan")
	assert_eq(a.task_info, "home")
	w.population._caravan_arrive(a, a.busy_until)
	assert_eq(a.task, &"trade")
	assert_true(a.in_world)


func test_no_caravan_without_profit() -> void:
	var w := WorldState.create_new(gd, 2)
	w.population.enabled = false
	var a := _merchant(w)
	for m: CityMarket in w.markets.values():
		m.book.clear()
	a.inventory.clear()
	a.orders.clear()
	w.population._start_caravan(a, w.sim_time)
	assert_eq(a.task, &"wait")
