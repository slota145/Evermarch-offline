class_name CityBuyer
extends RefCounted
## The city's own demand (data: cities.json demand_per_day). Keeps one buy order
## per demanded item on its market. It pays from the city treasury (D-369) and the
## goods it buys are consumed: the main buyer of refined goods.
## The price adapts: unmet demand raises it, quick fills lower it.
## Also runs the city shop (cities.json "shop"): a standing sell order of basic
## goods at a high fixed price, so the economy never runs out of starter tools.

const SHOP_STOCK := 5

const STEP_SECONDS := 300.0
## Each step is spread over this many slices (a part of the items each), so the city
## never reprices everything in one frame.
const SLICES := 6
const MIN_RATIO := 0.6
## Default top of the city's price for scarce goods (rules.json market.city_max_ratio).
const MAX_RATIO := 1.8

var enabled: bool = true
var next_step: float = 0.0
## Units still wanted per item (grows with time, capped at one day of demand).
var wanted: Dictionary[StringName, float] = {}
## Current buy price as a ratio of the city base price.
var ratio: Dictionary[StringName, float] = {}

var _city: CityDef
var _data: GameData
var _orders: Dictionary[StringName, MarketOrder] = {}
var _slice: int = 0
var _max_ratio: float = MAX_RATIO


func _init(city: CityDef, data: GameData) -> void:
	_city = city
	_data = data
	_max_ratio = float(data.market_rules().get("city_max_ratio", MAX_RATIO))
	for id: StringName in city.demand_per_day:
		wanted[id] = city.demand_per_day[id] * 0.25
		ratio[id] = city.demand_price


## Runs due steps up to `now`. Returns how many ran.
func update(m: CityMarket, now: float) -> int:
	if not enabled or _city.demand_per_day.is_empty():
		next_step = maxf(next_step, now)
		return 0
	var steps := 0
	while next_step <= now and steps < 1000 * SLICES:
		step(m, next_step, _slice)
		_slice = (_slice + 1) % SLICES
		next_step += STEP_SECONDS / SLICES
		steps += 1
	if next_step <= now:
		next_step = now + STEP_SECONDS / SLICES
	return steps


## One step for the items of `slice` (-1 = all); each item is stepped once per STEP_SECONDS.
func step(m: CityMarket, t: float, slice: int = -1) -> void:
	if slice <= 0:
		_restock_shop(m, t)
	var i := -1
	for id: StringName in _city.demand_per_day:
		i += 1
		if slice >= 0 and i % SLICES != slice:
			continue
		var daily := _city.demand_per_day[id] * m.demand_mult
		var prev: MarketOrder = _orders.get(id)
		var bought := 0
		if prev:
			bought = prev.initial - prev.amount
			m.book.cancel(prev.id)
			_orders.erase(id)
		wanted[id] = maxf(0.0, wanted[id] - bought)
		# Fills fast -> pay less; demand piling up -> pay more.
		if prev and bought >= prev.initial and prev.initial > 0:
			ratio[id] = maxf(MIN_RATIO, ratio[id] * 0.98)
		elif wanted[id] > daily * 0.5:
			ratio[id] = minf(_max_ratio, ratio[id] * 1.02)
		elif prev and bought == 0:
			ratio[id] = minf(_max_ratio, ratio[id] * 1.005)
		# Rare goods (under one a day) still get bought once a whole unit has piled up.
		wanted[id] = minf(maxf(daily, 1.0), wanted[id] + daily * STEP_SECONDS / 86400.0)
		var amount := floori(wanted[id])
		if amount <= 0:
			continue
		# The treasury pays (D-369): a low treasury buys cheaper, an empty one stops.
		var price := maxi(1, roundi(_city.base_price(_data.item(id)) * ratio[id] * treasury_mult(m)))
		amount = mini(amount, floori(_budget(m) / price))
		if amount <= 0:
			continue
		var o := MarketOrder.create(MarketOrder.OrderSide.BUY, id, price, amount, CityMarket.CITY, t, STEP_SECONDS * 2.0)
		var fills := m.book.submit(o, true)
		m._settle(fills, o, null, t)
		if o.amount > 0:
			_orders[id] = o
		else:
			wanted[id] = maxf(0.0, wanted[id] - amount)


## Price multiplier from the treasury: 1 when it holds `comfort_days` of demand,
## down to `empty_price` when it is empty.
func treasury_mult(m: CityMarket) -> float:
	var low := m._treasury_rule("empty_price", 0.6)
	return lerpf(low, 1.0, m.treasury_fill())


## Treasury silver not yet promised to the city's open buy orders.
func _budget(m: CityMarket) -> float:
	var held := 0
	for o: MarketOrder in _orders.values():
		held += o.price * o.amount
	return maxf(0.0, m.treasury - held)


func _restock_shop(m: CityMarket, t: float) -> void:
	for id: StringName in _city.shop:
		var price := maxi(1, roundi(_city.base_price(_data.item(id)) * _city.shop[id]))
		var have := 0
		for o: MarketOrder in m.book.orders(id, false):
			if o.owner == CityMarket.CITY:
				have += o.amount
		if have < SHOP_STOCK:
			m.npc_order(false, id, price, SHOP_STOCK - have, 1e12, t, CityMarket.CITY)


func to_dict() -> Dictionary:
	var w := {}
	var r := {}
	var o := {}
	for id: StringName in wanted:
		w[String(id)] = snappedf(wanted[id], 0.01)
		r[String(id)] = snappedf(ratio[id], 0.0001)
	for id: StringName in _orders:
		o[String(id)] = _orders[id].id
	return {"wanted": w, "ratio": r, "orders": o, "next_step": next_step, "slice": _slice}


## Call after the market's book was loaded (orders are looked up by id).
func load_dict(d: Dictionary, book: OrderBook = null) -> void:
	var w: Dictionary = d.get("wanted", {})
	var r: Dictionary = d.get("ratio", {})
	for id: StringName in wanted:
		wanted[id] = float(w.get(String(id), wanted[id]))
		ratio[id] = clampf(float(r.get(String(id), ratio[id])), MIN_RATIO, _max_ratio)
	_orders.clear()
	if book:
		var o: Dictionary = d.get("orders", {})
		for id: String in o:
			var order := book.get_order(int(o[id]))
			if order and order.owner == CityMarket.CITY:
				_orders[StringName(id)] = order
	next_step = float(d.get("next_step", next_step))
	_slice = clampi(int(d.get("slice", 0)), 0, SLICES - 1)
