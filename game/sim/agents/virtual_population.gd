class_name VirtualPopulation
extends RefCounted
## Players of "other sessions" (D-375): crowds of gatherers, hunters and crafters per
## city, tier and trade (VirtualGroup) that never appear in the 3D world. They follow
## the same economy as the visible simulated players: real silver and goods, market
## fees and taxes, tools that wear out, upkeep into the city treasury, inputs bought
## on the market. They give the market depth (many sellers and buyers) at the cost of
## a few numbers per group and game hour; the city's demand grows with them.
## Settings: agents.json "virtual".

const STEP := 7200.0
const ADVENTURE := &"adventure"
const CATCH_UP_GUARD := 12 * 40

var data: GameData
var pop: AgentPopulation
var enabled: bool = true
var groups: Array[VirtualGroup] = []
var by_id: Dictionary[StringName, VirtualGroup] = {}
var rng := RandomNumberGenerator.new()
var totals := {"made": 0, "moved": 0, "upkeep": 0, "tools_used": 0, "coins": 0, "gear_used": 0}

var _markets: Dictionary[StringName, CityMarket]
var _cfg: Dictionary = {}
var _career_day: Dictionary[StringName, int] = {}
## Cities whose treasury already got the start silver (populate runs again after the map is made).
var _topped: Dictionary[StringName, bool] = {}
## Gear items per "tier:slot" (adventurers' kit).
var _slot_cache: Dictionary[String, Array] = {}


func _init(game_data: GameData, population: AgentPopulation, markets: Dictionary[StringName, CityMarket], seed_value: int) -> void:
	data = game_data
	pop = population
	_markets = markets
	_cfg = game_data.agents.get("virtual", {})
	enabled = bool(_cfg.get("enabled", false))
	rng.seed = hash([seed_value, "virtual"])


func _f(key: String, default: float) -> float:
	return float(_cfg.get(key, default))


# --- Creation ---------------------------------------------------------------------

## Creates the groups of every city (replacing any old ones) and sizes the cities'
## demand to the larger population.
func populate(t: float) -> void:
	clear()
	if not enabled:
		return
	var tier_w: Array = _cfg.get("tier_weights", [1.0])
	var tier_total := 0.0
	for w: Variant in tier_w:
		tier_total += float(w)
	for city_id in GameData.sorted_ids(_markets.keys()):
		var per_city := int(_f("per_city", 0))
		var weights := _weights(city_id)
		var total := 0.0
		for w: float in weights.values():
			total += w
		if total <= 0.0 or per_city <= 0:
			continue
		for prof: StringName in weights:
			var p: Dictionary = pop._professions[prof]
			for i in tier_w.size():
				var n := roundi(per_city * weights[prof] / total * float(tier_w[i]) / tier_total)
				if n <= 0:
					continue
				var g := VirtualGroup.new(data)
				g.id = StringName("v_%s_%s_%d" % [city_id, prof, i + 1])
				g.city = city_id
				g.profession = prof
				g.kind = StringName(str(p.get("kind", "gather")))
				g.tier = i + 1
				if g.kind == &"gather" and _node_for(g) == null:
					continue # nothing of this kind grows within reach
				g.members = n
				g.planned = n
				_start_group(g, t)
		# Adventurers (D-376): the buyers of weapons, armour and potions.
		var adv := int(_f("adventurers_per_city", 0))
		for i in tier_w.size():
			var n := roundi(adv * float(tier_w[i]) / tier_total)
			if n <= 0:
				continue
			var g := VirtualGroup.new(data)
			g.id = StringName("v_%s_adventurer_%d" % [city_id, i + 1])
			g.city = city_id
			g.profession = &"adventurer"
			g.kind = ADVENTURE
			g.tier = i + 1
			g.members = n
			g.planned = n
			_start_group(g, t)
	_apply_demand(true)


func _start_group(g: VirtualGroup, t: float) -> void:
	var each := rng.randi_range(int(pop._f("start_silver_min", 500)), int(pop._f("start_silver_max", 1500)))
	if g.kind == &"craft":
		each += int(pop._f("crafter_silver_bonus", 0.0) * pow(2.0, g.tier - 1))
	g.wallet.silver = each * g.members
	g.silver_mark = 0
	if g.kind == ADVENTURE:
		# They arrive equipped (one kit each), worn to different degrees.
		for slot: String in _kit():
			var items := _slot_items(g.tier, slot)
			if not items.is_empty():
				g.tools[items[0]] = int(g.tools.get(items[0], 0)) + g.members * (_potion_days() if slot == "potion" else 1)
			g.slot_wear[slot] = rng.randf()
	elif g.kind != &"craft":
		var tool := pop._tool_for(_tool_type(g), g.tier)
		if tool != &"":
			g.tools[tool] = g.members
	g.next_step = t + rng.randf() * STEP
	_add(g)


