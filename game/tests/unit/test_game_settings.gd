extends TestCase


func test_clamping() -> void:
	var s := GameSettings.new()
	s.camera_pitch = 10.0
	assert_eq(s.camera_pitch, GameSettings.PITCH_MIN)
	s.ui_scale = 9.0
	assert_eq(s.ui_scale, GameSettings.UI_SCALE_MAX)


func test_invalid_values_fall_back() -> void:
	var s := GameSettings.new()
	s.language = "xx"
	assert_eq(s.language, "en")
	s.joystick_mode = "weird"
	assert_eq(s.joystick_mode, "auto")


func test_roundtrip() -> void:
	var a := GameSettings.new()
	a.camera_pitch = 60.0
	a.ui_scale = 1.25
	a.language = "en"
	a.joystick_mode = "on"
	var b := GameSettings.new()
	b.from_dict(a.to_dict())
	assert_eq(b.to_dict(), a.to_dict())


func test_minimap_scale_clamped_and_saved() -> void:
	var s := GameSettings.new()
	assert_eq(s.minimap_scale, 1.0)
	s.minimap_scale = 5.0
	assert_eq(s.minimap_scale, GameSettings.MINIMAP_SCALE_MAX)
	s.minimap_scale = 1.3
	var copy := GameSettings.new()
	copy.from_dict(s.to_dict())
	assert_true(is_equal_approx(copy.minimap_scale, 1.3), "minimap scale round trip")
