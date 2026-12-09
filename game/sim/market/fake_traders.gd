class_name FakeTraders
extends RefCounted
## Temporary market liquidity from M4. Since M5 simulated players trade instead;
## fake traders are off by default (rules.market.npc.enabled) and stay as a dev toggle.
## Every step (data: rules.market.npc) the traders:
## - let each reference price drift back toward the city's base price, with noise;
## - place a few buy orders below and sell orders above the reference price;
## - take some existing orders priced close to the reference (this is what fills
##   the player's reasonably priced orders and creates trade history).
## Player trades move the reference price: selling pushes it down, buying up.
## Deterministic for a given seed.

const MAX_CATCH_UP_STEPS := 5000

var enabled: bool = true
var next_step: float = 0.0
var base: Dictionary[StringName, float] = {}
var ref: Dictionary[StringName, float] = {}
var rng := RandomNumberGenerator.new()

var _cfg: Dictionary
var _items: Array[StringName] = []
var _tiers: Dictionary[StringName, int] = {}
var _tools: Dictionary[StringName, bool] = {}


func _init(city: CityDef, data: GameData, seed_value: int) -> void:
	_cfg = data.market_rules().get("npc", {})
	enabled = bool(_cfg.get("enabled", true))
	for id: StringName in data.items:
		_items.append(id)
	_items.sort_custom(func(a: StringName, b: StringName) -> bool: return String(a) < String(b))
	for id in _items:
		var def := data.item(id)
		base[id] = city.base_price(def)
		ref[id] = base[id]
		_tiers[id] = def.tier
		_tools[id] = def.max_stack == 1
	rng.seed = seed_value


func step_seconds() -> float:
	return maxf(1.0, _f("step_seconds", 20.0))


## Runs all steps due up to `now`. Returns how many ran.
func update(m: CityMarket, now: float) -> int:
	if not enabled:
		next_step = maxf(next_step, now)
		return 0
	var steps := 0
	while next_step <= now:
		if steps >= MAX_CATCH_UP_STEPS: # very long skip: jump ahead
			next_step = now + step_seconds()
			break
		step(m, next_step)
		next_step += step_seconds()
		steps += 1
	return steps


func step(m: CityMarket, t: float) -> void:
	m.expire_until(t)
	_drift()
	for i in int(_f("orders_per_step", 6.0)):
		_place_random(m, t)
	for i in int(_f("take_attempts", 3.0)):
		_take_random(m, t)


## A trade by the player of `units` (negative = player sold) moves the price.
func impact(item: StringName, units: int) -> void:
	if not ref.has(item):
		return
	var lot := float(lot_size(item))
	var change := clampf(units / lot * _f("impact_per_lot", 0.08), -0.25, 0.25)
	ref[item] = _clamp_ref(item, ref[item] * (1.0 + change))


## Typical NPC order size of an item.
func lot_size(item: StringName) -> int:
	if _tools.get(item, false):
		return 2
	return maxi(2, int(_f("amount_t1", 40.0) / pow(2.0, _tiers.get(item, 1) - 1)))


func to_dict() -> Dictionary:
	var r := {}
	for id: StringName in ref:
		r[String(id)] = snappedf(ref[id], 0.001)
	return {"ref": r, "rng_state": str(rng.state), "next_step": next_step}


func load_dict(d: Dictionary) -> void:
	var r: Dictionary = d.get("ref", {})
	for id: String in r:
		if ref.has(StringName(id)):
			ref[StringName(id)] = _clamp_ref(StringName(id), float(r[id]))
	if d.has("rng_state"):
		rng.state = str(d["rng_state"]).to_int()
	next_step = float(d.get("next_step", next_step))


func _drift() -> void:
	var revert := _f("revert", 0.02)
	var noise := _f("noise", 0.012)
	for id in _items:
		var v := ref[id] + (base[id] - ref[id]) * revert + base[id] * noise * rng.randf_range(-1.0, 1.0)
		ref[id] = _clamp_ref(id, v)


func _place_random(m: CityMarket, t: float) -> void:
	var id: StringName = _items[rng.randi() % _items.size()]
	var buy := rng.randf() < 0.5
	if m.book.count(id, buy, MarketOrder.NPC) >= int(_f("max_orders_per_side", 3.0)):
		return
	var mult := rng.randf_range(_f("buy_spread_min", 0.75), _f("buy_spread_max", 0.95)) if buy \
		else rng.randf_range(_f("sell_spread_min", 1.05), _f("sell_spread_max", 1.3))
	var price := maxi(1, roundi(ref[id] * mult))
	if not buy and price <= ref[id]:
		price = ceili(ref[id]) + 1 # cheap items: keep sells above the reference
	var lot := lot_size(id)
	var amount := rng.randi_range(maxi(1, lot / 4), lot)
	var life := rng.randf_range(_f("order_life_min", 600.0), _f("order_life_max", 1800.0))
	m.npc_order(buy, id, price, amount, life, t)


func _take_random(m: CityMarket, t: float) -> void:
	var id: StringName
	var buy: bool
	var player_orders := m.player_orders()
	if not player_orders.is_empty() and rng.randf() < 0.5:
		var o: MarketOrder = player_orders[rng.randi() % player_orders.size()]
		id = o.item
		buy = not o.is_buy()
	else:
		id = _items[rng.randi() % _items.size()]
		buy = rng.randf() < 0.5
	var tol := _f("take_tolerance", 0.12)
	var limit := maxi(1, floori(ref[id] * (1.0 + tol))) if buy else maxi(1, ceili(ref[id] * (1.0 - tol)))
	var amount := rng.randi_range(1, maxi(1, lot_size(id) / 2))
	m.npc_take(buy, id, amount, limit, t)


func _clamp_ref(id: StringName, v: float) -> float:
	return clampf(v, base[id] * _f("min_ratio", 0.4), base[id] * _f("max_ratio", 2.5))


func _f(key: String, default: float) -> float:
	return float(_cfg.get(key, default))
