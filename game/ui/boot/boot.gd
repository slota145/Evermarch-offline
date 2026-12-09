extends Node3D
## M0 boot scene: verifies 3D rendering, orientation handling and dev mode
## on every target. Replaced by the main menu in M1.

const GROUND_SIZE := 40.0

var _marker: MeshInstance3D
var _camera: Camera3D
var _info: Label


func _ready() -> void:
	_build_world()
	_build_ui()
	ScreenLayout.layout_changed.connect(_on_layout_changed)
	_on_layout_changed(ScreenLayout.is_portrait)
	Log.info("Boot scene ready")


func _process(delta: float) -> void:
	_marker.rotate_y(delta * 0.8)


func _build_world() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("8fb8c9")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("c9d6dc")
	env.ambient_light_energy = 0.35
	var world_env := WorldEnvironment.new()
	world_env.environment = env
	add_child(world_env)

	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, -35, 0)
	sun.shadow_enabled = true
	add_child(sun)

	_add_box(Vector3(GROUND_SIZE, 0.2, GROUND_SIZE), Vector3(0, -0.1, 0), Color("5d7a4a"))
	var rng := RandomNumberGenerator.new()
	rng.seed = 7
	for i in 24:
		var pos := Vector3(rng.randf_range(-16, 16), 0, rng.randf_range(-16, 16))
		if pos.length() < 4.0:
			continue
		var tall := rng.randf() < 0.6
		var size := Vector3(0.8, rng.randf_range(2.0, 4.0), 0.8) if tall else Vector3(1.6, 1.0, 1.6)
		pos.y = size.y * 0.5
		_add_box(size, pos, Color("4b6b3c") if tall else Color("8a8a84"))

	_marker = _add_box(Vector3(1, 1, 1), Vector3(0, 0.5, 0), Color("d9b25f"))

	_camera = Camera3D.new()
	_camera.fov = 45.0
	add_child(_camera)
	_camera.position = Vector3(0, 14, 11)
	_camera.look_at(Vector3.ZERO)


func _add_box(size: Vector3, pos: Vector3, color: Color) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos
	add_child(inst)
	return inst


func _build_ui() -> void:
	var layer := CanvasLayer.new()
	add_child(layer)
	_info = Label.new()
	_info.set_anchors_and_offsets_preset(Control.PRESET_CENTER_BOTTOM)
	_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_info.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_info.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_info.offset_bottom = -24
	_info.add_theme_font_size_override("font_size", 28)
	_info.add_theme_color_override("font_outline_color", Color.BLACK)
	_info.add_theme_constant_override("outline_size", 6)
	layer.add_child(_info)


func _on_layout_changed(is_portrait: bool) -> void:
	# Keep the horizontal field of view stable in portrait so the world isn't cropped.
	_camera.keep_aspect = Camera3D.KEEP_WIDTH if is_portrait else Camera3D.KEEP_HEIGHT
	_info.text = "EVERMARCH\n%s\n%s" % [
		BuildInfo.full_version(),
		"portrait" if is_portrait else "landscape",
	]
