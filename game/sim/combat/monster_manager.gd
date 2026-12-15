class_name MonsterManager
extends RefCounted
## Monster camps around cities (data: cities.json "camps", combat.json "monsters"):
## spawning, simple AI (wander, aggro, chase, attack with telegraphed specials,
## leash back home), deaths with loot and respawn timers. Monsters are not saved:
## camps start full when a world is loaded.

## A monster died; `loot`: item id -> count, `silver`; `skins`: item id -> count left on the
## carcass for a skinning knife (D-345).
signal killed(unit: Combatant, killer: StringName, loot: Dictionary, silver: int, skins: Dictionary)

var data: GameData
var combat: CombatSystem
var rng := RandomNumberGenerator.new()
## {unit, def, tier, home, respawn_at, wander_to, next_wander, returning}
## `returning`: left its territory (leash); walks home ignoring everyone, healing.
var monsters: Array[Dictionary] = []
var by_id: Dictionary[StringName, Dictionary] = {}
## Monsters by the coarse cell of their home (wake checks look only nearby).
var _by_cell: Dictionary = {}
var _last_active: Array[Dictionary] = []
## Terrain (optional): monsters don't walk into water or mountains.
var map: WorldMap
## Wild camps (WorldGen) were spawned.
var has_wild: bool = false
## Monsters with nobody (player, fighting agents) nearby sleep: no AI updates.
const WAKE_RADIUS := 55.0
const WAKE_CHECK := 0.5
var _wake_left: float = 0.0
var _awake_ids: Dictionary[StringName, bool] = {}
## Living non-monster units (refreshed with the awake check).
var _prey: Array[Combatant] = []
## Monsters updated this half-second: awake, busy, hurt or dead (the rest sleep).
var _active: Array[Dictionary] = []


func _init(game_data: GameData, combat_system: CombatSystem, seed_value: int) -> void:
	data = game_data
	combat = combat_system
	rng.seed = hash([seed_value, "monsters"])
	combat.event.connect(_on_event)


func spawn_camps(city: CityDef, t: float) -> void:
	spawn_list(city.camps, t)


## Spawns camps {monster, tier, pos, count}.
func spawn_list(camps: Array[Dictionary], t: float) -> void:
	var n := monsters.size()
	for camp in camps:
		var def: MonsterDef = data.monsters.get(camp["monster"])
		if def == null:
			continue
		for i in int(camp["count"]):
			n += 1
			var ang := TAU * i / float(camp["count"]) + rng.randf() * 0.5
			var home: Vector3 = camp["pos"] + Vector3(cos(ang), 0, sin(ang)) * rng.randf_range(0.5, 2.5)
			var u := Combatant.new()
			u.id = StringName("m%d" % n)
			u.team = &"monster"
			_apply_stats(u, def, int(camp["tier"]))
			u.position = home
			var m := {"unit": u, "def": def, "tier": int(camp["tier"]), "home": home, "respawn_at": 0.0,
				"wander_to": home, "next_wander": t + rng.randf_range(2.0, 8.0), "returning": false}
			monsters.append(m)
			_last_active.append(m)
			by_id[u.id] = m
			var cell := _wake_cell(home)
			if not _by_cell.has(cell):
				_by_cell[cell] = []
			(_by_cell[cell] as Array).append(m)
			combat.add(u)


func _apply_stats(u: Combatant, def: MonsterDef, tier: int) -> void:
	var mt: Dictionary = data.combat.get("monster_tier", {})
	u.display_name = def.id
	u.max_hp = def.hp * (1.0 + float(mt.get("hp", 0.9)) * (tier - 1))
	u.armor = def.armor * (1.0 + float(mt.get("armor", 0.5)) * (tier - 1))
	u.resist = def.resist * (1.0 + float(mt.get("armor", 0.5)) * (tier - 1))
	u.power = 1.0 + float(mt.get("damage", 0.6)) * (tier - 1)
	u.move_speed = def.speed
	u.auto_skill = def.auto_skill
	u.hp_regen = 0.0
	u.energy_regen = 0.0
	u.max_energy = 0.0
	u.restore()


