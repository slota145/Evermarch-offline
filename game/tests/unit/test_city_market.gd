extends TestCase

var gd: GameData
var wallet: Wallet
var inv: Inventory
var m: CityMarket


func before_each() -> void:
	gd = GameData.load_from_dir()
	wallet = Wallet.new(1000)
	inv = Inventory.new(gd, 10, 500.0)
	m = CityMarket.new(gd.cities.values()[0], gd, wallet, 1)
	m.traders.enabled = false
	m.buyer.enabled = false
	m.setup_fee = 0.02
	m.sales_tax = 0.05


func test_sell_order_escrows_items_and_pays_fee() -> void:
	inv.add(&"log_t1", 50)
	var r := m.player_sell(inv, &"log_t1", 20, 10, false)
	assert_eq(r["error"], "")
	assert_eq(r["listed"], 20)
	assert_eq(r["fee"], 4) # 2% of 200
	assert_eq(inv.count_of(&"log_t1"), 30)
	assert_eq(wallet.silver, 996)


func test_sell_fills_later_pay_net_of_tax() -> void:
	inv.add(&"log_t1", 20)
	m.player_sell(inv, &"log_t1", 20, 10, false)
	var traded := []
	m.player_traded.connect(func(id: StringName, n: int, s: int, sold: bool) -> void: traded.append([id, n, s, sold]))
	m.npc_take(true, &"log_t1", 15, 10, 5.0)
	assert_eq(wallet.silver, 1000 - 4 + 150 - 8) # tax 5% of 150 = 7.5 -> 8
	assert_eq(traded.size(), 1)
	assert_eq(traded[0][1], 15)
	assert_eq(m.player_orders()[0].amount, 5)


func test_instant_sell_takes_buy_orders_and_returns_rest() -> void:
	inv.add(&"ore_t1", 10)
	m.npc_order(true, &"ore_t1", 6, 4, 100.0, 0.0)
	var r := m.player_sell(inv, &"ore_t1", 10, 1, true)
	assert_eq(r["filled"], 4)
	assert_eq(r["listed"], 0)
	assert_eq(r["fee"], 0)
	assert_eq(inv.count_of(&"ore_t1"), 6, "unsold units back in the bag")
	assert_eq(wallet.silver, 1000 + 24 - 1)
	assert_eq(m.player_orders().size(), 0)


func test_instant_buy_refunds_better_prices_and_fills_bag() -> void:
	m.npc_order(false, &"plank_t1", 8, 3, 100.0, 0.0)
	m.npc_order(false, &"plank_t1", 9, 3, 100.0, 0.0)
	var r := m.player_buy(inv, &"plank_t1", 5, 9, true)
	assert_eq(r["filled"], 5)
	assert_eq(r["silver"], 3 * 8 + 2 * 9)
	assert_eq(wallet.silver, 1000 - 42)
	assert_eq(inv.count_of(&"plank_t1"), 5)


func test_buy_order_holds_silver_and_delivers_to_claims() -> void:
	var r := m.player_buy(inv, &"bar_t1", 10, 10, false)
	assert_eq(r["listed"], 10)
	assert_eq(wallet.silver, 1000 - 100 - 2)
	m.npc_take(false, &"bar_t1", 4, 10, 1.0)
	assert_eq(m.claims.get(&"bar_t1", 0), 4, "filled while away -> claims")
	assert_eq(inv.count_of(&"bar_t1"), 0)
	assert_eq(m.take_claims(inv), 4)
	assert_eq(inv.count_of(&"bar_t1"), 4)
	assert_true(m.cancel_player_order(m.player_orders()[0].id, inv))
	assert_eq(wallet.silver, 1000 - 100 - 2 + 60, "unfilled part refunded")


func test_not_enough_silver_or_items() -> void:
	assert_eq(m.player_buy(inv, &"axe_t3", 1, 5000, false)["error"], "MARKET_ERR_NO_SILVER")
	assert_eq(m.player_sell(inv, &"log_t1", 1, 5, false)["error"], "MARKET_ERR_NOT_ENOUGH_ITEMS")
	assert_eq(wallet.silver, 1000)


func test_expired_sell_goes_to_claims() -> void:
	inv.add(&"stone_t1", 5)
	m.player_sell(inv, &"stone_t1", 5, 50, false)
	var expired := []
	m.player_order_expired.connect(func(o: MarketOrder) -> void: expired.append(o))
	m.update(m.player_order_life + 1.0)
	assert_eq(expired.size(), 1)
	assert_eq(m.claims.get(&"stone_t1", 0), 5)


func test_trades_are_recorded_in_history() -> void:
	m.npc_order(false, &"log_t1", 5, 10, 100.0, 0.0)
	m.npc_take(true, &"log_t1", 4, 5, 30.0)
	var h := m.history_of(&"log_t1")
	assert_eq(h.last_price, 5)
	assert_eq(h.buckets.size(), 1)
	assert_eq(h.buckets[0]["volume"], 4)
	assert_eq(m.stats(&"log_t1")["best_sell"], 5)


