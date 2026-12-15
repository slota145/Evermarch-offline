class_name GameData
extends RefCounted
## All static game definitions. Built from plain dictionaries (JSON) so it can be
## loaded headless and in tests. Use validate() after loading.

const DATA_DIR := "res://data"
## Highest item / sector / monster tier.
const MAX_TIER := 6


## Ids in alphabetical order (sorting StringNames directly isn't alphabetical).
static func sorted_ids(keys: Array) -> Array[StringName]:
	var names: Array[String] = []
	for k: Variant in keys:
		names.append(str(k))
	names.sort()
	var out: Array[StringName] = []
	for n in names:
		out.append(StringName(n))
	return out

var items: Dictionary[StringName, ItemDef] = {}
var recipes: Dictionary[StringName, RecipeDef] = {}
var nodes: Dictionary[StringName, NodeDef] = {}
var rules: Dictionary = {}
var cities: Dictionary[StringName, CityDef] = {}
## City buildings that are not crafting stations.
const CITY_SERVICES: Array[StringName] = [&"market", &"bank", &"notice_board"]
## Simulated players settings (data/agents.json).
var agents: Dictionary = {}
## Combat settings (data/combat.json): player base stats, weapon skill sets, armor stats.
var combat: Dictionary = {}
var skills: Dictionary[StringName, SkillDef] = {}
var monsters: Dictionary[StringName, MonsterDef] = {}
## Open world layout (data/world.json): sectors, biomes, terrain, roads.
var world: Dictionary = {}
## City growth projects (data/town_buildings.json).
var town_buildings: Dictionary = {}
## City contracts on the notice boards (data/contracts.json).
var contracts: Dictionary = {}
## Guild rules and the simulated guilds (data/guilds.json).
var guilds: Dictionary = {}
## Guild seats: entrance, fast travel, buildings (data/guild_buildings.json).
var guild_buildings: Dictionary = {}
## Looks of the world (data/visuals.json): time of day, fog, grass, wind.
var visuals: Dictionary = {}
## Armour colours per tier (data/armor_tiers.json, written by tools/models/gen_human.py; D-399).
var armor_tiers: Dictionary = {}


static func load_from_dir(dir: String = DATA_DIR) -> GameData:
	var gd := from_dicts(
		_read_json(dir.path_join("items.json")),
		_read_json(dir.path_join("recipes.json")),
		_read_json(dir.path_join("resource_nodes.json")),
		_read_json(dir.path_join("rules.json")),
		_read_json(dir.path_join("cities.json")),
		_read_json(dir.path_join("agents.json")),
		_read_json(dir.path_join("combat.json")),
		_read_json(dir.path_join("town_layouts.json")),
	)
	var w: Variant = _read_json(dir.path_join("world.json"))
	if w is Dictionary:
		gd.world = w
	var tb: Variant = _read_json(dir.path_join("town_buildings.json"))
	if tb is Dictionary:
		gd.town_buildings = tb
	var vis: Variant = _read_json(dir.path_join("visuals.json"))
	if vis is Dictionary:
		gd.visuals = vis
	var at: Variant = _read_json(dir.path_join("armor_tiers.json"))
	if at is Dictionary:
		gd.armor_tiers = at
	var ct: Variant = _read_json(dir.path_join("contracts.json"))
	if ct is Dictionary:
		gd.contracts = ct
	var gl: Variant = _read_json(dir.path_join("guilds.json"))
	if gl is Dictionary:
		gd.guilds = gl
	var gb: Variant = _read_json(dir.path_join("guild_buildings.json"))
	if gb is Dictionary:
		gd.guild_buildings = gb
	return gd


