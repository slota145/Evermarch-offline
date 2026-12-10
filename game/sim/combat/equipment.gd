class_name Equipment
extends RefCounted
## Worn items of a character: weapon, off-hand, head, chest, hands, feet, back, mount (item ids; &"" = empty),
## with durability (0..100 %) per worn item. A broken item (0 %) gives nothing
## until repaired. Items in the bag carry no state of their own, so the wear of a
## damaged item taken off is remembered per item id (`bag_wear`) and comes back
## when it is put on again.

signal changed

const SLOTS: Array[StringName] = [&"weapon", &"offhand", &"head", &"chest", &"hands", &"feet", &"back", &"mount"]
const FULL := 100.0

var data: GameData
var slots: Dictionary[StringName, StringName] = {}
var durability: Dictionary[StringName, float] = {}
## Damaged items in the bag: item id -> durability of that copy.
var bag_wear: Dictionary[StringName, float] = {}
## Two quick slots for potions (item ids; drunk from the bag, the slot only points at the kind).
var potions: Array[StringName] = [&"", &""]
## Specializations that gate higher tiers (null = no requirements).
var mastery: Mastery


func _init(game_data: GameData) -> void:
	data = game_data
	for s in SLOTS:
		slots[s] = &""
		durability[s] = FULL


func item_in(slot: StringName) -> StringName:
	return slots.get(slot, &"")


## Worn item that still works (not broken), else &"". An off-hand item does
## nothing next to a two-handed weapon.
func usable(slot: StringName) -> StringName:
	if slot == &"offhand" and _two_handed_weapon():
		return &""
	return item_in(slot) if durability.get(slot, FULL) > 0.0 else &""


func _two_handed_weapon() -> bool:
	var w := item_in(&"weapon")
	return w != &"" and Loadout.is_two_handed(data, data.item(w).weapon_type)


func durability_of(slot: StringName) -> float:
	return durability.get(slot, FULL) if item_in(slot) != &"" else FULL


## Puts `id` on from `inv`; the previous item goes back to `inv`. Returns "" or an error key.
func equip(id: StringName, inv: Inventory) -> String:
	var def := data.item(id)
	if def == null or def.equip_slot() == &"":
		return "EQUIP_NOT_GEAR"
	if inv.count_of(id) <= 0:
		return "EQUIP_NOT_IN_BAG"
	if mastery and not mastery.can_use(def):
		return "EQUIP_MASTERY"
	var slot := def.equip_slot()
	if slot == &"offhand" and _two_handed_weapon():
		return "EQUIP_TWO_HANDED"
	if slot == &"back":
		# The bag must still fit everything with the new back item's slots.
		var needed := inv.used_slots() - 1 + (1 if slots[slot] != &"" else 0)
		if needed > inv.base_slots + def.bag_slots:
			return "EQUIP_BAG_FULL"
	var off_out := slot == &"weapon" and Loadout.is_two_handed(data, def.weapon_type) and slots[&"offhand"] != &""
	if off_out and inv.space_for(slots[&"offhand"]) <= 0 and inv.used_slots() >= inv.slots.size():
		return "EQUIP_BAG_FULL"
	inv.remove(id, 1)
	var old := slots[slot]
	if old != &"" and inv.add(old, 1) > 0:
		inv.add(id, 1) # no room for the old item: undo
		return "EQUIP_BAG_FULL"
	var old_dur: float = durability[slot]
	durability[slot] = bag_wear.get(id, FULL) # a damaged copy is used first
	bag_wear.erase(id)
	if old != &"":
		_remember(old, old_dur)
	slots[slot] = id
	if off_out:
		var off := slots[&"offhand"]
		if inv.add(off, 1) == 0: # a two-handed weapon needs both hands
			_remember(off, durability[&"offhand"])
			slots[&"offhand"] = &""
			durability[&"offhand"] = FULL
	changed.emit()
	return ""


func unequip(slot: StringName, inv: Inventory) -> String:
	var old: StringName = slots.get(slot, &"")
	if old == &"":
		return ""
	if slot == &"back" and inv.used_slots() + 1 > inv.base_slots:
		return "EQUIP_BAG_FULL" # the backpack's extra slots are in use
	if inv.add(old, 1) > 0:
		return "EQUIP_BAG_FULL"
	_remember(old, durability[slot])
	slots[slot] = &""
	durability[slot] = FULL
	changed.emit()
	return ""


func _remember(id: StringName, dur: float) -> void:
	if dur < FULL:
		bag_wear[id] = minf(dur, bag_wear.get(id, FULL))


