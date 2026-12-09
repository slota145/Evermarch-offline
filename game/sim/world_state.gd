class_name WorldState
extends RefCounted
## Everything that makes up one saved world: time, the player's characters (slots),
## resource nodes, markets, simulated players.
## Grows with each milestone (markets, agents, cities...). Serialization is
## versioned: bump SAVE_VERSION and add a step in SaveMigrations when the format changes.

const SAVE_VERSION := 4
## Economy (markets, agents) advances in slices of this many seconds, so long
## fast-forwards keep events roughly in time order.
const ECON_SLICE := 60.0
## A gap bigger than this means fast-forward: agents switch to abstract trips.
const DETAIL_MAX_GAP := 5.0
const SPAWN := Vector3(0, 0.1, 6)

var data: GameData
var seed_value: int = 1
var sim_time: float = 0.0
## The player's characters in this world; one is active (controlled), the others
## live on as owned agents. Silver (player_wallet) is shared by all of them.
var characters: Array[PlayerCharacter] = []
var active_id: StringName = &""
## Name of the active character.
var player_name: String:
	get:
		var ch := active_character()
		return ch.display_name if ch else "Wędrowiec"
## Live position of the active character (the world scene writes it every frame).
var player_position: Vector3 = SPAWN
## Bag of the active character.
var player_inventory: Inventory
var nodes: Dictionary[String, ResourceNodeState] = {}
var player_wallet: Wallet
var markets: Dictionary[StringName, CityMarket] = {}
var population: AgentPopulation
## Time up to which markets and agents were simulated.
var econ_time: float = 0.0


func _init(game_data: GameData) -> void:
	data = game_data
	player_inventory = Inventory.new(data, data.rule_int("bag_slots", 30), data.rule_float("bag_capacity", 100.0))
	player_wallet = Wallet.new()
	_create_markets()


func _create_markets() -> void:
	markets.clear()
	var ids: Array[StringName] = []
	ids.assign(data.cities.keys())
	ids.sort()
	for id in ids:
		markets[id] = CityMarket.new(data.cities[id], data, player_wallet, seed_value)
	population = AgentPopulation.new(data, nodes, markets, seed_value)
	population.player_wallet = player_wallet


## Fresh world with one character (`look`: creator choices, see PlayerCharacter).
static func create_new(game_data: GameData, world_seed: int = 1, look: Dictionary = {}) -> WorldState:
	var w := WorldState.new(game_data)
	w.seed_value = world_seed
	w._create_markets() # reseed traders
	w.player_wallet.silver = game_data.rule_int("start_silver", 0)
	w._warm_up(0.0)
	w._activate(w.create_character(look, 0.0))
	return w


# --- Characters ---------------------------------------------------------------------

func max_characters() -> int:
	return int(data.rules.get("characters", {}).get("max_slots", 4))


func active_character() -> PlayerCharacter:
	return character(active_id)


func character(id: StringName) -> PlayerCharacter:
	for ch in characters:
		if ch.id == id:
			return ch
	return null


## City the player's characters belong to (store gathered goods, gather around).
func home_city() -> StringName:
	var ids: Array[StringName] = []
	ids.assign(markets.keys())
	ids.sort()
	return ids[0] if not ids.is_empty() else &""


## New character with the start kit at the spawn point. While another character
## is active, the new one starts living in the world (resting). Null if slots are full.
func create_character(look: Dictionary, t: float) -> PlayerCharacter:
	if characters.size() >= max_characters():
		return null
	var ch := PlayerCharacter.new(data)
	var n := 1
	while character(StringName("c%d" % n)) != null:
		n += 1
	ch.id = StringName("c%d" % n)
	ch.apply_look(look)
	ch.position = SPAWN + Vector3(n - 1, 0, 0)
	ch.created_at = t
	for e: Dictionary in data.rules.get("start_kit", []):
		ch.inventory.add(StringName(e["item"]), int(e.get("count", 1)))
	characters.append(ch)
	if active_id != &"":
		population.add_owned(ch, home_city(), t)
	return ch


## Makes character `id` the controlled one; the previous one stays in the world as
## an owned agent where it stood. The party is dissolved.
func switch_to(id: StringName, t: float) -> bool:
	var ch := character(id)
	if ch == null or id == active_id:
		return false
	population.dissolve_party(t)
	var old := active_character()
	if old:
		old.position = player_position
		population.add_owned(old, home_city(), t)
	var a := population.remove_owned(id, t)
	if a:
		ch.position = Vector3(a.position.x, SPAWN.y, a.position.z)
	_activate(ch)
	return true


func _activate(ch: PlayerCharacter) -> void:
	active_id = ch.id
	player_inventory = ch.inventory
	player_position = ch.position


## Deletes an inactive character; its bag goes to the town storage.
func delete_character(id: StringName, t: float) -> bool:
	var ch := character(id)
	if ch == null or id == active_id:
		return false
	population.remove_owned(id, t)
	var m := market(home_city())
	for slot in ch.inventory.slots:
		if not slot.is_empty() and m:
			m.deposit(MarketOrder.PLAYER, slot["id"], int(slot["count"]))
	characters.erase(ch)
	return true


func set_activity(id: StringName, activity: StringName, t: float) -> void:
	var ch := character(id)
	if ch == null or not PlayerCharacter.ACTIVITIES.has(activity):
		return
	ch.activity = activity
	var a: Agent = population.by_id.get(id)
	if a and a.owned:
		population.set_activity(a, activity, t)


