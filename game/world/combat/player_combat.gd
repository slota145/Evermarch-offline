class_name PlayerCombat
extends Node
## The player's side of combat: target selection, auto-attack (walks into range),
## skills from the HUD buttons / keys (auto-aim or a given ground point), queued
## skills that walk into range first.

signal toast(text: String)

const CHASE_REPATH := 0.4

var world: WorldState
var player: Player
var views: CombatViews
## Auto-attacking the target (tap on a monster); a tap on the ground stops it.
var engaged: bool = false
var _queued: StringName = &""
var _queued_aim: Variant = null
var _repath_left: float = 0.0


func _ready() -> void:
	GameClock.sim_tick.connect(_on_tick)


func unit() -> Combatant:
	return world.player_unit


func target() -> Combatant:
	var t := world.combat.get_unit(unit().target)
	return t if t and t.alive else null


func select(id: StringName, engage: bool) -> void:
	unit().target = id
	views.selected_id = id
	engaged = engage
	_repath_left = 0.0


func clear_target() -> void:
	unit().target = &""
	views.selected_id = &""
	engaged = false
	_queued = &""


## Stops auto-attacking (e.g. the player walked somewhere); keeps the target.
func disengage() -> void:
	engaged = false
	_queued = &""


## Skill button `index` (0–5). `aim`: ground point from a drag / mouse, or null = auto.
func use_skill(index: int, aim: Variant = null) -> void:
	var u := unit()
	if not u.alive:
		return
	var skills := world.player_skills()
	if index < 0 or index >= skills.size() or skills[index] == &"":
		toast.emit(tr("COMBAT_NO_SKILL"))
		return
	_try_cast(skills[index], aim, true)


func _try_cast(sid: StringName, aim: Variant, report: bool) -> bool:
	var u := unit()
	var sk: SkillDef = world.data.skills[sid]
	var tgt := target()
	if tgt == null and sk.needs_target():
		tgt = world.combat.nearest_enemy(u, 15.0)
		if tgt:
			select(tgt.id, engaged)
	var err := world.combat.cast(u.id, sid, GameClock.sim_time, tgt.id if tgt else &"", aim)
	if err.is_empty():
		_queued = &""
		var look: Vector3 = aim if aim is Vector3 else (tgt.position if tgt else Vector3.ZERO)
		if aim is Vector3 or tgt:
			player.face_towards(look)
		if sk.slot != &"auto" and sk.needs_target():
			engaged = true # using an attack skill starts auto-attacking too
		return true
	if err == "COMBAT_OUT_OF_RANGE" and tgt:
		_queued = sid
		_queued_aim = aim
		engaged = true
		_chase(tgt, true)
	elif report and err != "COMBAT_COOLDOWN" and err != "COMBAT_BUSY":
		toast.emit(tr(err))
	return false


func _chase(tgt: Combatant, now: bool) -> void:
	if GameInput.get_move_input().length() > 0.05:
		return # the player steers by hand
	if now or _repath_left <= 0.0:
		_repath_left = CHASE_REPATH
		player.move_to(tgt.position)


func _on_tick(_tick: int, dt: float) -> void:
	_repath_left -= dt
	var u := unit()
	if not u.alive:
		return
	var tgt := target()
	if tgt == null:
		if u.target != &"":
			clear_target()
		return
	if Vector2(u.position.x - tgt.position.x, u.position.z - tgt.position.z).length() > 40.0:
		clear_target()
		return
	if not engaged:
		return
	var d := Vector2(u.position.x - tgt.position.x, u.position.z - tgt.position.z).length()
	if _queued != &"":
		var sk: SkillDef = world.data.skills[_queued]
		if d <= sk.reach + 0.8:
			player.stop()
			_try_cast(_queued, _queued_aim, false)
		else:
			_chase(tgt, false)
		return
	var auto: SkillDef = world.data.skills.get(u.auto_skill)
	if auto == null:
		return
	if d <= auto.reach + 0.6:
		if player.is_moving_to_destination():
			player.stop()
		if u.cooldown_left(auto.id, GameClock.sim_time) <= 0.0:
			_try_cast(auto.id, null, false)
	else:
		_chase(tgt, false)
