extends TestCase
## Virtual players of "other sessions" (D-375).

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_every_city_has_groups_that_trade_on_the_real_market() -> void:
	var w := WorldState.create_new(gd, 4)
	var v := w.virtual
	assert_true(v.enabled)
	for city_id: StringName in w.markets:
		assert_true(v.city_members(city_id) > 0, "%s has virtual players" % city_id)
		assert_true(w.markets[city_id].demand_mult > 1.0, "the city's demand grew with them")
	w.update(w.sim_time + 86400.0)
	var earned := 0
	var spent := 0
	for g in v.groups:
		earned += int(g.stats["earned"])
		spent += int(g.stats["spent"])
	assert_true(earned > 0, "groups sold on the market (%d)" % earned)
	assert_true(spent > 0, "groups bought on the market (%d)" % spent)
	assert_true(v.totals["upkeep"] > 0, "upkeep was paid into the treasuries")


func test_groups_survive_save_and_load() -> void:
	var w := WorldState.create_new(gd, 5)
	w.update(w.sim_time + 6 * 3600.0)
	var d := w.to_dict()
	var w2 := WorldState.new(gd)
	w2.apply_dict(SaveMigrations.migrate(JSON.parse_string(JSON.stringify(d))))
	assert_eq(w2.virtual.groups.size(), w.virtual.groups.size())
	var g: VirtualGroup = w.virtual.groups[3]
	var g2: VirtualGroup = w2.virtual.by_id[g.id]
	assert_eq(g2.members, g.members)
	assert_eq(g2.wallet.silver, g.wallet.silver)
	assert_eq(g2.stock_counts(), g.stock_counts())
	assert_almost_eq(w2.markets[g.city].demand_mult, w.markets[g.city].demand_mult, 0.0001)


func test_members_leave_the_worst_paid_trade_of_their_tier() -> void:
	var w := WorldState.create_new(gd, 6)
	var v := w.virtual
	var city: StringName = v.groups[0].city
	var tier1: Array[VirtualGroup] = []
	for g in v.groups:
		if g.city == city and g.tier == 1:
			g.income = 100.0
			tier1.append(g)
	assert_true(tier1.size() >= 2)
	var poor := tier1[0]
	var rich := tier1[1]
	poor.members = 20
	poor.planned = 20
	poor.income = -500.0
	rich.income = 5000.0
	var before := rich.members
	var silver := poor.wallet.silver + rich.wallet.silver
	v._careers(city)
	assert_eq(poor.members, 18, "a tenth of the members left")
	assert_eq(rich.members, before + 2)
	assert_eq(poor.wallet.silver + rich.wallet.silver, silver, "they took their silver along")
	for i in 30:
		v._careers(city)
	assert_eq(poor.members, 8, "a core of the planned members stays")


func test_a_glut_stops_gathering() -> void:
	var w := WorldState.create_new(gd, 7)
	var v := w.virtual
	var g: VirtualGroup = null
	for x in v.groups:
		if x.kind == &"gather" and x.tier == 1:
			g = x
			break
	var m: CityMarket = w.markets[g.city]
	var item := v._node_for(g).item
	g.stock.add(item, 9000)
	var before := g.stock.count_of(item)
	v._gather(g, m, 1.0, w.sim_time)
	assert_eq(g.stock.count_of(item), before, "nothing gathered while 9000 lie unsold")
	g.stock.remove(item, 9000)
	before = g.stock.count_of(item)
	v._gather(g, m, 1.0, w.sim_time)
	assert_true(g.stock.count_of(item) > before, "gathers again once the stock is gone")


func test_adventurers_earn_wear_out_gear_and_buy_on_the_market() -> void:
	var w := WorldState.create_new(gd, 8)
	var v := w.virtual
	var g: VirtualGroup = null
	for x in v.groups:
		if x.kind == VirtualPopulation.ADVENTURE and x.tier == 1:
			g = x
			break
	assert_true(g != null, "a T1 adventurer group")
	var m: CityMarket = w.markets[g.city]
	assert_eq(v._owned(g, "weapon"), g.members, "they start with a weapon each")
	# Lose all weapons: earning drops, and they buy new ones from a cheap seller.
	for id: StringName in g.tools.keys():
		if v._slot_of(gd.item(id)) == "weapon":
			g.tools.erase(id)
	var sword := &"sword_t1"
	var base := gd.cities[g.city].base_price(gd.item(sword))
	m.npc_order(false, sword, roundi(base * 0.9), g.members, 3600.0, w.sim_time)
	g.wallet.silver = 1000000
	var before := g.wallet.silver
	v._adventure(g, m, 2.0, w.sim_time)
	assert_true(v._owned(g, "weapon") > 0, "bought weapons on the market")
	assert_true(int(g.stats["earned"]) > 0, "earned coins")
	assert_true(g.wallet.silver < before, "paid for the gear")
	# Wear: a day of fighting uses up kit items.
	var used := int(v.totals["gear_used"])
	for i in 12:
		v._adventure(g, m, 2.0, w.sim_time)
	assert_true(int(v.totals["gear_used"]) > used, "gear wears out")
