class_name LightShafts
extends Node3D
## Shafts of sunlight between the trees (G3): a few soft, additive quads around the
## player, slanted along the sun and turned to the camera. How bright they are comes
## from the biome ("shafts" in data/visuals.json) and the daylight; how many from
## the graphics quality. Looks only.

var map: WorldMap
## Most shafts at once (quality preset); 0 hides them all.
var max_count: int = 0:
	set(v):
		max_count = maxi(0, v)
		_rebuild()
## Biome share × daylight, 0..1.
var strength: float = 0.0
var tint: Color = Color.WHITE
## Dev override: false hides the shafts whatever the quality.
var enabled: bool = true

var _cfg: Dictionary = {}
var _mat: ShaderMaterial
var _mesh: QuadMesh
var _items: Array[Dictionary] = [] # {node, ground: Vector3, age, life}
var _rng := RandomNumberGenerator.new()


func setup(cfg: Dictionary) -> void:
	_cfg = cfg
	_rng.seed = 4242
	_mat = ShaderMaterial.new()
	_mat.shader = preload("res://world/environment/light_shaft.gdshader")
	_mesh = QuadMesh.new()
	_mesh.size = Vector2(float(cfg.get("width", 2.4)), float(cfg.get("length", 14.0)))
	_mesh.center_offset = Vector3(0.0, _mesh.size.y * 0.5, 0.0) # pivot at the foot


func _rebuild() -> void:
	for it in _items:
		(it["node"] as Node).queue_free()
	_items.clear()
	if _mesh == null:
		return
	for i in max_count:
		var m := MeshInstance3D.new()
		m.mesh = _mesh
		m.material_override = _mat
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		m.visible = false
		m.set_instance_shader_parameter("seed", float(i) * 1.37)
		add_child(m)
		_items.append({"node": m, "ground": Vector3.INF, "age": 0.0, "life": 1.0})


## Moves the shafts with the player; `light_dir` = the sun's basis z (points towards the sun).
func update_shafts(center: Vector3, light_dir: Vector3, cam: Camera3D, delta: float) -> void:
	var on := enabled and strength > 0.01 and cam != null
	if not on:
		for it in _items:
			(it["node"] as MeshInstance3D).visible = false
			it["ground"] = Vector3.INF
		return
	var radius := float(_cfg.get("radius", 20.0))
	# Slant: along the light, but never flatter than `min_elevation` degrees.
	var up := light_dir.normalized()
	var flat := Vector2(up.x, up.z)
	var min_el := deg_to_rad(float(_cfg.get("min_elevation", 55.0)))
	if flat.length() > 0.001 and asin(clampf(up.y, -1.0, 1.0)) < min_el:
		var f := flat.normalized() * cos(min_el)
		up = Vector3(f.x, sin(min_el), f.y)
	# Spots around the part of the ground the camera sees (ahead of the player).
	var ahead := -cam.global_basis.z
	ahead.y = 0.0
	var view_center := center + (ahead.normalized() * radius * 0.3 if ahead.length() > 0.01 else Vector3.ZERO)
	_mat.set_shader_parameter("tint", tint)
	_mat.set_shader_parameter("strength", strength * float(_cfg.get("brightness", 0.35)))
	for it in _items:
		var node: MeshInstance3D = it["node"]
		var g: Vector3 = it["ground"]
		it["age"] = float(it["age"]) + delta
		var fresh := g == Vector3.INF
		if fresh or Vector2(g.x - view_center.x, g.z - view_center.z).length() > radius * 1.3 or float(it["age"]) > float(it["life"]):
			g = _spot(view_center, radius)
			it["ground"] = g
			it["life"] = _rng.randf_range(float(_cfg.get("life_min", 10.0)), float(_cfg.get("life_max", 22.0)))
			# The first ones (entering a forest, loading) are already shining.
			it["age"] = _rng.randf_range(2.5, float(it["life"]) - 2.5) if fresh else 0.0
		# Fades in and out over its life.
		var life := float(it["life"])
		var a := clampf(float(it["age"]) / 2.5, 0.0, 1.0) * clampf((life - float(it["age"])) / 2.5, 0.0, 1.0)
		node.set_instance_shader_parameter("fade", a)
		var to_cam := cam.global_position - g
		to_cam -= up * to_cam.dot(up)
		if to_cam.length() < 0.01:
			to_cam = Vector3.FORWARD
		var z := to_cam.normalized()
		var x := up.cross(z).normalized()
		node.global_transform = Transform3D(Basis(x, up, x.cross(up)), g)
		node.visible = true


## A random spot on the ground around the player.
func _spot(center: Vector3, radius: float) -> Vector3:
	var a := _rng.randf() * TAU
	var d := lerpf(float(_cfg.get("min_distance", 4.0)), radius, sqrt(_rng.randf()))
	var x := center.x + cos(a) * d
	var z := center.z + sin(a) * d
	var y := map.height_at(x, z) if map else center.y
	return Vector3(x, y + 0.2, z) # the foot fades out before it would cut into the ground
