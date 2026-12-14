extends TestCase


func test_biome_overrides_defaults() -> void:
	var l := BiomeLook.from_dicts({"saturation": 0.9, "contrast": 1.1}, {"saturation": 1.2, "fog": "ff0000", "grass": 40})
	assert_almost_eq(l.get_f("saturation"), 1.2, 0.0001, "biome wins")
	assert_almost_eq(l.get_f("contrast"), 1.1, 0.0001, "default kept")
	assert_eq(l.get_c("fog"), Color("ff0000"))
	assert_false(l.values.has("grass"), "keys that are not looks are ignored")


func test_zone_darkens_and_dulls() -> void:
	var l := BiomeLook.from_dicts({}, {"fog": "ffffff", "fog_max": 0.25, "shafts": 1.0})
	var z := l.with_zone({"fog": "000000", "fog_mix": 0.5, "fog_mult": 2.0, "light_mult": 0.8, "saturation_mult": 0.5})
	assert_almost_eq(z.get_f("fog_max"), 0.5, 0.0001)
	assert_almost_eq(z.get_f("light"), 0.8, 0.0001)
	assert_almost_eq(z.get_f("saturation"), 0.5, 0.0001)
	assert_almost_eq(z.get_c("fog").r, 0.5, 0.01)
	assert_almost_eq(l.get_f("fog_max"), 0.25, 0.0001, "the biome look itself is unchanged")
	assert_almost_eq(l.with_zone({}).get_f("fog_max"), 0.25, 0.0001, "no zone, same look")


func test_blend_moves_towards_target() -> void:
	var a := BiomeLook.from_dicts({}, {"saturation": 1.0, "fog": "000000"})
	var b := BiomeLook.from_dicts({}, {"saturation": 2.0, "fog": "ffffff"})
	var moved := a.blend(b, 0.25)
	assert_almost_eq(a.get_f("saturation"), 1.25, 0.0001)
	assert_almost_eq(a.get_c("fog").g, 0.25, 0.001)
	assert_true(moved > 0.2, "reports the change")
	assert_true(a.distance(b) > 0.7)
	a.blend(b, 1.0)
	assert_almost_eq(a.distance(b), 0.0, 0.0001, "full blend reaches the target")


func test_neutral_curve_is_identity() -> void:
	var l := BiomeLook.new()
	for x: float in [0.0, 0.2, 0.5, 1.0]:
		var c := l.grade_curve(x)
		assert_almost_eq(c.r, x, 0.0001)
		assert_almost_eq(c.b, x, 0.0001)


func test_curve_tints_shadows_and_lights() -> void:
	var l := BiomeLook.from_dicts({}, {"shadow_tint": "0000ff", "shadow_mix": 0.5, "light_tint": "ffcc88", "light_mix": 0.5})
	var dark := l.grade_curve(0.0)
	assert_true(dark.b > 0.4 and dark.r < 0.01, "black lifted towards the shadow colour")
	var bright := l.grade_curve(0.9)
	assert_true(bright.r > bright.b, "bright tones warm")
	var img := l.grade_image(16)
	assert_eq(img.get_width(), 16)


func test_gamma_darkens_middle_tones() -> void:
	var l := BiomeLook.from_dicts({"gamma": 1.5}, {})
	assert_true(l.grade_curve(0.5).g < 0.4, "middle darker")
	assert_almost_eq(l.grade_curve(1.0).g, 1.0, 0.0001, "white stays white")
	assert_almost_eq(l.grade_curve(0.0).g, 0.0, 0.0001, "black stays black")
