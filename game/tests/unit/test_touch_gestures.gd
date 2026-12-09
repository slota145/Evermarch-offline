extends TestCase

var g: TouchGestures


func before_each() -> void:
	g = TouchGestures.new()


func test_quick_touch_is_tap() -> void:
	g.touch(0, Vector2(100, 100), true, 0)
	var r := g.touch(0, Vector2(105, 102), false, 150)
	assert_eq(r.get("tap"), Vector2(105, 102))


func test_long_press_is_not_tap() -> void:
	g.touch(0, Vector2(100, 100), true, 0)
	assert_false(g.touch(0, Vector2(100, 100), false, 1000).has("tap"))


func test_drag_rotates_and_is_not_tap() -> void:
	g.touch(0, Vector2(100, 100), true, 0)
	assert_false(g.drag(0, Vector2(110, 100)).has("rotate"), "small move is still a potential tap")
	var r := g.drag(0, Vector2(160, 100))
	assert_almost_eq(r.get("rotate", 0.0), 50.0)
	assert_false(g.touch(0, Vector2(160, 100), false, 100).has("tap"))


func test_pinch_zoom() -> void:
	g.touch(0, Vector2(100, 100), true, 0)
	g.touch(1, Vector2(200, 100), true, 0)
	var r := g.drag(1, Vector2(300, 100))
	assert_almost_eq(r.get("zoom", 0.0), 0.5, 1e-5, "fingers apart -> zoom in (ratio < 1)")
	assert_false(g.touch(1, Vector2(300, 100), false, 50).has("tap"), "multi-touch never taps")
	assert_false(g.touch(0, Vector2(100, 100), false, 60).has("tap"))
	assert_eq(g.active_count(), 0)


func test_unknown_index_ignored() -> void:
	assert_eq(g.drag(5, Vector2.ZERO), {})
	assert_eq(g.touch(5, Vector2.ZERO, false, 0), {})
