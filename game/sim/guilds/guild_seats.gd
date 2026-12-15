class_name GuildSeats
extends RefCounted
## Guild seats (M11b, data/guild_buildings.json): every guild has an instanced seat whose
## entrance stands somewhere in the world. Buildings of the seat grow level by level:
## a level costs silver from the treasury (destroyed) and goods from the guild's
## storehouse, then takes time to build. Goods come from the members: the player puts
## them in, simulated members give a share of what they are about to sell. Simulated
## guilds build on their own. The player travels to the entrance fast (cooldown, a fee
## for the cargo).
##
## Player actions return "" on success or a localization key with the reason.

const PLAYER := Guild.PLAYER

var registry: GuildRegistry
var data: GameData
## Set by the world once it is generated (null in bare tests: no ground checks).
var map: WorldMap
## The player may not travel to the entrance before this time.
var travel_ready_at: float = 0.0

var _cfg: Dictionary
## {id, color, levels: [{silver, hours, cost: Dictionary[StringName, int], effects}]}
var _buildings: Array[Dictionary] = []
var _base: Dictionary = {}


func _init(reg: GuildRegistry, game_data: GameData) -> void:
	registry = reg
	data = game_data
	_cfg = game_data.guild_buildings
	_base = _cfg.get("base_effects", {})
	for b: Dictionary in _cfg.get("buildings", []):
		var levels: Array[Dictionary] = []
		for l: Dictionary in b.get("levels", []):
			var cost: Dictionary[StringName, int] = {}
			for id: String in l.get("cost", {}):
				cost[StringName(id)] = int(l["cost"][id])
			levels.append({"silver": int(l.get("silver", 0)), "hours": float(l.get("hours", 1.0)), "cost": cost,
				"effects": l.get("effects", {})})
		_buildings.append({"id": StringName(str(b.get("id", ""))), "color": Color(str(b.get("color", "8a7a66"))), "levels": levels})


func _f(group: String, key: String, default: float) -> float:
	return float(_cfg.get(group, {}).get(key, default))


# --- Buildings -----------------------------------------------------------------------

func building_ids() -> Array[StringName]:
	var out: Array[StringName] = []
	for b in _buildings:
		out.append(b["id"])
	return out


func building(id: StringName) -> Dictionary:
	for b in _buildings:
		if b["id"] == id:
			return b
	return {}


static func name_key(id: StringName) -> String:
	return "GUILD_BUILDING_" + String(id).to_upper()


## The main building: the others cannot outgrow it.
func main_id() -> StringName:
	return _buildings[0]["id"] if not _buildings.is_empty() else &""


func max_level(id: StringName) -> int:
	return (building(id).get("levels", []) as Array).size()


func level(g: Guild, id: StringName) -> int:
	return g.levels.get(id, 0)


## Data of level `lvl` (1-based) of a building; {} when there is none.
func level_data(id: StringName, lvl: int) -> Dictionary:
	var levels: Array = building(id).get("levels", [])
	return levels[lvl - 1] if lvl >= 1 and lvl <= levels.size() else {}


func built_levels(g: Guild) -> int:
	var n := 0
	for b in _buildings:
		n += level(g, b["id"])
	return n


## Value of an effect for a guild: the base value, replaced by the highest built
## level that sets it (null guild = base).
func effect(g: Guild, key: String) -> float:
	var v := float(_base.get(key, 0.0))
	if g == null:
		return v
	for b in _buildings:
		var lvl := level(g, b["id"])
		if lvl > 0 and (b["levels"][lvl - 1]["effects"] as Dictionary).has(key):
			v = float(b["levels"][lvl - 1]["effects"][key])
	return v


func renown(g: Guild) -> float:
	return built_levels(g) * float(_cfg.get("renown_per_level", 0.0))


## Whether the next level of a building may be planned at all (exists, the main
## building is high enough, not being built right now).
func _open(g: Guild, id: StringName) -> bool:
	var next := level(g, id) + 1
	if next > max_level(id) or g.build.get("id", &"") == id:
		return false
	return id == main_id() or level(g, main_id()) >= next


