class_name Player
extends CharacterBody3D
## Player character (greybox capsule). Moves by direct input (keyboard/joystick,
## camera-relative) or by click/tap-to-move along a route around water and
## mountains (`router`). Walks on the terrain height (Ground); `walkable` keeps it
## out of lakes and off cliffs.
## Direct input always cancels click-to-move.

signal destination_changed(target: Vector3, active: bool)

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

## (from, to) -> PackedVector3Array; empty Callable = straight line.
var router: Callable
## (Vector3) -> bool; empty Callable = everywhere.
var walkable: Callable

var _follower := PathFollower.new()
var _body: Node3D


func _ready() -> void:
	motion_mode = CharacterBody3D.MOTION_MODE_FLOATING # height comes from the terrain
	_build_greybox()


## Walks to `point` around obstacles (straight line without a router).
func move_to(point: Vector3) -> void:
	var path := PackedVector3Array([point])
	if router.is_valid():
		path = router.call(global_position, point)
		if path.size() > 1:
			path = path.slice(1) # starts where we stand
	_follower.set_path(path)
	destination_changed.emit(_follower.final_point(), true)


func stop() -> void:
	if _follower.is_active():
		_follower.clear()
		destination_changed.emit(Vector3.ZERO, false)


## Direction the character looks (flat, unit length).
func facing() -> Vector3:
	var f := -_body.global_transform.basis.z
	f.y = 0.0
	return f.normalized() if f.length() > 0.01 else Vector3(0, 0, -1)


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
	if dir.length() > 0.01 and walkable.is_valid():
		dir = _open_direction(dir)
	velocity.x = dir.x * speed
	velocity.z = dir.z * speed
	velocity.y = 0.0
	move_and_slide()
	global_position.y = Ground.height(global_position.x, global_position.z)

	if dir.length() > 0.01:
		var target_yaw := atan2(-dir.x, -dir.z)
		_body.rotation.y = lerp_angle(_body.rotation.y, target_yaw, 1.0 - exp(-TURN_SHARPNESS * delta))


## Direction that doesn't walk into water / a cliff: slides along the edge.
func _open_direction(dir: Vector3) -> Vector3:
	const LOOK := 0.6
	var p := global_position
	if walkable.call(p + dir * LOOK):
		return dir
	for d: Vector3 in [Vector3(dir.x, 0, 0), Vector3(0, 0, dir.z)]:
		if d.length() > 0.2 and walkable.call(p + d.normalized() * LOOK):
			return d.normalized() * d.length()
	if not walkable.call(p):
		return dir # stuck inside: let it walk out
	return Vector3.ZERO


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