## Forgets wear of items no longer in the bag (sold, dropped).
func prune(inv: Inventory) -> void:
	for id: StringName in bag_wear.keys():
		if inv.count_of(id) <= 0:
			bag_wear.erase(id)


## Points quick slot `index` (0/1) at a potion kind (&"" clears it).
func set_potion(index: int, id: StringName) -> String:
	if index < 0 or index >= potions.size():
		return "EQUIP_NOT_GEAR"
	if id != &"" and (data.item(id) == null or data.item(id).category != &"potion"):
		return "EQUIP_NOT_GEAR"
	for i in potions.size(): # one kind sits in one slot
		if potions[i] == id:
			potions[i] = &""
	potions[index] = id
	changed.emit()
	return ""


## The item in `slot` is gone for good (e.g. a mount lost on death). Returns its id.
func lose(slot: StringName) -> StringName:
	var old := item_in(slot)
	if old != &"":
		slots[slot] = &""
		durability[slot] = FULL
		changed.emit()
	return old


## Puts an item on directly (start gear, dev).
func wear(id: StringName) -> void:
	var def := data.item(id)
	if def and def.equip_slot() != &"":
		if def.category == &"weapon" and Loadout.is_two_handed(data, def.weapon_type):
			slots[&"offhand"] = &""
		slots[def.equip_slot()] = id
		durability[def.equip_slot()] = FULL
		changed.emit()


## Every worn item loses `points` of durability (death).
func damage_all(points: float) -> void:
	if points <= 0.0:
		return
	for s in SLOTS:
		if slots[s] != &"":
			durability[s] = maxf(0.0, durability[s] - points)
	changed.emit()


func set_all_durability(v: float) -> void:
	for s in SLOTS:
		durability[s] = clampf(v, 0.0, FULL)
	changed.emit()


## Silver to repair one worn item (cost grows with missing durability and value).
func repair_cost(slot: StringName) -> int:
	var id := item_in(slot)
	if id == &"" or durability[slot] >= FULL:
		return 0
	var rate := float(data.combat.get("repair", {}).get("cost_rate", 0.3))
	return maxi(1, ceili(data.item(id).value * rate * (FULL - durability[slot]) / FULL))


func repair_cost_all() -> int:
	var c := 0
	for s in SLOTS:
		c += repair_cost(s)
	return c


func repair_all() -> void:
	for s in SLOTS:
		durability[s] = FULL
	changed.emit()


func needs_repair() -> bool:
	return repair_cost_all() > 0


## The mount in the mount slot (usable), or null.
func mount_def() -> ItemDef:
	var id := usable(&"mount")
	return data.item(id) if id != &"" else null


## Extra carrying capacity from the mount and a backpack (kg).
func carry_bonus() -> float:
	var kg := 0.0
	for slot in [&"mount", &"back"]:
		var id := usable(slot)
		if id != &"":
			kg += data.item(id).carry
	return kg


## Extra bag slots from a backpack (even a broken one keeps its pockets).
func bag_slot_bonus() -> int:
	var id := item_in(&"back")
	return data.item(id).bag_slots if id != &"" else 0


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
	if potions.any(func(p: StringName) -> bool: return p != &""):
		d["potions"] = [String(potions[0]), String(potions[1])]
	return d


func load_dict(d: Dictionary) -> void:
	for s in SLOTS:
		var id := StringName(str(d.get(String(s), "")))
		slots[s] = id if data.items.has(id) else &""
	var saved: Array = d.get("potions", [])
	for i in potions.size():
		var pid := StringName(str(saved[i])) if i < saved.size() else &""
		potions[i] = pid if data.items.has(pid) and data.item(pid).category == &"potion" else &""
	changed.emit()


## Durability and bag wear: {"worn": {slot: pct}, "bag": {item: pct}}.
func wear_to_dict() -> Dictionary:
	var worn := {}
	for s in SLOTS:
		if slots[s] != &"" and durability[s] < FULL:
			worn[String(s)] = snappedf(durability[s], 0.01)
	var bag := {}
	for id: StringName in bag_wear:
		bag[String(id)] = snappedf(bag_wear[id], 0.01)
	return {"worn": worn, "bag": bag}


func wear_load_dict(d: Dictionary) -> void:
	var worn: Dictionary = d.get("worn", {})
	for s in SLOTS:
		durability[s] = clampf(float(worn.get(String(s), FULL)), 0.0, FULL)
	bag_wear.clear()
	var bag: Dictionary = d.get("bag", {})
	for k: String in bag:
		if data.items.has(StringName(k)):
			bag_wear[StringName(k)] = clampf(float(bag[k]), 0.0, FULL)
	changed.emit()
