class_name PlayerInteraction
extends Node
## Player-side interaction flow: walk to a resource node, carcass or station, then
## gather (repeating until depleted/full), skin the carcass (once) or open the station's crafting.
## Gathering progresses on simulation ticks, so time scale applies.

signal toast(text: String)
signal gather_progress(ratio: float, active: bool)
signal station_opened(station: StringName)
signal action_hint_changed(key: String)

enum Mode { IDLE, APPROACH, GATHER }

var player: Player
var world: WorldState
var fx_parent: Node3D

var mode: Mode = Mode.IDLE
var _target: Node3D # ResourceNodeView, CarcassView or StationView
var _elapsed: float = 0.0
var _duration: float = 1.0
var _hint: String = ""
var _hint_timer: float = 0.0


func _ready() -> void:
	GameClock.sim_tick.connect(_on_tick)


## Tap/click on a pickable collider. Returns true if it was interactive.
func interact_with(collider: Object) -> bool:
	if collider is ResourceNodeView or collider is StationView or collider is CarcassView:
		_approach(collider as Node3D)
		return true
	return false


## The HUD action button: cancel current action, or use the nearest thing in range.
func action() -> void:
	if mode != Mode.IDLE:
		cancel()
		return
	var target := _nearest_in_range()
	if target:
		_approach(target)
	else:
		toast.emit(tr("ACTION_NOTHING_NEARBY"))


func cancel() -> void:
	if mode == Mode.GATHER:
		gather_progress.emit(0.0, false)
	if mode == Mode.APPROACH:
		player.stop()
	mode = Mode.IDLE
	_target = null


## Tool type of the node being gathered (axe | pickaxe | sickle; skinning_knife on a carcass),
## &"" when not gathering.
func gather_tool_type() -> StringName:
	if mode == Mode.GATHER and _target is CarcassView:
		return _knife_type()
	if mode != Mode.GATHER or not (_target is ResourceNodeView):
		return &""
	return (_target as ResourceNodeView).state.def.tool_type


## Tier of the tool the player gathers with (the best one in the bag; 1 without one).
func gather_tool_tier() -> int:
	if mode == Mode.GATHER and _target is CarcassView:
		var knife := Skinning.best_knife(world.player_inventory, _knife_type(), int((_target as CarcassView).carcass["tier"]))
		return knife.tier if knife else 1
	if mode != Mode.GATHER or not (_target is ResourceNodeView):
		return 1
	var tool := Gathering.best_tool(world.player_inventory, (_target as ResourceNodeView).state.def)
	return tool.tier if tool else 1


func _approach(target: Node3D) -> void:
	cancel()
	_target = target
	if _in_range(target):
		_arrive()
	else:
		mode = Mode.APPROACH
		player.move_to(target.global_position)


func _arrive() -> void:
	player.stop()
	player.face_towards(_target.global_position)
	if _target is StationView:
		var station := (_target as StationView).station_id
		mode = Mode.IDLE
		_target = null
		station_opened.emit(station)
	else:
		_start_gather()


func _knife_type() -> StringName:
	return StringName(str(world.data.rules.get("skinning", {}).get("tool_type", "skinning_knife")))


func _start_skin() -> void:
	var c := (_target as CarcassView).carcass
	var err := Skinning.check(world.player_inventory, c, _knife_type())
	if not err.is_empty():
		toast.emit(tr(err) % c["tier"] if err == "SKIN_ERR_NO_KNIFE" else tr(err))
		mode = Mode.IDLE
		_target = null
		return
	var knife := Skinning.best_knife(world.player_inventory, _knife_type(), int(c["tier"]))
	_duration = Skinning.skin_time(float(c["skin_time"]), knife, int(c["tier"]), world.data.rule_float("tool_tier_speed_bonus", 0.15))
	_elapsed = 0.0
	mode = Mode.GATHER
	gather_progress.emit(0.0, true)


func _complete_skin() -> void:
	var view := _target as CarcassView
	var c := view.carcass
	var err := Skinning.check(world.player_inventory, c, _knife_type())
	if not err.is_empty():
		toast.emit(tr(err) % c["tier"] if err == "SKIN_ERR_NO_KNIFE" else tr(err))
		cancel()
		return
	var pos := view.global_position
	var taken := world.skin_carcass(c, world.player_inventory)
	var parts := PackedStringArray()
	for id: StringName in taken:
		parts.append("+%d %s" % [taken[id], Data.item_name(id)])
	if not parts.is_empty():
		FloatingText.spawn(fx_parent, pos + Vector3(0, 2.0, 0), "  ".join(parts))
	cancel()


