extends TestCase
## M10a: city layouts (data/town_layouts.json), gates and walking inside the walls.

var gd: GameData


func before_each() -> void:
	gd = GameData.load_from_dir()


func test_cities_use_the_layout() -> void:
	for c: CityDef in gd.cities.values():
		assert_eq(c.half_size, 32.0, "%s is 64x64" % c.id)
		assert_eq(c.gates.size(), 4, "four gates")
		for st in gd.get_stations():
			assert_true(c.stations.has(st), "%s has %s" % [c.id, st])
		assert_true(c.stations.has(&"market") and c.stations.has(&"bank"))
		var plots := 0
		for lot in c.lots:
			if lot["plot"] != &"":
				plots += 1
		assert_true(plots >= 8, "free plots to grow on: %d" % plots)


func test_turned_layouts_stay_inside_and_on_open_ground() -> void:
	var a: CityDef = gd.cities[&"dawnhold"]
	var b: CityDef = gd.cities[&"thornwood"]
	assert_ne(a.stations[&"smelter"], b.stations[&"smelter"], "turned layout")
	for c: CityDef in gd.cities.values():
		for lot in c.lots:
			var r: Rect2 = lot["rect"]
			assert_true(Rect2(-c.half_size, -c.half_size, c.half_size * 2, c.half_size * 2).encloses(r), "lot inside the walls")
			assert_false(r.has_point(Vector2((lot["door"] as Vector3).x, (lot["door"] as Vector3).z)), "door outside its building")
		for st: StringName in c.stations:
			assert_false(c.nav().is_blocked(c.station_pos(st)), "%s %s door is open" % [c.id, st])
			assert_false(c.nav().is_blocked(c.station_spot(st, 1.0)), "%s %s waiting spot is open" % [c.id, st])
		for i in 8:
			var spot := Vector3(cos(i * 0.8), 0, sin(i * 0.8)) * 4.5
			assert_false(c.nav().is_blocked(c.market_spot(spot)), "market spot open")


func test_routes_inside_go_around_buildings() -> void:
	for c: CityDef in gd.cities.values():
		var nav := c.nav()
		for gi in c.gates.size():
			for st: StringName in c.stations:
				var from := c.gate_point(gi, -3.0)
				var to := c.station_pos(st)
				var r := nav.route(from, to)
				assert_true(r[0].distance_to(from) < 0.01 and r[r.size() - 1].distance_to(to) < 0.01)
				for k in r.size() - 1:
					assert_true(nav.line_clear(r[k], r[k + 1]), "%s gate %d -> %s: segment %d clear" % [c.id, gi, st, k])


func test_leaving_uses_the_nearest_gate() -> void:
	var c: CityDef = gd.cities[&"dawnhold"]
	var west := c.center + Vector3(-200, 0, 0)
	var r := c.route(c.station_pos(&"smelter"), west)
	var gate := c.gate_point(c.best_gate(c.station_pos(&"smelter"), west), 0.0)
	assert_true(gate.x < c.center.x - 30.0, "west gate")
	var hit := false
	for p in r:
		hit = hit or p.distance_to(gate) < 4.0
	assert_true(hit, "walks out through it")
	assert_true(c.nav().is_blocked(c.center + Vector3(c.half_size - 0.5, 0, 10)), "wall blocks")
	assert_false(c.nav().is_blocked(c.gate_point(3, -0.5)), "gate is open")
