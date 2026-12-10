class_name CharacterModel
extends Node3D
## Animated human from assets/characters/human.glb: shows the worn armor (Outfit), the tool in hand
## and plays one clip at a time. The model faces +X and is 1 unit tall; this node turns it to face
## -Z (Godot forward) and scales it to HEIGHT metres.

const SCENE := preload("res://assets/characters/human.glb")
const HEIGHT := 1.8
## Locomotion clips are played faster or slower to match the speed (m/s at speed_scale 1).
const CLIP_SPEED := {&"walk": 1.9, &"run": 5.0}

var clip: StringName = &""
var _anim: AnimationPlayer
var _meshes: Array[MeshInstance3D] = []
var _tools: Dictionary[StringName, MeshInstance3D] = {}
var _outfit: Dictionary = {}


func _ready() -> void:
	var model := SCENE.instantiate() as Node3D
	model.rotation.y = PI / 2.0
	model.scale = Vector3.ONE * HEIGHT
	add_child(model)
	_collect(model)
	if _anim:
		for n in Outfit.LOOPED:
			if _anim.has_animation(n):
				_anim.get_animation(n).loop_mode = Animation.LOOP_LINEAR
	set_outfit(_outfit)
	set_tool(&"")
	play(&"idle", 0.0)


func _collect(n: Node) -> void:
	if n is AnimationPlayer and _anim == null:
		_anim = n
	elif n is MeshInstance3D:
		if n.name.begins_with("Tool_"):
			_tools[StringName(n.name)] = n
		else:
			_meshes.append(n)
	for c in n.get_children():
		_collect(c)


func set_outfit(outfit: Dictionary) -> void:
	_outfit = outfit.duplicate()
	for m in _meshes:
		var s: Variant = Outfit.shows(m.name, _outfit)
		if s != null:
			m.visible = s


## Shows one tool node (Outfit.tool_node) or none.
func set_tool(node: StringName) -> void:
	for n: StringName in _tools:
		_tools[n].visible = n == node


## Starts `name` unless it is already playing. `speed`: m/s for walk / run (0 = clip speed).
func play(name: StringName, blend: float = 0.2, speed: float = 0.0) -> void:
	if _anim == null or not _anim.has_animation(name):
		return
	if clip != name:
		clip = name
		_anim.play(name, blend)
	_anim.speed_scale = clampf(speed / CLIP_SPEED[name], 0.6, 1.6) if speed > 0.0 and CLIP_SPEED.has(name) else 1.0


## Hides the model beyond `metres` from the camera (0 = always drawn).
func set_draw_distance(metres: float) -> void:
	for m: MeshInstance3D in _meshes + _tools.values():
		m.visibility_range_end = metres


func set_shadows(on: bool) -> void:
	for m: MeshInstance3D in _meshes + _tools.values():
		m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if on else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
