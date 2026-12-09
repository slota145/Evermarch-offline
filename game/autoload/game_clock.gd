extends Node
## Drives the fixed-rate simulation tick, independent of frame rate.
## Simulation systems connect to `sim_tick`; presentation uses `_process`.

signal sim_tick(tick: int, dt: float)

const TICKS_PER_SECOND := 10.0
const MAX_TIME_SCALE := 1000.0

var tick: int = 0
var paused: bool = false
var time_scale: float = 1.0:
	set(value):
		time_scale = clampf(value, 0.0, MAX_TIME_SCALE)
## Total simulated seconds since the world started.
var sim_time: float = 0.0

var _stepper := FixedStepper.new(TICKS_PER_SECOND, 2000)


func _process(delta: float) -> void:
	if paused:
		return
	var steps := _stepper.advance(delta * time_scale)
	for i in steps:
		tick += 1
		sim_time += _stepper.step
		sim_tick.emit(tick, _stepper.step)


func set_time(seconds: float) -> void:
	sim_time = seconds
	_stepper.reset()


func reset() -> void:
	tick = 0
	sim_time = 0.0
	_stepper.reset()
