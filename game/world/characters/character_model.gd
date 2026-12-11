class_name CharacterModel
extends Node3D
## Animated human from assets/characters/human.glb: shows the worn armor (Outfit), the tool in hand
## and plays one clip at a time. The model faces +X and is 1 unit tall; this node turns it to face
## -Z (Godot forward) and scales it to HEIGHT metres.

const SCENE := preload("res://assets/characters/human.glb")
## Hand tools per tier, one mesh each ("axe_t1" ...), modelled in the space of the "Tool" bone
## (tools/models/gen_held_tools.py); the glTF export turned its Z-up into Y-up, this turns it back.
const HELD_TOOLS := preload("res://assets/models/held_tools.glb")
const TOOL_BONE := "Tool"
const TOOL_SOCKET := Basis(Vector3.RIGHT, PI / 2.0)
const HEIGHT := 1.8
## Locomotion clips are played faster or slower to match the speed (m/s at speed_scale 1).
const CLIP_SPEED := {&"walk": 1.9, &"run": 5.0}

var clip: StringName = &""
var _anim: AnimationPlayer
var _meshes: Array[MeshInstance3D] = []
var _skeleton: Skeleton3D
var _tool: MeshInstance3D
var _tool_name: StringName = &""
var _outfit: Dictionary = {}
var _draw_distance: float = 0.0
var _shadows: bool = true
## Tool meshes by name with game materials, shared by all characters.
static var _tool_meshes: Dictionary[StringName, Mesh] = {}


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
	elif n is Skeleton3D and _skeleton == null:
		_skeleton = n
	elif n is MeshInstance3D:
		if n.name.begins_with("Tool_"): # old tools baked into the character, replaced by HELD_TOOLS
			n.queue_free()
			return
		_meshes.append(n)
	for c in n.get_children():
		_collect(c)


func set_outfit(outfit: Dictionary) -> void:
	_outfit = outfit.duplicate()
	for m in _meshes:
		var s: Variant = Outfit.shows(m.name, _outfit)
		if s != null:
			m.visible = s


## Shows one tool in the right hand (Outfit.tool_node, e.g. "axe_t3") or none (&"").
func set_tool(node: StringName) -> void:
	if node == _tool_name:
		return
	_tool_name = node
	var mesh := tool_mesh(node)
	if mesh == null:
		if _tool:
			_tool.visible = false
		return
	if _tool == null:
		if _skeleton == null or _skeleton.find_bone(TOOL_BONE) < 0:
			return
		var socket := BoneAttachment3D.new()
		socket.bone_name = TOOL_BONE
		_skeleton.add_child(socket)
		_tool = MeshInstance3D.new()
		_tool.transform = Transform3D(TOOL_SOCKET, Vector3.ZERO)
		socket.add_child(_tool)
		_apply_draw(_tool)
	_tool.mesh = mesh
	_tool.visible = true


## Mesh of a held tool by name, with game materials (null when there is none).
static func tool_mesh(node: StringName) -> Mesh:
	if node == &"":
		return null
	if _tool_meshes.is_empty():
		var root := HELD_TOOLS.instantiate()
		for mi: MeshInstance3D in root.find_children("*", "MeshInstance3D", true, false):
			var mesh := mi.mesh.duplicate() as Mesh
			for i in mesh.get_surface_count():
				mesh.surface_set_material(i, _tool_material(mesh.surface_get_material(i)))
			_tool_meshes[StringName(mi.name)] = mesh
		root.free()
	return _tool_meshes.get(node)


## Painted vertex colours (sRGB), matte; surfaces named "Glow" (gems) are not darkened by the light.
static func _tool_material(src: Material) -> StandardMaterial3D:
	var glow := src != null and src.resource_name == "Glow"
	var key := &"glow" if glow else &"paint"
	if not _tool_mats.has(key):
		var m := StandardMaterial3D.new()
		m.vertex_color_use_as_albedo = true
		m.vertex_color_is_srgb = true
		# Matte: a flat blade facing the sun turned white with the default specular.
		m.roughness = 0.9
		m.metallic_specular = 0.15
		if glow:
			m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		_tool_mats[key] = m
	return _tool_mats[key]


static var _tool_mats: Dictionary[StringName, StandardMaterial3D] = {}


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
	_draw_distance = metres
	for m: MeshInstance3D in _meshes:
		_apply_draw(m)
	if _tool:
		_apply_draw(_tool)


func set_shadows(on: bool) -> void:
	_shadows = on
	for m: MeshInstance3D in _meshes:
		_apply_draw(m)
	if _tool:
		_apply_draw(_tool)


func _apply_draw(m: MeshInstance3D) -> void:
	m.visibility_range_end = _draw_distance
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if _shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
