class_name Equipment
extends RefCounted
## Worn items of a character: weapon, head, chest, feet (item ids; &"" = empty).

signal changed

const SLOTS: Array[StringName] = [&"weapon", &"head", &"chest", &"feet"]

var data: GameData
var slots: Dictionary[StringName, StringName] = {}


func _init(game_data: GameData) -> void:
	data = game_data
	for s in SLOTS:
		slots[s] = &""


func item_in(slot: StringName) -> StringName:
	return slots.get(slot, &"")


## Puts `id` on from `inv`; the previous item goes back to `inv`. Returns "" or an error key.
func equip(id: StringName, inv: Inventory) -> String:
	var def := data.item(id)
	if def == null or def.equip_slot() == &"":
		return "EQUIP_NOT_GEAR"
	if inv.count_of(id) <= 0:
		return "EQUIP_NOT_IN_BAG"
	var slot := def.equip_slot()
	inv.remove(id, 1)
	var old := slots[slot]
	if old != &"" and inv.add(old, 1) > 0:
		inv.add(id, 1) # no room for the old item: undo
		return "EQUIP_BAG_FULL"
	slots[slot] = id
	changed.emit()
	return ""


func unequip(slot: StringName, inv: Inventory) -> String:
	var old: StringName = slots.get(slot, &"")
	if old == &"":
		return ""
	if inv.add(old, 1) > 0:
		return "EQUIP_BAG_FULL"
	slots[slot] = &""
	changed.emit()
	return ""


## Puts an item on directly (start gear, dev).
func wear(id: StringName) -> void:
	var def := data.item(id)
	if def and def.equip_slot() != &"":
		slots[def.equip_slot()] = id
		changed.emit()


func total_weight() -> float:
	var w := 0.0
	for id: StringName in slots.values():
		if id != &"":
			w += data.item(id).weight
	return w


func to_dict() -> Dictionary:
	var d := {}
	for s in SLOTS:
		if slots[s] != &"":
			d[String(s)] = String(slots[s])
	return d


func load_dict(d: Dictionary) -> void:
	for s in SLOTS:
		var id := StringName(str(d.get(String(s), "")))
		slots[s] = id if data.items.has(id) else &""
	changed.emit()
