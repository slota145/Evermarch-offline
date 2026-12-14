class_name BiomeAmbience
extends Node3D
## Ambient particles of the biome the player stands in (G3): falling snow, blowing
## desert dust, butterflies over the glades, falling leaves and fireflies in the forest,
## glowing spores over the swamps. One mesh of quads per effect, moved entirely by its
## shader (ambient_particles.gdshaderinc) in a box around the view; this node only
## keeps the box with the camera and fades the effects in and out. Which effects a
## biome has, and how they look, is data: data/visuals.json "ambience" and each biome's
## "ambience". How many particles show follows the graphics quality. Looks only.

const SHAPES := {"dot": 0, "streak": 1, "leaf": 2, "butterfly": 3, "glow": 4}
## The shader clock starts again after this many seconds (keeps float precision; all
## particles jump once, which nobody sees).
const CLOCK_WRAP := 7200.0

## Dev override: false hides every effect.
var enabled: bool = true:
	set(v):
		enabled = v
		if not v:
			for id: String in _nodes:
				(_nodes[id] as MeshInstance3D).visible = false
## Share of each effect's particles shown (graphics quality), 0..1.
var quality_share: float = 1.0
## 0 (night) .. 1 (full day): some effects come out by day or by night only.
var daylight: float = 1.0
## Colour of the daylight on particles that do not shine themselves.
var light: Color = Color.WHITE
## Dev: effect id -> strength that overrides the place's (`gfx particles <id> <0-1>`).
var forced: Dictionary = {}

var _effects: Dictionary = {}
var _cfg: Dictionary = {}
var _mix := AmbienceMix.new()
var _place: Dictionary = {}
var _zone: Dictionary = {}
var _nodes: Dictionary = {} # effect id -> MeshInstance3D
var _now: float = 0.0
var _ground: float = 0.0
var _has_ground: bool = false


func setup(cfg: Dictionary) -> void:
	_cfg = cfg
	_effects = cfg.get("effects", {})
	var rng := RandomNumberGenerator.new()
	for id: String in _effects:
		var e: Dictionary = _effects[id]
		rng.seed = hash(["ambience", id])
		var node := MeshInstance3D.new()
		node.name = id.capitalize().replace(" ", "")
		node.mesh = _mesh(e, rng)
		node.material_override = _material(e)
		node.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var box := _vec3(e.get("box", [30, 12, 24]), Vector3(30, 12, 24))
		# The shader places the quads itself: the box (plus what they stray) is what gets culled.
		var margin := Vector3.ONE * (float(e.get("wander", 0.0)) * 2.0 + 1.0)
		node.custom_aabb = AABB(-box * 0.5 - margin, box + margin * 2.0)
		node.visible = false
		add_child(node)
		_nodes[id] = node


## The effects of the place the player stands in: {effect id: share} of the biome and of the zone.
func set_place(biome: Dictionary, zone: Dictionary) -> void:
	_place = biome
	_zone = zone


func ids() -> PackedStringArray:
	return PackedStringArray(_effects.keys())


## Strength (0..1) of an effect right now, and how many of its particles show.
func strength(id: String) -> float:
	return _mix.get_f(id)


func shown(id: String) -> int:
	return AmbienceMix.shown(int((_effects.get(id, {}) as Dictionary).get("count", 0)), strength(id), quality_share) if enabled else 0


## Keeps the particle boxes around the part of the ground the camera sees (`center` =
## the player) and moves the strengths towards the place's.
func update_ambience(center: Vector3, cam: Camera3D, delta: float) -> void:
	if _nodes.is_empty() or cam == null:
		return
	_now = fmod(_now + delta, CLOCK_WRAP)
	var target := AmbienceMix.targets(_effects, _place, _zone, daylight)
	for id: String in forced:
		if target.has(id):
			target[id] = float(forced[id])
	_mix.step(target, delta / maxf(0.1, float(_cfg.get("fade", 2.5))))
	# The ground level follows the player softly (ramps), jumps on a teleport.
	if not _has_ground or absf(center.y - _ground) > 6.0:
		_ground = center.y
		_has_ground = true
	_ground = lerpf(_ground, center.y, clampf(delta * 2.0, 0.0, 1.0))
	var ahead := -cam.global_basis.z
	ahead.y = 0.0
	ahead = ahead.normalized() if ahead.length() > 0.01 else Vector3.ZERO
	for id: String in _nodes:
		var node: MeshInstance3D = _nodes[id]
		var share := _mix.get_f(id) * quality_share
		node.visible = enabled and share > 0.004
		if not node.visible:
			continue
		var e: Dictionary = _effects[id]
		var at := Vector3(center.x, _ground + float(e.get("lift", 3.0)), center.z) + ahead * float(e.get("ahead", 4.0))
		node.global_position = at
		var mat: ShaderMaterial = node.material_override
		mat.set_shader_parameter("center", at)
		mat.set_shader_parameter("now", _now)
		mat.set_shader_parameter("amount", share)
		mat.set_shader_parameter("light", light)


