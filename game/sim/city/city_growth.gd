class_name CityGrowth
extends RefCounted
## A city's growth (M10b): projects from data/town_buildings.json are built one after
## another on the layout's plots. Goods come from the player (delivered at the
## construction board) or from anyone selling to the city's standing buy orders on
## its market; the city pays `pay_ratio` x its base price (silver is created, goods
## are used up). City level = 1 + finished projects. Effects of finished buildings
## are summed (agents, craft_return) or multiplied (*_mult).

signal progressed
signal completed(project: StringName)

const STEP_SECONDS := 300.0

var city: CityDef
var data: GameData
var projects: Array[Dictionary] = []
var built: Array[StringName] = []
## Units already delivered to the current project.
var delivered: Dictionary[StringName, int] = {}
var pay_ratio: float = 1.1
## Pays this much above the market price, but at most max_ratio x base.
var market_premium: float = 1.05
var max_ratio: float = 2.0
var order_share: float = 0.125
## Current price per needed good (follows the market; see step()).
var _price: Dictionary[StringName, int] = {}
var next_step: float = 0.0
var _orders: Dictionary[StringName, MarketOrder] = {}


func _init(city_def: CityDef, game_data: GameData) -> void:
	city = city_def
	data = game_data
	var cfg := game_data.town_buildings
	pay_ratio = float(cfg.get("pay_ratio", pay_ratio))
	market_premium = float(cfg.get("market_premium", market_premium))
	max_ratio = float(cfg.get("max_ratio", max_ratio))
	order_share = float(cfg.get("order_share", order_share))
	if city.lots.is_empty():
		return # old-style city without plots: no growth
	for p: Dictionary in cfg.get("projects", []):
		var cost: Dictionary[StringName, int] = {}
		for id: String in p.get("cost", {}):
			cost[StringName(id)] = int(p["cost"][id])
		projects.append({"id": StringName(str(p.get("id", ""))), "plot": StringName(str(p.get("plot", ""))),
			"cost": cost, "effects": p.get("effects", {}), "height": float(p.get("height", 4.5)),
			"color": Color(str(p.get("color", "9a8a70")))})
	apply_to_city()


func level() -> int:
	return 1 + built.size()


func max_level() -> int:
	return 1 + projects.size()


## The project being built ({} when the city is fully grown).
func current() -> Dictionary:
	for p in projects:
		if not built.has(p["id"]):
			return p
	return {}


func project(id: StringName) -> Dictionary:
	for p in projects:
		if p["id"] == id:
			return p
	return {}


func remaining(item: StringName) -> int:
	var p := current()
	if p.is_empty():
		return 0
	return maxi(0, int((p["cost"] as Dictionary).get(item, 0)) - delivered.get(item, 0))


## 0..1 share of the current project's goods delivered.
func progress() -> float:
	var p := current()
	if p.is_empty():
		return 1.0
	var need := 0
	var have := 0
	for id: StringName in p["cost"]:
		need += p["cost"][id]
		have += mini(delivered.get(id, 0), p["cost"][id])
	return float(have) / need if need > 0 else 1.0


## Silver the city pays per unit delivered: above the market price (at least
## pay_ratio, at most max_ratio x the city's base price).
func price(item: StringName) -> int:
	if _price.has(item):
		return _price[item]
	var def := data.item(item)
	return maxi(1, roundi(city.base_price(def) * pay_ratio)) if def else 0


func _update_price(m: CityMarket, item: StringName) -> void:
	var def := data.item(item)
	if def == null:
		return
	var base := city.base_price(def)
	var p := clampf(m.reference_price(item) * market_premium, base * pay_ratio, base * max_ratio)
	# The city's own demand bids too: stay above it.
	if m.buyer.ratio.has(item):
		p = clampf(maxf(p, base * m.buyer.ratio[item] + 1.0), base * pay_ratio, base * max_ratio)
	_price[item] = maxi(1, roundi(p))


## Takes up to `amount` units for the current project. Returns how many were taken.
func deliver(item: StringName, amount: int) -> int:
	var n := mini(amount, remaining(item))
	if n <= 0:
		return 0
	delivered[item] = delivered.get(item, 0) + n
	progressed.emit()
	_check_done()
	return n


