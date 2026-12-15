class_name Combatant
extends RefCounted
## One fighter in the CombatSystem (the player's character or a monster).
## Positions are on the ground plane; movement is done by the owner (player node /
## MonsterManager), the combat system only reads and occasionally dashes them.

var id: StringName
var team: StringName # player | monster
var display_name: String = ""
var position: Vector3 = Vector3.ZERO
var facing: Vector3 = Vector3(0, 0, -1)
var alive: bool = true

var max_hp: float = 1000.0
var hp: float = 1000.0
var max_energy: float = 100.0
var energy: float = 100.0
var energy_regen: float = 4.0
var hp_regen: float = 2.0
## Extra regeneration when out of combat (0 = none).
var hp_regen_ooc: float = 0.0
var armor: float = 0.0
var resist: float = 0.0
var damage_pct: float = 0.0
var speed_pct: float = 0.0
var move_speed: float = 5.0
## Damage/heal multiplier per skill (weapon or armor tier); `power` for the rest.
var power: float = 1.0
var skill_power: Dictionary[StringName, float] = {}
var auto_skill: StringName = &""

var shield: float = 0.0
var shield_until: float = 0.0
## Timed effects: {type: dot|hot|buff|slow|stun, amount, until, next_tick, interval, kind, stat, source}
var effects: Array[Dictionary] = []
var cooldowns: Dictionary[StringName, float] = {}
var casting_until: float = 0.0
## Asleep (monster with nobody around, unhurt): skipped by CombatSystem.update.
var dormant: bool = false
## Out of the world for a while (the player inside a guild seat): nobody's enemy.
var hidden: bool = false
var last_combat: float = -1.0e9
## Current enemy (selected by the player / chased by a monster).
var target: StringName = &""


func is_stunned(t: float) -> bool:
	for e in effects:
		if e["type"] == "stun" and e["until"] > t:
			return true
	return false


## Sum of active buffs on `stat` (percent).
func buff(stat: String, t: float) -> float:
	var v := 0.0
	for e in effects:
		if e["type"] == "buff" and e.get("stat") == stat and e["until"] > t:
			v += float(e["amount"])
	return v


## Movement speed multiplier (gear, buffs, slows).
func speed_mult(t: float) -> float:
	var v := speed_pct + buff("speed_pct", t)
	for e in effects:
		if e["type"] == "slow" and e["until"] > t:
			v -= float(e["amount"])
	return clampf(1.0 + v / 100.0, 0.2, 2.5)


func cooldown_left(skill: StringName, t: float) -> float:
	return maxf(0.0, cooldowns.get(skill, 0.0) - t)


func power_of(skill: StringName) -> float:
	return skill_power.get(skill, power)


func in_combat(t: float, seconds: float) -> bool:
	return t - last_combat < seconds


func hp_ratio() -> float:
	return hp / maxf(1.0, max_hp)


## Back to full health and energy, no effects (respawn).
func restore() -> void:
	alive = true
	hp = max_hp
	energy = max_energy
	shield = 0.0
	effects.clear()
	cooldowns.clear()
	casting_until = 0.0
	target = &""
