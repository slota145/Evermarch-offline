extends TestCase


func test_follows_waypoints_in_order() -> void:
	var f := PathFollower.new()
	f.set_path(PackedVector3Array([Vector3(0, 0.5, 0), Vector3(10, 0.5, 0), Vector3(10, 0.5, 10)]))
	# Start point is reached immediately (ignoring the 0.5 m height gap).
	var d := f.next_direction(Vector3(0, 0, 0))
	assert_true(d.is_equal_approx(Vector3(1, 0, 0)), "heads to 2nd waypoint, got %s" % d)
	d = f.next_direction(Vector3(9.9, 0, 0))
	assert_true(d.distance_to(Vector3(0, 0, 1)) < 0.02, "turns to last waypoint, got %s" % d)


func test_finishes_at_end() -> void:
	var f := PathFollower.new()
	f.set_path(PackedVector3Array([Vector3(0, 0, 0), Vector3(5, 0, 0)]))
	assert_true(f.is_active())
	assert_eq(f.next_direction(Vector3(0, 0, 0)), Vector3(1, 0, 0))
	assert_eq(f.next_direction(Vector3(4.8, 0, 0)), Vector3.ZERO)
	assert_false(f.is_active())


func test_empty_path() -> void:
	var f := PathFollower.new()
	assert_false(f.is_active())
	assert_eq(f.next_direction(Vector3.ZERO), Vector3.ZERO)
