class_name PlayerCharacter
extends RefCounted
## One of the player's character slots in a world. The active one is controlled by
## the player; the others live on as simulated players (AgentPopulation, owned agents)
## doing their chosen activity. Silver, market orders and town storage are shared
## by all characters of the player (one account); bags and positions are not.

## Activities of inactive characters: rest or gather one kind of resource node.
const ACTIVITIES: Array[StringName] = [&"rest", &"tree", &"rock", &"ore", &"fiber", &"herb"]
## Painted portraits to choose from (assets/portraits/portrait_01..NN).
const PORTRAITS := 12

var id: StringName
var display_name: String = "Wędrowiec"
var color: Color = Color("3d6fb6")
## Silhouette scales (greybox): height 0.9–1.1, build (width) 0.85–1.2.
var height: float = 1.0
var build: float = 1.0
## Chosen portrait, 1..PORTRAITS.
var portrait: int = 1
var position: Vector3 = Vector3(0, 0.1, 6)
var inventory: Inventory
var activity: StringName = &"rest"
var created_at: float = 0.0
## City the character started in (D-384).
var home: StringName = &""
var equipment: Equipment
## Chosen skill per weapon type and button: "sword.q" -> skill id.
var skill_choices: Dictionary = {}
## Combat specializations (weapon and armor types).
var mastery: Mastery


func _init(game_data: GameData) -> void:
	inventory = Inventory.new(game_data, game_data.rule_int("bag_slots", 30), game_data.rule_float("bag_capacity", 100.0))
	equipment = Equipment.new(game_data)
	mastery = Mastery.new(game_data)
	equipment.mastery = mastery
	equipment.changed.connect(func() -> void:
		inventory.bonus_capacity = equipment.carry_bonus()
		inventory.set_bonus_slots(equipment.bag_slot_bonus()))


## Starting gear (combat.json "start_gear"), worn.
func wear_start_gear(game_data: GameData) -> void:
	for id: Variant in game_data.combat.get("start_gear", []):
		equipment.wear(StringName(str(id)))


## Applies creator choices: {name, color (html), height, build, portrait}.
func apply_look(desc: Dictionary) -> void:
	var n := str(desc.get("name", display_name)).strip_edges()
	if not n.is_empty():
		display_name = n.left(20)
	color = Color.from_string(str(desc.get("color", color.to_html(false))), color)
	height = clampf(float(desc.get("height", height)), 0.85, 1.15)
	build = clampf(float(desc.get("build", build)), 0.8, 1.25)
	portrait = clampi(int(desc.get("portrait", portrait)), 1, PORTRAITS)


func to_dict() -> Dictionary:
	return {
		"id": String(id), "name": display_name, "color": color.to_html(false),
		"height": height, "build": build, "portrait": portrait,
		"position": [position.x, position.y, position.z],
		"inventory": inventory.to_dict(), "activity": String(activity), "created_at": created_at, "home": String(home),
		"equipment": equipment.to_dict(), "skills": skill_choices.duplicate(),
		"wear": equipment.wear_to_dict(), "mastery": mastery.to_dict(),
	}


func load_dict(d: Dictionary) -> void:
	id = StringName(str(d.get("id", "c1")))
	apply_look(d)
	var pos: Array = d.get("position", [])
	if pos.size() == 3:
		position = Vector3(float(pos[0]), float(pos[1]), float(pos[2]))
	inventory.load_dict(d.get("inventory", {}))
	var act := StringName(str(d.get("activity", "rest")))
	activity = act if ACTIVITIES.has(act) else &"rest"
	created_at = float(d.get("created_at", 0.0))
	home = StringName(str(d.get("home", "")))
	equipment.load_dict(d.get("equipment", {}))
	skill_choices = (d.get("skills", {}) as Dictionary).duplicate()
	equipment.wear_load_dict(d.get("wear", {}))
	mastery.load_dict(d.get("mastery", {}))