func update(t: float, dt: float) -> void:
	_wake_left -= dt
	if _wake_left <= 0.0:
		_wake_left = WAKE_CHECK
		_update_awake()
	for m in _active:
		var u: Combatant = m["unit"]
		var def: MonsterDef = m["def"]
		if not u.alive:
			if t >= m["respawn_at"]:
				u.restore()
				u.position = m["home"]
				combat.event.emit({"type": "respawn", "id": u.id})
			continue
		if not _awake_ids.has(u.id) and u.target == &"" and not m["returning"]:
			var sleep := u.hp >= u.max_hp and u.effects.is_empty()
			if sleep != u.dormant:
				u.dormant = sleep
				combat.awake_dirty = true
			continue # asleep: nobody around
		if u.dormant:
			u.dormant = false
			combat.awake_dirty = true
		if u.is_stunned(t) or u.casting_until > t:
			continue
		var home: Vector3 = m["home"]
		if m["returning"]:
			_return_home(m, u, t, dt)
			continue
		var tgt: Combatant = combat.get_unit(u.target)
		if tgt and (not tgt.alive or tgt.team == u.team):
			tgt = null
			u.target = &""
		if tgt == null:
			tgt = _find_prey(u, def)
			if tgt:
				u.target = tgt.id
		if tgt and def.flee:
			_flee(u, def, home, tgt, t, dt)
		elif tgt:
			if _flat(u.position).distance_to(home) > def.leash or _flat(tgt.position).distance_to(home) > def.leash + 6.0:
				m["returning"] = true # leash: give up and walk home
				_return_home(m, u, t, dt)
				continue
			_fight(u, def, tgt, t, dt)
		else:
			_idle(m, u, def, t, dt)


## Marks monsters near any non-monster unit as awake (checked once a second).
func _update_awake() -> void:
	_awake_ids.clear()
	_prey.clear()
	_active.clear()
	for c: Combatant in combat.non_monsters():
		if c.alive and c.team != &"monster":
			_prey.append(c)
	for c in _prey:
		var cc := _wake_cell(c.position)
		for dy in range(-1, 2):
			for dx in range(-1, 2):
				var list: Array = _by_cell.get(cc + Vector2i(dx, dy), [])
				for m: Dictionary in list:
					var home: Vector3 = m["home"]
					if absf(c.position.x - home.x) < WAKE_RADIUS and absf(c.position.z - home.z) < WAKE_RADIUS:
						_awake_ids[(m["unit"] as Combatant).id] = true
	# Active: monsters near someone, plus those not yet settled (dead, chasing,
	# going home, hurt). Settled sleepers far from everyone are skipped entirely.
	var keep: Dictionary = {}
	for m in _last_active:
		var u: Combatant = m["unit"]
		if not u.dormant or not u.alive or u.target != &"" or m["returning"] or _awake_ids.has(u.id):
			keep[u.id] = m
	for id: StringName in _awake_ids:
		if by_id.has(id):
			keep[id] = by_id[id]
	for m: Dictionary in keep.values():
		_active.append(m)
	_last_active = _active.duplicate()


func _wake_cell(p: Vector3) -> Vector2i:
	return Vector2i(floori(p.x / WAKE_RADIUS), floori(p.z / WAKE_RADIUS))


func _find_prey(u: Combatant, def: MonsterDef) -> Combatant:
	var best: Combatant = null
	var best_d := def.aggro
	for c: Combatant in _prey:
		if c.alive and not c.hidden and c.team != u.team and c.team != &"monster":
			var d := _flat(c.position).distance_to(_flat(u.position))
			if d <= best_d:
				best_d = d
				best = c
	return best


func _fight(u: Combatant, def: MonsterDef, tgt: Combatant, t: float, dt: float) -> void:
	var d := _flat(u.position).distance_to(_flat(tgt.position))
	var to_target := (_flat(tgt.position) - _flat(u.position)).normalized()
	if to_target.length() > 0.0:
		u.facing = to_target
	var special: SkillDef = data.skills.get(def.special_skill)
	if special and u.cooldown_left(special.id, t) <= 0.0:
		var reach := special.radius if special.shape == &"self_circle" else special.reach
		if d <= reach * 0.85:
			if combat.cast(u.id, special.id, t, tgt.id, tgt.position).is_empty():
				return
	var auto: SkillDef = data.skills.get(def.auto_skill)
	var auto_reach := auto.reach if auto else 2.0
	if d > auto_reach * 0.85:
		_move(u, tgt.position, d - auto_reach * 0.7, t, dt)
	elif auto and u.cooldown_left(auto.id, t) <= 0.0:
		combat.cast(u.id, auto.id, t, tgt.id)


