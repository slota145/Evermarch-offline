class_name Player
extends CharacterBody3D
## Player character (greybox capsule). Moves by direct input (keyboard/joystick,
## camera-relative) or by click/tap-to-move along the navigation mesh.
## Direct input always cancels click-to-move.

signal destination_changed(target: Vector3, active: bool)

const GRAVITY := 20.0
const TURN_SHARPNESS := 14.0

@export var move_speed: float = 5.5

var camera_yaw: float = 0.0
## Multiplier from carried weight (set by the world from the inventory).
var load_speed_factor: float = 1.0
var display_name: String = "Wędrowiec"
## Greybox look from the character creator.
var body_color: Color = Color("3d6fb6")
var height_scale: float = 1.0
var build_scale: float = 1.0

var _follower := PathFollower.new()
var _body: Node3D


func _ready() -> void:
	_build_greybox()


## Walks to `point` along the navigation mesh (straight line if no path found).
func move_to(point: Vector3) -> void:
	var map := get_world_3d().navigation_map
	var path := NavigationServer3D.map_get_path(map, global_position, point, true)
	if path.is_empty():
		path = PackedVector3Array([point])
	_follower.set_path(path)
	destination_changed.emit(_follower.final_point(), true)


func stop() -> void:
	if _follower.is_active():
		_follower.clear()
		destination_changed.emit(Vector3.ZERO, false)


func face_towards(point: Vector3) -> void:
	var d := point - global_position
	if Vector2(d.x, d.z).length() > 0.01:
		_body.rotation.y = atan2(-d.x, -d.z)


func is_moving_to_destination() -> bool:
	return _follower.is_active()


func _physics_process(delta: float) -> void:
	var input := GameInput.get_move_input()
	var dir := Vector3.ZERO
	var speed_factor := 1.0
	if input.length() > 0.05:
		stop()
		dir = MoveMath.input_to_world(input.normalized(), camera_yaw)
		speed_factor = input.length()
	elif _follower.is_active():
		dir = _follower.next_direction(global_position)
		if not _follower.is_active():
			destination_changed.emit(Vector3.ZERO, false)

	var speed := move_speed * speed_factor * load_speed_factor
	velocity.x = dir.x * speed
	velocity.z = dir.z * speed
	if is_on_floor():
		velocity.y = -0.5
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()

	if dir.length() > 0.01:
		var target_yaw := atan2(-dir.x, -dir.z)
		_body.rotation.y = lerp_angle(_body.rotation.y, target_yaw, 1.0 - exp(-TURN_SHARPNESS * delta))


func _build_greybox() -> void:
	var shape := CapsuleShape3D.new()
	shape.radius = 0.4
	shape.height = 1.8
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = 0.9
	add_child(col)

	_body = Node3D.new()
	_body.scale = Vector3(build_scale, height_scale, build_scale)
	add_child(_body)
	var capsule := CapsuleMesh.new()
	capsule.radius = 0.4
	capsule.height = 1.8
	var mat := StandardMaterial3D.new()
	mat.albedo_color = body_color
	capsule.material = mat
	var mesh := MeshInstance3D.new()
	mesh.mesh = capsule
	mesh.position.y = 0.9
	_body.add_child(mesh)
	# "Nose" so facing direction is visible.
	var nose_mesh := BoxMesh.new()
	nose_mesh.size = Vector3(0.25, 0.2, 0.35)
	var nose_mat := StandardMaterial3D.new()
	nose_mat.albedo_color = Color("f0d080")
	nose_mesh.material = nose_mat
	var nose := MeshInstance3D.new()
	nose.mesh = nose_mesh
	nose.position = Vector3(0, 1.4, -0.4)
	_body.add_child(nose)