## Rows for character lists: {id, name, color, activity, active, status}.
func character_summaries() -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	for ch in characters:
		var a: Agent = population.by_id.get(ch.id)
		out.append({
			"id": ch.id, "name": ch.display_name, "color": ch.color, "activity": ch.activity,
			"active": ch.id == active_id, "status": population.describe_task(a) if a else "",
		})
	return out


## The same rows read from a save file (main menu, no world loaded).
static func summaries_from_save(d: Dictionary) -> Array[Dictionary]:
	var out: Array[Dictionary] = []
	var active := str(d.get("player", {}).get("active", ""))
	for cd: Dictionary in d.get("characters", []):
		out.append({
			"id": StringName(str(cd.get("id", ""))), "name": str(cd.get("name", "?")),
			"color": Color.from_string(str(cd.get("color", "3d6fb6")), Color("3d6fb6")),
			"activity": StringName(str(cd.get("activity", "rest"))),
			"active": str(cd.get("id", "")) == active, "status": "",
		})
	return out


## Owned agents must match the inactive characters (after loading or old saves).
func _sync_owned(t: float) -> void:
	for a in population.agents.duplicate():
		if a.owned and (a.id == active_id or character(a.id) == null):
			population.remove_owned(a.id, t)
	for ch in characters:
		if ch.id == active_id:
			continue
		var a: Agent = population.by_id.get(ch.id)
		if a and a.owned:
			a.inventory = ch.inventory
			a.display_name = ch.display_name
		else:
			population.add_owned(ch, home_city(), t)


func add_node(uid: String, def: NodeDef, pos: Vector3) -> ResourceNodeState:
	var n := ResourceNodeState.new(uid, def, pos)
	nodes[uid] = n
	return n


## Advance world-level timers (respawns). Called on sim ticks.
func update(now: float) -> void:
	sim_time = now
	for n: ResourceNodeState in nodes.values():
		n.update(now)
	var detailed := now - econ_time <= DETAIL_MAX_GAP
	population.set_leader(player_position, now)
	var t := econ_time
	while t < now:
		t = minf(t + ECON_SLICE, now)
		for m: CityMarket in markets.values():
			m.update(t)
		population.update(t, detailed)
	econ_time = maxf(econ_time, now)


## New population that has already lived a few hours before `at` (abstract mode),
## so the market has orders and price history from the start.
func _warm_up(at: float) -> void:
	var hours := float(data.agents.get("warmup_hours", 0.0))
	var start := at - hours * 3600.0
	for m: CityMarket in markets.values():
		m.traders.next_step = start
		m.buyer.next_step = start
		m.now = start
	population.populate(start)
	econ_time = start
	update(at)


func market(city: StringName) -> CityMarket:
	return markets.get(city)


func to_dict() -> Dictionary:
	var node_states := {}
	for uid: String in nodes:
		var n := nodes[uid]
		if n.charges != n.def.charges: # only store changed nodes
			node_states[uid] = n.to_dict()
	var ch := active_character()
	if ch:
		ch.position = player_position
	var char_list := []
	for c in characters:
		char_list.append(c.to_dict())
	var market_states := {}
	for id: StringName in markets:
		market_states[String(id)] = markets[id].to_dict()
	return {
		"version": SAVE_VERSION,
		"seed": seed_value,
		"sim_time": sim_time,
		"player": {"silver": player_wallet.silver, "active": String(active_id)},
		"characters": char_list,
		"nodes": node_states,
		"markets": market_states,
		"agents": population.to_dict(),
		"econ_time": econ_time,
	}


## Applies saved data on top of a world whose nodes were already placed
## (node placement is deterministic from the seed). Input must be migrated.
func apply_dict(d: Dictionary) -> void:
	var old_seed := seed_value
	seed_value = int(d.get("seed", seed_value))
	if seed_value != old_seed:
		_create_markets()
	sim_time = float(d.get("sim_time", 0.0))
	var p: Dictionary = d.get("player", {})
	characters.clear()
	for cd: Dictionary in d.get("characters", []):
		var c := PlayerCharacter.new(data)
		c.load_dict(cd)
		characters.append(c)
	if characters.is_empty():
		var c := PlayerCharacter.new(data)
		c.id = &"c1"
		characters.append(c)
	var active := character(StringName(str(p.get("active", ""))))
	_activate(active if active else characters[0])
	player_wallet.silver = int(p.get("silver", 0))
	player_wallet.changed.emit()
	var saved_markets: Dictionary = d.get("markets", {})
	for id: StringName in markets:
		if saved_markets.has(String(id)):
			markets[id].load_dict(saved_markets[String(id)])
	var saved_agents: Dictionary = d.get("agents", {})
	if saved_agents.get("agents", []).is_empty():
		_warm_up(sim_time) # older world: simulated players move in now
	else:
		population.load_dict(saved_agents)
		econ_time = float(d.get("econ_time", sim_time))
	var saved_nodes: Dictionary = d.get("nodes", {})
	for uid: String in nodes:
		if saved_nodes.has(uid):
			nodes[uid].load_dict(saved_nodes[uid])
		else:
			nodes[uid].refill()
	_sync_owned(econ_time)