func _add(g: VirtualGroup) -> void:
	groups.append(g)
	by_id[g.id] = g
	var m: CityMarket = _markets[g.city]
	m.register_account(g.id, g.wallet)
	if not m.account_filled.is_connected(_on_filled):
		m.account_filled.connect(_on_filled)


## Fills of the groups' resting orders count as their trade (income, careers).
func _on_filled(owner: StringName, _item: StringName, _amount: int, silver: int, sold: bool) -> void:
	var g: VirtualGroup = by_id.get(owner)
	if g:
		g.stats["earned" if sold else "spent"] += silver


## Removes all groups (their orders leave the book; their goods and silver vanish).
func clear() -> void:
	for g in groups:
		var m: CityMarket = _markets.get(g.city)
		if m:
			for oid in g.order_ids:
				m.cancel_order(g.id, oid, g.stock)
			m.accounts.erase(g.id)
	groups.clear()
	by_id.clear()
	_apply_demand()


## Professions that have virtual members and their weights in a city (the same biome
## weights as the visible players, D-368). Merchants, bandits and breeders stay visible-only.
func _weights(city_id: StringName) -> Dictionary[StringName, float]:
	var out: Dictionary[StringName, float] = {}
	var w := pop._plan_weights(city_id)
	for prof: StringName in w:
		var p: Dictionary = pop._professions[prof]
		var kind := str(p.get("kind", ""))
		if p.get("pk", false) or not kind in ["gather", "craft", "hunt"]:
			continue
		if prof in (_cfg.get("skip", []) as Array):
			continue
		out[prof] = w[prof]
	return out


## City demand grows with the city's population: virtual members count as
## `demand_share` of a visible player each. A fresh world's treasury gets
## `treasury_days` of the added demand (the bigger economy needs more silver).
func _apply_demand(top_up: bool = false) -> void:
	for city_id: StringName in _markets:
		var m := _markets[city_id]
		var visible := maxi(1, pop._city_agents(city_id))
		var old := m.demand_value
		m.set_demand_mult(1.0 + city_members(city_id) * _f("demand_share", 1.0) / visible)
		if top_up and m.demand_value > old and not _topped.has(city_id):
			m.treasury += roundi((m.demand_value - old) * _f("treasury_days", 0.0))
			_topped[city_id] = true


func city_members(city_id: StringName) -> int:
	var n := 0
	for g in groups:
		if g.city == city_id and g.kind != ADVENTURE:
			n += g.members
	return n


func total_silver() -> int:
	var s := 0
	for g in groups:
		s += g.wallet.silver
	return s


# --- Update ------------------------------------------------------------------------

func update(t_end: float) -> void:
	if not enabled:
		return
	for g in groups:
		var guard := 0
		while g.next_step <= t_end and guard < CATCH_UP_GUARD:
			_step(g, g.next_step)
			g.next_step += STEP
			guard += 1
		if g.next_step <= t_end:
			g.next_step = t_end + STEP
	for city_id: StringName in _markets:
		var day := floori(t_end / 86400.0)
		if _career_day.get(city_id, day) < day:
			_careers(city_id)
		_career_day[city_id] = day


func _step(g: VirtualGroup, t: float) -> void:
	var m: CityMarket = _markets[g.city]
	_tidy_orders(g, m, t)
	m.take_claims_of(g.id, g.stock)
	_shelve_tools(g)
	var hours := STEP / 3600.0
	if g.members > 0:
		if g.kind == ADVENTURE:
			_adventure(g, m, hours, t)
		elif g.kind == &"craft":
			_craft(g, m, hours, t)
		else:
			_gather(g, m, hours, t)
		for item: StringName in g.stock_counts():
			if _sells(g, item):
				_sell(g, m, item, t)
	if floori(t / 86400.0) > floori((t - STEP) / 86400.0):
		_upkeep(g, m)


