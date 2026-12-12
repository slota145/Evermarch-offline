class_name Skinning
extends RefCounted
## Skinning a carcass (D-345): a dead animal leaves its hides on the carcass, and only a
## skinning knife of at least the animal's tier takes them off. Shared by the player and
## simulated hunters. A carcass is {id, unit, monster, tier, pos, items (id -> count),
## skin_time, expires} (WorldState.carcasses).


## Best knife of `tool_type` in the bag that can skin an animal of `tier`, or null.
static func best_knife(inv: Inventory, tool_type: StringName, tier: int) -> ItemDef:
	var best: ItemDef = null
	for slot in inv.slots:
		if slot.is_empty():
			continue
		var def := inv.data.item(slot["id"])
		if def and def.tool_type == tool_type and def.tier >= tier:
			if best == null or def.tier > best.tier:
				best = def
	return best


## Seconds to skin: the animal's own time, shorter with a knife above its tier (like gathering).
static func skin_time(base: float, knife: ItemDef, tier: int, bonus_per_tier: float) -> float:
	var extra := maxi(0, knife.tier - tier) if knife else 0
	return base * maxf(0.4, 1.0 - bonus_per_tier * extra)


## Why `inv` can't skin `carcass`, as a translatable key; "" if it can.
static func check(inv: Inventory, carcass: Dictionary, tool_type: StringName) -> String:
	if best_knife(inv, tool_type, int(carcass["tier"])) == null:
		return "SKIN_ERR_NO_KNIFE"
	var items: Dictionary = carcass["items"]
	for id: StringName in items:
		if inv.space_for(id) < int(items[id]):
			return "GATHER_ERR_BAG_FULL"
	return ""
