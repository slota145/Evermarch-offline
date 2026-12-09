class_name Gathering
extends RefCounted
## Gathering rules shared by the player and (later) simulated players.


## Best usable tool in the bag for this node (highest tier >= node tier), or null.
static func best_tool(inv: Inventory, node: NodeDef) -> ItemDef:
	var best: ItemDef = null
	for slot in inv.slots:
		if slot.is_empty():
			continue
		var def := inv.data.item(slot["id"])
		if def and def.tool_type == node.tool_type and def.tier >= node.tier:
			if best == null or def.tier > best.tier:
				best = def
	return best


## Seconds per gather: higher-tier tools are faster (bonus per tier above node).
static func gather_time(node: NodeDef, tool: ItemDef, bonus_per_tier: float) -> float:
	var extra := maxi(0, tool.tier - node.tier) if tool else 0
	return node.gather_time * maxf(0.4, 1.0 - bonus_per_tier * extra)


## Why the player can't gather, as a translatable key; "" if they can.
static func check(inv: Inventory, node: ResourceNodeState) -> String:
	if node.is_depleted():
		return "GATHER_ERR_DEPLETED"
	if best_tool(inv, node.def) == null:
		return "GATHER_ERR_NO_TOOL"
	if inv.space_for(node.def.item) < node.def.yield_count:
		return "GATHER_ERR_BAG_FULL"
	return ""