## Drops filled orders; cancels stale ones (goods / silver come back).
func _tidy_orders(g: VirtualGroup, m: CityMarket, t: float) -> void:
	var keep: Array[int] = []
	for oid in g.order_ids:
		var o := m.book.get_order(oid)
		if o == null or o.amount <= 0:
			continue
		if t - o.created > pop._f("reprice_seconds", 10800.0):
			m.cancel_order(g.id, oid, g.stock)
			continue
		keep.append(oid)
	g.order_ids = keep


func _open(g: VirtualGroup, m: CityMarket, item: StringName, buy_side: bool) -> int:
	var n := 0
	for oid in g.order_ids:
		var o := m.book.get_order(oid)
		if o and o.item == item and o.is_buy() == buy_side:
			n += o.amount
	return n


func _unsold(g: VirtualGroup, m: CityMarket, item: StringName) -> int:
	return g.stock.count_of(item) + _open(g, m, item, false)


## Silver the group lets sit in unsold stock of one item before it stops making it.
func _stock_cap(g: VirtualGroup) -> float:
	return maxf(_f("stock_value_per_member", 2000.0) * g.members, g.wallet.silver * 0.5)


# --- Gathering and hunting -----------------------------------------------------------

func _tool_type(g: VirtualGroup) -> StringName:
	if g.kind == &"hunt":
		return pop._knife_type()
	var defs := data.nodes_by_shape(StringName(str(pop._professions[g.profession].get("node_shape", ""))))
	return defs[0].tool_type if not defs.is_empty() else &""


## Highest node kind of the group's tier or lower within reach of its city.
func _node_for(g: VirtualGroup) -> NodeDef:
	var shape := StringName(str(pop._professions[g.profession].get("node_shape", "")))
	var best: NodeDef = null
	for n in data.nodes_by_shape(shape):
		if n.tier <= g.tier and (best == null or n.tier > best.tier) and pop.gather_reach(g.city, n) < INF:
			best = n
	return best


## Tools in the warehouse good for `min_tier` (lowest tier first: those wear out first).
func _tools(g: VirtualGroup, min_tier: int) -> Array[StringName]:
	var out: Array[StringName] = []
	var tt := _tool_type(g)
	for tier in range(min_tier, GameData.MAX_TIER + 1):
		var id := pop._tool_for(tt, tier)
		if id != &"":
			for k in g.tools.get(id, 0):
				out.append(id)
	return out


func _gather(g: VirtualGroup, m: CityMarket, hours: float, t: float) -> void:
	var item: StringName
	var per_unit: float
	var min_tier := g.tier
	if g.kind == &"hunt":
		item = StringName("hide_t%d" % g.tier)
		var secs: Array = _cfg.get("hunt_seconds_per_hide", [60.0])
		per_unit = float(secs[clampi(g.tier - 1, 0, secs.size() - 1)])
	else:
		var node := _node_for(g)
		if node == null:
			return
		item = node.item
		min_tier = node.tier
		var reach := pop.gather_reach(g.city, node) * pop._f("trip_detour", 1.25)
		var tool_def := data.item(pop._tool_for(_tool_type(g), g.tier))
		per_unit = Gathering.gather_time(node, tool_def, data.rule_float("tool_tier_speed_bonus", 0.15)) / node.yield_count
		per_unit += 2.0 * reach / pop._f("move_speed", 4.5) / _f("units_per_trip", 60.0)
	if not data.items.has(item):
		return
	var price := maxf(m.reference_price(item), 1.0)
	if _unsold(g, m, item) * price > _stock_cap(g):
		return # the market does not take more: the members do something else today
	var tools := _tools(g, min_tier)
	if tools.size() < g.members:
		_buy_tools(g, m, min_tier, g.members - tools.size(), t)
		_shelve_tools(g)
		tools = _tools(g, min_tier)
	var working := mini(g.members, tools.size())
	if working <= 0:
		return
	var units := floori(working * hours * _f("work_share", 0.15) * 3600.0 / maxf(0.1, per_unit) * rng.randf_range(0.8, 1.2))
	units -= g.stock.add(item, units)
	if units <= 0:
		return
	g.stats["made"] += units
	totals["made"] += units
	g.wear += units
	var uses := pop._f("tool_uses", 1000.0)
	while g.wear >= uses and not tools.is_empty():
		var used: StringName = tools.pop_front()
		g.tools[used] -= 1
		if g.tools[used] <= 0:
			g.tools.erase(used)
		g.wear -= uses
		totals["tools_used"] += 1


