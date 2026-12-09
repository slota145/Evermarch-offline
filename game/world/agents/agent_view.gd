class_name AgentView
extends StaticBody3D
## Greybox body of a simulated player near the camera: capsule + name tag.
## Pure presentation: position comes from the Agent (sim) every frame.

const COLORS := {
	&"gather": Color("6f8f5a"),
	&"craft": Color("8f6f9a"),
}

var agent: Agent
var _mesh: MeshInstance3D
var _label: Label3D
var _bob: float = 0.0
## Where the agent is working (resource node), set by the manager.
var target_position: Vector3 = Vector3.ZERO


func setup(a: Agent) -> void:
	agent = a
	collision_layer = PhysicsLayers.AGENT
	collision_mask = 0
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.35
	capsule.height = 1.7
	var mat := StandardMaterial3D.new()
	mat.albedo_color = COLORS.get(a.kind, Color.GRAY).lightened(0.12 * (a.tier - 1))
	capsule.material = mat
	_mesh = MeshInstance3D.new()
	_mesh.mesh = capsule
	_mesh.position.y = 0.85
	add_child(_mesh)
	var nose := MeshInstance3D.new() # shows facing direction
	var box := BoxMesh.new()
	box.size = Vector3(0.2, 0.2, 0.3)
	nose.mesh = box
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
	_label.modulate = Color("e8e8f0")
	_label.position.y = 2.15
	_label.visibility_range_end = 30.0
	add_child(_label)


func refresh(t: float, delta: float) -> void:
	var p := agent.position_at(t)
	position = Vector3(p.x, 0.0, p.z)
	var dir := agent.heading_at(t)
	if dir.length_squared() > 0.0:
		rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), minf(1.0, delta * 10.0))
	elif agent.task == &"gather":
		var n := agent.position.direction_to(_target_hint())
		if n.length_squared() > 0.0:
			rotation.y = atan2(-n.x, -n.z)
	# Working animation: a little bob while gathering / crafting.
	if agent.task == &"gather" or agent.task == &"craft":
		_bob += delta * 8.0
		_mesh.rotation.x = sin(_bob) * 0.25
	else:
		_mesh.rotation.x = 0.0


func _target_hint() -> Vector3:
	return target_position
