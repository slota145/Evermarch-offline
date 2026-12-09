class_name GameData
extends RefCounted
## All static game definitions. Built from plain dictionaries (JSON) so it can be
## loaded headless and in tests. Use validate() after loading.

const DATA_DIR := "res://data"

var items: Dictionary[StringName, ItemDef] = {}
var recipes: Dictionary[StringName, RecipeDef] = {}
var nodes: Dictionary[StringName, NodeDef] = {}
var rules: Dictionary = {}
var cities: Dictionary[StringName, CityDef] = {}
## Simulated players settings (data/agents.json).
var agents: Dictionary = {}


static func load_from_dir(dir: String = DATA_DIR) -> GameData:
	return from_dicts(
		_read_json(dir.path_join("items.json")),
		_read_json(dir.path_join("recipes.json")),
		_read_json(dir.path_join("resource_nodes.json")),
		_read_json(dir.path_join("rules.json")),
		_read_json(dir.path_join("cities.json")),
		_read_json(dir.path_join("agents.json")),
	)


static func from_dicts(item_list: Variant, recipe_list: Variant, node_list: Variant, rules_dict: Variant, city_list: Variant = [], agent_dict: Variant = {}) -> GameData:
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
			var c := CityDef.from_dict(d)
			gd.cities[c.id] = c
	if agent_dict is Dictionary:
		gd.agents = agent_dict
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
			if st != &"market" and not st in get_stations():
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
	for p: Dictionary in agents.get("professions", []):
		if p.get("kind") == "craft" and not StringName(str(p.get("station", ""))) in get_stations():
			errors.append("profession %s uses unknown station %s" % [p.get("id"), p.get("station")])
		if p.get("kind") == "gather" and nodes_by_shape(StringName(str(p.get("node_shape", "")))).is_empty():
			errors.append("profession %s gathers unknown node shape %s" % [p.get("id"), p.get("node_shape")])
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
