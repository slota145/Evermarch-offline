class_name CameraRig
extends Node3D
## Top-down 3/4 camera that follows a target. Yaw rotates around the target,
## pitch comes from settings, distance is the zoom level.
## Later modes (boat, ship, flying, interior) will change these parameters.

const ZOOM_MIN := 4.0
const ZOOM_MAX := 22.0
const ROTATE_SPEED_KEYS := 2.0 # rad/s
const ROTATE_PER_PIXEL := 0.006
const FOLLOW_SHARPNESS := 10.0
## Portrait screens are tall: tilt further down so the horizon stays out of view.
const PORTRAIT_PITCH_BONUS := 12.0
const ZOOM_SHARPNESS := 12.0

var target: Node3D
var yaw: float = 0.0
var pitch_degrees: float = 50.0
var distance: float = 14.0
var camera: Camera3D
## Dev: the camera looks this far beside its target (shots of a building instead of the player).
var look_offset: Vector3 = Vector3.ZERO
var _pitch_bonus: float = 0.0

var _target_distance: float = 14.0


func _ready() -> void:
	camera = Camera3D.new()
	camera.fov = 40.0
	camera.far = 400.0
	add_child(camera)
	pitch_degrees = Settings.data.camera_pitch
	Settings.changed.connect(func() -> void: pitch_degrees = Settings.data.camera_pitch)
	ScreenLayout.layout_changed.connect(_on_layout_changed)
	_on_layout_changed(ScreenLayout.is_portrait)
	if target:
		global_position = target.global_position
	_update_camera_transform()


func _process(delta: float) -> void:
	var rot := Input.get_axis("camera_rotate_left", "camera_rotate_right")
	if rot != 0.0:
		yaw += rot * ROTATE_SPEED_KEYS * delta
	var zoom_axis := Input.get_axis("camera_zoom_in", "camera_zoom_out")
	if zoom_axis != 0.0:
		zoom_by(1.0 + zoom_axis * delta * 1.5)
	if target:
		global_position = global_position.lerp(target.global_position + look_offset, 1.0 - exp(-FOLLOW_SHARPNESS * delta))
		# Trees open a window where they would cover the player (decor_model.gdshaderinc).
		RenderingServer.global_shader_parameter_set(&"player_pos", target.global_position)
	distance = lerpf(distance, _target_distance, 1.0 - exp(-ZOOM_SHARPNESS * delta))
	_update_camera_transform()


## factor > 1 zooms out, < 1 zooms in.
func zoom_by(factor: float) -> void:
	_target_distance = clampf(_target_distance * factor, ZOOM_MIN, ZOOM_MAX)


func rotate_by_pixels(dx: float) -> void:
	yaw -= dx * ROTATE_PER_PIXEL


func snap_to_target() -> void:
	if target:
		global_position = target.global_position + look_offset
	distance = _target_distance
	_update_camera_transform()


func _update_camera_transform() -> void:
	var pitch := deg_to_rad(minf(pitch_degrees + _pitch_bonus, 85.0))
	var offset := Vector3(0.0, sin(pitch), cos(pitch)) * distance
	camera.position = offset.rotated(Vector3.UP, yaw) + Vector3(0, 1.0, 0)
	camera.look_at(global_position + Vector3(0, 1.0, 0))


func _on_layout_changed(is_portrait: bool) -> void:
	# Keep horizontal coverage in portrait so the screen isn't a narrow slit.
	camera.keep_aspect = Camera3D.KEEP_WIDTH if is_portrait else Camera3D.KEEP_HEIGHT
	camera.fov = 55.0 if is_portrait else 45.0
	_pitch_bonus = PORTRAIT_PITCH_BONUS if is_portrait else 0.0
