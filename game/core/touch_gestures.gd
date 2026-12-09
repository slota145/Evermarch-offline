class_name TouchGestures
extends RefCounted
## Interprets raw world touches (not on UI) as tap / one-finger drag / pinch.
## Feed it events via touch()/drag(); read results from the returned dictionaries.
## Pure logic: positions are in screen pixels, no nodes involved.

## Max movement (px) and duration (ms) for a touch to count as a tap.
const TAP_MAX_DISTANCE := 24.0
const TAP_MAX_MSEC := 350

var _touches: Dictionary[int, Vector2] = {}
var _start_pos: Dictionary[int, Vector2] = {}
var _start_time: Dictionary[int, int] = {}
var _moved_far: Dictionary[int, bool] = {}
var _was_multi: bool = false


## Returns {"tap": Vector2} when a finger lifts as a tap, otherwise {}.
func touch(index: int, pos: Vector2, pressed: bool, time_msec: int) -> Dictionary:
	if pressed:
		_touches[index] = pos
		_start_pos[index] = pos
		_start_time[index] = time_msec
		_moved_far[index] = false
		if _touches.size() > 1:
			_was_multi = true
		return {}
	if not _touches.has(index):
		return {}
	var result := {}
	var is_tap := not _was_multi and not _moved_far[index] \
		and time_msec - _start_time[index] <= TAP_MAX_MSEC
	if is_tap:
		result["tap"] = pos
	_touches.erase(index)
	_start_pos.erase(index)
	_start_time.erase(index)
	_moved_far.erase(index)
	if _touches.is_empty():
		_was_multi = false
	return result


## Returns {"rotate": float px} for one-finger drags, {"zoom": float ratio} for pinch.
func drag(index: int, pos: Vector2) -> Dictionary:
	if not _touches.has(index):
		return {}
	var result := {}
	if _touches.size() == 1:
		var dx := pos.x - _touches[index].x
		if _start_pos[index].distance_to(pos) > TAP_MAX_DISTANCE:
			_moved_far[index] = true
		if _moved_far[index]:
			result["rotate"] = dx
	elif _touches.size() == 2:
		var other := -1
		for k: int in _touches:
			if k != index:
				other = k
		var before := _touches[index].distance_to(_touches[other])
		var after := pos.distance_to(_touches[other])
		if before > 1.0 and after > 1.0:
			result["zoom"] = before / after
	_touches[index] = pos
	return result


func active_count() -> int:
	return _touches.size()


func reset() -> void:
	_touches.clear()
	_start_pos.clear()
	_start_time.clear()
	_moved_far.clear()
	_was_multi = false