## Goods of the next level of `id` the storehouse does not hold yet.
func missing(g: Guild, id: StringName) -> Dictionary[StringName, int]:
	var out: Dictionary[StringName, int] = {}
	var ld := level_data(id, level(g, id) + 1)
	if ld.is_empty():
		return out
	for item: StringName in ld["cost"]:
		var lack: int = ld["cost"][item] - g.stock.get(item, 0)
		if lack > 0:
			out[item] = lack
	return out


## Goods the guild asks its members for: what the next levels of all open buildings
## need together, minus the storehouse.
func wanted(g: Guild) -> Dictionary[StringName, int]:
	var need: Dictionary[StringName, int] = {}
	for b in _buildings:
		if not _open(g, b["id"]):
			continue
		var cost: Dictionary = b["levels"][level(g, b["id"])]["cost"]
		for item: StringName in cost:
			need[item] = need.get(item, 0) + int(cost[item])
	var out: Dictionary[StringName, int] = {}
	for item: StringName in need:
		var lack: int = need[item] - g.stock.get(item, 0)
		if lack > 0:
			out[item] = lack
	return out


## Why the next level of `id` cannot be started now ("" = it can).
func build_error(g: Guild, id: StringName) -> String:
	var next := level(g, id) + 1
	if next > max_level(id):
		return "GUILD_BUILD_ERR_MAX"
	if not g.build.is_empty():
		return "GUILD_BUILD_ERR_BUSY"
	if id != main_id() and level(g, main_id()) < next:
		return "GUILD_BUILD_ERR_HALL"
	if not missing(g, id).is_empty():
		return "GUILD_BUILD_ERR_GOODS"
	if not g.treasury.can_pay(int(level_data(id, next)["silver"])):
		return "GUILD_BUILD_ERR_SILVER"
	return ""


## The master starts the next level of a building.
func start_build(id: StringName, t: float) -> String:
	var g := registry.player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) < Guild.MASTER:
		return "GUILD_ERR_RANK"
	if building(id).is_empty():
		return "GUILD_BUILD_ERR_MAX"
	var err := build_error(g, id)
	if err.is_empty():
		_begin(g, id, t)
		registry.changed.emit()
	return err


func _begin(g: Guild, id: StringName, t: float) -> void:
	var next := level(g, id) + 1
	var ld := level_data(id, next)
	var silver := int(ld["silver"])
	# The players's own contribution shrinks with the treasury: what was built is spent.
	if silver > 0 and g.has(PLAYER) and g.treasury.silver > 0:
		var e := g.members[PLAYER]
		e["taken"] = int(e["taken"]) + roundi(registry.player_balance(g) * float(silver) / g.treasury.silver)
	g.treasury.pay(silver)
	g.totals["built"] = int(g.totals.get("built", 0)) + silver
	for item: StringName in ld["cost"]:
		g.stock[item] = g.stock.get(item, 0) - int(ld["cost"][item])
		if g.stock[item] <= 0:
			g.stock.erase(item)
	g.build = {"id": id, "level": next, "until": t + float(ld["hours"]) * 3600.0}
	g.add_log(t, "GUILD_LOG_BUILD_START", [name_key(id), next])


## Finishes the building in progress at once (dev).
func finish_build(g: Guild, t: float) -> bool:
	if g.build.is_empty():
		return false
	g.build["until"] = t
	update(t)
	return true


## Dev: sets a building's level directly.
func set_level(g: Guild, id: StringName, lvl: int) -> void:
	g.levels[id] = clampi(lvl, 0, max_level(id))
	if g.build.get("id", &"") == id:
		g.build = {}
	registry.changed.emit()


## Finished constructions (called every simulation step).
func update(t: float) -> void:
	var any := false
	for id in GameData.sorted_ids(registry.guilds.keys()):
		var g: Guild = registry.guilds[id]
		if g.build.is_empty() or float(g.build["until"]) > t:
			continue
		var b: StringName = g.build["id"]
		var lvl := int(g.build["level"])
		g.levels[b] = lvl
		g.build = {}
		g.add_log(t, "GUILD_LOG_BUILT", [name_key(b), lvl])
		if g.has(PLAYER):
			registry.notice.emit("GUILD_NOTE_BUILT", [name_key(b), lvl])
		any = true
	if any:
		registry.changed.emit()


