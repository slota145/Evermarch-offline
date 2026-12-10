class_name Loadout
extends RefCounted
## What a character can do in combat, derived from equipment: stats and the six
## skill buttons (1 = Q, 2 = W, 3 = E from the weapon; 4–6 from head, chest, feet).
## Q and W have choices per weapon type (`choices`: "sword.q" -> skill id).

const BUTTON_SLOTS: Array[StringName] = [&"q", &"w", &"e", &"head", &"chest", &"feet"]


## Stat block: max_hp, max_energy, energy_regen, hp_regen, armor, resist, damage_pct, speed_pct.
## Broken items count as not worn. `mastery` adds specialization bonuses.
static func stats(gd: GameData, eq: Equipment, mastery: Mastery = null) -> Dictionary:
	var base: Dictionary = gd.combat.get("player", {})
	var st := {
		"max_hp": float(base.get("max_hp", 1000)), "max_energy": float(base.get("max_energy", 100)),
		"energy_regen": float(base.get("energy_regen", 4.0)), "hp_regen": float(base.get("hp_regen", 2.0)),
		"armor": 0.0, "resist": 0.0, "damage_pct": 0.0, "speed_pct": 0.0,
	}
	var armor_cfg: Dictionary = gd.combat.get("armor", {})
	var gear_cfg: Dictionary = gd.combat.get("gear", {})
	for slot in [&"head", &"chest", &"hands", &"feet", &"offhand", &"back"]:
		var id := eq.usable(slot)
		if id == &"":
			continue
		var def := gd.item(id)
		var mult := tier_mult(gd, def.tier)
		var add: Dictionary
		if def.category == &"armor":
			mult *= 1.0 + armor_bonus(gd, mastery, def.armor_type)
			add = armor_cfg.get(String(def.armor_type), {}).get(String(def.slot), {})
		else:
			add = gear_cfg.get(String(def.gear_type), {})
		for k: String in add:
			var v := float(add[k])
			st[k] = float(st.get(k, 0.0)) + (v * mult if k != "speed_pct" else v)
	if mastery:
		var wt := weapon_type(gd, eq)
		if wt != &"":
			st["damage_pct"] += mastery.level(wt) * float(gd.combat.get("mastery", {}).get("weapon_damage_per_level", 0.5))
	return st


## Stat multiplier bonus of an armor type from its specialization level.
static func armor_bonus(gd: GameData, mastery: Mastery, armor_type: StringName) -> float:
	if mastery == null:
		return 0.0
	return mastery.level(armor_type) * float(gd.combat.get("mastery", {}).get("armor_bonus_per_level", 0.3)) / 100.0


static func tier_mult(gd: GameData, tier: int) -> float:
	return 1.0 + float(gd.combat.get("tier_mult", 0.3)) * (tier - 1)


static func weapon_type(gd: GameData, eq: Equipment) -> StringName:
	var id := eq.usable(&"weapon")
	return gd.item(id).weapon_type if id != &"" else &""


## Damage multiplier of the weapon (tier).
static func weapon_power(gd: GameData, eq: Equipment) -> float:
	var id := eq.usable(&"weapon")
	return tier_mult(gd, gd.item(id).tier) if id != &"" else 0.6


## Two-handed weapon type (no off-hand item with it).
static func is_two_handed(gd: GameData, weapon_type: StringName) -> bool:
	return bool(gd.combat.get("weapons", {}).get(String(weapon_type), {}).get("two_handed", false))


static func auto_skill(gd: GameData, eq: Equipment) -> StringName:
	var wt := weapon_type(gd, eq)
	if wt == &"":
		return StringName(str(gd.combat.get("unarmed", "")))
	return StringName(str(gd.combat.get("weapons", {}).get(String(wt), {}).get("auto", "")))


## Skill options for a button slot (q/w/e: from the weapon type; head/chest/feet: one).
static func options(gd: GameData, eq: Equipment, slot: StringName) -> Array[StringName]:
	var out: Array[StringName] = []
	if slot == &"q" or slot == &"w" or slot == &"e":
		var wt := weapon_type(gd, eq)
		for sid: Variant in gd.combat.get("weapons", {}).get(String(wt), {}).get(String(slot), []):
			out.append(StringName(str(sid)))
	else:
		var id := eq.usable(slot)
		if id != &"":
			var sid := StringName("%s_%s" % [gd.item(id).armor_type, slot])
			if gd.skills.has(sid):
				out.append(sid)
	return out


## The six button skills (&"" = empty button).
static func buttons(gd: GameData, eq: Equipment, choices: Dictionary) -> Array[StringName]:
	var out: Array[StringName] = []
	var wt := String(weapon_type(gd, eq))
	for slot in BUTTON_SLOTS:
		var opts := options(gd, eq, slot)
		var chosen := StringName(str(choices.get("%s.%s" % [wt, slot], "")))
		out.append(chosen if opts.has(chosen) else (opts[0] if not opts.is_empty() else &""))
	return out


## Power of a skill: weapon tier for weapon skills, armor tier for armor skills.
static func skill_power(gd: GameData, eq: Equipment, skill: SkillDef) -> float:
	if skill.slot == &"head" or skill.slot == &"chest" or skill.slot == &"feet":
		var id := eq.usable(skill.slot)
		return tier_mult(gd, gd.item(id).tier) if id != &"" else 1.0
	return weapon_power(gd, eq)
