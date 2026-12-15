class_name CombatSystem
extends RefCounted
## Resolves skills between combatants (pure simulation, no nodes): costs, cooldowns,
## delayed hits with ground telegraphs, damage with armor/resist and shields,
## damage/heal over time, buffs, slows, stuns, dashes, regeneration and deaths.
## Presentation listens to `event` (damage numbers, telegraphs, deaths, dashes).

## {type: cast|telegraph|hit|damage|heal|death|dash|effect, ...}
## `hit`: a skill resolved {id (caster), skill, targets (unit ids), origin, point, dir}
## (before its damage/heal events), for visual effects.
signal event(e: Dictionary)

const BODY_RADIUS := 0.5

var data: GameData
var units: Dictionary[StringName, Combatant] = {}
## Units ticked each update: all but sleeping monsters (rebuilt when that changes).
var _awake: Array[Combatant] = []
var awake_dirty: bool = true
var _others: Array[Combatant] = []
var _others_dirty: bool = true
var pending: Array[Dictionary] = []
var now: float = 0.0
var _resist_k: float = 100.0
var _ooc_seconds: float = 6.0
## World setting: full (outlaws attack everyone), no_player (the player's
## characters are left alone), off (nobody fights people).
var pk_mode: StringName = &"full"


func _init(game_data: GameData) -> void:
	data = game_data
	_resist_k = float(data.combat.get("resist_k", 100.0))
	_ooc_seconds = float(data.combat.get("player", {}).get("ooc_seconds", 6.0))


func add(c: Combatant) -> void:
	units[c.id] = c
	awake_dirty = true
	_others_dirty = true


func remove(id: StringName) -> void:
	units.erase(id)
	awake_dirty = true
	_others_dirty = true
	pending = pending.filter(func(p: Dictionary) -> bool: return p["caster"] != id)


## Units that are not sleeping (cached list; may still hold dead units).
func awake() -> Array[Combatant]:
	if awake_dirty:
		awake_dirty = false
		_awake.clear()
		for c: Combatant in units.values():
			if not c.dormant:
				_awake.append(c)
	return _awake


## Units that are not monsters (player, agents' fighters), cached.
func non_monsters() -> Array[Combatant]:
	if _others_dirty:
		_others_dirty = false
		_others.clear()
		for c: Combatant in units.values():
			if c.team != &"monster":
				_others.append(c)
	return _others


func get_unit(id: StringName) -> Combatant:
	return units.get(id)


## Teams: player (the player's characters and party), citizen (simulated players),
## bandit (outlaw agents), monster. Monsters fight everyone; outlaws fight people
## depending on `pk_mode`; the player and citizens never fight each other.
func is_enemy(a: Combatant, b: Combatant) -> bool:
	if a.team == b.team or a.hidden or b.hidden:
		return false
	if a.team == &"monster" or b.team == &"monster":
		return true
	if a.team == &"bandit" or b.team == &"bandit":
		var other := b if a.team == &"bandit" else a
		match pk_mode:
			&"off":
				return false
			&"no_player":
				return other.team != &"player"
		return true
	return false


## Nearest living enemy of `c` within `radius` (null if none).
func nearest_enemy(c: Combatant, radius: float) -> Combatant:
	var best: Combatant = null
	var best_d := radius
	for u: Combatant in units.values():
		if absf(u.position.x - c.position.x) > radius or absf(u.position.z - c.position.z) > radius:
			continue
		if u.alive and is_enemy(c, u):
			var d := _flat(c.position).distance_to(_flat(u.position))
			if d <= best_d:
				best_d = d
				best = u
	return best


## "" if `c` can use `skill` now, otherwise an error key.
func can_cast(c: Combatant, skill: SkillDef, t: float) -> String:
	if not c.alive:
		return "COMBAT_DEAD"
	if c.is_stunned(t):
		return "COMBAT_STUNNED"
	if c.casting_until > t:
		return "COMBAT_BUSY"
	if c.cooldown_left(skill.id, t) > 0.0:
		return "COMBAT_COOLDOWN"
	if c.energy < skill.cost:
		return "COMBAT_NO_ENERGY"
	return ""


