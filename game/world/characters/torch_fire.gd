class_name TorchFire
extends Node3D
## Fire on a torch model (the torch meshes in held_items.glb are unlit): rising particles in world space,
## so the flame stays upright and trails when the character moves, and an optional flickering light.
## Child of the torch MeshInstance3D, placed at ORIGIN in the mesh's own space.

## Top of the fuel in the mesh's space: FIRE_Y (tools/models/gen_held_items.py) / body height, along -Z
## (the glTF export turned the handle's +Y into -Z).
const ORIGIN := Vector3(0.0, 0.0, -0.40 / 1.8)
## Above the crystal of the fire staff.
const STAFF_ORIGIN := Vector3(0.0, 0.0, -0.99 / 1.8)
## Flame colours per tier: [core, body, tip].
const COLOURS := {
	5: [Color("fff0f8"), Color("ff5aa8"), Color("8a2aa0")],
	6: [Color("f0fbff"), Color("6ac4ff"), Color("2a5ad0")],
}
const DEFAULT_COLOURS := [Color("fff4c0"), Color("ff9a2a"), Color("c0300a")]

static var _materials: Dictionary[int, StandardMaterial3D] = {}

var _light: OmniLight3D
var _t: float = 0.0


## `tier` picks the colours; `with_light` adds a small light (costly on phones: only the player's torch).
## `size` scales the flame (campfires: about 3); the caller sets the position afterwards.
func setup(tier: int, with_light: bool, draw_distance: float, size: float = 1.0) -> void:
	position = ORIGIN
	var cols: Array = COLOURS.get(tier, DEFAULT_COLOURS)
	var p := CPUParticles3D.new()
	p.amount = 24 if size <= 1.0 else 32
	p.lifetime = 0.6
	p.local_coords = false
	p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
	p.emission_sphere_radius = 0.035 * size
	p.direction = Vector3.UP
	p.spread = 25.0
	p.gravity = Vector3(0.0, 1.2, 0.0)
	p.initial_velocity_min = 0.3 * sqrt(size)
	p.initial_velocity_max = 0.6 * sqrt(size)
	p.scale_amount_min = 0.7
	p.scale_amount_max = 1.2
	var shrink := Curve.new()
	shrink.add_point(Vector2(0.0, 0.6))
	shrink.add_point(Vector2(0.15, 1.0))
	shrink.add_point(Vector2(1.0, 0.25))
	p.scale_amount_curve = shrink
	var ramp := Gradient.new()
	ramp.offsets = PackedFloat32Array([0.0, 0.25, 0.6, 1.0])
	ramp.colors = PackedColorArray([Color(cols[0], 0.55), Color(cols[1], 0.65), Color(cols[2], 0.4), Color(cols[2], 0.0)])
	p.color_ramp = ramp
	var quad := QuadMesh.new()
	quad.size = Vector2(0.17, 0.17) * size
	quad.material = _material()
	p.mesh = quad
	p.visibility_range_end = draw_distance
	p.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(p)
	if with_light:
		_light = OmniLight3D.new()
		_light.light_color = cols[1]
		_light.omni_range = 5.0
		_light.light_energy = 1.0
		_light.position = Vector3(0.0, 0.1, 0.0)
		add_child(_light)


func set_draw_distance(metres: float) -> void:
	for c in get_children():
		if c is CPUParticles3D:
			c.visibility_range_end = metres


func _process(delta: float) -> void:
	# Upright in the world whatever the hand does, in metres (the character is scaled to its height).
	global_basis = Basis.IDENTITY
	if _light == null:
		return
	_t += delta
	_light.light_energy = 1.0 + 0.15 * sin(_t * 13.0) + 0.1 * sin(_t * 31.0 + 1.3)


static func _material() -> StandardMaterial3D:
	if _materials.has(0):
		return _materials[0]
	var g := Gradient.new()
	g.set_color(0, Color(1, 1, 1, 1))
	g.set_color(1, Color(1, 1, 1, 0))
	var tex := GradientTexture2D.new()
	tex.gradient = g
	tex.fill = GradientTexture2D.FILL_RADIAL
	tex.fill_from = Vector2(0.5, 0.5)
	tex.fill_to = Vector2(0.5, 0.0)
	tex.width = 32
	tex.height = 32
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	m.billboard_mode = BaseMaterial3D.BILLBOARD_PARTICLES
	m.vertex_color_use_as_albedo = true
	m.albedo_texture = tex
	_materials[0] = m
	return m
