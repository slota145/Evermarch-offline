class_name MonsterView
extends StaticBody3D
## Greybox monster (box / capsule by shape) with name, health bar and a target ring.
## Pure presentation: follows its Combatant from the simulation.

const BAR_WIDTH := 1.2

var unit: Combatant
var def: MonsterDef
var tier: int = 1
var selected: bool = false:
	set(v):
		selected = v
		if _ring:
			_ring.visible = v

var _body: Node3D
var _hp_back: MeshInstance3D
var _hp_fill: MeshInstance3D
var _shown_ratio: float = 1.0
var _label: Label3D
var _ring: MeshInstance3D
var _hit_flash: float = 0.0
var _flashing: bool = false
var _mat: StandardMaterial3D
## First material of each kind stays referenced for the whole game: Godot drops
## a shader's compiled pipelines with its last material, and recompiling them
## when the next monster shows up stuttered on phones.
static var _keep: Dictionary[String, Material] = {}


static func _hold(kind: String, m: Material) -> void:
	if not _keep.has(kind):
		_keep[kind] = m


func setup(u: Combatant, d: MonsterDef, t: int) -> void:
	unit = u
	def = d
	tier = t
	collision_layer = PhysicsLayers.MONSTER
	collision_mask = 0
	var s := 1.0 + 0.12 * (t - 1)
	_body = Node3D.new()
	_body.scale = Vector3.ONE * s
	add_child(_body)
	_mat = StandardMaterial3D.new()
	_mat.albedo_color = d.color.darkened(minf(0.5, 0.1 * (t - 1)))
	# Emission always on (black = no glow): toggling it would switch to another
	# shader and compile it on the first hit.
	_mat.emission_enabled = true
	_mat.emission = Color.BLACK
	_hold("body", _mat)
	var mesh: Mesh
	var height := 1.0
	match d.shape:
		&"wolf":
			var b := BoxMesh.new()
			b.size = Vector3(0.55, 0.6, 1.2)
			mesh = b
			height = 0.6
		&"boar":
			var b := BoxMesh.new()
			b.size = Vector3(0.85, 0.8, 1.35)
			mesh = b
			height = 0.8
		&"bear":
			var b := BoxMesh.new()
			b.size = Vector3(1.1, 1.1, 1.8)
			mesh = b
			height = 1.1
		&"deer":
			var b := BoxMesh.new()
			b.size = Vector3(0.45, 0.7, 1.15)
			mesh = b
			height = 1.15
		_:
			var c := CapsuleMesh.new()
			c.radius = 0.38
			c.height = 1.75
			mesh = c
			height = 1.75
	mesh.surface_set_material(0, _mat)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position.y = height / 2.0
	_body.add_child(mi)
	var head := MeshInstance3D.new() # facing marker
	var hb := BoxMesh.new()
	hb.size = Vector3(0.3, 0.25, 0.3)
	var hm := StandardMaterial3D.new()
	hm.albedo_color = Color("e8d8b0") if d.shape != &"bandit" else Color("3a2a22")
	hb.material = hm
	_hold("head", hm)
	head.mesh = hb
	head.position = Vector3(0, height * 0.8, -0.55 if d.shape != &"bandit" else -0.3)
	_body.add_child(head)
	var col := CollisionShape3D.new()
	var shape := CylinderShape3D.new()
	shape.radius = 0.7 * s
	shape.height = height * s + 0.4
	col.shape = shape
	col.position.y = shape.height / 2.0
	add_child(col)
	var top := height * s + 0.5
	_label = Label3D.new()
	_label.text = "%s T%d" % [tr(d.name_key()), t]
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 40
	_label.pixel_size = 0.01
	_label.outline_size = 8
	_label.modulate = Color("d8e8b0") if d.flee else Color("ffb0a0")
	_label.position.y = top + 0.3
	_label.visibility_range_end = 35.0
	add_child(_label)
	_hp_back = _bar(Color(0.1, 0.1, 0.1, 0.8), top, 0.0)
	_hp_fill = _bar(Color("d04030"), top, 0.001)
	_ring = MeshInstance3D.new()
	var ring := TorusMesh.new()
	ring.inner_radius = 0.75 * s
	ring.outer_radius = 0.9 * s
	var rm := StandardMaterial3D.new()
	rm.albedo_color = Color("ffd36a")
	rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material = rm
	_hold("ring", rm)
	_ring.mesh = ring
	_ring.position.y = 0.05
	_ring.visible = false
	add_child(_ring)


func _bar(color: Color, y: float, z_offset: float) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = Vector2(BAR_WIDTH, 0.12)
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.render_priority = 1 if z_offset > 0.0 else 0
	m.no_depth_test = true
	q.material = m
	_hold("bar%d" % m.render_priority, m)
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.position.y = y
	add_child(mi)
	return mi


func flash() -> void:
	_hit_flash = 0.15


func refresh(delta: float) -> void:
	visible = unit.alive
	if not unit.alive:
		return
	var p := Ground.at(unit.position)
	position = position.lerp(p, minf(1.0, delta * 15.0)) if position.distance_to(p) < 4.0 else p
	var f := unit.facing
	if f.length_squared() > 0.0:
		rotation.y = lerp_angle(rotation.y, atan2(-f.x, -f.z), minf(1.0, delta * 10.0))
	var ratio := unit.hp_ratio()
	var show_bar := ratio < 0.999 or selected
	_hp_back.visible = show_bar
	_hp_fill.visible = show_bar
	if show_bar and absf(ratio - _shown_ratio) > 0.002:
		# Billboard materials ignore node scale: resize the quad itself, anchored left.
		_shown_ratio = ratio
		var q := _hp_fill.mesh as QuadMesh
		q.size.x = maxf(0.001, BAR_WIDTH * ratio)
		q.center_offset.x = -BAR_WIDTH * 0.5 * (1.0 - ratio)
	_hit_flash -= delta
	if (_hit_flash > 0.0) != _flashing:
		_flashing = _hit_flash > 0.0
		_mat.emission = Color(1, 0.4, 0.3) if _flashing else Color.BLACK
	# Casting a special: crouch a bit (windup).
	_body.scale.y = (1.0 + 0.12 * (tier - 1)) * (0.85 if unit.casting_until > GameClock.sim_time else 1.0)
