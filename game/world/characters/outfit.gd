class_name Outfit
extends RefCounted
## What a character looks like: armor type worn per visible slot (head / chest / hands / feet ->
## plate | leather | cloth) and which animation fits an action. Pure data, no nodes.
##
## Model nodes (assets/characters/player.glb, built by tools/models/gen_human.py) are matched by name:
## "<Slot>_<set>_t<N>" is one armor piece (sets: leather, plate, robe = cloth), worn from tier N up to the next
## shape of that slot ("Head_robe_t1" a cap, "_t2" a small hat, "_t3" the pointed hat), "<Slot>_<set>_x<N>" an
## extra shown at tier N only (a clasp); the colours change per tier too (CharacterModel.paint_of, D-399).
## "Body" (head, hands, feet) and "Undercloth" (shirt and trousers) are always shown, "Hair" unless something is
## worn on the head.

const SLOTS: Array[StringName] = [&"head", &"chest", &"hands", &"feet"]
const TYPES: Array[StringName] = [&"plate", &"leather", &"cloth"]
## Clips that repeat (the rest play once).
const LOOPED: Array[StringName] = [&"idle", &"walk", &"run", &"gather", &"mine", &"woodcut", &"skin", &"ride", &"ride_run"]
## Armor type of each set of pieces in the model.
const SETS: Dictionary[String, StringName] = {"leather": &"leather", "plate": &"plate", "robe": &"cloth"}
const STAFFS: Array[StringName] = [&"fire_staff", &"frost_staff", &"holy_staff", &"nature_staff"]
## Long weapons held upright in a fight while standing or moving (clips "idle_pole", "walk_pole", "run_pole"),
## not pointing ahead from a hanging hand like a lance.
const POLES: Array[StringName] = [&"fire_staff", &"frost_staff", &"holy_staff", &"nature_staff", &"spear"]
## Tools with a model in hand (assets/models/held_items.glb, tools/models/gen_held_items.py).
const HELD_TOOLS: Array[StringName] = [&"axe", &"pickaxe", &"sickle", &"skinning_knife"]
const MAX_TOOL_TIER := 6
## Tier a worn slot shows when no tier is given (monsters dressed from data).
const DEFAULT_TIER := 4
## Weapons with a model, and where each is carried outside a fight (CharacterModel.PLACES).
const CARRY: Dictionary[StringName, StringName] = {
	&"sword": &"belt_left", &"dagger": &"belt_right",
	&"battleaxe": &"back_weapon", &"hammer": &"back_weapon", &"spear": &"back_spear",
	&"bow": &"back_bow", &"crossbow": &"back_crossbow",
	&"fire_staff": &"back_spear", &"frost_staff": &"back_spear", &"holy_staff": &"back_spear", &"nature_staff": &"back_spear",
}
## Weapons held in a fight somewhere else than the right hand's tool grip (CharacterModel.PLACES).
const DRAWN: Dictionary[StringName, StringName] = {&"bow": &"left_hand_bow", &"crossbow": &"right_hand_crossbow"}
## Off-hand items with a model (gear_type): [place in a fight, outside it, while a tool is used]
## (CharacterModel.PLACES; &"" = not shown). The torch stays lit in the hand, put away only for work.
const OFFHAND: Dictionary[StringName, Array] = {
	&"shield": [&"left_forearm", &"back", &"back"],
	&"torch": [&"left_hand", &"left_hand", &""],
	&"book": [&"left_hand_flat", &"belt_back", &"belt_back"],
}


## Armor worn in `eq` (broken pieces still show).
static func from_equipment(eq: Equipment, data: GameData) -> Dictionary[StringName, StringName]:
	var out: Dictionary[StringName, StringName] = {}
	for slot in SLOTS:
		var id := eq.item_in(slot)
		var def := data.item(id) if id != &"" else null
		if def and def.armor_type in TYPES:
			out[slot] = def.armor_type
	return out


## Tier of the armor worn in `eq` per slot (Outfit.from_equipment).
static func tiers_from_equipment(eq: Equipment, data: GameData) -> Dictionary[StringName, int]:
	var out: Dictionary[StringName, int] = {}
	for slot in SLOTS:
		var id := eq.item_in(slot)
		var def := data.item(id) if id != &"" else null
		if def and def.armor_type in TYPES:
			out[slot] = clampi(def.tier, 1, MAX_TOOL_TIER)
	return out


## Tiers of a simulated player's outfit (Outfit.for_agent): its own tier, a piece now and then one lower.
static func agent_tiers(tier: int, seed_text: String, outfit: Dictionary) -> Dictionary[StringName, int]:
	var h := hash(seed_text + "#tier")
	var out: Dictionary[StringName, int] = {}
	for i in SLOTS.size():
		if outfit.has(SLOTS[i]):
			out[SLOTS[i]] = clampi(tier - (1 if (h >> (i * 2)) % 4 == 0 else 0), 1, MAX_TOOL_TIER)
	return out


## Simulated players carry no equipment: a stable look from what they do and how far they got.
static func for_agent(kind: StringName, tier: int, seed_text: String, bandit: bool = false) -> Dictionary[StringName, StringName]:
	var h := hash(seed_text)
	var main: StringName
	if bandit:
		main = &"leather"
	else:
		match kind:
			&"craft": main = &"cloth"
			&"haul": main = [&"cloth", &"leather"][h % 2]
			&"hunt": main = &"leather"
			_: main = [&"leather", &"leather", &"cloth"][h % 3]
	var out: Dictionary[StringName, StringName] = {&"chest": main, &"feet": main}
	if (h >> 3) % 3 != 0:
		out[&"hands"] = main
	if bandit or tier >= 4:
		out[&"feet"] = &"plate"
	if bandit or (tier >= 3 and (h >> 5) % 2 == 0):
		out[&"head"] = &"plate"
	if tier >= 5:
		out[&"chest"] = &"plate"
		out[&"hands"] = &"plate"
	return out


