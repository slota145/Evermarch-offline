class_name AgentViewManager
extends Node3D
## Shows simulated players near the player (the detailed level of detail):
## creates views for agents that are online, in the world and within VIEW_RADIUS,
## frees the others. Positions update every frame from the simulation.

const VIEW_RADIUS := 45.0
const SCAN_SECONDS := 0.25
## New views per frame at most (a crowd in town would otherwise appear in one frame).
const MAX_NEW_PER_FRAME := 3

var world: WorldState
var focus: Node3D # usually the player
var visible_agents: bool = true

var _views: Dictionary[StringName, AgentView] = {}
var _scan_left: float = 0.0


func _process(delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(delta)
	Perf.add("widoki agentów", p0)


func _timed_process(delta: float) -> void:
	if world == null or focus == null:
		return
	_scan_left -= delta
	if _scan_left <= 0.0:
		_scan_left = SCAN_SECONDS
		_scan()
	var t := GameClock.sim_time
	for v: AgentView in _views.values():
		v.refresh(t, delta)
		var u: Combatant = world.fighters.units.get(v.agent.id)
		v.set_health(u.hp_ratio() if u and u.alive else -1.0)
		v.attacking = u != null and u.alive and u.casting_until > t
		if u and v.agent.task == &"fight":
			v.rotation.y = atan2(-u.facing.x, -u.facing.z)


func _scan() -> void:
	var t := GameClock.sim_time
	var center := focus.global_position
	var wanted: Dictionary[StringName, bool] = {}
	if visible_agents:
		for a in world.population.agents:
			if not a.online or not a.in_world:
				continue
			var p := a.position_at(t)
			if world.population.party.has(a.id) or Vector2(p.x - center.x, p.z - center.z).length() <= VIEW_RADIUS:
				wanted[a.id] = true
	for id: StringName in _views.keys():
		if not wanted.has(id):
			_views[id].queue_free()
			_views.erase(id)
	var created := 0
	for id: StringName in wanted:
		if not _views.has(id):
			if created >= MAX_NEW_PER_FRAME:
				_scan_left = 0.0 # more next frame
				continue
			created += 1
			var v := AgentView.new()
			var ag: Agent = world.population.by_id[id]
			var look := world.character(id) if ag.owned else null
			v.setup(ag, look, world.population.is_bandit(ag))
			v.weapon = _weapon_of(ag, look)
			v.offhand = _offhand_of(look)
			add_child(v)
			_views[id] = v
		var a := _views[id].agent
		_views[id].guild_tag = world.guilds.tag_of(Guild.PLAYER if a.owned else id)
		_views[id].set_in_party(world.population.party.has(id))
		if a.task == &"gather" and world.nodes.has(a.task_info):
			_views[id].target_position = world.nodes[a.task_info].position


## Weapon model of an agent: the real equipment of the player's own characters, else the sim's choice.
func _weapon_of(a: Agent, look: PlayerCharacter) -> StringName:
	if look and look.equipment:
		var id := look.equipment.item_in(&"weapon")
		var def := world.data.item(id) if id != &"" else null
		return Outfit.weapon_node(def.weapon_type, def.tier) if def else &""
	return Outfit.weapon_node(world.fighters.weapon_type_for(a), a.tier)


## Off-hand model of the player's own characters (simulated players carry none).
func _offhand_of(look: PlayerCharacter) -> StringName:
	if look and look.equipment:
		var id := look.equipment.item_in(&"offhand")
		var def := world.data.item(id) if id != &"" else null
		return Outfit.offhand_node(def.gear_type, def.tier) if def else &""
	return &""


func visible_count() -> int:
	return _views.size()
