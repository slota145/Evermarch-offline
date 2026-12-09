extends Node3D
## M1 game world: greybox test zone, player, camera, HUD, pause menu.
## Also routes world input (input not consumed by UI) to the player and camera.

var player: Player
var camera_rig: CameraRig
var hud: Hud
var pause_menu: PauseMenu

var _gestures := TouchGestures.new()
var _mouse_move_held: bool = false
var _mouse_rotate_held: bool = false
var _marker: MeshInstance3D


func _ready() -> void:
	_build_environment()
	TestZoneBuilder.build(self, 1)

	player = Player.new()
	player.position = Vector3(0, 0.1, 6)
	add_child(player)
	player.destination_changed.connect(_on_destination_changed)

	camera_rig = CameraRig.new()
	camera_rig.target = player
	add_child(camera_rig)
	camera_rig.snap_to_target()

	_marker = _make_marker()
	add_child(_marker)

	var ui := CanvasLayer.new()
	add_child(ui)
	hud = Hud.new()
	ui.add_child(hud)
	hud.set_player_name(player.display_name)
	hud.menu_pressed.connect(func() -> void: pause_menu.open())
	hud.skill_pressed.connect(func(slot: int) -> void: Log.debug("Skill %d (M7)" % slot))
	hud.action_pressed.connect(func() -> void: Log.debug("Action (M2)"))

	pause_menu = PauseMenu.new()
	ui.add_child(pause_menu)

	_register_dev_commands()
	tree_exiting.connect(_unregister_dev_commands)
	Log.info("World ready")


func _process(_delta: float) -> void:
	player.camera_yaw = camera_rig.yaw
	if _mouse_move_held and not Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT):
		_mouse_move_held = false
	if _mouse_move_held:
		_move_to_screen_point(get_viewport().get_mouse_position())


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause_menu"):
		pause_menu.open()
		get_viewport().set_input_as_handled()
		return
	for i in 6:
		if event.is_action_pressed("skill_%d" % (i + 1)):
			Log.debug("Skill %d (M7)" % (i + 1))

	# Touch: tap = walk there, 1-finger drag = rotate, pinch = zoom.
	var st := event as InputEventScreenTouch
	if st:
		var r := _gestures.touch(st.index, st.position, st.pressed, Time.get_ticks_msec())
		if r.has("tap"):
			_move_to_screen_point(r["tap"])
		return
	var sd := event as InputEventScreenDrag
	if sd:
		var r := _gestures.drag(sd.index, sd.position)
		if r.has("rotate"):
			camera_rig.rotate_by_pixels(r["rotate"])
		if r.has("zoom"):
			camera_rig.zoom_by(r["zoom"])
		return

	# Mouse (real mouse only; touch-emulated mouse events are ignored here).
	if event.device == InputEvent.DEVICE_ID_EMULATION:
		return
	var mb := event as InputEventMouseButton
	if mb:
		match mb.button_index:
			MOUSE_BUTTON_LEFT:
				_mouse_move_held = mb.pressed
				if mb.pressed:
					_move_to_screen_point(mb.position)
			MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE:
				_mouse_rotate_held = mb.pressed
			MOUSE_BUTTON_WHEEL_UP:
				camera_rig.zoom_by(0.9)
			MOUSE_BUTTON_WHEEL_DOWN:
				camera_rig.zoom_by(1.1)
		return
	var mm := event as InputEventMouseMotion
	if mm and _mouse_rotate_held:
		camera_rig.rotate_by_pixels(mm.relative.x)


func _notification(what: int) -> void:
	if what == NOTIFICATION_APPLICATION_FOCUS_OUT:
		_mouse_move_held = false
		_mouse_rotate_held = false
		_gestures.reset()


func _move_to_screen_point(screen_pos: Vector2) -> void:
	var cam := camera_rig.camera
	var origin := cam.project_ray_origin(screen_pos)
	var normal := cam.project_ray_normal(screen_pos)
	var hit: Variant = Plane(Vector3.UP, 0.0).intersects_ray(origin, normal)
	if hit == null:
		return
	player.move_to(hit as Vector3)


func _on_destination_changed(target: Vector3, active: bool) -> void:
	_marker.visible = active
	_marker.global_position = target + Vector3(0, 0.05, 0)


func _make_marker() -> MeshInstance3D:
	var mesh := CylinderMesh.new()
	mesh.top_radius = 0.35
	mesh.bottom_radius = 0.35
	mesh.height = 0.05
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color(1, 0.85, 0.3, 0.7)
	mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	mat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	mesh.material = mat
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.visible = false
	return m


func _build_environment() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color("8fb8c9")
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color("c9d6dc")
	env.ambient_light_energy = 0.35
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	var we := WorldEnvironment.new()
	we.environment = env
	add_child(we)
	var sun := DirectionalLight3D.new()
	sun.rotation_degrees = Vector3(-55, -35, 0)
	sun.shadow_enabled = true
	sun.directional_shadow_max_distance = 60.0
	add_child(sun)


# --- Dev commands ------------------------------------------------------------

const DEV_COMMANDS: PackedStringArray = ["tp", "speed", "pos"]


func _register_dev_commands() -> void:
	DevConsole.register("tp", _cmd_tp, "Teleport player", "<x> <z>")
	DevConsole.register("speed", _cmd_speed, "Get/set player move speed", "[value]")
	DevConsole.register("pos", _cmd_pos, "Show player position and camera")


func _unregister_dev_commands() -> void:
	for c in DEV_COMMANDS:
		DevConsole.unregister(c)


func _cmd_tp(args: PackedStringArray) -> String:
	if args.size() < 2 or not args[0].is_valid_float() or not args[1].is_valid_float():
		return "Usage: tp <x> <z>"
	player.stop()
	player.global_position = Vector3(args[0].to_float(), 0.5, args[1].to_float())
	camera_rig.snap_to_target()
	return "Teleported to %s" % player.global_position


func _cmd_speed(args: PackedStringArray) -> String:
	if args.size() > 0 and args[0].is_valid_float():
		player.move_speed = clampf(args[0].to_float(), 0.5, 50.0)
	return "speed = %.1f" % player.move_speed


func _cmd_pos(_args: PackedStringArray) -> String:
	var p := player.global_position
	return "player (%.1f, %.1f, %.1f) | cam yaw %.0f° dist %.1f pitch %.0f°" % [
		p.x, p.y, p.z, rad_to_deg(camera_rig.yaw), camera_rig.distance, camera_rig.pitch_degrees]
