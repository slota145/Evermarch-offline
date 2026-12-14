class_name StationView
extends StaticBody3D
## A crafting station building: its painted model when the station has one
## (data/visuals.json "station_models"), else a greybox house with a roof. The node sits at
## the door (where the player stands); the building fills its lot.

const ROOF_COLOR := Color("5a4636")
const SIGN_COLOR := Color("ffe9a8")
const SMOKE_DRAW_DISTANCE := 70.0

## data/visuals.json "station_models": station id -> {model, glow, light, smoke}.
static var models: Dictionary = {}
## Dev (`buildings greybox`): draw every station as a greybox house.
static var use_models: bool = true
## Distance (m from the camera) where a model's far mesh takes over; a "station_models"
## entry's "far" overrides it. Dev `buildings far <m>` (0 = far mesh everywhere).
static var far_distance: float = 45.0
## Dev (`buildings shadow full|proxy`): the full mesh casts the shadow instead of its shadow mesh.
static var full_shadow: bool = false
const FAR_MARGIN := 3.0
static var _smoke_material: StandardMaterial3D

var station_id: StringName
var _light: OmniLight3D
var _light_energy: float = 1.0
## The fire's light at night as a multiple of its light by day.
var _light_night: float = 1.0
var _t: float = 0.0


## `door`: point in front of the entrance (world); `rect`: the lot (world x, z).
## `interactive` false: a plain building (no station to use); `sign_text` replaces the station name.
## `front`: the way the lot's door looks (unit, ground plane); needed for a model.
func setup(id: StringName, door: Vector3, color: Color, rect: Rect2, height: float = 4.5, interactive: bool = true, sign_text: String = "",
		front: Vector3 = Vector3.ZERO) -> void:
	station_id = id
	if interactive:
		add_to_group(&"stations")
	position = door
	collision_layer = PhysicsLayers.WORLD | (PhysicsLayers.STATION if interactive else 0)
	var label := sign_text if not sign_text.is_empty() else "STATION_" + String(id).to_upper()
	if use_models and models.has(String(id)) and front.length_squared() > 0.5:
		var def: Dictionary = models[String(id)]
		var model := BuildingModel.of(def)
		if not model.is_empty():
			_setup_model(def, model, front, label)
			return
	var mid := rect.get_center()
	var offset := Vector3(mid.x - door.x, 0, mid.y - door.z)
	var size := Vector3(rect.size.x, height, rect.size.y)
	_box(size, offset + Vector3(0, height / 2, 0), color)
	_box(Vector3(size.x + 0.6, 0.5, size.z + 0.6), offset + Vector3(0, height + 0.25, 0), ROOF_COLOR)
	var shape := BoxShape3D.new()
	shape.size = size
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position = offset + Vector3(0, height / 2, 0)
	add_child(col)
	# Door: a dark panel on the side facing the street.
	var to_door := -offset
	var door_size := Vector3(1.6, 2.4, 0.1) if absf(to_door.z) > absf(to_door.x) else Vector3(0.1, 2.4, 1.6)
	var edge := Vector3(0, 0, signf(to_door.z) * (size.z / 2 + 0.05)) if absf(to_door.z) > absf(to_door.x) \
		else Vector3(signf(to_door.x) * (size.x / 2 + 0.05), 0, 0)
	_box(door_size, offset + edge + Vector3(0, 1.2, 0), Color("3a2a1e"))
	_sign(label, offset + Vector3(0, height + 1.3, 0))


