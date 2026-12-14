class_name CharacterStage
extends Control
## Painted tavern background with the animated 3D character standing on its stone podium
## (character select / creator). The background matches the orientation; the camera is
## placed so the feet land on the podium painted in the picture. Drag to turn the character.

## Per orientation: picture, where the feet stand (UV in the picture) and how tall a
## 1.8 m character is, as a fraction of the picture height.
const BACKGROUNDS := {
	false: {"path": "res://assets/ui/bg_tavern_landscape.jpg", "feet": Vector2(0.5, 0.79), "height": 0.40},
	true: {"path": "res://assets/ui/bg_tavern_portrait.jpg", "feet": Vector2(0.5, 0.79), "height": 0.25},
}
const FOV := 30.0
const TURN_SPEED := 0.012

var _bg: TextureRect
var _shadow: Control
var _viewport: SubViewport
var _camera: Camera3D
var _body: Node3D
var _model: CharacterModel
var _feet_px := Vector2.ZERO
var _char_px := 0.0
var _height := 1.0
var _build := 1.0


func _init() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_PASS
	_bg = TextureRect.new()
	_bg.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_bg.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_bg.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_bg)
	_bg.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	_shadow = Control.new()
	_shadow.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_shadow.draw.connect(_draw_shadow)
	add_child(_shadow)
	_shadow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var holder := SubViewportContainer.new()
	holder.stretch = true
	holder.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(holder)
	holder.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_viewport = SubViewport.new()
	_viewport.transparent_bg = true
	_viewport.own_world_3d = true
	_viewport.msaa_3d = Viewport.MSAA_2X
	holder.add_child(_viewport)
	_build_scene()


func _build_scene() -> void:
	var env := Environment.new()
	env.background_mode = Environment.BG_CLEAR_COLOR
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.62, 0.5, 0.4)
	env.ambient_light_energy = 0.7
	var we := WorldEnvironment.new()
	we.environment = env
	_viewport.add_child(we)
	# Warm key light from the front-left, orange rim light from the fire behind.
	var key := DirectionalLight3D.new()
	key.light_color = Color(1.0, 0.88, 0.72)
	key.light_energy = 1.25
	key.rotation_degrees = Vector3(-35, -30, 0)
	_viewport.add_child(key)
	var rim := OmniLight3D.new()
	rim.light_color = Color(1.0, 0.55, 0.2)
	rim.light_energy = 3.0
	rim.omni_range = 4.0
	rim.position = Vector3(0.3, 1.6, -1.4)
	_viewport.add_child(rim)
	_camera = Camera3D.new()
	_camera.fov = FOV
	_camera.keep_aspect = Camera3D.KEEP_HEIGHT
	_viewport.add_child(_camera)
	_body = Node3D.new()
	_viewport.add_child(_body)
	_model = CharacterModel.new()
	_model.rotation.y = PI # the model faces -Z, the camera looks from +Z
	_body.add_child(_model)


func _ready() -> void:
	ScreenLayout.layout_changed.connect(func(_p: bool) -> void: _place())
	resized.connect(_place)
	_place()


## Body proportions from the creator (1.0 = medium).
func set_look(height_scale: float, build_scale: float) -> void:
	_height = height_scale
	_build = build_scale
	_body.scale = Vector3(build_scale, height_scale, build_scale)
	_shadow.queue_redraw()


## Worn armor (Outfit.from_equipment); a dictionary slot -> item id from a save works too.
func set_equipment(equipment: Dictionary) -> void:
	var eq := Equipment.new(Data.gd)
	eq.load_dict(equipment)
	_model.set_outfit(Outfit.from_equipment(eq, Data.gd), Outfit.tiers_from_equipment(eq, Data.gd))


func reset_turn() -> void:
	_model.rotation.y = PI


func _place() -> void:
	if size.x <= 0.0 or size.y <= 0.0:
		return
	var bg: Dictionary = BACKGROUNDS[size.y > size.x]
	var tex: Texture2D = load(bg["path"])
	_bg.texture = tex
	# Same "cover" fit as the TextureRect: scale to fill, centred, overflow cropped.
	var img := tex.get_size()
	var k := maxf(size.x / img.x, size.y / img.y)
	var origin := (size - img * k) / 2.0
	_feet_px = origin + (bg["feet"] as Vector2) * img * k
	_char_px = float(bg["height"]) * img.y * k
	# Camera: 1.8 m spans _char_px pixels at the character's distance.
	var ppm := _char_px / CharacterModel.HEIGHT
	var visible_h := size.y / ppm
	var dist := visible_h / (2.0 * tan(deg_to_rad(FOV) / 2.0))
	_camera.position = Vector3(0.0, (_feet_px.y - size.y / 2.0) / ppm, dist)
	_body.position.x = (_feet_px.x - size.x / 2.0) / ppm
	_shadow.queue_redraw()


func _draw_shadow() -> void:
	if _char_px <= 0.0:
		return
	var r := _char_px * 0.2 * _build
	_shadow.draw_set_transform(_feet_px, 0.0, Vector2(1.0, 0.28))
	for i in 6:
		var f := 1.0 - i / 6.0
		_shadow.draw_circle(Vector2.ZERO, r * f, Color(0.05, 0.03, 0.02, 0.09))
	_shadow.draw_set_transform(Vector2.ZERO)


func _gui_input(event: InputEvent) -> void:
	var dx := 0.0
	if event is InputEventScreenDrag:
		dx = (event as InputEventScreenDrag).relative.x
	elif event is InputEventMouseMotion and (event as InputEventMouseMotion).button_mask & MOUSE_BUTTON_MASK_LEFT:
		dx = (event as InputEventMouseMotion).relative.x
	if dx != 0.0:
		_model.rotation.y += dx * TURN_SPEED
		accept_event()