## Uses a skill. `target_id`: chosen enemy (else the nearest in reach); `aim`: ground
## point for circle/cone/line skills (else aimed at the target or straight ahead).
## Returns "" or an error key.
func cast(caster_id: StringName, skill_id: StringName, t: float, target_id: StringName = &"", aim: Variant = null) -> String:
	var c: Combatant = units.get(caster_id)
	var sk: SkillDef = data.skills.get(skill_id)
	if c == null or sk == null:
		return "COMBAT_NO_SKILL"
	var err := can_cast(c, sk, t)
	if not err.is_empty():
		return err
	var tgt: Combatant = units.get(target_id)
	if tgt and (not tgt.alive or not is_enemy(c, tgt)):
		tgt = null
	var reach := maxf(sk.reach, sk.radius)
	if tgt == null and (sk.needs_target() or (sk.is_aimed() and aim == null)):
		tgt = nearest_enemy(c, reach + 1.0)
	if sk.needs_target():
		if tgt == null:
			return "COMBAT_NO_TARGET"
		if _flat(c.position).distance_to(_flat(tgt.position)) > sk.reach + BODY_RADIUS * 2.0:
			return "COMBAT_OUT_OF_RANGE"
	var origin := _flat(c.position)
	var point := origin
	var dir := c.facing
	if aim is Vector3:
		point = _flat(aim)
	elif tgt:
		point = _flat(tgt.position)
	else:
		point = origin + c.facing * sk.reach * 0.7
	if (point - origin).length() > 0.05:
		dir = (point - origin).normalized()
	if sk.shape == &"circle" and origin.distance_to(point) > sk.reach:
		point = origin + dir * sk.reach
	if sk.shape == &"self_circle":
		point = origin
	c.energy -= sk.cost
	c.cooldowns[sk.id] = t + sk.cooldown
	c.facing = dir
	if sk.needs_target() and tgt:
		c.target = tgt.id
	var p := {"caster": c.id, "skill": sk, "target": tgt.id if tgt else &"", "origin": origin,
		"point": point, "dir": dir, "hit_at": t + sk.cast_time, "power": c.power_of(sk.id), "aimed": aim is Vector3}
	event.emit({"type": "cast", "id": c.id, "skill": sk.id, "dir": dir})
	if sk.cast_time > 0.0:
		c.casting_until = t + sk.cast_time
		pending.append(p)
		event.emit({"type": "telegraph", "id": c.id, "skill": sk.id, "team": c.team, "shape": sk.shape, "origin": origin,
			"point": point, "dir": dir, "radius": sk.radius, "reach": sk.reach, "angle": sk.angle,
			"width": sk.width, "duration": sk.cast_time, "target": p["target"], "aimed": p["aimed"]})
	else:
		_resolve(p)
	return ""


## Advances timers to `t`: delayed hits, effects over time, regeneration.
func update(t: float) -> void:
	var dt := clampf(t - now, 0.0, 1.0)
	now = t
	if not pending.is_empty():
		var due: Array[Dictionary] = []
		var rest: Array[Dictionary] = []
		for p in pending:
			(due if p["hit_at"] <= t else rest).append(p)
		pending = rest
		for p in due:
			_resolve(p)
	for c: Combatant in awake():
		if not c.alive or c.dormant:
			continue
		_tick_effects(c, t)
		if not c.alive:
			continue
		c.energy = minf(c.max_energy, c.energy + (c.energy_regen + c.buff("energy_regen", t)) * dt)
		var regen := c.hp_regen
		if c.hp_regen_ooc > 0.0 and not c.in_combat(t, _ooc_seconds):
			regen += c.hp_regen_ooc
		c.hp = minf(c.max_hp, c.hp + regen * dt)
		if c.shield > 0.0 and t >= c.shield_until:
			c.shield = 0.0


func _tick_effects(c: Combatant, t: float) -> void:
	var keep: Array[Dictionary] = []
	for e in c.effects:
		if e["type"] == "dot" or e["type"] == "hot":
			while e["next_tick"] <= t and e["ticks_left"] > 0 and c.alive:
				e["ticks_left"] -= 1
				e["next_tick"] += e["interval"]
				if e["type"] == "dot":
					var src: Combatant = units.get(e["source"])
					_damage(src if src else c, c, e["amount"], e["kind"], false)
				else:
					_heal(c, e["amount"])
			if e["ticks_left"] > 0:
				keep.append(e)
		elif e["until"] > t:
			keep.append(e)
	c.effects = keep


