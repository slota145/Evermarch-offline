class_name CharacterModel
extends Node3D
## Animated human from assets/characters/human.glb: shows the worn armor (Outfit), the tool or weapon
## in hand, the weapon carried at the belt, and plays one clip at a time. The model faces +X and is 1 unit tall; this node turns it to face
## -Z (Godot forward) and scales it to HEIGHT metres.

const SCENE := preload("res://assets/characters/human.glb")
## Tools and weapons per tier, one mesh each ("axe_t1", "sword_t3" ...), modelled in the space of the
## "Tool" bone (tools/models/gen_held_items.py); the glTF export turned its Z-up into Y-up, this turns it back.
const HELD_ITEMS := preload("res://assets/models/held_items.glb")
const TOOL_BONE := "Tool"
const TOOL_SOCKET := Basis(Vector3.RIGHT, PI / 2.0)
## Places for items outside the right hand, in the skeleton's space at rest (model units, 1 = body height;
## +X is forward, +Y up, -Z the character's left): [bone, grip centre, towards the tip, out of the flat side].
## Weapons are carried at the belt (Outfit.CARRY); off-hand items go to the left arm in a fight and to the
## back or the belt outside it (Outfit.OFFHAND).
const PLACES := {
	&"belt_left": [&"Hip", Vector3(0.035, 0.585, -0.172), Vector3(-0.5, -0.85, -0.1), Vector3(0.0, 0.0, -1.0)],
	&"belt_right": [&"Hip", Vector3(-0.05, 0.58, 0.17), Vector3(-0.2, -0.97, 0.08), Vector3(0.0, 0.0, 1.0)],
	&"left_forearm": [&"L_Forearm", Vector3(-0.017, 0.644, -0.285), Vector3(-0.3, 0.65, 0.7), Vector3(0.0, 0.72, -0.69)],
	&"left_hand": [&"L_Hand", Vector3(-0.022, 0.512, -0.333), Vector3(0.109, 0.935, 0.336), Vector3(-0.447, 0.509, -0.736)],
	&"left_hand_flat": [&"L_Hand", Vector3(-0.022, 0.512, -0.333), Vector3(0.891, 0.328, -0.314), Vector3(-0.447, 0.509, -0.736)],
	&"back": [&"Spine02", Vector3(-0.1, 0.70, 0.0), Vector3(0.0, 1.0, 0.0), Vector3(-1.0, 0.0, 0.0)],
	&"back_weapon": [&"Spine02", Vector3(-0.13, 0.5, 0.12), Vector3(0.0, 0.85, -0.53), Vector3(-1.0, 0.0, 0.0)],
	&"back_spear": [&"Spine02", Vector3(-0.13, 0.42, 0.1), Vector3(0.0, 0.94, -0.34), Vector3(-1.0, 0.0, 0.0)],
	&"back_bow": [&"Spine02", Vector3(-0.13, 0.72, 0.0), Vector3(0.0, 0.9, -0.43), Vector3(-1.0, 0.0, 0.0)],
	&"back_crossbow": [&"Spine02", Vector3(-0.15, 0.6, 0.0), Vector3(-1.0, 0.0, 0.0), Vector3(0.0, 0.0, 1.0)],
	&"left_hand_bow": [&"L_Hand", Vector3(-0.022, 0.512, -0.333), Vector3(0.104, 0.84, 0.533), Vector3(0.485, -0.51, 0.71)],
	&"right_hand_crossbow": [&"R_Hand", Vector3(-0.022, 0.512, 0.333), Vector3(0.004, 0.874, -0.486), Vector3(-0.351, 0.456, 0.818)],
	&"belt_back": [&"Spine02", Vector3(-0.115, 0.56, 0.07), Vector3(0.0, 1.0, 0.0), Vector3(-1.0, 0.0, 0.0)],
}
const HEIGHT := 1.8
## Locomotion clips are played faster or slower to match the speed (m/s at speed_scale 1).
const CLIP_SPEED := {&"walk": 1.9, &"run": 5.0}

var clip: StringName = &""
## A lit torch also lights its surroundings (set for the player only: lights cost on phones).
var torch_light: bool = false
var _anim: AnimationPlayer
var _meshes: Array[MeshInstance3D] = []
var _skeleton: Skeleton3D
var _tool: MeshInstance3D
var _tool_name: StringName = &""
var _weapon: StringName = &""
var _drawn: bool = false
var _offhand: StringName = &""
var _offhand_drawn: bool = false
var _hand_name: StringName = &""
var _carried: Dictionary[StringName, MeshInstance3D] = {}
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


## Shows one tool in the right hand (Outfit.tool_node, e.g. "axe_t3") or none (&""); the tool takes the
## hand from a drawn weapon.
func set_tool(node: StringName) -> void:
	_tool_name = node
	_update_held()


