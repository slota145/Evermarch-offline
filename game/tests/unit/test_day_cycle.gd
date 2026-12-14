extends TestCase
## G1: time of day for the looks (core/day_cycle.gd, data/visuals.json).


func _cycle() -> DayCycle:
	return DayCycle.from_dict(GameData.load_from_dir().visuals.get("day", {}))


func test_hour_follows_game_time() -> void:
	var c := _cycle()
	assert_almost_eq(c.hour_at(0.0), c.start_hour, 1e-4)
	var day := c.cycle_minutes * 60.0
	assert_almost_eq(c.hour_at(day), c.start_hour, 1e-3, "full circle")
	assert_almost_eq(c.hour_at(day / 2.0), fposmod(c.start_hour + 12.0, 24.0), 1e-3)
	assert_almost_eq(c.hour_at(0.0, 3.0), c.start_hour + 3.0, 1e-4, "dev offset")


func test_values_interpolate_and_wrap() -> void:
	var c := _cycle()
	var noon: float = c.value("sun_energy", 12.0)
	var night: float = c.value("sun_energy", 1.0)
	assert_true(noon > night * 2.0, "noon much brighter than night")
	assert_true(c.value("sky_top", 23.9) is Color)
	var a: Color = c.value("sky_top", 23.99)
	var b: Color = c.value("sky_top", 0.0)
	assert_true(a.is_equal_approx(b) or (a - b).get_luminance() < 0.02, "no jump at midnight")
	# Halfway between two keys.
	var mid: float = c.value("sun_energy", 9.25)
	assert_true(mid > 0.9 and mid < 1.15)


func test_light_angles_day_and_night() -> void:
	var c := _cycle()
	assert_false(c.is_night(12.0))
	assert_true(c.is_night(23.0))
	assert_true(c.is_night(3.0))
	var noon := c.light_angles((c.dawn + c.dusk) / 2.0)
	assert_almost_eq(noon.x, c.sun_elevation.y, 0.5, "sun highest at midday")
	assert_true(c.light_angles(c.dawn + 0.1).x < 20.0, "low in the morning")
	var moon := c.light_angles(0.5)
	assert_true(moon.x >= 30.0, "moonlight from high up, readable shadows")


func test_sun_elevation_from_data() -> void:
	var c := DayCycle.from_dict({"dawn": 6.0, "dusk": 18.0, "sun_elevation": [10, 45]})
	assert_almost_eq(c.light_angles(12.0).x, 45.0, 0.5, "midday height from data")
	assert_almost_eq(c.light_angles(6.0).x, 10.0, 0.5, "dawn height from data")
