class_name RecipeDef
extends RefCounted
## Crafting/refining recipe (data/recipes.json). Inputs/outputs map item id -> count.

var id: StringName
var station: StringName
var inputs: Dictionary[StringName, int] = {}
var outputs: Dictionary[StringName, int] = {}
var time: float = 1.0


static func from_dict(d: Dictionary) -> RecipeDef:
	var r := RecipeDef.new()
	r.id = StringName(d["id"])
	r.station = StringName(d.get("station", ""))
	r.time = float(d.get("time", 1.0))
	for e: Dictionary in d.get("inputs", []):
		r.inputs[StringName(e["item"])] = int(e["count"])
	for e: Dictionary in d.get("outputs", []):
		r.outputs[StringName(e["item"])] = int(e["count"])
	return r