## The weapon the character owns (Outfit.weapon_node, e.g. "sword_t3"; &"" = none or no model) and whether
## it is drawn (in hand) or carried at its place (Outfit.carry_slot).
func set_weapon(node: StringName, drawn: bool) -> void:
	_weapon = node
	_drawn = drawn
	_update_held()


## The off-hand item the character wears (Outfit.offhand_node, e.g. "shield_t2"; &"" = none) and whether it
## is in use (fight): then on the left arm, else at its carry place (Outfit.offhand_place).
func set_offhand(node: StringName, drawn: bool) -> void:
	_offhand = node
	_offhand_drawn = drawn
	_update_held()


func _update_held() -> void:
	var hand := _tool_name if _tool_name != &"" else (_weapon if _drawn else &"")
	var shown: Dictionary[StringName, StringName] = {}
	var held_at := Outfit.drawn_place(hand) if hand == _weapon else &""
	if held_at != &"": # bows are held in their own way, not in the tool grip
		shown[held_at] = hand
		hand = &""
	_show_in_hand(hand)
	var carried := _weapon if _weapon != &"" and held_at == &"" and hand != _weapon else &""
	if carried != &"":
		shown[Outfit.carry_slot(carried)] = carried
	if _offhand != &"":
		var place := Outfit.offhand_place(_offhand, _offhand_drawn, _tool_name != &"")
		if place != &"":
			shown[place] = _offhand
	for s: StringName in _carried:
		if not shown.has(s):
			_carried[s].visible = false
	for s: StringName in shown:
		var mi := _carry_mesh(s)
		if mi:
			mi.mesh = item_mesh(shown[s])
			mi.visible = mi.mesh != null
			_set_fire(mi, shown[s])


## Torch models are unlit: a TorchFire on the mesh while it shows a torch, or a fire staff in the hand.
func _set_fire(mi: MeshInstance3D, node: StringName) -> void:
	var old := mi.get_node_or_null(^"Fire")
	var kind := String(node).get_slice("_t", 0)
	var want := kind == "torch" or (kind == "fire_staff" and mi == _tool)
	if old and (not want or old.get_meta(&"node", &"") != node):
		mi.remove_child(old)
		old.queue_free()
		old = null
	if want and old == null:
		var f := TorchFire.new()
		f.name = &"Fire"
		f.set_meta(&"node", node)
		if kind == "torch":
			f.setup(String(node).get_slice("_t", 1).to_int(), torch_light, _draw_distance)
		else:
			f.setup(1, torch_light, _draw_distance, 0.75)
			f.position = TorchFire.STAFF_ORIGIN
		mi.add_child(f)


func _carry_mesh(slot: StringName) -> MeshInstance3D:
	if _carried.has(slot):
		return _carried[slot]
	if not PLACES.has(slot):
		return null
	var d: Array = PLACES[slot]
	var bi := _skeleton.find_bone(String(d[0])) if _skeleton else -1
	if bi < 0:
		return null
	var tip := (d[2] as Vector3).normalized()
	var side := ((d[3] as Vector3) - tip * (d[3] as Vector3).dot(tip)).normalized()
	var want := Transform3D(Basis(side, tip, side.cross(tip)), d[1]) * Transform3D(TOOL_SOCKET, Vector3.ZERO)
	var socket := BoneAttachment3D.new()
	socket.bone_name = String(d[0])
	_skeleton.add_child(socket)
	var mi := MeshInstance3D.new()
	mi.transform = _skeleton.get_bone_global_rest(bi).affine_inverse() * want
	socket.add_child(mi)
	_apply_draw(mi)
	_carried[slot] = mi
	return mi


func _show_in_hand(node: StringName) -> void:
	if node == _hand_name:
		return
	_hand_name = node
	var mesh := item_mesh(node)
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
	_set_fire(_tool, node)


## Mesh of a held tool or weapon by name, with game materials (null when there is none).
static func item_mesh(node: StringName) -> Mesh:
	if node == &"":
		return null
	if _tool_meshes.is_empty():
		var root := HELD_ITEMS.instantiate()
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
	for m: MeshInstance3D in [_tool] + _carried.values():
		if m:
			_apply_draw(m)


func set_shadows(on: bool) -> void:
	_shadows = on
	for m: MeshInstance3D in _meshes:
		_apply_draw(m)
	for m: MeshInstance3D in [_tool] + _carried.values():
		if m:
			_apply_draw(m)


func _apply_draw(m: MeshInstance3D) -> void:
	m.visibility_range_end = _draw_distance
	var fire := m.get_node_or_null(^"Fire") as TorchFire
	if fire:
		fire.set_draw_distance(_draw_distance)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_ON if _shadows else GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
