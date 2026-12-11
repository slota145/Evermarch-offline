class_name AgentFighters
extends RefCounted
## Simulated players in combat (detailed mode only). Agents outside towns (and
## party members everywhere) get a Combatant, so monsters see and attack them.
## While engaged, an agent's task is "fight" and this class moves it and uses its
## skills; afterwards AgentPopulation.end_fight() resumes its plans.
##
## Who starts fights:
## - everyone fights back when attacked (citizens flee when badly hurt);
## - party members help the leader (the player's target and attackers);
## - hunters attack monsters of their tier near them;
## - bandits (outlaws) attack people in lawless zones (red/black) when the PK
##   setting allows it, and monsters otherwise.
## Gear of simulated players is derived from profession and tier (combat.json
## "agent_combat"); the player's own characters use their real equipment.

## An agent died (`killer`: unit id, `pos`: where).
signal agent_died(a: Agent, killer: StringName, pos: Vector3)

var data: GameData
var pop: AgentPopulation
var combat: CombatSystem
var monsters: MonsterManager
var zones: ZoneMap
## Returns the PlayerCharacter for an owned agent id (set by WorldState).
var character_of: Callable
## Agent id -> its combat unit.
var units: Dictionary[StringName, Combatant] = {}
## Agent id -> enemy unit id while engaged.
var engaged: Dictionary[StringName, StringName] = {}
var _skills: Dictionary[StringName, Array] = {}
var _engage_pos: Dictionary[StringName, Vector3] = {}
var _cfg: Dictionary = {}
var _dead: Array[StringName] = []


func _init(game_data: GameData, population: AgentPopulation, combat_system: CombatSystem, monster_manager: MonsterManager, zone_map: ZoneMap) -> void:
	data = game_data
	pop = population
	combat = combat_system
	monsters = monster_manager
	zones = zone_map
	_cfg = data.combat.get("agent_combat", {})
	combat.event.connect(_on_event)


func _f(key: String, default: float) -> float:
	return float(_cfg.get(key, default))


func update(t: float, dt: float) -> void:
	for id in _dead:
		_remove(id)
	_dead.clear()
	for a in pop.agents:
		if not _wants_unit(a, t):
			if units.has(a.id):
				if engaged.has(a.id):
					engaged.erase(a.id)
				_remove(a.id)
			continue
		var u: Combatant = units.get(a.id)
		if u == null:
			u = _create_unit(a, t)
		if not u.alive:
			continue
		if engaged.has(a.id):
			_fight_step(a, u, t, dt)
		else:
			var p := a.position_at(t)
			u.position = Vector3(p.x, 0.0, p.z)
			if a.task == &"fight": # engagement lost (e.g. after loading): resume
				pop.end_fight(a, t, false)
				continue
			var e := _choose_enemy(a, u, t)
			if e:
				_engage(a, u, e, t)
	for id: StringName in units.keys():
		if not pop.by_id.has(id):
			_remove(id)


## Fast-forward: fights end, everyone healed.
func reset_all(t: float) -> void:
	for id: StringName in engaged.keys():
		var a: Agent = pop.by_id.get(id)
		engaged.erase(id)
		if a and a.task == &"fight":
			pop.end_fight(a, t, false)
	for u: Combatant in units.values():
		u.restore()


func _wants_unit(a: Agent, t: float) -> bool:
	if not a.online or not a.in_world or a.task == &"offline" or a.task == &"dead":
		return false
	if pop.party.has(a.id) or engaged.has(a.id):
		return true
	var p := a.position_at(t)
	for c: CityDef in data.cities.values():
		if c.is_inside(p):
			return false
	return true


func team_of(a: Agent) -> StringName:
	if a.owned or pop.party.has(a.id):
		return &"player"
	return &"bandit" if pop.is_bandit(a) else &"citizen"


func _create_unit(a: Agent, t: float) -> Combatant:
	var u := Combatant.new()
	u.id = a.id
	u.display_name = a.display_name
	var p := a.position_at(t)
	u.position = Vector3(p.x, 0.0, p.z)
	units[a.id] = u
	refresh_unit(a)
	u.restore()
	combat.add(u)
	return u