func _resolve(p: Dictionary) -> void:
	var c: Combatant = units.get(p["caster"])
	if c == null or not c.alive:
		return
	var sk: SkillDef = p["skill"]
	var power: float = p["power"]
	_follow_caster(c, sk, p)
	var targets := _targets(c, sk, p)
	var ids: Array[StringName] = []
	for tg in targets:
		ids.append(tg.id)
	event.emit({"type": "hit", "id": c.id, "skill": sk.id, "targets": ids, "origin": p["origin"],
		"point": p["point"], "dir": p["dir"]})
	for e in sk.effects:
		var amount := float(e.get("amount", 0.0)) * power
		match str(e.get("type")):
			"damage":
				for tg in targets:
					_damage(c, tg, amount, str(e.get("kind", "phys")), true)
			"dot":
				for tg in targets:
					if tg.alive:
						tg.effects.append({"type": "dot", "amount": amount, "ticks_left": int(e.get("ticks", 3)),
							"interval": float(e.get("interval", 1.0)), "next_tick": now + float(e.get("interval", 1.0)),
							"kind": str(e.get("kind", "phys")), "source": c.id, "until": INF})
			"slow", "stun":
				for tg in targets:
					if tg.alive:
						tg.effects.append({"type": str(e["type"]), "amount": float(e.get("amount", 0.0)), "until": now + float(e.get("duration", 1.0))})
						event.emit({"type": "effect", "id": tg.id, "effect": str(e["type"])})
			"heal":
				if sk.shape == &"self" or bool(e.get("self", false)):
					_heal(c, amount)
			"hot":
				c.effects.append({"type": "hot", "amount": amount, "ticks_left": int(e.get("ticks", 3)),
					"interval": float(e.get("interval", 1.0)), "next_tick": now + float(e.get("interval", 1.0)), "until": INF})
			"shield":
				c.shield = maxf(c.shield, amount)
				c.shield_until = now + float(e.get("duration", 4.0))
				event.emit({"type": "effect", "id": c.id, "effect": "shield"})
			"buff":
				c.effects.append({"type": "buff", "stat": str(e.get("stat", "")), "amount": float(e.get("amount", 0.0)), "until": now + float(e.get("duration", 3.0))})
				event.emit({"type": "effect", "id": c.id, "effect": "buff"})
			"energy":
				c.energy = minf(c.max_energy, c.energy + float(e.get("amount", 0.0)))
			"dash":
				_dash(c, e, p)


## Skills cast from the body (cone, line, self circle) leave from where the
## caster is when the hit lands, not where the cast started; without a manual
## aim they also turn towards their target if it moved.
func _follow_caster(c: Combatant, sk: SkillDef, p: Dictionary) -> void:
	if sk.shape != &"cone" and sk.shape != &"line" and sk.shape != &"self_circle":
		return
	var origin := _flat(c.position)
	var shift: Vector3 = origin - p["origin"]
	p["origin"] = origin
	var dir: Vector3 = p["dir"]
	var tg: Combatant = units.get(p["target"])
	if not p.get("aimed", false) and tg and tg.alive and _flat(tg.position).distance_to(origin) > 0.3:
		dir = (_flat(tg.position) - origin).normalized()
		p["dir"] = dir
		c.facing = dir
	p["point"] = origin if sk.shape == &"self_circle" else p["point"] + shift


## Units hit by a resolved skill (enemies; empty for pure self skills).
func _targets(c: Combatant, sk: SkillDef, p: Dictionary) -> Array[Combatant]:
	var out: Array[Combatant] = []
	match sk.shape:
		&"target":
			var tg: Combatant = units.get(p["target"])
			if tg and tg.alive and (sk.cast_time <= 0.0 or _flat(c.position).distance_to(_flat(tg.position)) <= sk.reach * 1.5 + 1.0):
				out.append(tg)
		&"self_circle", &"circle":
			var center: Vector3 = _flat(c.position) if sk.shape == &"self_circle" else p["point"]
			for u: Combatant in units.values():
				if u.alive and is_enemy(c, u) and _flat(u.position).distance_to(center) <= sk.radius + BODY_RADIUS:
					out.append(u)
		&"cone":
			var origin: Vector3 = p["origin"]
			var dir: Vector3 = p["dir"]
			for u: Combatant in units.values():
				if not u.alive or not is_enemy(c, u):
					continue
				var v := _flat(u.position) - origin
				if v.length() <= sk.reach + BODY_RADIUS and (v.length() < 0.6 or rad_to_deg(dir.angle_to(v.normalized())) <= sk.angle / 2.0):
					out.append(u)
		&"line":
			var origin: Vector3 = p["origin"]
			var dir: Vector3 = p["dir"]
			for u: Combatant in units.values():
				if not u.alive or not is_enemy(c, u):
					continue
				var v := _flat(u.position) - origin
				var along := v.dot(dir)
				var side := (v - dir * along).length()
				if along >= -BODY_RADIUS and along <= sk.reach + BODY_RADIUS and side <= sk.width / 2.0 + BODY_RADIUS:
					out.append(u)
	return out