## The painted model: its "door" anchor on this node (the lot's door point), its front along
## `front`; collision boxes from its solids, the sign, the fire's light and the chimney's smoke
## at its anchors.
func _setup_model(def: Dictionary, model: Dictionary, front: Vector3, label: String) -> void:
	var anchors: Dictionary = model["anchors"]
	var basis := Basis(Vector3.UP, BuildingModel.turn_to(front))
	var place := Transform3D(basis, -(basis * (anchors.get("door", Vector3.ZERO) as Vector3)))
	var inst := MeshInstance3D.new()
	inst.name = "Model"
	inst.mesh = model["mesh"]
	inst.transform = place
	add_child(inst)
	# Far mesh beyond `far`, shadow mesh in place of the full mesh's shadow (D-402).
	var far: float = float(def.get("far", far_distance))
	if model.get("far") != null:
		var lo := MeshInstance3D.new()
		lo.name = "Far"
		lo.mesh = model["far"]
		lo.transform = place
		lo.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		lo.visibility_range_begin = far
		lo.visibility_range_begin_margin = FAR_MARGIN
		add_child(lo)
		if far <= 0.0:
			inst.visible = false
		else:
			inst.visibility_range_end = far
			inst.visibility_range_end_margin = FAR_MARGIN
	if model.get("shadow") != null and not full_shadow:
		inst.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		var sh := MeshInstance3D.new()
		sh.name = "Shadow"
		sh.mesh = model["shadow"]
		sh.transform = place
		sh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_SHADOWS_ONLY
		add_child(sh)
	for box: AABB in model["solids"]:
		var shape := BoxShape3D.new()
		shape.size = box.size
		var col := CollisionShape3D.new()
		col.shape = shape
		col.transform = place * Transform3D(Basis.IDENTITY, box.get_center())
		add_child(col)
	_sign(label, place * (anchors.get("sign", Vector3(0, 4.5, 0)) as Vector3))
	if def.has("light") and anchors.has("fire"):
		var l: Dictionary = def["light"]
		_light = OmniLight3D.new()
		_light.light_color = Color.from_string(str(l.get("color", "ff9a48")), Color.ORANGE)
		_light_energy = float(l.get("energy", 1.5))
		_light_night = float(l.get("night", 1.0))
		_light.light_energy = _light_energy
		_light.omni_range = float(l.get("range", 6.0))
		_light.omni_attenuation = float(l.get("attenuation", 1.4))
		_light.shadow_enabled = false
		_light.distance_fade_enabled = true
		_light.distance_fade_begin = 45.0
		_light.distance_fade_length = 15.0
		_light.position = place * (anchors["fire"] as Vector3)
		add_child(_light)
	if bool(def.get("smoke", false)) and anchors.has("smoke"):
		add_child(_smoke(place * (anchors["smoke"] as Vector3)))


func _process(delta: float) -> void:
	if _light == null: # a station without a fire: nothing to flicker
		set_process(false)
		return
	_t += delta
	var dark := lerpf(_light_night, 1.0, WorldLighting.daylight)
	_light.light_energy = _light_energy * dark * (1.0 + 0.12 * sin(_t * 11.0) + 0.08 * sin(_t * 27.0 + 1.3))


func _sign(text: String, pos: Vector3) -> void:
	var sign := Label3D.new()
	sign.text = text
	sign.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sign.font_size = 64
	sign.pixel_size = 0.012
	sign.outline_size = 10
	sign.modulate = SIGN_COLOR
	sign.position = pos
	add_child(sign)


## Slow grey puffs rising from a chimney's mouth.
static func _smoke(pos: Vector3) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.name = "Smoke"
	p.position = pos
	p.amount = 10
	p.lifetime = 4.5
	p.preprocess = 4.5
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.12
	p.direction = Vector3.UP
	p.spread = 14.0
	p.gravity = Vector3(0.12, 0.05, 0.06)
	p.initial_velocity_min = 0.45
	p.initial_velocity_max = 0.75
	p.scale_amount_min = 0.8
	p.scale_amount_max = 1.3
	var swell := Curve.new()
	swell.add_point(Vector2(0.0, 0.35))
	swell.add_point(Vector2(1.0, 1.0))
	p.scale_amount_curve = swell
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.15, 0.6, 1.0])
	ramp.colors = PackedColorArray([Color(0.30, 0.28, 0.27, 0.0), Color(0.34, 0.32, 0.31, 0.5), Color(0.5, 0.49, 0.48, 0.28), Color(0.62, 0.61, 0.6, 0.0)])
	p.color_ramp = ramp
	var quad := QuadMesh.new()
	quad.size = Vector2(1.1, 1.1)
	if _smoke_material == null:
		_smoke_material = StandardMaterial3D.new()
		_smoke_material.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_smoke_material.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_smoke_material.vertex_color_use_as_albedo = true
		_smoke_material.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
		_smoke_material.albedo_texture = _puff_texture()
	quad.material = _smoke_material
	p.mesh = quad
	p.visibility_range_end = SMOKE_DRAW_DISTANCE
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return p


## A soft round blob (white, alpha falling to the rim).
static func _puff_texture() -> GradientTexture2D:
	var g := Gradient.new()
	g.offsets = PackedFloat32Array([0.0, 0.55, 1.0])
	g.colors = PackedColorArray([Color(1, 1, 1, 1), Color(1, 1, 1, 0.55), Color(1, 1, 1, 0)])
	var tex := GradientTexture2D.new()
	tex.gradient = g
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(1.0, 0.5)
	tex.width = 64
	tex.height = 64
	return tex


func _box(size: Vector3, pos: Vector3, color: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos
	add_child(inst)


func interaction_point() -> Vector3:
	return global_position
