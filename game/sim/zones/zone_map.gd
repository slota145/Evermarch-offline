class_name ZoneMap
extends RefCounted
## Danger zones of the world (rules.json "zones"): rings around cities (blue near
## the town, yellow further out, red beyond) plus special areas (the black
## "Dark Forest"). Each zone type has its rules: durability loss on death, whether
## the bag is lost, whether outlaws (PK) operate there, loot and gathering bonuses.

const BLUE := &"blue"
const YELLOW := &"yellow"
const RED := &"red"
const BLACK := &"black"
const ORDER: Array[StringName] = [BLUE, YELLOW, RED, BLACK]

var data: GameData
var _rings: Array[Dictionary] = [] # {zone, radius}, by radius
var _outer: StringName = RED
var _areas: Array[Dictionary] = [] # {zone, rect: Rect2 (x, z), name}
var _types: Dictionary = {}
var _centers: Array[Vector3] = []


func _init(game_data: GameData) -> void:
	data = game_data
	var cfg: Dictionary = data.rules.get("zones", {})
	for r: Dictionary in cfg.get("rings", []):
		_rings.append({"zone": StringName(str(r.get("zone", "blue"))), "radius": float(r.get("radius", 0.0))})
	_rings.sort_custom(func(a: Dictionary, b: Dictionary) -> bool: return a["radius"] < b["radius"])
	_outer = StringName(str(cfg.get("outer", "red")))
	for ar: Dictionary in cfg.get("areas", []):
		var r: Array = ar.get("rect", [0, 0, 0, 0])
		var rect := Rect2(Vector2(float(r[0]), float(r[1])), Vector2(float(r[2]) - float(r[0]), float(r[3]) - float(r[1])))
		_areas.append({"zone": StringName(str(ar.get("zone", "black"))), "rect": rect.abs(), "name": str(ar.get("name", ""))})
	_types = cfg.get("types", {})
	for c: CityDef in data.cities.values():
		_centers.append(c.center)


## Zone at a ground position. Without zone data everything is blue.
func zone_at(pos: Vector3) -> StringName:
	var p := Vector2(pos.x, pos.z)
	for ar in _areas:
		if (ar["rect"] as Rect2).has_point(p):
			return ar["zone"]
	if _rings.is_empty():
		return BLUE
	var d := INF
	for c in _centers:
		d = minf(d, p.distance_to(Vector2(c.x, c.z)))
	for r in _rings:
		if d < r["radius"]:
			return r["zone"]
	return _outer


## Name key of a special area at `pos` ("" if none).
func area_at(pos: Vector3) -> String:
	var p := Vector2(pos.x, pos.z)
	for ar in _areas:
		if (ar["rect"] as Rect2).has_point(p):
			return ar["name"]
	return ""


func rule(zone: StringName, key: String, default: Variant) -> Variant:
	return _types.get(String(zone), {}).get(key, default)


func color(zone: StringName) -> Color:
	return Color.from_string(str(rule(zone, "color", "808080")), Color.GRAY)


## Durability (percent points) worn items lose on death here.
func durability_loss(zone: StringName) -> float:
	return float(rule(zone, "durability_loss", 0.0))


## Whether dying here drops the bag. With PK off, red and black act like yellow.
func bag_loss(zone: StringName, pk_mode: StringName) -> bool:
	return bool(rule(zone, "bag_loss", false)) and pk_mode != &"off"


## Outlaws (bandit agents) attack people here.
func is_lawless(zone: StringName) -> bool:
	return bool(rule(zone, "pk", false))


func loot_mult(zone: StringName) -> float:
	return float(rule(zone, "loot_mult", 1.0))


## Chance of one extra unit per gather.
func gather_bonus(zone: StringName) -> float:
	return float(rule(zone, "gather_bonus", 0.0))


## Translation key of a zone name (ZONE_BLUE...).
static func name_key(zone: StringName) -> String:
	return "ZONE_" + String(zone).to_upper()