func _damage(src: Combatant, tg: Combatant, amount: float, kind: String, direct: bool) -> void:
	if not tg.alive:
		return
	var mult := 1.0 + (src.damage_pct + src.buff("damage_pct", now)) / 100.0
	var res := tg.armor * (1.0 + tg.buff("armor_pct", now) / 100.0) if kind == "phys" else tg.resist * (1.0 + tg.buff("resist_pct", now) / 100.0)
	var dmg := amount * mult * _resist_k / (_resist_k + maxf(0.0, res))
	var absorbed := minf(tg.shield, dmg)
	tg.shield -= absorbed
	dmg -= absorbed
	tg.hp -= dmg
	tg.last_combat = now
	src.last_combat = now
	if tg.target == &"" and src != tg:
		tg.target = src.id
	event.emit({"type": "damage", "id": tg.id, "source": src.id, "amount": roundi(dmg), "absorbed": roundi(absorbed), "kind": kind, "direct": direct})
	if tg.hp <= 0.0:
		tg.hp = 0.0
		tg.alive = false
		tg.effects.clear()
		tg.shield = 0.0
		tg.casting_until = 0.0
		pending = pending.filter(func(p: Dictionary) -> bool: return p["caster"] != tg.id)
		event.emit({"type": "death", "id": tg.id, "killer": src.id})


## Effects on oneself outside a skill (potions): heal, hot, energy, shield, buff,
## cleanse (removes slows, stuns and damage over time). `power` scales amounts of
## heal / hot / energy / shield, `buff_power` scales buffs.
func apply_self(c: Combatant, effects: Array, power: float, buff_power: float) -> void:
	if not c.alive:
		return
	for e: Dictionary in effects:
		var amount := float(e.get("amount", 0.0))
		match str(e.get("type")):
			"heal":
				_heal(c, amount * power)
			"hot":
				c.effects.append({"type": "hot", "amount": amount * power, "ticks_left": int(e.get("ticks", 3)),
					"interval": float(e.get("interval", 1.0)), "next_tick": now + float(e.get("interval", 1.0)), "until": INF})
			"energy":
				c.energy = minf(c.max_energy, c.energy + amount * power)
			"shield":
				c.shield = maxf(c.shield, amount * power)
				c.shield_until = now + float(e.get("duration", 4.0))
				event.emit({"type": "effect", "id": c.id, "effect": "shield"})
			"buff":
				c.effects.append({"type": "buff", "stat": str(e.get("stat", "")), "amount": amount * buff_power, "until": now + float(e.get("duration", 3.0))})
				event.emit({"type": "effect", "id": c.id, "effect": "buff"})
			"cleanse":
				var kept: Array[Dictionary] = []
				for x in c.effects:
					if not (x["type"] in ["slow", "stun", "dot"]):
						kept.append(x)
				c.effects = kept
				event.emit({"type": "effect", "id": c.id, "effect": "cleanse"})


func _heal(c: Combatant, amount: float) -> void:
	if not c.alive:
		return
	var before := c.hp
	c.hp = minf(c.max_hp, c.hp + amount)
	event.emit({"type": "heal", "id": c.id, "amount": roundi(c.hp - before)})


func _dash(c: Combatant, e: Dictionary, p: Dictionary) -> void:
	var from := _flat(c.position)
	var to := from
	match str(e.get("to", "forward")):
		"target":
			var tg: Combatant = units.get(p["target"])
			if tg == null:
				return
			var tp := _flat(tg.position)
			to = tp - (tp - from).normalized() * 1.4 if from.distance_to(tp) > 1.4 else from
		"back":
			to = from - (p["dir"] as Vector3) * float(e.get("distance", 5.0))
		_:
			to = from + (p["dir"] as Vector3) * float(e.get("distance", 5.0))
	c.position = Vector3(to.x, c.position.y, to.z)
	event.emit({"type": "dash", "id": c.id, "from": from, "to": c.position})


static func _flat(v: Vector3) -> Vector3:
	return Vector3(v.x, 0.0, v.z)
