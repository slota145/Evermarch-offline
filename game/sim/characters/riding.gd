class_name Riding
extends RefCounted
## Riding state of the active character: getting on takes a short cast (broken by
## moving or being hit); a hit or using a skill throws the rider off.

signal changed

const CAST := 1.5
## Moving farther than this during the cast cancels it.
const CAST_MOVE := 0.6

var mounted: bool = false
## End of the mounting cast (-1: not casting).
var cast_end: float = -1.0
var _cast_pos: Vector3


func casting() -> bool:
	return cast_end >= 0.0


## Mounting cast progress 0..1 at time `t` (0 when not casting).
func cast_ratio(t: float) -> float:
	return clampf(1.0 - (cast_end - t) / CAST, 0.0, 1.0) if casting() else 0.0


func start(t: float, pos: Vector3) -> void:
	cast_end = t + CAST
	_cast_pos = pos
	changed.emit()


## Finishes the cast when due. Returns true when the rider just got on.
func update(t: float, pos: Vector3) -> bool:
	if not casting():
		return false
	if Vector2(pos.x - _cast_pos.x, pos.z - _cast_pos.z).length() > CAST_MOVE:
		reset()
		return false
	if t < cast_end:
		return false
	cast_end = -1.0
	mounted = true
	changed.emit()
	return true


## Off the mount and no cast in progress.
func reset() -> void:
	if mounted or casting():
		mounted = false
		cast_end = -1.0
		changed.emit()
