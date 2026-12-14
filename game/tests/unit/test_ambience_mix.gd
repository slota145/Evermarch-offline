extends TestCase

const EFFECTS := {
	"snowfall": {},
	"butterflies": {"when": "day"},
	"fireflies": {"when": "night", "day_share": 0.25},
}


func test_biome_names_its_effects() -> void:
	var t := AmbienceMix.targets(EFFECTS, {"snowfall": 0.8, "unknown": 1.0}, {}, 1.0)
	assert_almost_eq(float(t["snowfall"]), 0.8, 0.0001)
	assert_almost_eq(float(t["butterflies"]), 0.0, 0.0001, "not named by the biome")
	assert_false(t.has("unknown"), "effects without a definition are left out")


func test_zone_adds_and_caps() -> void:
	var t := AmbienceMix.targets(EFFECTS, {"snowfall": 0.8}, {"snowfall": 0.6}, 1.0)
	assert_almost_eq(float(t["snowfall"]), 1.0, 0.0001)


func test_day_and_night_effects() -> void:
	var place := {"butterflies": 1.0, "fireflies": 1.0, "snowfall": 1.0}
	var day := AmbienceMix.targets(EFFECTS, place, {}, 1.0)
	var night := AmbienceMix.targets(EFFECTS, place, {}, 0.0)
	assert_almost_eq(float(day["butterflies"]), 1.0, 0.0001)
	assert_almost_eq(float(night["butterflies"]), 0.0, 0.0001, "butterflies sleep at night")
	assert_almost_eq(float(day["fireflies"]), 0.25, 0.0001, "a few fireflies by day")
	assert_almost_eq(float(night["fireflies"]), 1.0, 0.0001)
	assert_almost_eq(float(night["snowfall"]), 1.0, 0.0001, "snow falls at any hour")


func test_step_fades_in_and_out() -> void:
	var mix := AmbienceMix.new()
	assert_true(mix.step({"snowfall": 1.0}, 0.4))
	assert_almost_eq(mix.get_f("snowfall"), 0.4, 0.0001)
	mix.step({"snowfall": 1.0}, 0.4)
	mix.step({"snowfall": 1.0}, 0.4)
	assert_almost_eq(mix.get_f("snowfall"), 1.0, 0.0001, "never past the target")
	assert_false(mix.step({"snowfall": 1.0}, 0.4), "settled")
	# The player left the biome: the effect is no longer a target at all.
	assert_true(mix.step({}, 0.4))
	assert_almost_eq(mix.get_f("snowfall"), 0.6, 0.0001)
	assert_almost_eq(mix.get_f("dust"), 0.0, 0.0001, "unknown effects read as 0")


func test_shown_count_follows_strength_and_quality() -> void:
	assert_eq(AmbienceMix.shown(400, 1.0, 1.0), 400)
	assert_eq(AmbienceMix.shown(400, 0.5, 0.5), 100)
	assert_eq(AmbienceMix.shown(400, 2.0, 1.0), 400, "strength is capped")
	assert_eq(AmbienceMix.shown(400, 1.0, 0.0), 0)
