class_name FixedStepper
extends RefCounted
## Converts variable frame time into a whole number of fixed simulation steps.
## Pure logic (no nodes) so it can be unit-tested and reused headless.

## Seconds of simulated time per step.
var step: float
## Upper bound on steps per advance() call, to avoid a "spiral of death"
## after a long hitch (excess time is dropped).
var max_steps_per_advance: int
var _accumulator: float = 0.0


func _init(steps_per_second: float = 10.0, max_steps: int = 50) -> void:
	assert(steps_per_second > 0.0)
	step = 1.0 / steps_per_second
	max_steps_per_advance = max_steps


## Adds elapsed (already time-scaled) seconds; returns how many steps to run now.
func advance(delta: float) -> int:
	if delta <= 0.0:
		return 0
	_accumulator += delta
	var steps := int(floor(_accumulator / step + 1e-9))
	if steps > max_steps_per_advance:
		steps = max_steps_per_advance
		_accumulator = 0.0
	else:
		_accumulator -= steps * step
	return steps


## Fraction (0..1) of the next step already elapsed; for render interpolation.
func alpha() -> float:
	return clampf(_accumulator / step, 0.0, 1.0)


func reset() -> void:
	_accumulator = 0.0
