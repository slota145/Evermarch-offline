class_name ContractBoard
extends RefCounted
## City contracts (M10c, data/contracts.json) on every city's notice board.
## Offers: deliver goods to the city, or hunt monsters of the city's camps. The player
## accepts a few (max_accepted, all cities), finishes them before the deadline and
## turns them in at the issuing city's board. Offers nobody takes are done by residents
## from time to time (delivery offers then really buy the goods on the market).
##
## A contract: {id, city, type: "deliver"|"hunt", item | monster, tier, count,
## progress, reward, posted, expires (accepted only)}.

signal changed
signal completed(contract: Dictionary)
signal failed(contract: Dictionary)

var data: GameData
var markets: Dictionary[StringName, CityMarket]
## city -> open offers
var offers: Dictionary[StringName, Array] = {}
## The player's accepted contracts.
var active: Array[Dictionary] = []
## Recent contracts done by residents: {city, name, text}.
var log: Array[Dictionary] = []
var next_refresh: float = 0.0
var next_id: int = 1
## Picks a resident's name in a city (set by the world; "" = none).
var resident_name: Callable
var rng := RandomNumberGenerator.new()

var _cfg: Dictionary


func _init(game_data: GameData, city_markets: Dictionary[StringName, CityMarket], world_seed: int) -> void:
	data = game_data
	markets = city_markets
	_cfg = game_data.contracts
	rng.seed = hash([world_seed, "contracts"])
	for id in GameData.sorted_ids(markets.keys()):
		offers[id] = []


func _f(key: String, default: float) -> float:
	return float(_cfg.get(key, default))


func max_accepted() -> int:
	return int(_f("max_accepted", 3))


## Runs board refreshes up to `t` (new offers, residents, deadlines).
func update(t: float) -> void:
	if _cfg.is_empty():
		return
	var step := _f("refresh_hours", 4.0) * 3600.0
	var n := 0
	while next_refresh <= t and n < 400:
		refresh(next_refresh)
		next_refresh += step
		n += 1
	if next_refresh <= t:
		next_refresh = t + step
	_expire(t)


func refresh(t: float) -> void:
	var take := _f("resident_take_chance", 0.2)
	for city: StringName in offers:
		var list: Array = offers[city]
		for c: Dictionary in list.duplicate():
			if rng.randf() < take:
				list.erase(c)
				_resident_does(c, t)
		while list.size() < int(_f("offers", 4)):
			var c := _generate(city, t)
			if c.is_empty():
				break
			list.append(c)
	changed.emit()


func _expire(t: float) -> void:
	for c in active.duplicate():
		if t > float(c["expires"]) and not is_ready(c):
			active.erase(c)
			failed.emit(c)
			changed.emit()


# --- Generation ---------------------------------------------------------------------

func _generate(city: StringName, t: float) -> Dictionary:
	var c := {}
	if rng.randf() < _f("hunt_share", 0.35):
		c = _hunt(city)
	if c.is_empty():
		c = _deliver(city)
	if c.is_empty():
		return c
	c["id"] = next_id
	next_id += 1
	c["city"] = city
	c["progress"] = 0
	c["posted"] = t
	return c


func _deliver(city: StringName) -> Dictionary:
	var cfg: Dictionary = _cfg.get("deliver", {})
	var kinds: Array = cfg.get("kinds", [])
	if kinds.is_empty():
		return {}
	var tiers: Array = cfg.get("tiers", [1, 3])
	for attempt in 8:
		var item := StringName("%s_t%d" % [kinds[rng.randi() % kinds.size()], rng.randi_range(int(tiers[0]), int(tiers[1]))])
		var def := data.item(item)
		if def == null:
			continue
		var unit := unit_price(city, item)
		var vr: Array = cfg.get("value_range", [1500, 9000])
		var count := clampi(roundi(rng.randf_range(float(vr[0]), float(vr[1])) / unit), 3, 300)
		return {"type": "deliver", "item": item, "tier": def.tier, "count": count,
			"reward": roundi(unit * count * float(cfg.get("reward_ratio", 1.4)))}
	return {}


func _hunt(city: StringName) -> Dictionary:
	var c: CityDef = data.cities[city]
	var camps := c.camps.filter(func(k: Dictionary) -> bool: return data.monsters.has(k["monster"]))
	if camps.is_empty():
		return {}
	var camp: Dictionary = camps[rng.randi() % camps.size()]
	var cfg: Dictionary = _cfg.get("hunt", {})
	var cr: Array = cfg.get("count", [4, 10])
	var count := rng.randi_range(int(cr[0]), int(cr[1]))
	var per: Array = cfg.get("reward_per_kill", [60])
	var tier := int(camp["tier"])
	return {"type": "hunt", "monster": camp["monster"], "tier": tier, "count": count,
		"reward": int(per[clampi(tier - 1, 0, per.size() - 1)]) * count}


## Market price of a good in a city (base price if it never traded).
func unit_price(city: StringName, item: StringName) -> float:
	var m: CityMarket = markets.get(city)
	var base := data.cities[city].base_price(data.item(item))
	if m == null:
		return base
	var ref := m.reference_price(item)
	return clampf(ref, base * 0.5, base * 3.0) if ref > 0.0 else base


