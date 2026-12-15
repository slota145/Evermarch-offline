class_name AgentView
extends StaticBody3D
## A simulated player near the camera: animated character (CharacterModel) + name tag.
## Pure presentation: position comes from the Agent (sim) every frame.

## Models farther than this from the camera are not drawn (phones).
const DRAW_DISTANCE := 40.0

var agent: Agent
var bandit: bool = false
## Guild tag shown after the name ("" = no guild); set by the view manager.
var guild_tag: String = ""
var model: CharacterModel
var _label: Label3D
var _hp: Label3D
var _last: Vector3 = Vector3.INF
var _speed: float = 0.0
## Set by the manager while the agent fights: swinging a weapon right now.
var attacking: bool = false
## Model of the agent's weapon (Outfit.weapon_node), set by the manager; drawn while fighting.
var weapon: StringName = &""
## Model of the agent's off-hand item (Outfit.offhand_node), set by the manager.
var offhand: StringName = &""
## Where the agent is working (resource node), set by the manager.
var target_position: Vector3 = Vector3.ZERO


## `look`: the player's own character (colour and silhouette), else null.
func setup(a: Agent, look: PlayerCharacter = null, is_bandit: bool = false) -> void:
	agent = a
	bandit = is_bandit
	collision_layer = PhysicsLayers.AGENT
	collision_mask = 0
	model = CharacterModel.new()
	if look:
		model.scale = Vector3(look.build, look.height, look.build)
	add_child(model)
	model.set_draw_distance(DRAW_DISTANCE)
	model.set_shadows(false)
	if look and look.equipment:
		model.set_outfit(Outfit.from_equipment(look.equipment, look.equipment.data), Outfit.tiers_from_equipment(look.equipment, look.equipment.data))
	else:
		var outfit := Outfit.for_agent(a.kind, a.tier, String(a.id), bandit)
		model.set_outfit(outfit, Outfit.agent_tiers(a.tier, String(a.id), outfit))
		if bandit: # black armor, like the bandit monsters (data/visuals.json monster_models.bandit)
			model.set_armor_tint(str((MonsterView.models.get("bandit", {}) as Dictionary).get("armor_tint", "")))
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


## Health bar over the head while hurt / fighting (ratio < 0 hides it).
func set_health(ratio: float) -> void:
	_hp.visible = ratio >= 0.0 and ratio < 0.999
	if _hp.visible:
		var full := clampi(roundi(ratio * 10.0), 0, 10)
		_hp.text = "■".repeat(full) + "□".repeat(10 - full)


## Party members get a golden name tag.
func set_in_party(v: bool) -> void:
	_label.modulate = Color("ffd36a") if v else (Color("9fd8ff") if agent.owned else (Color("ff7a6a") if bandit else Color("e8e8f0")))
	_label.text = ("★ " if v else "") + ("☠ " if bandit else "") + agent.display_name \
		+ (" [%s]" % guild_tag if not guild_tag.is_empty() else "")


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
	if delta > 0.0:
		var moved := 0.0 if _last == Vector3.INF else Vector2(position.x - _last.x, position.z - _last.z).length()
		_speed = lerpf(_speed, moved / delta, minf(1.0, delta * 6.0)) if moved < 5.0 else 0.0
	_last = position
	_animate()


## Walk / run while moving; at work: the gathering clip with its tool, crafting by hand, fighting.
func _animate() -> void:
	var clip := Outfit.move_clip(_speed)
	var tool := &""
	if clip == &"idle":
		match agent.task:
			&"gather":
				clip = Outfit.gather_clip(agent.tool_type)
				tool = Outfit.tool_node(agent.tool_type, agent.tier)
			&"craft":
				clip = &"gather"
			&"fight":
				clip = Outfit.attack_clip(StringName(String(weapon).get_slice("_t", 0))) if attacking else &"idle"
	model.set_tool(tool)
	model.set_weapon(weapon, agent.task == &"fight")
	model.set_offhand(offhand, agent.task == &"fight")
	model.play(clip, 0.2, _speed)


func _target_hint() -> Vector3:
	return target_position