func _start_gather() -> void:
	if _target is CarcassView:
		_start_skin()
		return
	var view := _target as ResourceNodeView
	var err := Gathering.check(world.player_inventory, view.state)
	if not err.is_empty():
		toast.emit(tr(err))
		mode = Mode.IDLE
		_target = null
		return
	var tool := Gathering.best_tool(world.player_inventory, view.state.def)
	_duration = Gathering.gather_time(view.state.def, tool, world.data.rule_float("tool_tier_speed_bonus", 0.15))
	_elapsed = 0.0
	mode = Mode.GATHER
	gather_progress.emit(0.0, true)


func _complete_gather() -> void:
	if _target is CarcassView:
		_complete_skin()
		return
	var view := _target as ResourceNodeView
	var node := view.state
	var inv := world.player_inventory
	var err := Gathering.check(inv, node)
	if not err.is_empty():
		toast.emit(tr(err))
		cancel()
		return
	node.harvest(GameClock.sim_time)
	var amount := node.roll_yield(randf())
	var got := amount - inv.add(node.def.item, amount)
	FloatingText.spawn(fx_parent, view.global_position + Vector3(0, 2.5, 0), "+%d %s" % [got, Data.item_name(node.def.item)])
	var next_err := Gathering.check(inv, node)
	if next_err.is_empty():
		_elapsed = 0.0 # keep gathering this node
		gather_progress.emit(0.0, true)
	else:
		if next_err == "GATHER_ERR_BAG_FULL":
			toast.emit(tr(next_err))
		cancel()


func _on_tick(_tick: int, dt: float) -> void:
	if mode != Mode.GATHER:
		return
	if not is_instance_valid(_target) or (_target is CarcassView and not world.carcasses.has((_target as CarcassView).carcass)):
		cancel() # the carcass rotted away (or someone else took it)
		return
	_elapsed += dt
	gather_progress.emit(clampf(_elapsed / _duration, 0.0, 1.0), true)
	if _elapsed >= _duration:
		_complete_gather()


func _physics_process(delta: float) -> void:
	var manual := GameInput.get_move_input().length() > 0.05
	match mode:
		Mode.APPROACH:
			if not is_instance_valid(_target):
				cancel()
			elif _in_range(_target):
				_arrive()
			elif manual or not player.is_moving_to_destination():
				# Player took control, or the path ended out of range.
				if not manual:
					toast.emit(tr("ACTION_CANT_REACH"))
				mode = Mode.IDLE
				_target = null
		Mode.GATHER:
			if manual:
				cancel()
	_hint_timer -= delta
	if _hint_timer <= 0.0:
		_hint_timer = 0.2
		_update_hint()


func _update_hint() -> void:
	var key := "HUD_ACTION"
	if mode == Mode.GATHER or mode == Mode.APPROACH:
		key = "HUD_STOP"
	else:
		var t := _nearest_in_range()
		if t is ResourceNodeView:
			key = "HUD_GATHER"
		elif t is CarcassView:
			key = "HUD_SKIN"
		elif t is StationView:
			key = "HUD_USE"
	if key != _hint:
		_hint = key
		action_hint_changed.emit(key)


func _range_for(target: Node3D) -> float:
	if target is StationView:
		return world.data.rule_float("station_range", 4.0)
	if target is CarcassView:
		return float(world.data.rules.get("skinning", {}).get("range", 2.6))
	return world.data.rule_float("gather_range", 2.4)


func _in_range(target: Node3D) -> bool:
	var a := player.global_position
	var b := target.global_position
	return Vector2(a.x - b.x, a.z - b.z).length() <= _range_for(target)


func _nearest_in_range() -> Node3D:
	var best: Node3D = null
	var best_d := INF
	for group: StringName in [&"stations", &"resource_nodes", &"carcasses"]:
		for n: Node in get_tree().get_nodes_in_group(group):
			var t := n as Node3D
			if t is ResourceNodeView and (t as ResourceNodeView).state.is_depleted():
				continue
			if not _in_range(t):
				continue
			var d := player.global_position.distance_to(t.global_position)
			if d < best_d:
				best_d = d
				best = t
	return best