## Bought tools leave the warehouse for the members' hands.
func _shelve_tools(g: VirtualGroup) -> void:
	if g.kind == &"craft":
		return
	if g.kind == ADVENTURE:
		for id: StringName in g.stock_counts():
			if _slot_of(data.item(id)) != "":
				g.tools[id] = int(g.tools.get(id, 0)) + g.stock.remove(id, g.stock.count_of(id))
		return
	var tt := _tool_type(g)
	for id: StringName in g.stock_counts():
		var def := data.item(id)
		if def and def.tool_type == tt and tt != &"":
			var n := g.stock.remove(id, g.stock.count_of(id))
			g.tools[id] = int(g.tools.get(id, 0)) + n


## Buys replacement tools: from the market up to the city shop's price, best tier first.
func _buy_tools(g: VirtualGroup, m: CityMarket, min_tier: int, n: int, t: float) -> void:
	var budget := g.wallet.silver * 0.5
	for tier in range(g.tier, min_tier - 1, -1):
		var tool := pop._tool_for(_tool_type(g), tier)
		if tool == &"" or n <= 0:
			continue
		var limit := roundi(data.cities[g.city].base_price(data.item(tool)) * 2.1)
		var q := m.book.quote(tool, true, n, limit)
		var amount := mini(int(q["amount"]), floori(budget / maxf(1.0, float(q["worst_price"]))))
		if amount <= 0:
			continue
		var r := m.buy(g.id, g.stock, tool, amount, int(q["worst_price"]), true)
		n -= int(r["filled"])
		budget -= int(r["silver"])
		g.stats["spent"] += int(r["silver"])
	# Still short: a standing order of the own tier so toolsmiths see the demand.
	var want := pop._tool_for(_tool_type(g), g.tier)
	if n > 0 and want != &"" and _open(g, m, want, true) == 0:
		var price := roundi(m.reference_price(want))
		var k := mini(n, floori(budget / maxf(1.0, price * 1.05)))
		if k > 0:
			_order(g, m, true, want, k, price, t)


# --- Crafting ------------------------------------------------------------------------

func _craft(g: VirtualGroup, m: CityMarket, hours: float, t: float) -> void:
	var r := _choose_recipe(g, m)
	g.recipe = r.id if r else &""
	if r == null:
		return
	var cap := maxi(1, floori(g.members * hours * _f("crafts_per_member_hour", 4.0)))
	var n := mini(cap, Crafting.max_craftable(g.stock, r))
	if n > 0 and Crafting.craft(g.stock, r, n, m.growth.craft_return(r.station), rng.randf()).is_empty():
		m.charge_station(g.wallet, r, n, true)
		var made: int = r.outputs.values()[0] * n
		g.stats["made"] += made
		totals["made"] += made
	# Inputs for the next hours, up to what the recipe is still worth.
	var out_id: StringName = r.outputs.keys()[0]
	var value := maxf(m.reference_price(out_id), m.book.best_buy(out_id)) * r.outputs[out_id]
	var unit_cost := _inputs_cost(m, r)
	var stretch := clampf(value / maxf(1.0, unit_cost) / (1.0 + pop._f("craft_min_margin", 0.15)), 0.5, 3.0)
	var target := cap * int(_f("buy_hours", 3.0))
	target = mini(target, floori(g.wallet.silver * 0.8 / maxf(1.0, unit_cost * maxf(1.0, stretch))))
	for id: StringName in r.inputs:
		var need: int = r.inputs[id] * target - g.stock.count_of(id) - _open(g, m, id, true)
		if need > 0:
			_buy_input(g, m, id, need, m.reference_price(id) * stretch, t)


## Inputs at market prices plus the station fee of one batch.
func _inputs_cost(m: CityMarket, r: RecipeDef) -> float:
	var cost := float(m.station_fee_for(r))
	for id: StringName in r.inputs:
		cost += m.reference_price(id) * r.inputs[id]
	return cost


