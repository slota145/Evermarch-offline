class_name WorldState
extends RefCounted
## Everything that makes up one saved world: time, player, resource nodes.
## Grows with each milestone (markets, agents, cities...). Serialization is
## versioned: bump SAVE_VERSION and add a step in SaveMigrations when the format changes.

const SAVE_VERSION := 1

var data: GameData
var seed_value: int = 1
var sim_time: float = 0.0
var player_name: String = "Wędrowiec"
var player_position: Vector3 = Vector3(0, 0.1, 6)
var player_inventory: Inventory
var nodes: Dictionary[String, ResourceNodeState] = {}


func _init(game_data: GameData) -> void:
	data = game_data
	player_inventory = Inventory.new(data, data.rule_int("bag_slots", 30), data.rule_float("bag_capacity", 100.0))


## Fresh world: start kit in the bag.
static func create_new(game_data: GameData, world_seed: int = 1) -> WorldState:
	var w := WorldState.new(game_data)
	w.seed_value = world_seed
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


func to_dict() -> Dictionary:
	var node_states := {}
	for uid: String in nodes:
		var n := nodes[uid]
		if n.charges != n.def.charges: # only store changed nodes
			node_states[uid] = n.to_dict()
	return {
		"version": SAVE_VERSION,
		"seed": seed_value,
		"sim_time": sim_time,
		"player": {
			"name": player_name,
			"position": [player_position.x, player_position.y, player_position.z],
			"inventory": player_inventory.to_dict(),
		},
		"nodes": node_states,
	}


## Applies saved data on top of a world whose nodes were already placed
## (node placement is deterministic from the seed). Input must be migrated.
func apply_dict(d: Dictionary) -> void:
	seed_value = int(d.get("seed", seed_value))
	sim_time = float(d.get("sim_time", 0.0))
	var p: Dictionary = d.get("player", {})
	player_name = str(p.get("name", player_name))
	var pos: Array = p.get("position", [])
	if pos.size() == 3:
		player_position = Vector3(float(pos[0]), float(pos[1]), float(pos[2]))
	player_inventory.load_dict(p.get("inventory", {}))
	var saved_nodes: Dictionary = d.get("nodes", {})
	for uid: String in nodes:
		if saved_nodes.has(uid):
			nodes[uid].load_dict(saved_nodes[uid])
		else:
			nodes[uid].refill()
