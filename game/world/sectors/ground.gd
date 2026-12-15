class_name Ground
extends RefCounted
## Terrain height for views: the simulation is flat (y = 0), the 3D layer lifts
## everything onto the hills. Set `map` when a world is shown.

static var map: WorldMap


## A flat pocket outside the world (the instanced guild seat, M11b): inside `_flat_rect`
## (world x, z) the ground is `_flat_height`.
static var _flat_rect := Rect2()
static var _flat_on: bool = false
static var _flat_height: float = 0.0


static func set_flat(rect: Rect2, y: float) -> void:
	_flat_rect = rect
	_flat_height = y
	_flat_on = true


static func clear_flat() -> void:
	_flat_on = false


static func height(x: float, z: float) -> float:
	if _flat_on and _flat_rect.has_point(Vector2(x, z)):
		return _flat_height
	return map.height_at(x, z) if map else 0.0


## `p` moved onto the ground (+ `lift`).
static func at(p: Vector3, lift: float = 0.0) -> Vector3:
	return Vector3(p.x, height(p.x, p.z) + lift, p.z)


## First ground hit of a ray (e.g. from the camera), or null.
static func raycast(from: Vector3, dir: Vector3, max_dist: float = 400.0) -> Variant:
	if map == null:
		return Plane(Vector3.UP, 0.0).intersects_ray(from, dir)
	var step := 2.0
	var prev := 0.0
	var t := 0.0
	while t <= max_dist:
		var p := from + dir * t
		if p.y <= height(p.x, p.z):
			var lo := prev
			var hi := t
			for i in 10:
				var mid := (lo + hi) * 0.5
				var q := from + dir * mid
				if q.y <= height(q.x, q.z):
					hi = mid
				else:
					lo = mid
			return from + dir * hi
		prev = t
		t += step
	return null
