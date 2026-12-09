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


static func from_dict(d: Dictionary) -> ItemDef:
	var def := ItemDef.new()
	def.id = StringName(d["id"])
	def.category = StringName(d.get("category", "resource"))
	def.tier = int(d.get("tier", 1))
	def.weight = float(d.get("weight", 0.0))
	def.max_stack = maxi(1, int(d.get("max_stack", 1)))
	def.tool_type = StringName(d.get("tool_type", ""))
	def.value = maxi(1, int(d.get("value", 1)))
	return def


## Translation key of the display name, e.g. ITEM_LOG_T1.
func name_key() -> String:
	return "ITEM_" + String(id).to_upper()