## Game animal: runs away from the attacker, staying inside its leash (circles along the
## edge when cornered); calms down once the attacker is far away.
func _flee(u: Combatant, def: MonsterDef, home: Vector3, tgt: Combatant, t: float, dt: float) -> void:
	var from := _flat(tgt.position)
	var pos := _flat(u.position)
	if pos.distance_to(from) > def.leash:
		u.target = &""
		return
	var away := pos - from
	away = (away.normalized() if away.length() > 0.01 else Vector3.RIGHT) * 4.0
	var to := pos + away
	var off := to - _flat(home)
	var edge := def.leash * 0.85
	if off.length() > edge:
		to = _flat(home) + off.normalized() * edge
		if to.distance_to(pos) < 1.0: # cornered: run along the edge
			var side := Vector3(-away.z, 0, away.x)
			to = pos + (side if (pos + side).distance_to(from) > (pos - side).distance_to(from) else -side)
	_move(u, to, to.distance_to(pos), t, dt)


## Leashed: walks home faster than usual, ignores attackers and heals on the way;
## fully healed once home.
func _return_home(m: Dictionary, u: Combatant, t: float, dt: float) -> void:
	var home: Vector3 = m["home"]
	u.target = &""
	u.effects = u.effects.filter(func(e: Dictionary) -> bool: return e["type"] == "slow" or e["type"] == "stun")
	var d := _flat(u.position).distance_to(_flat(home))
	if d <= 0.5:
		m["returning"] = false
		m["wander_to"] = home
		u.hp = u.max_hp
		return
	_move(u, home, d, t, dt * 1.5)
	u.hp = minf(u.max_hp, u.hp + u.max_hp * 0.1 * dt)


func _idle(m: Dictionary, u: Combatant, def: MonsterDef, t: float, dt: float) -> void:
	var home: Vector3 = m["home"]
	if t >= m["next_wander"]:
		m["next_wander"] = t + rng.randf_range(4.0, 10.0)
		var ang := rng.randf() * TAU
		m["wander_to"] = home + Vector3(cos(ang), 0, sin(ang)) * rng.randf_range(0.0, def.wander)
	var to: Vector3 = m["wander_to"]
	var d := _flat(u.position).distance_to(_flat(to))
	if d > 0.3:
		var far := _flat(u.position).distance_to(home) > def.wander + 2.0
		_move(u, to, d, t, dt * (2.0 if far else 0.45))
		if far:
			u.hp = minf(u.max_hp, u.hp + u.max_hp * 0.2 * dt) # returning home heals


func _move(u: Combatant, to: Vector3, max_dist: float, t: float, dt: float) -> void:
	var dir := _flat(to) - _flat(u.position)
	if dir.length() < 0.01 or max_dist <= 0.0:
		return
	dir = dir.normalized()
	var step := minf(max_dist, u.move_speed * u.speed_mult(t) * dt)
	var next := u.position + dir * step
	if map and not map.is_walkable(next):
		# Slide along the shore / cliff instead of walking in.
		var sx := u.position + Vector3(dir.x, 0, 0) * step
		var sz := u.position + Vector3(0, 0, dir.z) * step
		next = sx if map.is_walkable(sx) else (sz if map.is_walkable(sz) else u.position)
	u.position = next
	u.facing = dir


## Fast-forward: no fights; everyone alive, healed and home.
func reset_all() -> void:
	for m in monsters:
		var u: Combatant = m["unit"]
		u.restore()
		u.position = m["home"]
		m["wander_to"] = m["home"]
		m["returning"] = false


func _on_event(e: Dictionary) -> void:
	if e["type"] != "death" or not by_id.has(e["id"]):
		return
	var m: Dictionary = by_id[e["id"]]
	var def: MonsterDef = m["def"]
	m["respawn_at"] = combat.now + def.respawn
	var loot := {}
	var skins := {}
	for l: Dictionary in def.loot:
		var n := rng.randi_range(int(l.get("min", 1)), int(l.get("max", 1)))
		if n > 0:
			(skins if bool(l.get("skin", false)) else loot)[StringName("%s_t%d" % [l["item"], m["tier"]])] = n
	if not skins.is_empty(): # the carcass lies there first: no new animal before it is gone
		var lie := float(data.rules.get("skinning", {}).get("carcass_seconds", 90.0))
		m["respawn_at"] = combat.now + maxf(def.respawn, lie + 5.0)
	var silver := rng.randi_range(def.silver_min, def.silver_max) * int(m["tier"])
	killed.emit(m["unit"], e.get("killer", &""), loot, silver, skins)


func tier_of(id: StringName) -> int:
	return int(by_id[id]["tier"]) if by_id.has(id) else 1


func def_of(id: StringName) -> MonsterDef:
	return by_id[id]["def"] if by_id.has(id) else null


static func _flat(v: Vector3) -> Vector3:
	return Vector3(v.x, 0.0, v.z)