static func from_dicts(item_list: Variant, recipe_list: Variant, node_list: Variant, rules_dict: Variant, city_list: Variant = [], agent_dict: Variant = {}, combat_dict: Variant = {}, layout_dict: Variant = {}) -> GameData:
	var gd := GameData.new()
	if item_list is Array:
		for d: Dictionary in item_list:
			var it := ItemDef.from_dict(d)
			gd.items[it.id] = it
	if recipe_list is Array:
		for d: Dictionary in recipe_list:
			var r := RecipeDef.from_dict(d)
			gd.recipes[r.id] = r
	if node_list is Array:
		for d: Dictionary in node_list:
			var n := NodeDef.from_dict(d)
			gd.nodes[n.id] = n
	if rules_dict is Dictionary:
		gd.rules = rules_dict
	if city_list is Array:
		for d: Dictionary in city_list:
			var c := CityDef.from_dict(d, layout_dict if layout_dict is Dictionary else {})
			gd.cities[c.id] = c
	if agent_dict is Dictionary:
		gd.agents = agent_dict
	if combat_dict is Dictionary:
		gd.combat = combat_dict
		for d: Dictionary in combat_dict.get("skills", []):
			var sk := SkillDef.from_dict(d)
			gd.skills[sk.id] = sk
		for d: Dictionary in combat_dict.get("monsters", []):
			var m := MonsterDef.from_dict(d)
			gd.monsters[m.id] = m
	return gd


## Returns a list of human-readable problems (empty = OK).
func validate() -> PackedStringArray:
	var errors := PackedStringArray()
	if items.is_empty():
		errors.append("no items loaded")
	for r: RecipeDef in recipes.values():
		if r.outputs.is_empty():
			errors.append("recipe %s has no outputs" % r.id)
		for id: StringName in r.inputs.keys() + r.outputs.keys():
			if not items.has(id):
				errors.append("recipe %s references unknown item %s" % [r.id, id])
		if not r.station in get_stations():
			errors.append("recipe %s uses unknown station %s" % [r.id, r.station])
	for n: NodeDef in nodes.values():
		if not items.has(n.item):
			errors.append("node %s yields unknown item %s" % [n.id, n.item])
	for e: Dictionary in rules.get("start_kit", []):
		if not items.has(StringName(e.get("item", ""))):
			errors.append("start kit has unknown item %s" % e.get("item"))
	for c: CityDef in cities.values():
		for st: StringName in c.stations:
			if not st in CITY_SERVICES and not st in get_stations():
				errors.append("city %s has unknown station %s" % [c.id, st])
		for id: StringName in c.shop:
			if not items.has(id):
				errors.append("city %s shop sells unknown item %s" % [c.id, id])
		for id: StringName in c.demand_per_day:
			if not items.has(id):
				errors.append("city %s demands unknown item %s" % [c.id, id])
		for key: String in c.price_mod:
			if not items.has(StringName(key)) and not _has_category(StringName(key)):
				errors.append("city %s price_mod references unknown item/category %s" % [c.id, key])
	errors.append_array(_validate_combat())
	for p: Dictionary in town_buildings.get("projects", []):
		for id: String in p.get("cost", {}):
			if not items.has(StringName(id)):
				errors.append("project %s needs unknown item %s" % [p.get("id"), id])
		for c: CityDef in cities.values():
			if not c.lots.is_empty() and c.lots.filter(func(l: Dictionary) -> bool: return String(l["plot"]) == str(p.get("plot"))).is_empty():
				errors.append("project %s: city %s has no plot %s" % [p.get("id"), c.id, p.get("plot")])
	var up: Dictionary = town_buildings.get("upgrades", {})
	for lvl: String in up.get("levels", {}):
		for id: String in up["levels"][lvl].get("cost", {}):
			if not items.has(StringName(id)):
				errors.append("upgrade level %s needs unknown item %s" % [lvl, id])
	for st: Variant in up.get("stations", []):
		if not StringName(str(st)) in get_stations():
			errors.append("upgrade of unknown station %s" % st)
	for p: Dictionary in agents.get("professions", []):
		if p.get("kind") == "craft" and not StringName(str(p.get("station", ""))) in get_stations():
			errors.append("profession %s uses unknown station %s" % [p.get("id"), p.get("station")])
		if p.get("kind") == "gather" and nodes_by_shape(StringName(str(p.get("node_shape", "")))).is_empty():
			errors.append("profession %s gathers unknown node shape %s" % [p.get("id"), p.get("node_shape")])
	return errors


