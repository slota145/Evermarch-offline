class_name MountView
extends Node3D
## The animal under a riding player: an animated model from data/visuals.json "mount_models"
## (coat and tack picked by the mount's tier), or greybox boxes for a kind without one.
## Pure presentation: Player feeds it its speed every frame.

## {kind: {model, scale, seat: [height, back], coats: [mesh per tier], tack, anims: {idle, walk, run},
## walk_speed, run_speed}}; set by GameWorld from data/visuals.json.
static var models: Dictionary = {}
const MODEL_ROOT := "res://assets/animals/"

## Where the rider's hips go, in the player's body space (metres), with the horse standing still.
var seat: Vector3 = Vector3(0, 1.3, 0)
## What the mount is doing: idle | walk | run (the rider's clip follows it).
var gait: String = "idle"
var _anim: AnimationPlayer
## The bone under the saddle and the seat in that bone's rest space (the rider rocks with the back).
var _skel: Skeleton3D
var _bone: int = -1
var _seat_in_bone: Vector3
var _rest_basis: Basis
var _anims: Dictionary = {}
var _walk_speed: float = 3.5
var _run_speed: float = 9.6
var _clip: String = ""


## Builds the mount of `kind` (horse | ox) at `tier` (1..6).
func setup(kind: StringName, tier: int) -> void:
	var m: Dictionary = models.get(String(kind), {})
	if m.is_empty():
		_greybox(kind == &"ox")
		return
	var scene := load(MODEL_ROOT + str(m["model"])) as PackedScene
	var model := scene.instantiate() as Node3D
	var s := float(m.get("scale", 1.0))
	model.scale = Vector3.ONE * s
	model.rotation.y = PI # models look along +Z, the player along -Z
	add_child(model)
	var coats: Array = m.get("coats", [])
	var coat := str(coats[clampi(tier - 1, 0, coats.size() - 1)]) if not coats.is_empty() else ""
	var tack := str(m.get("tack", "")) % tier if str(m.get("tack", "")).contains("%d") else ""
	var keep: Array[String] = [coat, tack]
	for mi: MeshInstance3D in model.find_children("*", "MeshInstance3D", true, false):
		if coats.is_empty() or String(mi.name) in keep:
			mi.material_override = MonsterView._painted(str(m.get("tint", "")))
		else:
			mi.get_parent().remove_child(mi)
			mi.free()
	var players := model.find_children("*", "AnimationPlayer", true, false)
	_anim = players[0] as AnimationPlayer if not players.is_empty() else null
	_anims = m.get("anims", {})
	_walk_speed = float(m.get("walk_speed", 3.5)) * s
	_run_speed = float(m.get("run_speed", 9.6)) * s
	var at: Array = m.get("seat", [1.3, 0.0])
	seat = Vector3(0, float(at[0]) * s, float(at[1]) * s)
	var skels := model.find_children("*", "Skeleton3D", true, false)
	if not skels.is_empty():
		_skel = skels[0] as Skeleton3D
		_bone = _skel.find_bone(str(m.get("seat_bone", "spine")))
		if _bone >= 0:
			# glTF: the model's back is -Z of its own space before the turn, up is +Y
			var rest := _skel.get_bone_global_rest(_bone)
			_seat_in_bone = rest.affine_inverse() * Vector3(0, float(at[0]), -float(at[1]))
			_rest_basis = rest.basis.orthonormalized()
	animate(0.0)


## The seat as it is this frame, in the space of this node's parent (the player's body): where the hips go
## and how the horse's back is turned against its rest (pitch and roll of the gait).
func seat_transform() -> Transform3D:
	if _skel == null or _bone < 0:
		return Transform3D(Basis(), seat)
	var pose := _skel.get_bone_global_pose(_bone)
	var skel_to_parent := (get_parent() as Node3D).global_transform.affine_inverse() * _skel.global_transform
	var at := skel_to_parent * (pose * _seat_in_bone)
	var turn := pose.basis.orthonormalized() * _rest_basis.inverse()
	var outer := skel_to_parent.basis.orthonormalized()
	return Transform3D(outer * turn * outer.inverse(), at)


## Picks and paces the clip for the speed over the ground (m/s).
func animate(speed: float) -> void:
	if _anim == null:
		return
	var kind := "idle"
	var rate := 1.0
	gait = "idle"
	if speed > 0.3:
		kind = "run" if speed > 0.5 * (_walk_speed + _run_speed) else "walk"
		rate = clampf(speed / (_run_speed if kind == "run" else _walk_speed), 0.5, 1.8)
	gait = kind
	var clip := str(_anims.get(kind, ""))
	if clip == "" or not _anim.has_animation(clip):
		return
	if clip != _clip:
		var a := _anim.get_animation(clip)
		a.loop_mode = Animation.LOOP_LINEAR # imported clips don't loop
		_anim.play(clip, 0.25)
		_clip = clip
	_anim.speed_scale = rate


func _greybox(ox: bool) -> void:
	var color := Color("5e4a3a") if ox else Color("7a5230")
	var torso := Vector3(1.0, 0.9, 1.9) if ox else Vector3(0.6, 0.75, 1.7)
	_box(torso, Vector3(0, 0.55 + torso.y / 2.0, 0), color)
	_box(Vector3(0.5, 0.5, 0.5) if ox else Vector3(0.32, 0.6, 0.55),
		Vector3(0, 1.1, -1.1) if ox else Vector3(0, 1.45, -1.0), color.darkened(0.15))
	for x in [-1, 1]:
		for z in [-1, 1]:
			_box(Vector3(0.16, 0.6, 0.16), Vector3(x * torso.x * 0.35, 0.3, z * torso.z * 0.35), color.darkened(0.3))
	seat = Vector3(0, 0.55 + torso.y + 0.4, 0)


func _box(size: Vector3, pos: Vector3, color: Color) -> void:
	var box := BoxMesh.new()
	box.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	box.material = mat
	var m := MeshInstance3D.new()
	m.mesh = box
	m.position = pos
	add_child(m)
