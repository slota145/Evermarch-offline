class_name CityGrowth
extends RefCounted
## A city's growth (M10b): projects from data/town_buildings.json are built one after
## another on the layout's plots. Goods come from the player (delivered at the
## construction board) or from anyone selling to the city's standing buy orders on
## its market; the city pays `pay_ratio` x its base price (silver is created, goods
## are used up). City level = 1 + finished projects. Effects of finished buildings
## are summed (agents, craft_return) or multiplied (*_mult). After the craft guild
## (M10d) the projects go on as workshop upgrades: levels 2..3 per station, shorter
## crafting time and more materials back (for the player and the residents).

signal progressed
signal completed(project: StringName)
## A workshop reached a new level (M10d).
signal station_upgraded(station: StringName, level: int)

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
## Workshop levels (M10d): station -> 1..max; missing = 1.
var station_levels: Dictionary[StringName, int] = {}
## Workshop the player chose to upgrade next ("" = first in data order).
var upgrade_target: StringName = &""
var _upgrades: Dictionary = {}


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
	_upgrades = cfg.get("upgrades", {})
	apply_to_city()


func level() -> int:
	return 1 + built.size()


func max_level() -> int:
	return 1 + projects.size()


## The project being built ({} when the city is fully grown): the next building,
## then (once unlocked) workshop upgrades.
func current() -> Dictionary:
	for p in projects:
		if not built.has(p["id"]):
			return p
	var st := next_upgrade()
	return upgrade_project(st, station_level(st) + 1) if st != &"" else {}


func project(id: StringName) -> Dictionary:
	for p in projects:
		if p["id"] == id:
			return p
	return {}


# --- Workshop upgrades (M10d) --------------------------------------------------------

func upgrades_unlocked() -> bool:
	return not _upgrades.is_empty() and built.has(StringName(str(_upgrades.get("unlocked_by", ""))))


func max_station_level() -> int:
	return 1 + (_upgrades.get("levels", {}) as Dictionary).size()


func station_level(station: StringName) -> int:
	return station_levels.get(station, 1)


## Stations that can still be upgraded, in data order.
func upgradable() -> Array[StringName]:
	var out: Array[StringName] = []
	if not upgrades_unlocked():
		return out
	for st: Variant in _upgrades.get("stations", []):
		var id := StringName(str(st))
		if city.stations.has(id) and station_level(id) < max_station_level():
			out.append(id)
	return out


## The workshop being upgraded now ("" = none).
func next_upgrade() -> StringName:
	var list := upgradable()
	if list.is_empty():
		return &""
	return upgrade_target if list.has(upgrade_target) else list[0]


## Picks the workshop to upgrade next; only while nothing was delivered to the current one.
func choose_upgrade(station: StringName) -> String:
	if not upgradable().has(station):
		return "BUILD_ERR_NOTHING"
	var cur := current()
	if cur.get("kind") == &"upgrade" and cur["station"] != station:
		for id: StringName in delivered:
			if delivered[id] > 0:
				return "BUILD_ERR_STARTED"
	if cur.get("station") != station:
		delivered.clear()
	upgrade_target = station
	apply_to_city()
	progressed.emit()
	return ""


## Workshops of this city that upgrades apply to (data order).
func upgrade_stations() -> Array[StringName]:
	var out: Array[StringName] = []
	for st: Variant in _upgrades.get("stations", []):
		if city.stations.has(StringName(str(st))):
			out.append(StringName(str(st)))
	return out


## Data of an upgrade level ({cost, time_mult, craft_return}).
func upgrade_level_data(lvl: int) -> Dictionary:
	return (_upgrades.get("levels", {}) as Dictionary).get(str(lvl), {})


func upgrade_project(station: StringName, lvl: int) -> Dictionary:
	var ld: Dictionary = (_upgrades.get("levels", {}) as Dictionary).get(str(lvl), {})
	if ld.is_empty():
		return {}
	var cost: Dictionary[StringName, int] = {}
	for id: String in ld.get("cost", {}):
		cost[StringName(id)] = int(ld["cost"][id])
	return {"id": StringName("upgrade_%s_%d" % [station, lvl]), "kind": &"upgrade", "station": station, "level": lvl,
		"cost": cost, "effects": {}}


## Crafting time multiplier of a workshop (its level).
func time_mult(station: StringName) -> float:
	var v := 1.0
	for lvl in range(2, station_level(station) + 1):
		v = minf(v, float((_upgrades.get("levels", {}) as Dictionary).get(str(lvl), {}).get("time_mult", 1.0)))
	return v


## Share of inputs returned when crafting at a workshop: the guild's plus its level's.
func craft_return(station: StringName) -> float:
	var v := effect("craft_return")
	var lvl := station_level(station)
	if lvl >= 2:
		v += float((_upgrades.get("levels", {}) as Dictionary).get(str(lvl), {}).get("craft_return", 0.0))
	return v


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
## Dev: sets a workshop's level directly (1..max).
func set_station_level(station: StringName, lvl: int) -> void:
	station_levels[station] = clampi(lvl, 1, max_station_level())
	if upgrade_target == station:
		upgrade_target = &""
	delivered.clear()
	apply_to_city()
	station_upgraded.emit(station, station_levels[station])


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
	delivered.clear()
	if p.get("kind") == &"upgrade":
		station_levels[p["station"]] = p["level"]
		upgrade_target = &""
		apply_to_city()
		station_upgraded.emit(p["station"], p["level"])
		return
	built.append(p["id"])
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
	var upgrading: StringName = site["station"] if site.get("kind") == &"upgrade" else &""
	var board_at := StringName(str(_upgrades.get("unlocked_by", ""))) if upgrading != &"" else &""
	for lot in city.lots:
		if lot["station"] != &"":
			lot["upgrading"] = lot["station"] == upgrading
			lot["level"] = station_level(lot["station"])
			continue
		if lot["plot"] == &"":
			continue
		lot["built"] = false
		lot.erase("project")
		lot.erase("site")
		lot.erase("board")
		for p in projects:
			if p["plot"] == lot["plot"] and (built.has(p["id"]) or p == site):
				lot["built"] = true
				lot["project"] = p["id"]
				lot["site"] = p == site
				lot["board"] = p["id"] == board_at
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
		amount = mini(amount, maxi(0, m.treasury) / maxi(1, price(id))) # paid by the treasury (D-369)
		if amount <= 0:
			continue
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
	var lv := {}
	for st: StringName in station_levels:
		lv[String(st)] = station_levels[st]
	return {"built": built.map(func(s: StringName) -> String: return String(s)), "delivered": d, "orders": o, "next_step": next_step, "prices": pr,
		"station_levels": lv, "upgrade_target": String(upgrade_target)}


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
	station_levels.clear()
	var lv: Dictionary = d.get("station_levels", {})
	for st: String in lv:
		station_levels[StringName(st)] = clampi(int(lv[st]), 1, max_station_level())
	upgrade_target = StringName(str(d.get("upgrade_target", "")))
	_price.clear()
	var pr: Dictionary = d.get("prices", {})
	for id: String in pr:
		_price[StringName(id)] = int(pr[id])
	apply_to_city()