## Most profitable recipe of the station at market prices, skipping products the
## group already holds too much of (null = none pays).
func _choose_recipe(g: VirtualGroup, m: CityMarket) -> RecipeDef:
	var station := StringName(str(pop._professions[g.profession].get("station", "")))
	var best: RecipeDef = null
	var best_score := 0.0
	for r in data.recipes_for_station(station):
		var out_id: StringName = r.outputs.keys()[0]
		var def := data.item(out_id)
		if def == null or def.tier > g.tier:
			continue
		var value := maxf(m.reference_price(out_id), m.book.best_buy(out_id)) * r.outputs[out_id]
		if _unsold(g, m, out_id) * value / r.outputs[out_id] > _stock_cap(g):
			continue
		var cost := _inputs_cost(m, r)
		# Higher tiers are worth more per craft; a little noise spreads the groups.
		var score := (value - cost) / maxf(1.0, cost) * value * rng.randf_range(0.85, 1.15)
		if value > cost and score > best_score:
			best_score = score
			best = r
	return best


func _buy_input(g: VirtualGroup, m: CityMarket, item: StringName, need: int, limit: float, t: float) -> void:
	var lim := maxi(1, roundi(limit))
	var q := m.book.quote(item, true, need, lim)
	if int(q["amount"]) > 0 and g.wallet.can_pay(q["total"]):
		var r := m.buy(g.id, g.stock, item, q["amount"], q["worst_price"], true)
		need -= int(r["filled"])
		g.stats["spent"] += int(r["silver"])
	if need <= 0:
		return
	var price := maxi(1, roundi(minf(limit * pop._f("craft_bid_share", 0.85), m.reference_price(item))))
	var bid := m.book.best_buy(item)
	if bid >= price:
		price = mini(bid + 1, lim)
	var k := mini(need, floori(g.wallet.silver * 0.5 / maxf(1.0, price * 1.05)))
	if k > 0:
		_order(g, m, true, item, k, price, t)


# --- Selling ----------------------------------------------------------------------------

## What the group puts on the market: its products (not its tools or crafting inputs).
func _sells(g: VirtualGroup, item: StringName) -> bool:
	if g.kind == ADVENTURE:
		return false
	var def := data.item(item)
	if def == null or def.tool_type == _tool_type(g) and g.kind != &"craft":
		return false
	if g.kind != &"craft":
		return true
	var r: RecipeDef = data.recipes.get(g.recipe)
	return r == null or not r.inputs.has(item)


## Lowest price the group takes: gatherers half the base price (D-371), crafters
## what the inputs cost (D-372).
func _floor(g: VirtualGroup, m: CityMarket, item: StringName) -> float:
	var def := data.item(item)
	if g.kind != &"craft":
		return data.cities[g.city].base_price(def) * pop._f("min_ask_ratio", 0.5)
	var station := StringName(str(pop._professions[g.profession].get("station", "")))
	for r in data.recipes_for_station(station):
		if r.outputs.has(item):
			return _inputs_cost(m, r) / maxf(1.0, r.outputs[item]) * pop._f("craft_min_ask", 1.0)
	return 0.0


func _sell(g: VirtualGroup, m: CityMarket, item: StringName, t: float) -> void:
	var have := g.stock.count_of(item)
	if have <= 0 or _open(g, m, item, false) > 0:
		return
	var floor_price := _floor(g, m, item)
	var price := maxf(m.reference_price(item), floor_price)
	var bid := m.book.best_buy(item)
	if bid >= price * 0.97:
		var r := m.sell(g.id, g.stock, item, have, maxi(1, roundi(price * 0.97)), true)
		g.stats["earned"] += int(r["silver"])
		have -= int(r["filled"])
	if have <= 0:
		return
	var ask := m.book.best_sell(item)
	if ask > 0 and ask <= price:
		price = maxf(floor_price, maxf(price * 0.92, ask - 1))
	var p := maxi(1, roundi(price))
	while have > 0 and not g.wallet.can_pay(m.fee_for(p * have)):
		have /= 2
	if have > 0:
		_order(g, m, false, item, have, p, t)


func _order(g: VirtualGroup, m: CityMarket, is_buy: bool, item: StringName, n: int, price: int, _t: float) -> void:
	var life := pop._f("order_hours", 12.0) * 3600.0
	var r := m.buy(g.id, g.stock, item, n, price, false, life) if is_buy else m.sell(g.id, g.stock, item, n, price, false, life)
	if is_buy:
		g.stats["spent"] += int(r.get("silver", 0))
	else:
		g.stats["earned"] += int(r.get("silver", 0))
	var o: MarketOrder = r.get("order")
	if o:
		g.order_ids.append(o.id)


# --- Adventurers (D-376) --------------------------------------------------------------

## Kit slots and how many of each a member uses up a day (agents.json virtual.kit).
func _kit() -> Dictionary:
	return _cfg.get("kit", {})


