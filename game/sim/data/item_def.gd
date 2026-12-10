class_name ItemDef
extends RefCounted
## Static definition of an item type (loaded from data/items.json).

var id: StringName
var category: StringName # resource | refined | tool | ...
var tier: int = 1
var weight: float = 0.0 # kg per unit
var max_stack: int = 1
var tool_type: StringName = &"" # for tools: axe | pickaxe
var value: int = 1 # base market value in silver (cities and traders move prices around it)
var weapon_type: StringName = &"" # weapons: types in combat.json "weapons" (sword, bow, dagger, hammer...)
var armor_type: StringName = &"" # armor: plate | leather | cloth
var slot: StringName = &"" # armor: head | chest | feet
var mount_type: StringName = &"" # mounts: horse | ox
var ride_speed: float = 1.0 # mounts: movement multiplier while riding
var carry: float = 0.0 # mounts, backpacks: extra carrying capacity (kg) while in their slot
var gear_type: StringName = &"" # off-hand: shield | book | torch; back: cape | backpack
var bag_slots: int = 0 # backpacks: extra bag slots


static func from_dict(d: Dictionary) -> ItemDef:
	var def := ItemDef.new()
	def.id = StringName(d["id"])
	def.category = StringName(d.get("category", "resource"))
	def.tier = int(d.get("tier", 1))
	def.weight = float(d.get("weight", 0.0))
	def.max_stack = maxi(1, int(d.get("max_stack", 1)))
	def.tool_type = StringName(d.get("tool_type", ""))
	def.value = maxi(1, int(d.get("value", 1)))
	def.weapon_type = StringName(d.get("weapon_type", ""))
	def.armor_type = StringName(d.get("armor_type", ""))
	def.slot = StringName(d.get("slot", ""))
	def.mount_type = StringName(d.get("mount_type", ""))
	def.ride_speed = float(d.get("ride_speed", 1.0))
	def.carry = float(d.get("carry", 0.0))
	def.gear_type = StringName(d.get("gear_type", ""))
	def.bag_slots = int(d.get("bag_slots", 0))
	return def


## Subcategory inside the category (for browsing): armor type, weapon type, tool
## type, otherwise the item family (id without the `_t<N>` tier suffix).
func group() -> StringName:
	match category:
		&"armor":
			if armor_type != &"":
				return armor_type
		&"weapon":
			if weapon_type != &"":
				return weapon_type
		&"tool":
			if tool_type != &"":
				return tool_type
		&"mount":
			if mount_type != &"":
				return mount_type
		&"offhand", &"back":
			if gear_type != &"":
				return gear_type
	var s := String(id)
	var cut := s.rfind("_t")
	if cut > 0 and s.substr(cut + 2).is_valid_int():
		return StringName(s.substr(0, cut))
	return id


## Equipment slot this item goes to (weapon | offhand | head | chest | hands | feet | back | mount), or &"" if none.
func equip_slot() -> StringName:
	if category == &"weapon":
		return &"weapon"
	if category == &"mount" or category == &"offhand" or category == &"back":
		return category
	if category == &"armor":
		return slot
	return &""


## Translation key of the display name, e.g. ITEM_LOG_T1.
func name_key() -> String:
	return "ITEM_" + String(id).to_upper()
