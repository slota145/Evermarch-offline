class_name Player
extends CharacterBody3D
## Player character (animated model wearing its armor, see CharacterModel). Moves by direct input (keyboard/joystick,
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
## Rider meshes (lifted while mounted) and the greybox mount under them.
var _rider: Node3D
var _mount: Node3D
var _mount_kind: StringName = &""
var model: CharacterModel
## Set by the world each frame: work / skill clip and tool (&"" = none), dead.
var action_clip: StringName = &""
var action_tool: StringName = &""
## Set by the world: model of the equipped weapon (Outfit.weapon_node) and whether it is drawn (fighting).
var weapon: StringName = &""
var weapon_drawn: bool = false
## Model of the equipped off-hand item (Outfit.offhand_node), used together with the weapon.
var offhand: StringName = &""
var dead: bool = false
var _flinch: float = 0.0
## Dev mode: clip played instead of everything else (&"" = off).
var forced_clip: StringName = &""
## Dev: the forced clip stands still at this share of its length (-1 = plays).
var forced_at: float = -1.0
## Dev mode: tier of the tool shown with a forced mine / woodcut clip.
var forced_tier: int = 1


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
	_rider = Node3D.new()
	_body.add_child(_rider)
	model = CharacterModel.new()
	model.torch_light = true
	_rider.add_child(model)


## Armor shown on the character (Outfit.from_equipment).
func set_outfit(outfit: Dictionary) -> void:
	model.set_outfit(outfit)


## A short flinch when hit (only while standing still and not working).
func flinch() -> void:
	_flinch = 0.35


func _process(delta: float) -> void:
	_flinch -= delta
	var speed := Vector2(velocity.x, velocity.z).length() if is_physics_processing() else 0.0
	var clip := Outfit.move_clip(speed)
	var tool := &""
	if dead:
		clip = &"death"
	elif _mount_kind != &"":
		clip = &"idle"
	elif action_clip != &"" and (clip == &"idle" or action_tool == &""):
		clip = action_clip
		tool = action_tool
	elif clip == &"idle" and _flinch > 0.0:
		clip = &"hit"
	var drawn := weapon_drawn
	if forced_clip != &"":
		var kinds := {&"woodcut": &"axe", &"mine": &"pickaxe", &"gather": &"sickle", &"skin": &"skinning_knife"}
		tool = Outfit.tool_node(kinds.get(forced_clip, &""), forced_tier)
		clip = forced_clip
		drawn = clip in [&"attack", &"spell", &"bow", &"crossbow"] or String(clip).ends_with("_pole")
	model.set_tool(tool)
	model.set_weapon(weapon, drawn)
	model.set_offhand(offhand, drawn)
	model.play(clip, 0.15, speed)
	if forced_clip != &"" and forced_at >= 0.0:
		model.hold_at(forced_at)


## Shows the rider on a greybox mount (`kind`: horse | ox) or on foot (&"").
func set_mount(kind: StringName) -> void:
	if kind == _mount_kind:
		return
	_mount_kind = kind
	if _mount:
		_mount.queue_free()
		_mount = null
	_rider.position.y = 0.0
	if kind == &"":
		return
	var ox := kind == &"ox"
	var color := Color("5e4a3a") if ox else Color("7a5230")
	_mount = Node3D.new()
	_body.add_child(_mount)
	var torso := Vector3(1.0, 0.9, 1.9) if ox else Vector3(0.6, 0.75, 1.7)
	_mount_box(torso, Vector3(0, 0.55 + torso.y / 2.0, 0), color)
	_mount_box(Vector3(0.5, 0.5, 0.5) if ox else Vector3(0.32, 0.6, 0.55),
		Vector3(0, 1.1, -1.1) if ox else Vector3(0, 1.45, -1.0), color.darkened(0.15))
	for x in [-1, 1]:
		for z in [-1, 1]:
			_mount_box(Vector3(0.16, 0.6, 0.16), Vector3(x * torso.x * 0.35, 0.3, z * torso.z * 0.35), color.darkened(0.3))
	_rider.position.y = 0.55 + torso.y - 0.5


func _mount_box(size: Vector3, pos: Vector3, color: Color) -> void:
	var box := BoxMesh.new()
	box.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	box.material = mat
	var m := MeshInstance3D.new()
	m.mesh = box
	m.position = pos
	_mount.add_child(m)