## Stats and skills from the agent's gear (own characters: real equipment).
func refresh_unit(a: Agent) -> void:
	var u: Combatant = units.get(a.id)
	if u == null:
		return
	u.team = team_of(a)
	var eq: Equipment
	var mastery: Mastery = null
	var choices := {}
	var ch: PlayerCharacter = character_of.call(a.id) if a.owned and character_of.is_valid() else null
	if ch:
		eq = ch.equipment
		mastery = ch.mastery
		choices = ch.skill_choices
	else:
		eq = gear_for(a)
	var st := Loadout.stats(data, eq, mastery)
	var mult := 1.0 if ch else _f("max_hp_mult", 0.8)
	u.max_hp = float(st["max_hp"]) * mult
	u.hp = minf(u.hp, u.max_hp)
	u.max_energy = st["max_energy"]
	u.energy_regen = st["energy_regen"]
	u.hp_regen = st["hp_regen"]
	u.hp_regen_ooc = float(data.combat.get("player", {}).get("hp_regen_ooc", 30.0))
	u.armor = st["armor"]
	u.resist = st["resist"]
	u.damage_pct = st["damage_pct"]
	u.speed_pct = st["speed_pct"]
	u.move_speed = _f("move_speed", 4.6)
	u.auto_skill = Loadout.auto_skill(data, eq)
	u.power = Loadout.weapon_power(data, eq)
	u.skill_power.clear()
	var list: Array[StringName] = []
	var buttons := Loadout.buttons(data, eq, choices)
	for i in [0, 2]: # Q and E (W is mostly movement)
		if i < buttons.size() and buttons[i] != &"":
			list.append(buttons[i])
	for sid in list + [u.auto_skill]:
		if sid != &"":
			u.skill_power[sid] = Loadout.skill_power(data, eq, data.skills[sid])
	_skills[a.id] = list


## Weapon type a simulated player fights with (deterministic per agent, combat.json agent_combat.weapons).
func weapon_type_for(a: Agent) -> StringName:
	var role := "bandit" if pop.is_bandit(a) else String(a.kind)
	var types: Array = _cfg.get("weapons", {}).get(role, ["sword"])
	return StringName(str(types[absi(hash(a.id)) % types.size()])) if not types.is_empty() else &"sword"


## Gear of a simulated player: weapon and armor of its tier (deterministic per agent).
func gear_for(a: Agent) -> Equipment:
	var eq := Equipment.new(data)
	var role := "bandit" if pop.is_bandit(a) else String(a.kind)
	var tier := clampi(a.tier, 1, GameData.MAX_TIER)
	eq.wear(StringName("%s_t%d" % [weapon_type_for(a), tier]))
	var armor := str(_cfg.get("armor", {}).get(role, "leather"))
	for slot in ["head", "chest", "hands", "feet"]:
		eq.wear(StringName("%s_%s_t%d" % [armor, slot, tier]))
	return eq


func _remove(id: StringName) -> void:
	if units.has(id):
		combat.remove(id)
		units.erase(id)
	engaged.erase(id)
	_skills.erase(id)
	_engage_pos.erase(id)


func _valid_enemy(u: Combatant, e: Combatant) -> bool:
	return e != null and e.alive and combat.is_enemy(u, e)


func _choose_enemy(a: Agent, u: Combatant, _t: float) -> Combatant:
	var hit: Combatant = combat.get_unit(u.target)
	if _valid_enemy(u, hit) and _dist(u, hit) <= _f("engage_max", 26.0):
		return hit
	u.target = &""
	if pop.party.has(a.id):
		return _party_enemy(u)
	if a.kind != &"hunt":
		return null
	var bandit := pop.is_bandit(a)
	if bandit and zones and zones.is_lawless(zones.zone_at(u.position)):
		var victim := _nearest(u, _f("pk_radius", 12.0), func(c: Combatant) -> bool:
			return c.team != &"monster" and zones.is_lawless(zones.zone_at(c.position)))
		if victim:
			return victim
	return _nearest(u, _f("hunt_radius", 12.0), func(c: Combatant) -> bool:
		return c.team == &"monster" and monsters.tier_of(c.id) <= a.tier)


## Party members: the leader's target, or whoever attacks the leader or the party.
func _party_enemy(u: Combatant) -> Combatant:
	var leader: Combatant = combat.get_unit(&"player")
	if leader == null or not leader.alive:
		return null
	var lt: Combatant = combat.get_unit(leader.target)
	if _valid_enemy(u, lt) and _dist(leader, lt) <= 20.0:
		return lt
	return _nearest(u, 16.0, func(c: Combatant) -> bool:
		return c.target == &"player" or pop.party.has(c.target))


