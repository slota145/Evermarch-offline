extends TestCase


func _assert_vec(actual: Vector3, expected: Vector3, msg: String = "") -> void:
	assert_true(actual.is_equal_approx(expected), "expected %s, got %s %s" % [expected, actual, msg])


func test_forward_with_default_camera_goes_minus_z() -> void:
	_assert_vec(MoveMath.input_to_world(Vector2(0, -1), 0.0), Vector3(0, 0, -1))


func test_right_with_default_camera_goes_plus_x() -> void:
	_assert_vec(MoveMath.input_to_world(Vector2(1, 0), 0.0), Vector3(1, 0, 0))


func test_rotated_camera() -> void:
	# Camera turned 90° left (yaw +90°): "forward" on screen is world -X.
	_assert_vec(MoveMath.input_to_world(Vector2(0, -1), PI / 2), Vector3(-1, 0, 0))