func _validate_combat() -> PackedStringArray:
	var errors := PackedStringArray()
	if combat.is_empty():
		return errors
	for wtype: String in combat.get("weapons", {}):
		var wset: Dictionary = combat["weapons"][wtype]
		var ids: Array = [wset.get("auto", "")] + wset.get("q", []) + wset.get("w", []) + wset.get("e", [])
		for sid: Variant in ids:
			if not skills.has(StringName(str(sid))):
				errors.append("weapon %s uses unknown skill %s" % [wtype, sid])
	for it: ItemDef in items.values():
		if (it.category == &"offhand" or it.category == &"back") and not combat.get("gear", {}).has(String(it.gear_type)):
			errors.append("%s has no gear stats for %s" % [it.id, it.gear_type])
		if it.category == &"weapon" and not combat.get("weapons", {}).has(String(it.weapon_type)):
			errors.append("weapon %s has unknown type %s" % [it.id, it.weapon_type])
		if it.category == &"armor":
			if not combat.get("armor", {}).get(String(it.armor_type), {}).has(String(it.slot)):
				errors.append("armor %s has no stats for %s/%s" % [it.id, it.armor_type, it.slot])
			if Loadout.BUTTON_SLOTS.has(it.slot) and not skills.has(StringName("%s_%s" % [it.armor_type, it.slot])):
				errors.append("armor %s has no skill %s_%s" % [it.id, it.armor_type, it.slot])
	var fx_types := ["slash", "projectile", "burst", "beam", "aura", "dash"]
	for sk: SkillDef in skills.values():
		if not sk.fx.is_empty() and not fx_types.has(str(sk.fx.get("type", ""))):
			errors.append("skill %s has unknown fx type %s" % [sk.id, sk.fx.get("type")])
	for m: MonsterDef in monsters.values():
		for sid in [m.auto_skill, m.special_skill]:
			if sid != &"" and not skills.has(sid):
				errors.append("monster %s uses unknown skill %s" % [m.id, sid])
		for l: Dictionary in m.loot:
			for t in range(1, 4):
				if not items.has(StringName("%s_t%d" % [l["item"], t])):
					errors.append("monster %s drops unknown item %s_t%d" % [m.id, l["item"], t])
	for c: CityDef in cities.values():
		for camp in c.camps:
			if not monsters.has(camp["monster"]):
				errors.append("city %s camp has unknown monster %s" % [c.id, camp["monster"]])
	for id: Variant in combat.get("start_gear", []):
		var it := item(StringName(str(id)))
		if it == null or it.equip_slot() == &"":
			errors.append("start gear %s is not equippable" % id)
	return errors


## Node types of one shape (tree / rock / ore), any tier.
func nodes_by_shape(shape: StringName) -> Array[NodeDef]:
	var out: Array[NodeDef] = []
	for n: NodeDef in nodes.values():
		if n.shape == shape:
			out.append(n)
	return out


func _has_category(cat: StringName) -> bool:
	for it: ItemDef in items.values():
		if it.category == cat:
			return true
	return false


## Market settings (rules.json "market"), with `npc` sub-dictionary.
func market_rules() -> Dictionary:
	return rules.get("market", {})


func item(id: StringName) -> ItemDef:
	return items.get(id)


func get_stations() -> Array[StringName]:
	var result: Array[StringName] = []
	for s: String in rules.get("stations", []):
		result.append(StringName(s))
	return result


func recipes_for_station(station: StringName) -> Array[RecipeDef]:
	var result: Array[RecipeDef] = []
	for r: RecipeDef in recipes.values():
		if r.station == station:
			result.append(r)
	return result


func rule_float(key: String, default: float) -> float:
	return float(rules.get(key, default))


func rule_int(key: String, default: int) -> int:
	return int(rules.get(key, default))


static func _read_json(path: String) -> Variant:
	if not FileAccess.file_exists(path):
		push_error("Missing data file: %s" % path)
		return null
	var json := JSON.new()
	if json.parse(FileAccess.get_file_as_string(path)) != OK:
		push_error("JSON error in %s line %d: %s" % [path, json.get_error_line(), json.get_error_message()])
		return null
	return json.data
