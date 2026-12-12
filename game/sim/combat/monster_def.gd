class_name MonsterDef
extends RefCounted
## Monster type (data/combat.json "monsters"); stats are for tier 1 and scale with
## the camp tier (combat.json "monster_tier").

var id: StringName
var hp: float = 300.0
var armor: float = 0.0
var resist: float = 0.0
var speed: float = 4.5
var aggro: float = 8.0
var leash: float = 20.0
var wander: float = 4.0
var auto_skill: StringName
var special_skill: StringName
var respawn: float = 60.0
var shape: StringName = &"wolf"
var color: Color = Color.GRAY
## [{item (without _tN), min, max, skin}]; `skin`: stays on the carcass until someone skins it
## with a knife (D-345), the rest goes straight to the killer.
var loot: Array[Dictionary] = []
## Seconds to skin it with a knife of its tier (0 = nothing to skin).
var skin_time: float = 0.0
var silver_min: int = 0
var silver_max: int = 0
## Specialization experience for killing it (tier 1; scaled by tier).
var fame: float = 10.0
## Game animal: never attacks, runs away from whoever hurts it (inside its leash).
var flee: bool = false
## Lowest camp tier it appears at (world camps).
var min_tier: int = 1


static func from_dict(d: Dictionary) -> MonsterDef:
	var m := MonsterDef.new()
	m.id = StringName(str(d["id"]))
	m.hp = float(d.get("hp", 300))
	m.armor = float(d.get("armor", 0))
	m.resist = float(d.get("resist", 0))
	m.speed = float(d.get("speed", 4.5))
	m.aggro = float(d.get("aggro", 8.0))
	m.leash = float(d.get("leash", 20.0))
	m.wander = float(d.get("wander", 4.0))
	m.auto_skill = StringName(str(d.get("auto", "")))
	m.special_skill = StringName(str(d.get("special", "")))
	m.respawn = float(d.get("respawn", 60.0))
	m.shape = StringName(str(d.get("shape", "wolf")))
	m.color = Color(str(d.get("color", "808080")))
	m.loot.assign(d.get("loot", []))
	m.skin_time = float(d.get("skin_time", 0.0))
	var s: Array = d.get("silver", [0, 0])
	m.silver_min = int(s[0])
	m.silver_max = int(s[1]) if s.size() > 1 else int(s[0])
	m.fame = float(d.get("fame", 10.0))
	m.flee = bool(d.get("flee", false))
	m.min_tier = int(d.get("min_tier", 1))
	return m


func name_key() -> String:
	return "MONSTER_" + String(id).to_upper()
