extends TestCase


func test_whole_steps() -> void:
	var s := FixedStepper.new(10.0)
	assert_eq(s.advance(0.35), 3)
	assert_almost_eq(s.alpha(), 0.5)


func test_accumulates_small_deltas() -> void:
	var s := FixedStepper.new(10.0)
	var total := 0
	for i in 100:
		total += s.advance(0.016)
	# 1.6 s at 10 steps/s
	assert_eq(total, 16)


func test_ignores_non_positive() -> void:
	var s := FixedStepper.new(10.0)
	assert_eq(s.advance(0.0), 0)
	assert_eq(s.advance(-1.0), 0)


func test_clamps_after_hitch() -> void:
	var s := FixedStepper.new(10.0, 5)
	assert_eq(s.advance(10.0), 5)
	assert_eq(s.advance(0.0), 0)
	assert_almost_eq(s.alpha(), 0.0)
