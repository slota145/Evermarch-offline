class_name SkillDef
extends RefCounted
## A combat skill (data/combat.json "skills"). Shapes:
## target (one enemy in range), self, self_circle (around the caster), circle (at a
## point in range), cone (in front of the caster), line (rectangle from the caster).
## `cast_time` > 0 = the hit lands after a delay, shown on the ground as a telegraph.
## Effects: damage, dot, heal, hot, shield, buff, slow, stun, dash, energy.

var id: StringName
var slot: StringName # auto | q | w | e | head | chest | feet | special (monsters)
var cooldown: float = 1.0
var cost: float = 0.0
var shape: StringName = &"target"
var reach: float = 0.0
var radius: float = 0.0
var angle: float = 90.0 # cone, degrees
var width: float = 2.0 # line
var cast_time: float = 0.0
var effects: Array[Dictionary] = []
## Visual effect (presentation only): {type: slash|projectile|burst|beam|aura|dash, color,
## size, pre (fall|rain: shown during the cast), ...}. See SkillFx.
var fx: Dictionary = {}


static func from_dict(d: Dictionary) -> SkillDef:
	var s := SkillDef.new()
	s.id = StringName(str(d["id"]))
	s.slot = StringName(str(d.get("slot", "q")))
	s.cooldown = float(d.get("cooldown", 1.0))
	s.cost = float(d.get("cost", 0.0))
	s.shape = StringName(str(d.get("shape", "target")))
	s.reach = float(d.get("range", 0.0))
	s.radius = float(d.get("radius", 0.0))
	s.angle = float(d.get("angle", 90.0))
	s.width = float(d.get("width", 2.0))
	s.cast_time = float(d.get("cast", 0.0))
	s.effects.assign(d.get("effects", []))
	s.fx = d.get("fx", {})
	return s


## Needs an enemy target (or aims at one).
func needs_target() -> bool:
	return shape == &"target" and _hits_enemies()


## Aimed at a point or direction (circle / cone / line).
func is_aimed() -> bool:
	return shape == &"circle" or shape == &"cone" or shape == &"line"


func _hits_enemies() -> bool:
	for e in effects:
		if e.get("type") in ["damage", "dot", "slow", "stun"]:
			return true
	return false


## Translation key of the display name.
func name_key() -> String:
	return "SKILL_" + String(id).to_upper()