func _resident_does(c: Dictionary, t: float) -> void:
	var who := str(resident_name.call(c["city"])) if resident_name.is_valid() else ""
	if who.is_empty():
		return
	if c["type"] == "deliver":
		var m: CityMarket = markets.get(c["city"])
		if m:
			# The resident buys the goods for the city: real demand on the market.
			var price := ceili(unit_price(c["city"], c["item"]) * 1.2)
			m.npc_order(true, c["item"], price, int(c["count"]), 600.0, t, CityMarket.CITY)
	log.push_front({"city": c["city"], "name": who, "contract": c})
	if log.size() > 6:
		log.resize(6)


# --- The player --------------------------------------------------------------------

func find(id: int) -> Dictionary:
	for c in active:
		if c["id"] == id:
			return c
	for list: Array in offers.values():
		for c: Dictionary in list:
			if c["id"] == id:
				return c
	return {}


func is_active(c: Dictionary) -> bool:
	return active.has(c)


## Hunt done (kills counted); a delivery is ready when the goods are handed in.
func is_ready(c: Dictionary) -> bool:
	return c["type"] == "hunt" and int(c["progress"]) >= int(c["count"])


## Takes an offer. Returns "" or an error key.
func accept(id: int, t: float) -> String:
	if active.size() >= max_accepted():
		return "CONTRACT_ERR_FULL"
	for city: StringName in offers:
		var list: Array = offers[city]
		for c: Dictionary in list:
			if c["id"] == id:
				list.erase(c)
				c["expires"] = t + _f("duration_hours", 24.0) * 3600.0
				active.append(c)
				changed.emit()
				return ""
	return "CONTRACT_ERR_GONE"


func abandon(id: int) -> void:
	var c := find(id)
	if is_active(c):
		active.erase(c)
		changed.emit()


## Hands in goods for a delivery (or claims a finished hunt) at `city`'s board.
## Result: {error, delivered, reward}; reward > 0 when the contract was completed.
func turn_in(id: int, city: StringName, inv: Inventory, wallet: Wallet) -> Dictionary:
	var c := find(id)
	if not is_active(c):
		return {"error": "CONTRACT_ERR_GONE", "delivered": 0, "reward": 0}
	if c["city"] != city:
		return {"error": "CONTRACT_ERR_CITY", "delivered": 0, "reward": 0}
	var given := 0
	if c["type"] == "deliver":
		given = mini(inv.count_of(c["item"]), int(c["count"]) - int(c["progress"]))
		if given <= 0:
			return {"error": "CONTRACT_ERR_NO_GOODS", "delivered": 0, "reward": 0}
		inv.remove(c["item"], given)
		c["progress"] = int(c["progress"]) + given
	elif not is_ready(c):
		return {"error": "CONTRACT_ERR_NOT_DONE", "delivered": 0, "reward": 0}
	var reward := 0
	if int(c["progress"]) >= int(c["count"]):
		reward = int(c["reward"])
		wallet.add(reward)
		active.erase(c)
		completed.emit(c)
	changed.emit()
	return {"error": "", "delivered": given, "reward": reward}


## A monster the player killed counts for hunts of its kind and at least its tier.
func on_kill(monster: StringName, tier: int) -> void:
	var any := false
	for c in active:
		if c["type"] == "hunt" and c["monster"] == monster and tier >= int(c["tier"]) and not is_ready(c):
			c["progress"] = int(c["progress"]) + 1
			any = true
	if any:
		changed.emit()


## Board marker: "?" something to turn in here, "!" offers to take, "" nothing.
func marker(city: StringName, inv: Inventory) -> String:
	for c in active:
		if c["city"] == city and (is_ready(c) or (c["type"] == "deliver" and inv and inv.count_of(c["item"]) > 0)):
			return "?"
	if active.size() < max_accepted() and not (offers.get(city, []) as Array).is_empty():
		return "!"
	return ""


# --- Save ----------------------------------------------------------------------------

func to_dict() -> Dictionary:
	var o := {}
	for city: StringName in offers:
		o[String(city)] = (offers[city] as Array).map(_contract_out)
	return {"offers": o, "active": active.map(_contract_out), "next_refresh": next_refresh, "next_id": next_id,
		"rng": rng.state}


func load_dict(d: Dictionary) -> void:
	var o: Dictionary = d.get("offers", {})
	for city: StringName in offers:
		offers[city] = (o.get(String(city), []) as Array).map(_contract_in).filter(func(c: Dictionary) -> bool: return not c.is_empty())
	active.assign((d.get("active", []) as Array).map(_contract_in).filter(func(c: Dictionary) -> bool: return not c.is_empty()))
	next_refresh = float(d.get("next_refresh", next_refresh))
	next_id = int(d.get("next_id", next_id))
	if d.has("rng"):
		rng.state = int(d["rng"])


func _contract_out(c: Dictionary) -> Dictionary:
	var out := c.duplicate()
	for k in ["city", "item", "monster"]:
		if out.has(k):
			out[k] = String(out[k])
	return out


func _contract_in(v: Variant) -> Dictionary:
	if not v is Dictionary:
		return {}
	var c: Dictionary = (v as Dictionary).duplicate()
	c["id"] = int(c.get("id", 0))
	c["city"] = StringName(str(c.get("city", "")))
	if not markets.has(c["city"]):
		return {}
	for k in ["count", "progress", "reward", "tier"]:
		c[k] = int(c.get(k, 0))
	if c.get("type") == "deliver":
		c["item"] = StringName(str(c.get("item", "")))
		if data.item(c["item"]) == null:
			return {}
	else:
		c["monster"] = StringName(str(c.get("monster", "")))
	return c
