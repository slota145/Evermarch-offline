class_name CityDef
extends RefCounted
## Static definition of a city (data/cities.json): prices, layout, demand.
## Layout coordinates are on the ground plane (x, z); offsets are relative to `center`.

var id: StringName
## Price multipliers keyed by item id or item category (item id wins).
var price_mod: Dictionary = {}
var center: Vector3 = Vector3.ZERO
var half_size: float = 12.0
## Gate opening (offset from center), on the wall line.
var gate: Vector3 = Vector3(0, 0, 12)
## Station id -> offset from center (includes "market").
var stations: Dictionary[StringName, Vector3] = {}
## Typical distance from the town to resource nodes of tier 1..6 (abstract gathering trips).
var gather_distance: Array[float] = [80.0, 200.0, 330.0, 450.0, 560.0, 680.0]
## Units per day the city itself consumes (buys on its market): a source of silver, a sink of goods.
var demand_per_day: Dictionary[StringName, float] = {}
## City buy price as a ratio of the base price (adapts over time).
var demand_price: float = 0.95
## City shop: item -> price ratio to base. Always for sale, unlimited (a price ceiling;
## silver paid leaves the economy).
var shop: Dictionary[StringName, float] = {}
## How fast sector tiers grow with the distance from this city (1 = normal; outposts
## have a small safe ring).
var tier_growth: float = 1.0
## Simulated players living here (-1: agents.json per_city).
var agents: int = -1
## Monster camps around the city: {monster, tier, pos (absolute world x, z), count}.
var camps: Array[Dictionary] = []


static func from_dict(d: Dictionary) -> CityDef:
	var c := CityDef.new()
	c.id = StringName(d["id"])
	c.price_mod = d.get("price_mod", {})
	c.center = _v(d.get("center", [0, 0]))
	c.half_size = float(d.get("half_size", 12.0))
	c.gate = _v(d.get("gate", [0, 12]))
	var st: Dictionary = d.get("stations", {})
	for k: String in st:
		c.stations[StringName(k)] = _v(st[k])
	var gdist: Array = d.get("gather_distance", [])
	for i in mini(gdist.size(), c.gather_distance.size()):
		c.gather_distance[i] = float(gdist[i])
	var dem: Dictionary = d.get("demand_per_day", {})
	for k: String in dem:
		c.demand_per_day[StringName(k)] = float(dem[k])
	c.demand_price = float(d.get("demand_price", 0.95))
	c.tier_growth = float(d.get("tier_growth", 1.0))
	c.agents = int(d.get("agents", -1))
	var sh: Dictionary = d.get("shop", {})
	for k: String in sh:
		c.shop[StringName(k)] = float(sh[k])
	for camp: Dictionary in d.get("camps", []):
		c.camps.append({"monster": StringName(str(camp.get("monster", ""))), "tier": clampi(int(camp.get("tier", 1)), 1, GameData.MAX_TIER),
			"pos": _v(camp.get("pos", [0, 0])), "count": maxi(1, int(camp.get("count", 1)))})
	return c


static func _v(a: Variant) -> Vector3:
	return Vector3(float(a[0]), 0.0, float(a[1])) if a is Array and a.size() >= 2 else Vector3.ZERO


## Translation key of the city name, e.g. CITY_DAWNHOLD.
func name_key() -> String:
	return "CITY_" + String(id).to_upper()


## Base price of an item in this city (silver per unit).
func base_price(item: ItemDef) -> float:
	var mod := float(price_mod.get(String(item.id), price_mod.get(String(item.category), 1.0)))
	return maxf(1.0, item.value * mod)


## World position of a station / the market (ground level).
func station_pos(station: StringName) -> Vector3:
	return center + stations.get(station, Vector3.ZERO)


func is_inside(p: Vector3) -> bool:
	return absf(p.x - center.x) < half_size and absf(p.z - center.z) < half_size


## Walking route between two points, through the gate when crossing the wall.
func route(from: Vector3, to: Vector3) -> PackedVector3Array:
	var pts := PackedVector3Array([from])
	var a := is_inside(from)
	var b := is_inside(to)
	if a != b:
		var gate_in := center + gate * ((half_size - 3.0) / maxf(1.0, gate.length()))
		var gate_out := center + gate * ((half_size + 3.0) / maxf(1.0, gate.length()))
		if a:
			pts.append(gate_in)
			pts.append(gate_out)
		else:
			pts.append(gate_out)
			pts.append(gate_in)
	pts.append(to)
	return pts
