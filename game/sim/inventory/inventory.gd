class_name Inventory
extends RefCounted
## Slot-based bag. Each slot is {} (empty) or {"id": StringName, "count": int}.
## Weight capacity is soft: you can exceed it, but movement slows (see load_ratio()).
## Pure logic; needs GameData only for stack sizes and weights.

signal changed

var data: GameData
var slots: Array[Dictionary] = []
var capacity: float = 100.0 # kg
## Extra capacity from a mount (not saved: it follows the equipped mount).
var bonus_capacity: float = 0.0


func _init(game_data: GameData, slot_count: int = 30, capacity_kg: float = 100.0) -> void:
	data = game_data
	capacity = capacity_kg
	slots.resize(slot_count)
	for i in slot_count:
		slots[i] = {}


## Adds items, filling existing stacks first. Returns how many did NOT fit.
func add(id: StringName, count: int) -> int:
	var def := data.item(id)
	if def == null or count <= 0:
		return count
	var left := count
	for slot in slots:
		if left == 0:
			break
		if not slot.is_empty() and slot["id"] == id and slot["count"] < def.max_stack:
			var put := mini(left, def.max_stack - int(slot["count"]))
			slot["count"] += put
			left -= put
	for i in slots.size():
		if left == 0:
			break
		if slots[i].is_empty():
			var put := mini(left, def.max_stack)
			slots[i] = {"id": id, "count": put}
			left -= put
	if left != count:
		changed.emit()
	return left


## How many of `id` would fit right now (ignores weight).
func space_for(id: StringName) -> int:
	var def := data.item(id)
	if def == null:
		return 0
	var space := 0
	for slot in slots:
		if slot.is_empty():
			space += def.max_stack
		elif slot["id"] == id:
			space += def.max_stack - int(slot["count"])
	return space


## Removes up to `count`; returns how many were actually removed.
func remove(id: StringName, count: int) -> int:
	var left := count
	for i in range(slots.size() - 1, -1, -1):
		if left == 0:
			break
		var slot := slots[i]
		if slot.is_empty() or slot["id"] != id:
			continue
		var take := mini(left, int(slot["count"]))
		slot["count"] -= take
		left -= take
		if slot["count"] <= 0:
			slots[i] = {}
	if left != count:
		changed.emit()
	return count - left


func count_of(id: StringName) -> int:
	var n := 0
	for slot in slots:
		if not slot.is_empty() and slot["id"] == id:
			n += int(slot["count"])
	return n


func has_all(items: Dictionary[StringName, int], multiplier: int = 1) -> bool:
	for id: StringName in items:
		if count_of(id) < items[id] * multiplier:
			return false
	return true


func total_weight() -> float:
	var w := 0.0
	for slot in slots:
		if not slot.is_empty():
			var def := data.item(slot["id"])
			if def:
				w += def.weight * int(slot["count"])
	return w


## 0 = empty, 1 = at capacity, >1 = overloaded.
func total_capacity() -> float:
	return capacity + bonus_capacity


func load_ratio() -> float:
	var cap := total_capacity()
	return total_weight() / cap if cap > 0.0 else 0.0


## Movement speed multiplier from carried weight: full speed up to capacity,
## then linearly slower down to 30% at 150% load.
func speed_multiplier() -> float:
	var r := load_ratio()
	if r <= 1.0:
		return 1.0
	return clampf(1.0 - (r - 1.0) * 1.4, 0.3, 1.0)


func used_slots() -> int:
	var n := 0
	for slot in slots:
		if not slot.is_empty():
			n += 1
	return n


func clear() -> void:
	for i in slots.size():
		slots[i] = {}
	changed.emit()


func to_dict() -> Dictionary:
	var out: Array = []
	for slot in slots:
		out.append({} if slot.is_empty() else {"id": String(slot["id"]), "count": slot["count"]})
	return {"capacity": capacity, "slots": out}


## Unknown item ids (e.g. removed from data) are dropped.
func load_dict(d: Dictionary) -> void:
	capacity = float(d.get("capacity", capacity))
	var saved: Array = d.get("slots", [])
	for i in slots.size():
		slots[i] = {}
		if i < saved.size() and saved[i] is Dictionary and not saved[i].is_empty():
			var id := StringName(saved[i].get("id", ""))
			var c := int(saved[i].get("count", 0))
			if data.items.has(id) and c > 0:
				slots[i] = {"id": id, "count": mini(c, data.item(id).max_stack)}
	changed.emit()
