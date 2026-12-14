class_name CharacterModel
extends Node3D
## Animated human from assets/characters/player.glb (the hero: tools/models/gen_human.py <out.glb> --game, D-398):
## shows the worn armor (Outfit), the tool or weapon in hand, the weapon carried at the belt, and plays one
## clip at a time. The model is in metres, painted in vertex colours and faces +Z; this node turns it to
## face -Z (Godot forward).

const SCENE := preload("res://assets/characters/player.glb")
## Tools and weapons per tier, one mesh each ("axe_t1", "sword_t3" ...), modelled in tool space: handle +Y,
## working edge -Z, 1 unit = HEIGHT metres (tools/models/gen_held_items.py); the glTF export turned its Z-up
## into Y-up, TOOL_SOCKET turns it back.
const HELD_ITEMS := preload("res://assets/models/held_items.glb")
const TOOL_SOCKET := Basis(Vector3.RIGHT, PI / 2.0)
## Places for held and carried items, in the skeleton's space at rest (metres, T-pose with the palms down;
## +X is the character's left, +Y up, +Z forward): [bone, grip centre, towards the tip, out of the flat side].
## The item's -Z (blade edge, axe bit, back of the bow) then looks along tip x side. In the fists the handle
## runs forward and the working edge along the knuckles, as the clips expect (humanoid_rig.GRIP_AXIS,
## edge_axis): the clips turn it away from the figure. A hanging arm turns "towards the shoulder" up.
## Weapons are carried at the belt (Outfit.CARRY); off-hand items go to the left arm in a fight and to the
## back or the belt outside it (Outfit.OFFHAND).
const HAND := &"hand"
const PLACES := {
	&"hand": [&"hand_r", Vector3(-0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"belt_left": [&"root", Vector3(0.27, 0.99, 0.0), Vector3(0.1, -0.85, -0.5), Vector3(1.0, 0.0, 0.0)],
	&"belt_right": [&"root", Vector3(-0.27, 0.98, -0.03), Vector3(-0.08, -0.97, -0.2), Vector3(-1.0, 0.0, 0.0)],
	&"left_forearm": [&"arm_lower_l", Vector3(0.652, 1.49, -0.05), Vector3(-1.0, 0.0, 0.0), Vector3(0.0, 1.0, 0.0)],
	&"left_hand": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(-0.7, 0.3, 0.64), Vector3(0.0, 1.0, 0.0)],
	&"left_hand_flat": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"back": [&"chest", Vector3(0.0, 1.27, -0.235), Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_weapon": [&"chest", Vector3(-0.24, 0.98, -0.245), Vector3(0.53, 0.85, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_spear": [&"chest", Vector3(-0.22, 0.8, -0.245), Vector3(0.34, 0.94, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_bow": [&"chest", Vector3(0.0, 1.3, -0.24), Vector3(0.43, 0.9, 0.0), Vector3(0.0, 0.0, -1.0)],
	&"back_crossbow": [&"chest", Vector3(0.0, 1.12, -0.25), Vector3(0.0, 0.0, -1.0), Vector3(-1.0, 0.0, 0.0)],
	&"left_hand_bow": [&"hand_l", Vector3(0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, -1.0, 0.0)],
	&"right_hand_crossbow": [&"hand_r", Vector3(-0.851, 1.356, -0.047), Vector3(0.0, 0.0, 1.0), Vector3(0.0, 1.0, 0.0)],
	&"belt_back": [&"chest", Vector3(-0.12, 1.0, -0.2), Vector3(0.0, 1.0, 0.0), Vector3(0.0, 0.0, -1.0)],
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
var _armor_tint: String = ""
var _draw_distance: float = 0.0
var _shadows: bool = true
## Tool meshes by name with game materials, shared by all characters.
static var _tool_meshes: Dictionary[StringName, Mesh] = {}


func _ready() -> void:
	var model := SCENE.instantiate() as Node3D
	model.rotation.y = PI
	add_child(model)
	_collect(model)
	if _anim:
		for n in _anim.get_animation_list():
			if StringName(n.trim_suffix("_pole")) in Outfit.LOOPED:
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
		if Outfit.shows(n.name, {}) == null: # the bare body under the clothes is never seen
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
		m.material_override = paint_of(m.name, _armor_tint)


## Colour (hex) the armor pieces are multiplied by ("" = as painted): bandits wear theirs blackened.
func set_armor_tint(tint: String) -> void:
	_armor_tint = tint
	set_outfit(_outfit)


## Material of a model node: armor pieces of a tinted character (bandits) take the tint; other pieces may be
## lifted per set (data/visuals.json "character_paint": the game's tone curve crushed the dark leather of the
## sheets into maroon and the grey trousers into black).
static func paint_of(node_name: String, armor_tint: String = "") -> Material:
	var armor := Outfit.is_armor(node_name)
	if armor and armor_tint != "":
		return paint(Color(armor_tint))
	var lifts: Dictionary = Data.gd.visuals.get("character_paint", {}) if Data.gd else {}
	var key := node_name.to_lower().get_slice("_", 1) if armor else node_name.to_lower()
	var g: Array = lifts.get(key, [])
	return paint(Color(float(g[0]), float(g[1]), float(g[2])) if g.size() == 3 else Color.WHITE)


## One material per colour multiplier (components may pass 1 to lift) for everything painted in vertex
## colours by tools/models/gen_humanoids.py.
static func paint(color: Color = Color.WHITE) -> Material:
	var key := StringName("body" + str(color))
	if not _tool_mats.has(key):
		var m := StandardMaterial3D.new()
		m.vertex_color_use_as_albedo = true
		m.roughness = 0.95
		# Little sky in the sheen: dark leather and cloth turned purple from the blue sky's reflection.
		m.metallic_specular = 0.15
		# The side away from the sun still reads (the sheets' colours, not a black shape from the top camera).
		m.diffuse_mode = BaseMaterial3D.DIFFUSE_LAMBERT_WRAP
		m.albedo_color = color
		_tool_mats[key] = m
	return _tool_mats[key]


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
	var mi := attach(_skeleton, slot)
	if mi == null:
		return null
	_apply_draw(mi)
	_carried[slot] = mi
	return mi


## An empty mesh holder at PLACES[slot] on `skeleton` (any skeleton of the player model: bandit monsters
## use it too), or null when the place or its bone is missing.
static func attach(skeleton: Skeleton3D, slot: StringName) -> MeshInstance3D:
	if skeleton == null or not PLACES.has(slot):
		return null
	var d: Array = PLACES[slot]
	var bi := skeleton.find_bone(String(d[0]))
	if bi < 0:
		return null
	var tip := (d[2] as Vector3).normalized()
	var side := ((d[3] as Vector3) - tip * (d[3] as Vector3).dot(tip)).normalized()
	var want := Transform3D(Basis(side, tip, side.cross(tip)), d[1]) * Transform3D(TOOL_SOCKET.scaled(Vector3.ONE * HEIGHT), Vector3.ZERO)
	var socket := BoneAttachment3D.new()
	socket.bone_name = String(d[0])
	skeleton.add_child(socket)
	var mi := MeshInstance3D.new()
	mi.transform = skeleton.get_bone_global_rest(bi).affine_inverse() * want
	socket.add_child(mi)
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
		_tool = attach(_skeleton, HAND)
		if _tool == null:
			return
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


## Starts `name` unless it is already playing (idle / walk / run with a staff or spear drawn: their "_pole"
## variants). `speed`: m/s for walk / run (0 = clip speed).
func play(name: StringName, blend: float = 0.2, speed: float = 0.0) -> void:
	if _anim == null or not _anim.has_animation(name):
		return
	var base := name
	if _drawn and _tool_name == &"" and Outfit.is_pole(_weapon) and _anim.has_animation(String(name) + "_pole"):
		name = StringName(String(name) + "_pole") # a staff or a spear stands upright in the fist
	if clip != name:
		clip = name
		_anim.play(name, blend)
	_anim.speed_scale = clampf(speed / CLIP_SPEED[base], 0.6, 1.6) if speed > 0.0 and CLIP_SPEED.has(base) else 1.0


## Stops the playing clip at `share` of its length (dev: screenshots of one moment of a shot or a blow).
func hold_at(share: float) -> void:
	if _anim == null or _anim.assigned_animation == "":
		return
	var name := _anim.assigned_animation
	_anim.stop() # no blend from the clip before: paused mid-blend it would still show that one
	_anim.play(name, 0.0)
	_anim.seek(_anim.current_animation_length * clampf(share, 0.0, 1.0), true)
	_anim.pause()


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