func _nearest(u: Combatant, radius: float, ok: Callable) -> Combatant:
	var best: Combatant = null
	var best_d := radius
	for c: Combatant in combat.units.values():
		if absf(c.position.x - u.position.x) > radius or absf(c.position.z - u.position.z) > radius:
			continue
		if c == u or not _valid_enemy(u, c) or not ok.call(c):
			continue
		var d := _dist(u, c)
		if d <= best_d:
			best_d = d
			best = c
	return best


func _engage(a: Agent, u: Combatant, e: Combatant, t: float) -> void:
	engaged[a.id] = e.id
	_engage_pos[a.id] = u.position
	u.target = e.id
	pop.begin_fight(a, t)
	a.position = u.position


func _disengage(a: Agent, u: Combatant, t: float, retreat: bool) -> void:
	engaged.erase(a.id)
	_engage_pos.erase(a.id)
	u.target = &""
	a.position = Vector3(u.position.x, 0.0, u.position.z)
	pop.end_fight(a, t, retreat)


func _fight_step(a: Agent, u: Combatant, t: float, dt: float) -> void:
	var e: Combatant = combat.get_unit(engaged[a.id])
	var in_party := pop.party.has(a.id)
	if not _valid_enemy(u, e):
		var next := _choose_enemy(a, u, t)
		if next:
			engaged[a.id] = next.id
			u.target = next.id
			e = next
		else:
			_disengage(a, u, t, false)
			return
	if in_party and _dist_v(u.position, pop.leader_pos) > 18.0:
		_disengage(a, u, t, false) # keep up with the leader
		return
	if not in_party:
		var start: Vector3 = _engage_pos.get(a.id, u.position)
		if _dist_v(u.position, start) > _f("leash", 30.0) or _dist(u, e) > _f("engage_max", 26.0):
			_disengage(a, u, t, false)
			return
		if u.hp_ratio() < _f("flee_hp", 0.3):
			_disengage(a, u, t, true)
			return
	if not u.is_stunned(t) and u.casting_until <= t:
		_act(a, u, e, t, dt)
	a.position = Vector3(u.position.x, 0.0, u.position.z)
	a.route = PackedVector3Array()


func _act(a: Agent, u: Combatant, e: Combatant, t: float, dt: float) -> void:
	var d := _dist(u, e)
	var to := (_flat(e.position) - _flat(u.position)).normalized()
	if to.length() > 0.0:
		u.facing = to
	for sid: StringName in _skills.get(a.id, []):
		var sk: SkillDef = data.skills.get(sid)
		if sk == null or combat.can_cast(u, sk, t) != "":
			continue
		var reach := maxf(sk.reach, sk.radius)
		if sk.shape == &"self" or (sk.shape != &"self_circle" and d <= reach * 0.9) or (sk.shape == &"self_circle" and d <= sk.radius):
			if combat.cast(u.id, sid, t, e.id, e.position).is_empty():
				return
	var auto: SkillDef = data.skills.get(u.auto_skill)
	var auto_reach := auto.reach if auto else 2.0
	if d > auto_reach * 0.85:
		var dir := to
		var step := minf(d - auto_reach * 0.7, u.move_speed * u.speed_mult(t) * dt)
		if step > 0.0:
			u.position += dir * step
	elif auto and u.cooldown_left(auto.id, t) <= 0.0:
		combat.cast(u.id, auto.id, t, e.id)


func _on_event(e: Dictionary) -> void:
	if e["type"] != "death" or not units.has(e["id"]):
		return
	var id: StringName = e["id"]
	var a: Agent = pop.by_id.get(id)
	var u: Combatant = units[id]
	engaged.erase(id)
	_dead.append(id)
	if a:
		var pos := Vector3(u.position.x, 0.0, u.position.z)
		a.position = pos
		pop.agent_died(a, combat.now)
		agent_died.emit(a, e.get("killer", &""), pos)


func is_engaged(id: StringName) -> bool:
	return engaged.has(id)


func _dist(a: Combatant, b: Combatant) -> float:
	return _dist_v(a.position, b.position)


static func _dist_v(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


static func _flat(v: Vector3) -> Vector3:
	return Vector3(v.x, 0.0, v.z)