## Finishes the current project at once (dev).
func finish_current() -> StringName:
	var p := current()
	if p.is_empty():
		return &""
	for id: StringName in p["cost"]:
		delivered[id] = p["cost"][id]
	_check_done()
	return p["id"]


func _check_done() -> void:
	var p := current()
	if p.is_empty():
		return
	for id: StringName in p["cost"]:
		if delivered.get(id, 0) < p["cost"][id]:
			return
	built.append(p["id"])
	delivered.clear()
	apply_to_city()
	completed.emit(p["id"])


## Sum (agents, craft_return) or product (*_mult) of an effect over finished buildings.
func effect(key: String) -> float:
	var mult := key.ends_with("_mult")
	var v := 1.0 if mult else 0.0
	for id in built:
		var e: Dictionary = project(id).get("effects", {})
		if e.has(key):
			v = v * float(e[key]) if mult else v + float(e[key])
	return v


## Marks the city's plots: finished buildings and the construction site (blocks walking).
func apply_to_city() -> void:
	var site := current()
	for lot in city.lots:
		if lot["plot"] == &"":
			continue
		lot["built"] = false
		lot.erase("project")
		lot.erase("site")
		for p in projects:
			if p["plot"] == lot["plot"] and (built.has(p["id"]) or p == site):
				lot["built"] = true
				lot["project"] = p["id"]
				lot["site"] = p == site
	city.nav().rebuild()


# --- Market orders -----------------------------------------------------------------

## Keeps a buy order per still-needed good on the market; fills count as deliveries.
func update(m: CityMarket, now: float) -> int:
	if projects.is_empty() or next_step > now:
		return 0
	step(m, now)
	next_step = now + STEP_SECONDS
	return 1


func step(m: CityMarket, t: float) -> void:
	var p := current()
	for id: StringName in _orders.keys():
		var o := _orders[id]
		var filled := o.initial - o.amount
		m.book.cancel(o.id)
		_orders.erase(id)
		if filled > 0:
			delivered[id] = delivered.get(id, 0) + filled
	if not p.is_empty():
		progressed.emit()
	_check_done()
	p = current()
	if p.is_empty():
		return
	for id: StringName in p["cost"]:
		var left := remaining(id)
		if left <= 0:
			continue
		_update_price(m, id)
		var amount := mini(left, maxi(1, ceili(p["cost"][id] * order_share)))
		var o := MarketOrder.create(MarketOrder.OrderSide.BUY, id, price(id), amount, CityMarket.CITY, t, STEP_SECONDS * 2.0)
		var fills := m.book.submit(o, true)
		m._settle(fills, o, null, t)
		if o.amount > 0:
			_orders[id] = o
		var got := amount - o.amount
		if got > 0 and o.amount <= 0:
			delivered[id] = delivered.get(id, 0) + got
	_check_done()


func to_dict() -> Dictionary:
	var o := {}
	for id: StringName in _orders:
		o[String(id)] = _orders[id].id
	var d := {}
	for id: StringName in delivered:
		d[String(id)] = delivered[id]
	var pr := {}
	for id: StringName in _price:
		pr[String(id)] = _price[id]
	return {"built": built.map(func(s: StringName) -> String: return String(s)), "delivered": d, "orders": o, "next_step": next_step, "prices": pr}


## Call after the market's book was loaded (orders are looked up by id).
func load_dict(d: Dictionary, book: OrderBook = null) -> void:
	built.clear()
	for id: Variant in d.get("built", []):
		if not project(StringName(str(id))).is_empty():
			built.append(StringName(str(id)))
	delivered.clear()
	var dd: Dictionary = d.get("delivered", {})
	for id: String in dd:
		delivered[StringName(id)] = int(dd[id])
	_orders.clear()
	if book:
		var o: Dictionary = d.get("orders", {})
		for id: String in o:
			var order := book.get_order(int(o[id]))
			if order and order.owner == CityMarket.CITY:
				_orders[StringName(id)] = order
	next_step = float(d.get("next_step", next_step))
	_price.clear()
	var pr: Dictionary = d.get("prices", {})
	for id: String in pr:
		_price[StringName(id)] = int(pr[id])
	apply_to_city()