## The daily round of one guild: the chronicle notes the gifts; a guild led by a
## simulated player starts the cheapest level it can afford.
func daily(g: Guild, t: float) -> void:
	if g.day_goods > 0:
		g.add_log(t, "GUILD_LOG_GIFTS", [g.day_goods])
		g.day_goods = 0
	if g.master() == PLAYER or g.master() == &"" or not g.build.is_empty():
		return
	var best: StringName = &""
	for b in _buildings:
		var id: StringName = b["id"]
		if build_error(g, id).is_empty() and (best == &"" or level(g, id) < level(g, best)):
			best = id
	if best != &"":
		_begin(g, best, t)


## A fresh simulated guild already has a hall that fits its members.
func fit_start_level(g: Guild) -> void:
	var main := main_id()
	if main == &"":
		return
	var lvl := 0
	while lvl < max_level(main) and float(_level_effect(main, lvl, "max_members")) < g.members.size():
		lvl += 1
	if lvl > 0:
		g.levels[main] = lvl


func _level_effect(id: StringName, lvl: int, key: String) -> float:
	var ld := level_data(id, lvl)
	return float((ld.get("effects", {}) as Dictionary).get(key, _base.get(key, 0.0))) if not ld.is_empty() else float(_base.get(key, 0.0))


# --- Storehouse ------------------------------------------------------------------------

func _item_value(item: StringName) -> int:
	var def := data.item(item)
	return def.value if def else 0


func _store(g: Guild, member: StringName, item: StringName, n: int) -> void:
	g.stock[item] = g.stock.get(item, 0) + n
	g.totals["goods"] = int(g.totals.get("goods", 0)) + n
	if g.members.has(member):
		var e := g.members[member]
		e["goods"] = int(e.get("goods", 0)) + n * _item_value(item)


## The player puts goods from `inv` into the storehouse: only what the next levels
## still need. Returns how many units were taken.
func donate(inv: Inventory, item: StringName, amount: int, t: float) -> int:
	var g := registry.player_guild()
	if g == null:
		return 0
	var n := mini(mini(amount, inv.count_of(item)), wanted(g).get(item, 0))
	if n <= 0:
		return 0
	n = inv.remove(item, n)
	_store(g, PLAYER, item, n)
	g.add_log(t, "GUILD_LOG_GOODS", [registry.member_name(PLAYER), n, "ITEM_" + String(item).to_upper()])
	registry.changed.emit()
	return n


## A simulated member about to sell `count` of `item` gives a share of it to its
## guild when the guild's next buildings need it. Returns the units given.
func agent_gift(a: Agent, item: StringName, count: int) -> int:
	var g := registry.guild_of(a.id)
	if g == null or count <= 0:
		return 0
	var lack: int = wanted(g).get(item, 0)
	if lack <= 0:
		return 0
	var n := mini(mini(lack, count), floori(count * _f("donation", "share", 0.1) + registry.rng.randf()))
	if n <= 0:
		return 0
	n = a.inventory.remove(item, n)
	_store(g, a.id, item, n)
	g.day_goods += n
	return n


# --- Entrance ----------------------------------------------------------------------

func enter_range() -> float:
	return _f("entrance", "enter_range", 4.0)


## Silver the treasury pays for moving the entrance (the first placement is free).
func move_cost(g: Guild) -> int:
	return int(_f("entrance", "move_cost", 0.0)) if g and g.has_entrance else 0


## Why an entrance cannot stand at `pos` ("" = it can).
func site_error(g: Guild, pos: Vector3) -> String:
	for c: CityDef in data.cities.values():
		if c.is_inside(pos):
			return "GUILD_SEAT_ERR_CITY"
	if map and (not map.is_walkable(pos) or not map.cell_open(pos)):
		return "GUILD_SEAT_ERR_GROUND"
	var min_d := _f("entrance", "min_distance", 10.0)
	for other: Guild in registry.guilds.values():
		if other != g and other.has_entrance and _flat_distance(other.entrance, pos) < min_d:
			return "GUILD_SEAT_ERR_NEAR"
	return ""


