class_name SkillText
extends RefCounted
## Human-readable description of a skill from its data (localized keys).


static func describe(sk: SkillDef, power: float) -> String:
	var parts := PackedStringArray()
	for e in sk.effects:
		var amount := roundi(float(e.get("amount", 0)) * power)
		match str(e.get("type")):
			"damage":
				parts.append(TranslationServer.translate("SKT_DAMAGE_" + str(e.get("kind", "phys")).to_upper()) % amount)
			"dot":
				parts.append(TranslationServer.translate("SKT_DOT") % [amount, int(e.get("ticks", 1))])
			"heal":
				parts.append(TranslationServer.translate("SKT_HEAL") % amount)
			"hot":
				parts.append(TranslationServer.translate("SKT_HOT") % [amount, int(e.get("ticks", 1))])
			"shield":
				parts.append(TranslationServer.translate("SKT_SHIELD") % [amount, float(e.get("duration", 0))])
			"buff":
				parts.append(TranslationServer.translate("SKT_BUFF_" + str(e.get("stat", "")).to_upper()) % [int(e.get("amount", 0)), float(e.get("duration", 0))])
			"slow":
				parts.append(TranslationServer.translate("SKT_SLOW") % [int(e.get("amount", 0)), float(e.get("duration", 0))])
			"stun":
				parts.append(TranslationServer.translate("SKT_STUN") % float(e.get("duration", 0)))
			"dash":
				parts.append(TranslationServer.translate("SKT_DASH_" + str(e.get("to", "forward")).to_upper()))
			"energy":
				parts.append(TranslationServer.translate("SKT_ENERGY") % int(e.get("amount", 0)))
	var shape := TranslationServer.translate("SKT_SHAPE_" + String(sk.shape).to_upper())
	var info := PackedStringArray()
	if not shape.begins_with("SKT_"):
		info.append(shape % (sk.radius if sk.shape in [&"circle", &"self_circle"] else sk.reach))
	elif sk.reach > 0.0:
		info.append(TranslationServer.translate("SKT_RANGE") % sk.reach)
	if sk.cast_time > 0.0:
		info.append(TranslationServer.translate("SKT_CAST") % sk.cast_time)
	info.append(TranslationServer.translate("SKT_COOLDOWN") % sk.cooldown)
	if sk.cost > 0.0:
		info.append(TranslationServer.translate("SKT_COST") % int(sk.cost))
	return ", ".join(parts) + "\n" + " · ".join(info)


## What a potion does at its tier, with the shared cooldown.
static func potion(gd: GameData, def: ItemDef) -> String:
	var cfg: Dictionary = gd.combat.get("potions", {})
	var power := Loadout.tier_mult(gd, def.tier)
	var buff_power := 1.0 + float(cfg.get("buff_per_tier", 0.1)) * (def.tier - 1)
	var parts := PackedStringArray()
	for e: Dictionary in cfg.get("types", {}).get(String(def.gear_type), []):
		var amount := float(e.get("amount", 0))
		match str(e.get("type")):
			"heal":
				parts.append(TranslationServer.translate("SKT_HEAL") % roundi(amount * power))
			"hot":
				parts.append(TranslationServer.translate("SKT_HOT") % [roundi(amount * power), int(e.get("ticks", 1))])
			"energy":
				parts.append(TranslationServer.translate("SKT_ENERGY") % roundi(amount * power))
			"buff":
				parts.append(TranslationServer.translate("SKT_BUFF_" + str(e.get("stat", "")).to_upper()) % [roundi(amount * buff_power), float(e.get("duration", 0))])
			"cleanse":
				parts.append(TranslationServer.translate("SKT_CLEANSE"))
	return TranslationServer.translate("POTION_DESC") % [", ".join(parts), float(cfg.get("cooldown", 30.0))]


## Gear stats line (armor: stats; weapon: power and auto attack).
static func gear(gd: GameData, def: ItemDef) -> String:
	if def.category == &"weapon":
		var auto := StringName(str(gd.combat.get("weapons", {}).get(String(def.weapon_type), {}).get("auto", "")))
		var p := Loadout.tier_mult(gd, def.tier)
		var line := TranslationServer.translate("GEAR_POWER") % p
		if Loadout.is_two_handed(gd, def.weapon_type):
			line += " · " + TranslationServer.translate("GEAR_TWO_HANDED")
		if gd.skills.has(auto):
			line += " · " + TranslationServer.translate("GEAR_AUTO") % describe(gd.skills[auto], p).get_slice("\n", 0)
		return line
	if def.category == &"armor":
		var add: Dictionary = gd.combat.get("armor", {}).get(String(def.armor_type), {}).get(String(def.slot), {})
		var mult := Loadout.tier_mult(gd, def.tier)
		var parts := PackedStringArray()
		for k: String in add:
			var v := float(add[k]) * (mult if k != "speed_pct" else 1.0)
			parts.append(TranslationServer.translate("STAT_" + k.to_upper()) % v)
		return ", ".join(parts)
	if def.category == &"offhand" or def.category == &"back":
		var add: Dictionary = gd.combat.get("gear", {}).get(String(def.gear_type), {})
		var mult := Loadout.tier_mult(gd, def.tier)
		var parts := PackedStringArray()
		for k: String in add:
			var v := float(add[k]) * (mult if k != "speed_pct" else 1.0)
			parts.append(TranslationServer.translate("STAT_" + k.to_upper()) % v)
		if def.carry > 0.0 or def.bag_slots > 0:
			parts.append(TranslationServer.translate("GEAR_BACKPACK") % [def.carry, def.bag_slots])
		if def.category == &"offhand":
			parts.append(TranslationServer.translate("GEAR_OFFHAND_IDLE"))
		return ", ".join(parts)
	if def.category == &"mount":
		return TranslationServer.translate("GEAR_MOUNT") % [def.ride_speed, def.carry]
	return ""