## Days of potions an adventurer keeps at hand.
func _potion_days() -> int:
	return maxi(1, roundi(float(_kit().get("potion", 1.0)) * _f("potion_stock_days", 2.0)))


func _slot_of(def: ItemDef) -> String:
	if def == null:
		return ""
	if def.category == &"weapon":
		return "weapon"
	if def.category == &"potion":
		return "potion"
	if def.category == &"armor" and _kit().has(String(def.slot)):
		return String(def.slot)
	return ""


## Items that fill `slot` at `tier`, sorted by id (deterministic).
func _slot_items(tier: int, slot: String) -> Array:
	var key := "%d:%s" % [tier, slot]
	if not _slot_cache.has(key):
		var out: Array = []
		for def: ItemDef in data.items.values():
			if def.tier == tier and _slot_of(def) == slot:
				out.append(def.id)
		out.sort()
		_slot_cache[key] = out
	return _slot_cache[key]


## Gear of a slot the group holds (its tier or better).
func _owned(g: VirtualGroup, slot: String) -> int:
	var n := 0
	for id: StringName in g.tools:
		var def := data.item(id)
		if def and def.tier >= g.tier and _slot_of(def) == slot:
			n += g.tools[id]
	return n


## Silver a fully equipped member earns a day: what the kit wears out at base
## prices × `adventure_income_ratio` (coins, loot, contracts; a faucet).
func _adventure_income(tier: int) -> float:
	var cost := 0.0
	for slot: String in _kit():
		var items := _slot_items(tier, slot)
		if items.is_empty():
			continue
		var v := 0.0
		for id: StringName in items:
			v += data.item(id).value
		cost += float(_kit()[slot]) * v / items.size()
	return cost * _f("adventure_income_ratio", 1.5)


## Adventurers go out with what they have, wear it down, earn by how well equipped
## they are and buy replacements on the market (D-376).
func _adventure(g: VirtualGroup, m: CityMarket, hours: float, t: float) -> void:
	var kit := _kit()
	var cover_sum := 0.0
	for slot: String in kit:
		var rate := float(kit[slot]) * hours / 24.0
		var owned := _owned(g, slot)
		var cover := clampf(float(owned) / g.members, 0.0, 1.0) if slot != "potion" \
				else clampf(float(owned) / maxf(1.0, g.members * rate), 0.0, 1.0)
		cover_sum += cover
		g.slot_wear[slot] = float(g.slot_wear.get(slot, 0.0)) + g.members * cover * rate
		while g.slot_wear[slot] >= 1.0 and _use_up(g, slot):
			g.slot_wear[slot] -= 1.0
		g.slot_wear[slot] = minf(g.slot_wear[slot], 1.0)
	var kit_share := cover_sum / maxf(1.0, kit.size())
	var base := _f("adventure_base_share", 0.3)
	var coins := roundi(g.members * _adventure_income(g.tier) * hours / 24.0 * (base + (1.0 - base) * kit_share))
	g.wallet.add(coins)
	g.stats["earned"] += coins
	totals["coins"] = int(totals.get("coins", 0)) + coins
	var budget := g.wallet.silver * _f("adventure_spend_share", 0.7)
	for slot: String in kit:
		var want := g.members * (_potion_days() if slot == "potion" else 1) - _owned(g, slot)
		if want > 0:
			budget = _buy_gear(g, m, slot, want, budget, t)


## Removes one item of `slot` (lowest tier first). False when there is none.
func _use_up(g: VirtualGroup, slot: String) -> bool:
	var best: StringName = &""
	for id: StringName in g.tools:
		var def := data.item(id)
		if def and def.tier >= g.tier and _slot_of(def) == slot and (best == &"" or def.tier < data.item(best).tier):
			best = id
	if best == &"":
		return false
	g.tools[best] -= 1
	if g.tools[best] <= 0:
		g.tools.erase(best)
	totals["gear_used"] = int(totals.get("gear_used", 0)) + 1
	return true


