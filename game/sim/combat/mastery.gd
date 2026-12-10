class_name Mastery
extends RefCounted
## Combat specializations of one character (combat.json "mastery"): a level
## 0..max for every weapon type and armor type, raised by fame from kills.
## Levels give small bonuses (weapon: damage, armor: the piece's stats) and gate
## higher tiers (e.g. T2 needs level 10, T3 needs 30).

signal level_up(type: StringName, level: int)

var data: GameData
## Type (sword, bow, plate...) -> experience (fame).
var xp: Dictionary[StringName, float] = {}


## Every specialization: weapon types, then armor types (from combat.json).
static func types(gd: GameData) -> Array[StringName]:
	var out: Array[StringName] = []
	for k: String in gd.combat.get("weapons", {}):
		out.append(StringName(k))
	for k: String in gd.combat.get("armor", {}):
		out.append(StringName(k))
	return out


func _init(game_data: GameData) -> void:
	data = game_data


func _cfg(key: String, default: float) -> float:
	return float(data.combat.get("mastery", {}).get(key, default))


func max_level() -> int:
	return int(_cfg("max_level", 100))


## Experience needed to reach `level`.
func xp_for(level: int) -> float:
	return _cfg("xp_base", 15.0) * pow(float(level), _cfg("xp_exp", 1.6))


func level(type: StringName) -> int:
	var x: float = xp.get(type, 0.0)
	if x <= 0.0:
		return 0
	var l := floori(pow(x / _cfg("xp_base", 15.0), 1.0 / _cfg("xp_exp", 1.6)) + 0.000001)
	return clampi(l, 0, max_level())


## Progress to the next level, 0..1.
func progress(type: StringName) -> float:
	var l := level(type)
	if l >= max_level():
		return 1.0
	var a := xp_for(l)
	return clampf((float(xp.get(type, 0.0)) - a) / maxf(0.001, xp_for(l + 1) - a), 0.0, 1.0)


func add(type: StringName, amount: float) -> void:
	if type == &"" or amount <= 0.0:
		return
	var before := level(type)
	xp[type] = float(xp.get(type, 0.0)) + amount
	var after := level(type)
	if after > before:
		level_up.emit(type, after)


func set_level(type: StringName, l: int) -> void:
	xp[type] = xp_for(clampi(l, 0, max_level())) + 0.01
	level_up.emit(type, level(type))


## Weapon or armor type of an item (&"" for other items).
static func type_of(def: ItemDef) -> StringName:
	if def == null:
		return &""
	return def.weapon_type if def.weapon_type != &"" else def.armor_type


## Level a tier needs (combat.json "mastery.tier_levels").
static func required_level(gd: GameData, tier: int) -> int:
	var lv: Array = gd.combat.get("mastery", {}).get("tier_levels", [])
	return int(lv[clampi(tier, 1, lv.size()) - 1]) if not lv.is_empty() else 0


func can_use(def: ItemDef) -> bool:
	if def.category == &"mount" or def.category == &"offhand" or def.category == &"back":
		return true # no specialization: the price is the barrier
	return level(type_of(def)) >= required_level(data, def.tier)


## Kill fame for a monster of `tier` with base `fame`.
static func kill_fame(gd: GameData, fame: float, tier: int) -> float:
	var tf: Array = gd.combat.get("mastery", {}).get("tier_fame", [1, 2.5, 6])
	return fame * float(tf[clampi(tier, 1, tf.size()) - 1])


## Shares fame from a kill: the weapon type gets all of it, each worn armor
## type a part (combat.json "armor_xp_share" per piece).
func award(eq: Equipment, fame: float) -> void:
	var w := eq.usable(&"weapon")
	if w != &"":
		add(data.item(w).weapon_type, fame)
	var share := _cfg("armor_xp_share", 0.34)
	for slot in [&"head", &"chest", &"feet"]:
		var id := eq.usable(slot)
		if id != &"":
			add(data.item(id).armor_type, fame * share)


func to_dict() -> Dictionary:
	var d := {}
	for k: StringName in xp:
		d[String(k)] = snappedf(xp[k], 0.01)
	return d


func load_dict(d: Dictionary) -> void:
	xp.clear()
	for k: String in d:
		xp[StringName(k)] = maxf(0.0, float(d[k]))
