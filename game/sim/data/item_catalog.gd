class_name ItemCatalog
extends RefCounted
## Items arranged for browsing: category -> subcategory (ItemDef.group) -> ids,
## sorted by tier (then armor slot). Categories in CATEGORY_ORDER first.

const CATEGORY_ORDER: Array[StringName] = [&"resource", &"refined", &"tool", &"weapon", &"offhand", &"armor", &"back", &"potion", &"mount"]
const SLOT_ORDER: Array[StringName] = [&"head", &"chest", &"hands", &"feet"]


## {category: {group: Array[StringName]}} with keys inserted in browsing order.
static func build(items: Dictionary) -> Dictionary:
	var defs: Array[ItemDef] = []
	for def: ItemDef in items.values():
		defs.append(def)
	defs.sort_custom(_before)
	var out: Dictionary = {}
	for def in defs:
		if not out.has(def.category):
			out[def.category] = {}
		var groups: Dictionary = out[def.category]
		var g := def.group()
		if not groups.has(g):
			groups[g] = [] as Array[StringName]
		(groups[g] as Array[StringName]).append(def.id)
	return out


## Tiers present in `ids` (sorted).
static func tiers_of(items: Dictionary, ids: Array[StringName]) -> Array[int]:
	var out: Array[int] = []
	for id in ids:
		var def: ItemDef = items[id]
		if not out.has(def.tier):
			out.append(def.tier)
	out.sort()
	return out


static func _before(a: ItemDef, b: ItemDef) -> bool:
	var ca := _rank(CATEGORY_ORDER, a.category)
	var cb := _rank(CATEGORY_ORDER, b.category)
	if ca != cb:
		return ca < cb
	if a.category != b.category:
		return String(a.category) < String(b.category)
	if a.group() != b.group():
		return String(a.group()) < String(b.group())
	if a.tier != b.tier:
		return a.tier < b.tier
	var sa := _rank(SLOT_ORDER, a.slot)
	var sb := _rank(SLOT_ORDER, b.slot)
	if sa != sb:
		return sa < sb
	return String(a.id) < String(b.id)


static func _rank(order: Array[StringName], key: StringName) -> int:
	var i := order.find(key)
	return i if i >= 0 else order.size()