## Buys gear of a slot: the cheapest asks (against base value) up to `gear_max_ratio`,
## the rest as a buy order so crafters see the demand. Returns the budget left.
func _buy_gear(g: VirtualGroup, m: CityMarket, slot: String, want: int, budget: float, t: float) -> float:
	var items := _slot_items(g.tier, slot)
	if items.is_empty():
		return budget
	var city: CityDef = data.cities[g.city]
	var offers: Array = []
	for id: StringName in items:
		var ask := m.book.best_sell(id)
		if ask > 0:
			offers.append([float(ask) / city.base_price(data.item(id)), id])
	offers.sort()
	for o: Array in offers:
		if want <= 0 or budget <= 0.0:
			break
		var id: StringName = o[1]
		var limit := roundi(city.base_price(data.item(id)) * _f("gear_max_ratio", 2.1))
		var q := m.book.quote(id, true, want, limit)
		var n := mini(int(q["amount"]), floori(budget / maxf(1.0, float(q["worst_price"]))))
		if n <= 0:
			continue
		var r := m.buy(g.id, g.stock, id, n, int(q["worst_price"]), true)
		want -= int(r["filled"])
		budget -= int(r["silver"])
		g.stats["spent"] += int(r["silver"])
	_shelve_tools(g)
	if want <= 0:
		return budget
	for id: StringName in items:
		if _open(g, m, id, true) > 0:
			return budget # one standing order per slot
	var pick: StringName = items[rng.randi() % items.size()]
	var price := roundi(minf(m.reference_price(pick), city.base_price(data.item(pick)) * _f("gear_bid_ratio", 1.1)))
	var k := mini(want, floori(budget / maxf(1.0, price * 1.05)))
	if k > 0:
		_order(g, m, true, pick, k, price, t)
		budget -= price * k
	return budget


# --- Upkeep and careers ----------------------------------------------------------------

func _upkeep(g: VirtualGroup, m: CityMarket) -> void:
	var lux := maxf(0.0, g.wallet.silver - pop._f("luxury_threshold", 4000.0) * g.members) * pop._f("luxury_rate_per_day", 0.05)
	var cost := mini(g.wallet.silver, roundi(pop._f("upkeep_per_day", 80.0) * g.members + lux))
	g.wallet.pay(cost)
	m.fund(cost)
	totals["upkeep"] += cost
	# Silver per member and day from trade (what careers compare).
	var net: int = int(g.stats["earned"]) - int(g.stats["spent"])
	var today := float(net - g.silver_mark) / maxf(1.0, g.members)
	g.silver_mark = net
	g.income = lerpf(g.income, today, pop._f("career_income_weight", 0.3))


## Once a day: members of the worst paid group of a tier move to the best paid one
## of the same tier and city (with their share of the silver).
func _careers(city_id: StringName) -> void:
	var by_tier: Dictionary[int, Array] = {}
	for g in groups:
		if g.city == city_id and g.kind != ADVENTURE:
			if not by_tier.has(g.tier):
				by_tier[g.tier] = []
			by_tier[g.tier].append(g)
	for tier: int in by_tier:
		var list: Array = by_tier[tier]
		var best: VirtualGroup = null
		var worst: VirtualGroup = null
		for g: VirtualGroup in list:
			if best == null or g.income > best.income:
				best = g
			var floor_n := ceili(g.planned * pop._f("career_keep_share", 0.4))
			if g.members > floor_n and (worst == null or g.income < worst.income):
				worst = g
		if best == null or worst == null or best == worst:
			continue
		if best.income - worst.income < pop._f("career_min_gain", 300.0):
			continue
		var floor_n := ceili(worst.planned * pop._f("career_keep_share", 0.4))
		var k := mini(worst.members - floor_n, maxi(1, ceili(worst.members * _f("career_move_share", 0.1))))
		if k <= 0:
			continue
		var silver := roundi(worst.wallet.silver * float(k) / worst.members)
		worst.wallet.pay(silver)
		best.wallet.add(silver)
		worst.members -= k
		best.members += k
		totals["moved"] += k


# --- Save -----------------------------------------------------------------------------

func to_dict() -> Dictionary:
	var list: Array = []
	for g in groups:
		list.append(g.to_dict())
	return {"groups": list, "totals": totals.duplicate()}


## Loads saved groups; a save without them (older world) gets fresh groups.
func load_dict(d: Dictionary, t: float) -> void:
	var list: Array = d.get("groups", [])
	if list.is_empty():
		populate(t)
		return
	groups.clear()
	by_id.clear()
	for gd: Dictionary in list:
		var g := VirtualGroup.new(data)
		g.load_dict(gd)
		if _markets.has(g.city):
			_add(g)
	var tot: Dictionary = d.get("totals", {})
	for k: String in totals:
		totals[k] = int(tot.get(k, 0))
	_apply_demand()
