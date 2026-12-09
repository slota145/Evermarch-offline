class_name MoveMath
extends RefCounted
## Movement helpers shared by the player (and later by agents).


## Converts screen-space input (x = right, y = down/back) into a world XZ direction
## for a camera rotated `yaw` radians around Y (yaw 0 = camera looking towards -Z).
static func input_to_world(input: Vector2, yaw: float) -> Vector3:
	var dir := Vector3(input.x, 0.0, input.y)
	return dir.rotated(Vector3.UP, yaw)
