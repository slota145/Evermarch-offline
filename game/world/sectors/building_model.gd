class_name BuildingModel
extends RefCounted
## A town building's painted model (tools/models/gen_buildings.py from a plan in
## tools/models/buildings/): the mesh with the decor material, the places its plan names
## (empties "Anchor_door", "Anchor_sign", "Anchor_fire", "Anchor_smoke") and the boxes nobody
## walks through (empties "Solid_<n>": at the box's middle, scale = half its size).
## Everything is in the model's own space: it stands on y = 0, its front looks towards +Z.

const ROOT := "res://assets/models/buildings/"

static var _cache: Dictionary = {}


## {"mesh": Mesh, "anchors": {name: Vector3}, "solids": Array[AABB]} of a data/visuals.json
## "station_models" entry; {} when its file is missing. Cached per file and look.
static func of(def: Dictionary) -> Dictionary:
	var file := str(def.get("model", ""))
	var path := file if file.begins_with("res://") else ROOT + file
	var key := "%s|%s|%s" % [path, str(def.get("glow", 0.0)), str(def.get("tint", ""))]
	if _cache.has(key):
		return _cache[key]
	var out := places(path) if file != "" else {}
	if out.is_empty():
		push_warning("building model missing: %s" % path)
	else:
		var look := {"models": [path], "vertex_colors": true, "glow": float(def.get("glow", 0.0)),
			"see_through": bool(def.get("see_through", false))}
		if def.has("tint"):
			look["tint"] = def["tint"]
		out["mesh"] = SectorBuilder._model_mesh(look, 0)
	_cache[key] = out
	return out


## {"anchors": {name: Vector3}, "solids": Array[AABB]} read from a model's file; {} without the file.
static func places(path: String) -> Dictionary:
	if not ResourceLoader.exists(path):
		return {}
	var scene := load(path) as PackedScene
	if scene == null:
		return {}
	var root := scene.instantiate()
	var anchors := {}
	var solids: Array[AABB] = []
	_collect(root, Transform3D.IDENTITY, anchors, solids)
	root.free()
	return {"anchors": anchors, "solids": solids}


## The turn (radians round Y) that points a model's front along `front` (a lot's face).
static func turn_to(front: Vector3) -> float:
	return atan2(front.x, front.z)


static func _collect(n: Node, parent: Transform3D, anchors: Dictionary, solids: Array[AABB]) -> void:
	var t := parent
	if n is Node3D:
		t = parent * (n as Node3D).transform
		var name := String(n.name)
		if name.begins_with("Anchor_"):
			anchors[name.trim_prefix("Anchor_")] = t.origin
		elif name.begins_with("Solid_"):
			var half := t.basis.get_scale().abs()
			solids.append(AABB(t.origin - half, half * 2.0))
	for c in n.get_children():
		_collect(c, t, anchors, solids)
