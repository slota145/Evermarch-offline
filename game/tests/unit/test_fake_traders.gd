extends TestCase

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func _market(seed_value: int) -> CityMarket:
	var m := CityMarket.new(gd.cities.values()[0], gd, Wallet.new(0), seed_value)
	m.traders.enabled = true # off by default since M5 (simulated players trade instead)
	m.buyer.enabled = false
	return m


func test_traders_create_a_living_market() -> void:
	var m := _market(3)
	m.update(3600.0)
	assert_true(m.book.size() > 20, "book has orders: %d" % m.book.size())
	var with_trades := 0
	for id: StringName in gd.items:
		var s := m.stats(id)
		if s["best_buy"] > 0 and s["best_sell"] > 0:
			assert_true(s["best_buy"] < s["best_sell"], "book not crossed for %s" % id)
		if m.history_of(id).last_price > 0:
			with_trades += 1
	assert_true(with_trades > 5, "trades happened for %d items" % with_trades)


func test_book_stays_bounded_and_prices_in_range_over_a_day() -> void:
	var m := _market(5)
	m.update(86400.0)
	var max_side := int(gd.market_rules()["npc"]["max_orders_per_side"])
	assert_true(m.book.size() <= gd.items.size() * 2 * max_side, "book size %d" % m.book.size())
	for id: StringName in gd.items:
		var r := m.traders.ref[id] / m.traders.base[id]
		assert_true(r >= 0.39 and r <= 2.51, "%s ratio %f" % [id, r])


func test_deterministic_for_seed() -> void:
	var a := _market(9)
	var b := _market(9)
	a.update(1800.0)
	b.update(1800.0)
	assert_eq(JSON.stringify(a.to_dict()), JSON.stringify(b.to_dict()))


func test_player_selling_lowers_price() -> void:
	var m := _market(2)
	var before := m.traders.ref[&"log_t1"]
	m.traders.impact(&"log_t1", -200)
	assert_true(m.traders.ref[&"log_t1"] < before)


func test_reasonable_player_sell_order_gets_filled() -> void:
	var m := _market(4)
	var inv := Inventory.new(gd, 10, 999.0)
	m.player_wallet.silver = 100
	inv.add(&"log_t1", 30)
	m.update(600.0)
	var price := maxi(1, roundi(m.traders.ref[&"log_t1"]))
	m.player_sell(inv, &"log_t1", 30, price, false)
	m.update(600.0 + 3600.0)
	var left := 0
	for o in m.player_orders():
		left += o.amount
	left += m.claims.get(&"log_t1", 0)
	assert_true(left < 30, "some sold within an hour (left %d)" % left)
	assert_true(m.player_wallet.silver > 100)