func test_market_save_roundtrip() -> void:
	inv.add(&"log_t1", 10)
	m.player_sell(inv, &"log_t1", 10, 7, false)
	m.claims[&"bar_t1"] = 3
	m.npc_order(true, &"log_t1", 3, 10, 100.0, 0.0)
	var d: Dictionary = JSON.parse_string(JSON.stringify(m.to_dict()))
	var copy := CityMarket.new(gd.cities.values()[0], gd, Wallet.new(0), 1)
	copy.load_dict(d)
	assert_eq(copy.book.size(), 2)
	assert_eq(copy.player_orders().size(), 1)
	assert_eq(copy.claims[&"bar_t1"], 3)
	assert_eq(copy.traders.rng.state, m.traders.rng.state)


## D-369: the city pays its demand out of a treasury that taxes and fees fill.
func test_city_buys_from_its_treasury() -> void:
	assert_true(m.treasury > 0 and m.demand_value > 0.0, "a city starts with silver")
	assert_almost_eq(m.treasury_fill(), 1.0, 0.001)
	var start := m.treasury
	m.buyer.enabled = true
	m.buyer.step(m, 0.0) # places the demand orders
	var id: StringName = m.city.demand_per_day.keys()[0]
	var bid := m.book.best_buy(id)
	assert_true(bid > 0, "city bids on %s" % id)
	inv.add(id, 5)
	var r := m.player_sell(inv, id, 5, 1, true)
	assert_eq(r["filled"], 5)
	var tax := m.tax_for(bid * 5)
	var burned := roundi(tax * m.tax_burn_share)
	assert_eq(m.treasury, start - bid * 5 + tax - burned, "the city paid the goods and kept part of the tax")
	assert_eq(int(m.totals["burned"]), burned, "the rest of the tax left the game")
	# Fees go to the treasury too.
	inv.add(&"log_t1", 10)
	var before := m.treasury
	var r2 := m.player_sell(inv, &"log_t1", 10, 50, false)
	assert_eq(m.treasury, before + int(r2["fee"]))


func test_empty_treasury_buys_cheaper_then_stops() -> void:
	m.buyer.enabled = true
	m.buyer.step(m, 0.0)
	var id: StringName = m.city.demand_per_day.keys()[0]
	var full_bid := m.book.best_buy(id)
	var fresh := CityMarket.new(m.city, gd, Wallet.new(0), 1)
	fresh.traders.enabled = false
	fresh.treasury = roundi(fresh.demand_value * 0.3)
	fresh.buyer.step(fresh, 0.0)
	var low_bid := fresh.book.best_buy(id)
	assert_true(low_bid > 0 and low_bid < full_bid, "low treasury bids less (%d < %d)" % [low_bid, full_bid])
	var broke := CityMarket.new(m.city, gd, Wallet.new(0), 1)
	broke.traders.enabled = false
	broke.treasury = 0
	broke.buyer.step(broke, 0.0)
	assert_eq(broke.book.best_buy(id), 0, "an empty treasury places no orders")
	# Daily income refills it slowly.
	broke.update(86400.0)
	assert_almost_eq(float(broke.treasury), broke.demand_value * 0.02, broke.demand_value * 0.002)


func test_treasury_survives_save() -> void:
	m.treasury = 12345
	var copy := CityMarket.new(m.city, gd, Wallet.new(0), 1)
	copy.load_dict(m.to_dict())
	assert_eq(copy.treasury, 12345)


func test_station_fee_is_a_share_of_the_output_value_and_is_burned() -> void:
	m.station_fee = 0.05
	var r: RecipeDef = gd.recipes_for_station(&"smelter")[0]
	var out_id: StringName = r.outputs.keys()[0]
	var expected := ceili(m.city.base_price(gd.item(out_id)) * r.outputs[out_id] * 0.05 * 3)
	assert_eq(m.station_fee_for(r, 3), expected)
	var treasury := m.treasury
	assert_true(m.charge_station(wallet, r, 3))
	assert_eq(wallet.silver, 1000 - expected)
	assert_eq(m.treasury, treasury, "the fee doesn't go to the treasury")
	assert_eq(int(m.totals["burned"]), expected)
	var poor := Wallet.new(0)
	assert_false(m.charge_station(poor, r, 3), "can't pay: nothing charged")


func test_treasury_overflow_leaves_the_game_slowly() -> void:
	var cap := m.demand_value * 3.0 # rules: cap_days 3
	m.update(0.0)
	m.treasury = roundi(cap * 2.0)
	m.update(86400.0)
	var income := m.demand_value * 0.02
	var expected := cap * 2.0 + income - cap * (1.0 - exp(-0.3))
	assert_almost_eq(float(m.treasury), expected, cap * 0.01, "about 26% of the surplus is gone in a day")
	assert_true(int(m.totals["burned"]) > 0)
	# Below the cap nothing is burned.
	m.treasury = roundi(cap * 0.5)
	var burned := int(m.totals["burned"])
	m.update(2.0 * 86400.0)
	assert_eq(int(m.totals["burned"]), burned)
