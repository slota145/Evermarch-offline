class_name CityDef
extends RefCounted
## Static definition of a city (data/cities.json): prices, layout, demand.
## Layout coordinates are on the ground plane (x, z); offsets are relative to `center`.

var id: StringName
## Price multipliers keyed by item id or item category (item id wins).
var price_mod: Dictionary = {}
var center: Vector3 = Vector3.ZERO
var half_size: float = 12.0
## Gate openings (offsets from center) on the wall line.
var gates: Array[Vector3] = [Vector3(0, 0, 12)]
var gate_width: float = 5.0
## Half extent of the central plaza (0: none) and width of the main streets.
var plaza: float = 0.0
var street_width: float = 0.0
## Station id -> offset from center of the point in front of its door (includes "market").
var stations: Dictionary[StringName, Vector3] = {}
## Station id -> direction its door faces (unit, ground plane).
var station_front: Dictionary[StringName, Vector3] = {}
## Building lots (data/town_layouts.json, turned): {rect: Rect2 (offsets x, z),
## door: Vector3 offset, front: Vector3, station: StringName or plot: StringName, size}.
var lots: Array[Dictionary] = []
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
## What the character creator shows (D-384): {biome, resources: [kind...], difficulty 1..2}.
var start_info: Dictionary = {}

var _nav: CityNav


## `layouts`: data/town_layouts.json (a city with "layout" takes its size, gates and lots from there).
static func from_dict(d: Dictionary, layouts: Dictionary = {}) -> CityDef:
	var c := CityDef.new()
	c.id = StringName(d["id"])
	c.price_mod = d.get("price_mod", {})
	c.start_info = d.get("start", {})
	c.center = _v(d.get("center", [0, 0]))
	c.half_size = float(d.get("half_size", 12.0))
	c.gates = [_v(d.get("gate", [0, c.half_size]))]
	var st: Dictionary = d.get("stations", {})
	for k: String in st:
		c.stations[StringName(k)] = _v(st[k])
		c.station_front[StringName(k)] = Vector3(0, 0, 1)
	var layout: Dictionary = layouts.get(str(d.get("layout", "")), {})
	if not layout.is_empty():
		c._apply_layout(layout, int(d.get("layout_turn", 0)))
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


func _apply_layout(l: Dictionary, turn: int) -> void:
	var basis := Basis(Vector3.UP, -PI / 2.0 * posmod(turn, 4))
	var tv := func(v: Vector3) -> Vector3: return (basis * v).snapped(Vector3(0.01, 0.01, 0.01))
	half_size = float(l.get("half_size", half_size))
	gate_width = float(l.get("gate_width", gate_width))
	plaza = float(l.get("plaza", 0.0))
	street_width = float(l.get("street_width", 0.0))
	gates.clear()
	for g: Variant in l.get("gates", []):
		gates.append(tv.call(_v(g)))
	if gates.is_empty():
		gates.append(Vector3(0, 0, half_size))
	stations.clear()
	station_front.clear()
	const FACES := {"n": Vector3(0, 0, -1), "s": Vector3(0, 0, 1), "e": Vector3(1, 0, 0), "w": Vector3(-1, 0, 0)}
	for ld: Dictionary in l.get("lots", []):
		var r: Array = ld.get("rect", [0, 0, 0, 0])
		var a: Vector3 = tv.call(Vector3(float(r[0]), 0, float(r[1])))
		var b: Vector3 = tv.call(Vector3(float(r[2]), 0, float(r[3])))
		var rect := Rect2(Vector2(minf(a.x, b.x), minf(a.z, b.z)), Vector2(absf(b.x - a.x), absf(b.z - a.z)))
		var lot := {"rect": rect, "door": tv.call(_v(ld.get("door", [0, 0]))),
			"front": tv.call(FACES.get(str(ld.get("face", "s")), Vector3(0, 0, 1))),
			"station": StringName(str(ld.get("station", ""))), "plot": StringName(str(ld.get("plot", ""))),
			"size": StringName(str(ld.get("size", "small")))}
		lots.append(lot)
		if lot["station"] != &"":
			stations[lot["station"]] = lot["door"]
			station_front[lot["station"]] = lot["front"]


static func _v(a: Variant) -> Vector3:
	return Vector3(float(a[0]), 0.0, float(a[1])) if a is Array and a.size() >= 2 else Vector3.ZERO


## Translation key of the city name, e.g. CITY_DAWNHOLD.
func name_key() -> String:
	return "CITY_" + String(id).to_upper()


## Base price of an item in this city (silver per unit).
func base_price(item: ItemDef) -> float:
	var mod := float(price_mod.get(String(item.id), price_mod.get(String(item.category), 1.0)))
	return maxf(1.0, item.value * mod)


## World position of a station / the market (ground level, in front of its door).
func station_pos(station: StringName) -> Vector3:
	return center + stations.get(station, Vector3.ZERO)


## Where someone waits at a station: in front of the door, spread sideways by `spread` (-1..1).
func station_spot(station: StringName, spread: float) -> Vector3:
	var f: Vector3 = station_front.get(station, Vector3(0, 0, 1))
	return station_pos(station) + f * 1.0 + Vector3(-f.z, 0, f.x) * spread * 2.5


## A spot around the market stalls (`spot`: offset 3.2..4.5 m from agents.json spread).
func market_spot(spot: Vector3) -> Vector3:
	for lot in lots:
		if lot["station"] == &"market":
			return center + Vector3((lot["rect"] as Rect2).get_center().x, 0, (lot["rect"] as Rect2).get_center().y) + spot * 1.6
	return station_pos(&"market") + spot


## Gate point (world) just inside (`offset` < 0) or outside (> 0) the wall.
func gate_point(index: int, offset: float) -> Vector3:
	var g := gates[index]
	return center + g * ((half_size + offset) / maxf(1.0, g.length()))


## Index of the gate that makes the shortest walk from `inside` to `outside`.
func best_gate(inside: Vector3, outside: Vector3) -> int:
	var best := 0
	var best_d := INF
	for i in gates.size():
		var g := gate_point(i, 0.0)
		var d := Vector2(g.x - inside.x, g.z - inside.z).length() + Vector2(g.x - outside.x, g.z - outside.z).length()
		if d < best_d:
			best_d = d
			best = i
	return best


## Walkable-ground grid inside the walls (lazily built).
func nav() -> CityNav:
	if _nav == null:
		_nav = CityNav.new(self)
	return _nav


func is_inside(p: Vector3) -> bool:
	return absf(p.x - center.x) < half_size and absf(p.z - center.z) < half_size


## Walking route between two points (no world map): around buildings, through the
## best gate when crossing the wall.
func route(from: Vector3, to: Vector3) -> PackedVector3Array:
	var a := is_inside(from)
	var b := is_inside(to)
	if a and b:
		return nav().route(from, to)
	if not a and not b:
		return PackedVector3Array([from, to])
	var g := best_gate(from, to) if a else best_gate(to, from)
	var pts := PackedVector3Array()
	if a:
		pts.append_array(nav().route(from, gate_point(g, -3.0)))
		pts.append(gate_point(g, 3.0))
		pts.append(to)
	else:
		pts.append(from)
		pts.append(gate_point(g, 3.0))
		pts.append_array(nav().route(gate_point(g, -3.0), to))
	return pts


## A lot with a building on it (stations; plots once built).
func lot_built(lot: Dictionary) -> bool:
	return lot["station"] != &"" or bool(lot.get("built", false))
