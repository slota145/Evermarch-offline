class_name WorldState
extends RefCounted
## Everything that makes up one saved world: time, player, resource nodes, markets,
## simulated players.
## Grows with each milestone (markets, agents, cities...). Serialization is
## versioned: bump SAVE_VERSION and add a step in SaveMigrations when the format changes.

const SAVE_VERSION := 3
## Economy (markets, agents) advances in slices of this many seconds, so long
## fast-forwards keep events roughly in time order.
const ECON_SLICE := 60.0
## A gap bigger than this means fast-forward: agents switch to abstract trips.
const DETAIL_MAX_GAP := 5.0

var data: GameData
var seed_value: int = 1
var sim_time: float = 0.0
var player_name: String = "Wędrowiec"
var player_position: Vector3 = Vector3(0, 0.1, 6)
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


## Fresh world: start kit in the bag.
static func create_new(game_data: GameData, world_seed: int = 1) -> WorldState:
	var w := WorldState.new(game_data)
	w.seed_value = world_seed
	w._create_markets() # reseed traders
	w.player_wallet.silver = game_data.rule_int("start_silver", 0)
	w._warm_up(0.0)
	for e: Dictionary in game_data.rules.get("start_kit", []):
		w.player_inventory.add(StringName(e["item"]), int(e.get("count", 1)))
	return w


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
	var market_states := {}
	for id: StringName in markets:
		market_states[String(id)] = markets[id].to_dict()
	return {
		"version": SAVE_VERSION,
		"seed": seed_value,
		"sim_time": sim_time,
		"player": {
			"name": player_name,
			"position": [player_position.x, player_position.y, player_position.z],
			"inventory": player_inventory.to_dict(),
			"silver": player_wallet.silver,
		},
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
	player_name = str(p.get("name", player_name))
	var pos: Array = p.get("position", [])
	if pos.size() == 3:
		player_position = Vector3(float(pos[0]), float(pos[1]), float(pos[2]))
	player_inventory.load_dict(p.get("inventory", {}))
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