static func _flat_distance(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


## The master puts the entrance of the seat where the player stands (or moves it there).
func place_entrance(pos: Vector3, t: float) -> String:
	var g := registry.player_guild()
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if g.rank_of(PLAYER) < Guild.MASTER:
		return "GUILD_ERR_RANK"
	var err := site_error(g, pos)
	if not err.is_empty():
		return err
	var cost := move_cost(g)
	if cost > 0 and not g.treasury.pay(cost):
		return "GUILD_BUILD_ERR_SILVER"
	g.add_log(t, "GUILD_LOG_ENTRANCE_MOVED" if g.has_entrance else "GUILD_LOG_ENTRANCE", [])
	g.entrance = Vector3(pos.x, 0.0, pos.z)
	g.has_entrance = true
	registry.changed.emit()
	return ""


## Gives every guild without an entrance one outside a gate of its city (guilds
## founded by the player choose theirs). Call when the map is known.
func fit_entrances() -> void:
	var per_city: Dictionary[StringName, int] = {}
	var any := false
	for id in GameData.sorted_ids(registry.guilds.keys()):
		var g: Guild = registry.guilds[id]
		var k: int = per_city.get(g.city, 0)
		per_city[g.city] = k + 1
		if g.has_entrance or g.by_player or not data.cities.has(g.city):
			continue
		g.entrance = _gate_site(data.cities[g.city], k)
		g.has_entrance = true
		any = true
	if any:
		registry.changed.emit()


## A spot outside gate number `k` of a city, to the side of the road.
func _gate_site(city: CityDef, k: int) -> Vector3:
	var gate := k % maxi(1, city.gates.size())
	var out := city.gate_point(gate, _f("entrance", "sim_gate_offset", 20.0))
	var dir := (out - city.center).normalized()
	var side := Vector3(-dir.z, 0, dir.x) * _f("entrance", "sim_side_offset", 10.0) * (1.0 if (k / maxi(1, city.gates.size())) % 2 == 0 else -1.0)
	var p := out + side
	if map:
		p = map.nearest_open(p)
	return Vector3(p.x, 0.0, p.z)


# --- Fast travel ----------------------------------------------------------------------

## Silver the player pays for travelling from `from` to the entrance with the bag `inv`:
## nothing with a light bag, else by the bag's weight and value and the distance.
func travel_fee(g: Guild, from: Vector3, inv: Inventory) -> int:
	if g == null or not g.has_entrance or inv == null:
		return 0
	var kg := inv.total_weight() - _f("travel", "free_kg", 0.0)
	if kg <= 0.0:
		return 0
	var value := 0.0
	for slot in inv.slots:
		if not slot.is_empty():
			value += _item_value(slot["id"]) * int(slot["count"])
	var km := _flat_distance(from, g.entrance) / 1000.0
	return ceili(km * (kg * _f("travel", "silver_per_kg_km", 0.0) + value * _f("travel", "value_share_per_km", 0.0)) * effect(g, "travel_fee_mult"))


func travel_cooldown(g: Guild) -> float:
	return _f("travel", "cooldown_seconds", 600.0) * effect(g, "travel_cooldown_mult")


func combat_lock() -> float:
	return _f("travel", "combat_seconds", 10.0)


## Seconds the player still waits before the next travel.
func travel_wait(t: float) -> float:
	return maxf(0.0, travel_ready_at - t)


## Why the player cannot travel to the entrance now ("" = can; the fee is checked too).
func travel_error(g: Guild, from: Vector3, inv: Inventory, wallet: Wallet, t: float) -> String:
	if g == null:
		return "GUILD_ERR_NO_GUILD"
	if not g.has_entrance:
		return "GUILD_SEAT_ERR_NO_ENTRANCE"
	if travel_wait(t) > 0.0:
		return "GUILD_TRAVEL_ERR_WAIT"
	if not wallet.can_pay(travel_fee(g, from, inv)):
		return "GUILD_ERR_SILVER"
	return ""


## Pays the fee and starts the cooldown (the world moves the player).
func travel(g: Guild, from: Vector3, inv: Inventory, wallet: Wallet, t: float) -> String:
	var err := travel_error(g, from, inv, wallet, t)
	if not err.is_empty():
		return err
	var fee := travel_fee(g, from, inv)
	wallet.pay(fee)
	g.totals["travel"] = int(g.totals.get("travel", 0)) + fee
	travel_ready_at = t + travel_cooldown(g)
	return ""