## One mesh for all particles of an effect: a quad each (butterflies: two wings, so a
## column of vertices down the middle), all at the origin; the shader moves them.
static func _mesh(e: Dictionary, rng: RandomNumberGenerator) -> ArrayMesh:
	var count := maxi(1, int(e.get("count", 100)))
	var wings := str(e.get("shape", "dot")) == "butterfly"
	var columns := PackedFloat32Array([-1.0, 0.0, 1.0]) if wings else PackedFloat32Array([-1.0, 1.0])
	var per := columns.size() * 2
	var verts := PackedVector3Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var custom := PackedFloat32Array()
	var idx := PackedInt32Array()
	verts.resize(count * per)
	uvs.resize(count * per)
	colors.resize(count * per)
	custom.resize(count * per * 4)
	for i in count:
		var place := Color(rng.randf(), rng.randf(), rng.randf(), rng.randf())
		# Rank just below 1: the last particle still shows at full strength (8-bit colours).
		var pick := Color((i + 0.5) / count * 0.99, rng.randf(), rng.randf(), rng.randf())
		for c in columns.size():
			for row in 2:
				var v := i * per + c * 2 + row
				uvs[v] = Vector2(columns[c], -1.0 if row == 0 else 1.0)
				colors[v] = pick
				custom[v * 4] = place.r
				custom[v * 4 + 1] = place.g
				custom[v * 4 + 2] = place.b
				custom[v * 4 + 3] = place.a
			if c > 0:
				var b := i * per + c * 2
				idx.append_array([b - 2, b, b + 1, b - 2, b + 1, b - 1])
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = verts
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_CUSTOM0] = custom
	arrays[Mesh.ARRAY_INDEX] = idx
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_CUSTOM_RGBA_FLOAT << Mesh.ARRAY_FORMAT_CUSTOM0_SHIFT)
	return mesh


static func _material(e: Dictionary) -> ShaderMaterial:
	var mat := ShaderMaterial.new()
	var shape := str(e.get("shape", "dot"))
	mat.shader = preload("res://world/environment/ambient_glow.gdshader") if shape == "glow" \
		else preload("res://world/environment/ambient_particles.gdshader")
	mat.set_shader_parameter("shape", int(SHAPES.get(shape, 0)))
	mat.set_shader_parameter("box", _vec3(e.get("box", [30, 12, 24]), Vector3(30, 12, 24)))
	mat.set_shader_parameter("velocity", _vec3(e.get("velocity", [0, 0, 0]), Vector3.ZERO))
	var size: Array = e.get("size", [0.05, 0.1])
	mat.set_shader_parameter("size", Vector2(float(size[0]), float(size[1])) * 0.5) # data: full size in metres
	for key: String in ["speed_var", "wander", "wander_speed", "stretch", "spin", "flap", "twinkle", "alpha"]:
		if e.has(key):
			mat.set_shader_parameter(key, float(e[key]))
	var colors: Array = e.get("colors", ["ffffff"])
	for i in 3:
		mat.set_shader_parameter("color_" + "abc"[i], Color.from_string(str(colors[i % colors.size()]), Color.WHITE))
	return mat


static func _vec3(v: Variant, fallback: Vector3) -> Vector3:
	var a: Array = v if v is Array else []
	return Vector3(float(a[0]), float(a[1]), float(a[2])) if a.size() >= 3 else fallback