## Whether model node `node_name` is shown in `outfit` at `tiers` (slot -> tier, DEFAULT_TIER when missing);
## null for nodes that are never shown (the bare body under the clothes) or are not part of the character.
## stages: "<slot>_<set>" -> the N of the model's "_t<N>" nodes of it (CharacterModel collects them); without it
## a piece shows from its N up.
static func shows(node_name: String, outfit: Dictionary, tiers: Dictionary = {}, stages: Dictionary = {}) -> Variant:
	var p := armor_part(node_name)
	if not p.is_empty():
		if outfit.get(p[0], &"") != SETS[p[1]]:
			return false
		var tier: int = tiers.get(p[0], DEFAULT_TIER)
		if p[2] == "x":
			return p[3] == tier
		return p[3] == stage_for(tier, stages.get("%s_%s" % [p[0], p[1]], [p[3]]))
	match node_name:
		"Body", "Undercloth": return true
		"Hair": return not outfit.has(&"head")
	return null


## An armor node's name taken apart: [slot, set, "t" | "x", N] ("Head_robe_t3" -> [&"head", "robe", "t", 3]);
## [] for any other node.
static func armor_part(node_name: String) -> Array:
	var parts := node_name.to_lower().split("_")
	if parts.size() != 3 or not StringName(parts[0]) in SLOTS or not SETS.has(parts[1]):
		return []
	var tag := parts[2].left(1)
	if not (tag in ["t", "x"]) or not parts[2].substr(1).is_valid_int():
		return []
	return [StringName(parts[0]), parts[1], tag, parts[2].substr(1).to_int()]


## The shape worn at `tier` out of the shapes `stages` (the N of "_t<N>"): the highest not above it; 0 = none
## (bare hands at T1 of the robe).
static func stage_for(tier: int, stages: Array) -> int:
	var best := 0
	for s: int in stages:
		if s <= tier and s > best:
			best = s
	return best


## Whether model node `node_name` is a piece of armor (those can be tinted, see CharacterModel.set_armor_tint).
static func is_armor(node_name: String) -> bool:
	return not armor_part(node_name).is_empty()


## Work animation and tool for gathering with `tool_type` (axe | pickaxe | sickle).
static func gather_clip(tool_type: StringName) -> StringName:
	match tool_type:
		&"axe": return &"woodcut"
		&"pickaxe": return &"mine"
		&"skinning_knife": return &"skin"
	return &"gather"


## Model of the tool held while gathering with `tool_type` of `tier` ("axe_t3"; &"" = bare hands).
static func tool_node(tool_type: StringName, tier: int = 1) -> StringName:
	if tool_type in HELD_TOOLS:
		return StringName("%s_t%d" % [tool_type, clampi(tier, 1, MAX_TOOL_TIER)])
	return &""


## Model of a weapon of `weapon_type` and `tier` ("sword_t3"; &"" = no model yet).
static func weapon_node(weapon_type: StringName, tier: int = 1) -> StringName:
	if CARRY.has(weapon_type):
		return StringName("%s_t%d" % [weapon_type, clampi(tier, 1, MAX_TOOL_TIER)])
	return &""


## Where the weapon model `node` ("sword_t3") is carried when not in hand (&"" = nowhere).
static func carry_slot(node: StringName) -> StringName:
	var kind := StringName(String(node).get_slice("_t", 0))
	return CARRY.get(kind, &"")


## Off-hand model for an item of `gear_type` (shield | torch | book) and tier, or &"" when it has none.
static func offhand_node(gear_type: StringName, tier: int = 1) -> StringName:
	if OFFHAND.has(gear_type):
		return StringName("%s_t%d" % [gear_type, clampi(tier, 1, MAX_TOOL_TIER)])
	return &""


## Where the off-hand model `node` ("shield_t2") is shown: in a fight, outside it, or while working
## with a tool (&"" = hidden).
static func offhand_place(node: StringName, fighting: bool, working: bool = false) -> StringName:
	var places: Array = OFFHAND.get(StringName(String(node).get_slice("_t", 0)), [])
	if places.is_empty():
		return &""
	return places[2] if working else (places[0] if fighting else places[1])


## Where the weapon model `node` ("bow_t2") is held in a fight, or &"" for the right hand's tool grip.
static func drawn_place(node: StringName) -> StringName:
	return DRAWN.get(StringName(String(node).get_slice("_t", 0)), &"")


## Clip for using a skill with `weapon_type` (staffs cast, bows and crossbows shoot, everything else swings).
static func attack_clip(weapon_type: StringName) -> StringName:
	if weapon_type == &"bow" or weapon_type == &"crossbow":
		return weapon_type
	return &"spell" if weapon_type in STAFFS else &"attack"


## Locomotion clip for a horizontal speed in m/s.
static func move_clip(speed: float) -> StringName:
	if speed > 3.6:
		return &"run"
	if speed > 0.25:
		return &"walk"
	return &"idle"


## Whether the weapon model `node` ("spear_t3") is a long weapon held upright (POLES).
static func is_pole(node: StringName) -> bool:
	return StringName(String(node).get_slice("_t", 0)) in POLES
