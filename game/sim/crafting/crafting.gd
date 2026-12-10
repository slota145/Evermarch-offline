class_name Crafting
extends RefCounted
## Crafting rules: checks and executes recipes against an inventory.


static func max_craftable(inv: Inventory, recipe: RecipeDef) -> int:
	var best := 1 << 30
	for id: StringName in recipe.inputs:
		best = mini(best, inv.count_of(id) / recipe.inputs[id])
	return 0 if best == 1 << 30 else best


## Crafts `times` batches. Returns "" on success or an error key (translatable).
## `return_rate` (a city's craft guild) gives back that share of the inputs; `roll`
## (0..1) rounds the fractions.
static func craft(inv: Inventory, recipe: RecipeDef, times: int = 1, return_rate: float = 0.0, roll: float = 0.5) -> String:
	if times <= 0:
		return "CRAFT_ERR_NOTHING"
	if not inv.has_all(recipe.inputs, times):
		return "CRAFT_ERR_MISSING"
	for id: StringName in recipe.outputs:
		if inv.space_for(id) < recipe.outputs[id] * times:
			return "CRAFT_ERR_NO_SPACE"
	for id: StringName in recipe.inputs:
		inv.remove(id, recipe.inputs[id] * times)
	for id: StringName in recipe.outputs:
		inv.add(id, recipe.outputs[id] * times)
	if return_rate > 0.0:
		for id: StringName in recipe.inputs:
			inv.add(id, returned(recipe.inputs[id] * times, return_rate, roll))
	return ""


## Units given back of `used` inputs at `rate` (`roll` 0..1 rounds the fraction).
static func returned(used: int, rate: float, roll: float) -> int:
	return floori(used * rate + clampf(roll, 0.0, 0.999))
