class_name PathFollower
extends RefCounted
## Follows a polyline path on the XZ plane. Waypoint reach is measured in 2D,
## so a navmesh floating slightly above the ground doesn't matter.
## Pure logic: reusable by the player and by simulated agents without nodes.

var waypoint_tolerance: float = 0.3
var arrive_tolerance: float = 0.5

var _path: PackedVector3Array = []
var _index: int = 0


func set_path(path: PackedVector3Array) -> void:
	_path = path
	_index = 0


func clear() -> void:
	_path = PackedVector3Array()
	_index = 0


func is_active() -> bool:
	return _index < _path.size()


func final_point() -> Vector3:
	return _path[_path.size() - 1] if not _path.is_empty() else Vector3.ZERO


## Returns the normalized XZ direction to walk in, or ZERO when finished.
func next_direction(position: Vector3) -> Vector3:
	while _index < _path.size():
		var is_last := _index == _path.size() - 1
		var tol := arrive_tolerance if is_last else waypoint_tolerance
		var to := _path[_index] - position
		to.y = 0.0
		if to.length() > tol:
			return to.normalized()
		_index += 1
	return Vector3.ZERO
