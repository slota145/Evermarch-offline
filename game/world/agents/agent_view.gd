class_name AgentView
extends StaticBody3D
## Greybox body of a simulated player near the camera: capsule + name tag.
## Pure presentation: position comes from the Agent (sim) every frame.

const COLORS := {
	&"gather": Color("6f8f5a"),
	&"craft": Color("8f6f9a"),
	&"haul": Color("c09a4a"),
}

var agent: Agent
var bandit: bool = false
var _mesh: MeshInstance3D
var _label: Label3D
var _hp: Label3D
var _bob: float = 0.0
## Where the agent is working (resource node), set by the manager.
var target_position: Vector3 = Vector3.ZERO


## `look`: the player's own character (colour and silhouette), else null.
func setup(a: Agent, look: PlayerCharacter = null, is_bandit: bool = false) -> void:
	agent = a
	bandit = is_bandit
	collision_layer = PhysicsLayers.AGENT
	collision_mask = 0
	var color: Color = COLORS.get(a.kind, Color.GRAY).lightened(0.12 * (a.tier - 1))
	if look:
		color = look.color
	if bandit:
		color = Color("5a2a2a")
	_mesh = MeshInstance3D.new()
	_mesh.mesh = _capsule(color)
	_mesh.position.y = 0.85
	if look:
		_mesh.scale = Vector3(look.build, look.height, look.build)
		_mesh.position.y = 0.85 * look.height
	add_child(_mesh)
	var nose := MeshInstance3D.new() # shows facing direction
	if _nose == null:
		_nose = BoxMesh.new()
		_nose.size = Vector3(0.2, 0.2, 0.3)
	nose.mesh = _nose
	_mesh.add_child(nose)
	nose.position = Vector3(0, 0.45, -0.35)
	var shape := CapsuleShape3D.new()
	shape.radius = 0.4
	shape.height = 1.8
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = 0.9
	add_child(col)
	_label = Label3D.new()
	_label.text = a.display_name
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 48
	_label.pixel_size = 0.01
	_label.outline_size = 8
	_label.modulate = Color("9fd8ff") if a.owned else Color("e8e8f0")
	_label.position.y = 2.15
	_label.visibility_range_end = 30.0
	add_child(_label)
	_hp = Label3D.new()
	_hp.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_hp.font_size = 40
	_hp.pixel_size = 0.01
	_hp.outline_size = 6
	_hp.position.y = 2.5
	_hp.modulate = Color("ff6a5a")
	_hp.visible = false
	add_child(_hp)
	set_in_party(false)


static var _capsules: Dictionary = {}
static var _nose: BoxMesh


## Shared capsule mesh (and material) per colour.
static func _capsule(color: Color) -> CapsuleMesh:
	var key := color.to_html()
	if not _capsules.has(key):
		var capsule := CapsuleMesh.new()
		capsule.radius = 0.35
		capsule.height = 1.7
		var mat := StandardMaterial3D.new()
		mat.albedo_color = color
		capsule.material = mat
		_capsules[key] = capsule
	return _capsules[key]


## Health bar over the head while hurt / fighting (ratio < 0 hides it).
func set_health(ratio: float) -> void:
	_hp.visible = ratio >= 0.0 and ratio < 0.999
	if _hp.visible:
		var full := clampi(roundi(ratio * 10.0), 0, 10)
		_hp.text = "■".repeat(full) + "□".repeat(10 - full)


## Party members get a golden name tag.
func set_in_party(v: bool) -> void:
	_label.modulate = Color("ffd36a") if v else (Color("9fd8ff") if agent.owned else (Color("ff7a6a") if bandit else Color("e8e8f0")))
	_label.text = ("★ " if v else "") + ("☠ " if bandit else "") + agent.display_name


func refresh(t: float, delta: float) -> void:
	var p := agent.position_at(t)
	position = Ground.at(p)
	var dir := agent.heading_at(t)
	if dir.length_squared() > 0.0:
		rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), minf(1.0, delta * 10.0))
	elif agent.task == &"gather":
		var n := agent.position.direction_to(_target_hint())
		if n.length_squared() > 0.0:
			rotation.y = atan2(-n.x, -n.z)
	# Working animation: a little bob while gathering / crafting.
	if agent.task == &"gather" or agent.task == &"craft" or agent.task == &"fight":
		_bob += delta * 8.0
		_mesh.rotation.x = sin(_bob) * 0.25
	else:
		_mesh.rotation.x = 0.0


func _target_hint() -> Vector3:
	return target_position
