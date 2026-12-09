class_name CharacterCreator
extends OverlayMenu
## Greybox character creator: name, colour, height, build (with a flat preview).

signal created(look: Dictionary)
signal cancelled

const HEIGHTS := [0.9, 1.0, 1.1]
const BUILDS := [0.85, 1.0, 1.2]

var _name_edit: LineEdit
var _preview: CharacterPreview
var _color: Color
var _height: float = 1.0
var _build: float = 1.0
var _colors: Array = []
var _names: Array = []
var _swatches: Dictionary[Button, Color] = {}


func _ready() -> void:
	var cfg: Dictionary = Data.gd.rules.get("characters", {})
	_colors = cfg.get("colors", ["3d6fb6"])
	_names = cfg.get("default_names", ["Wędrowiec"])
	_color = Color(str(_colors[0]))
	var title := Label.new()
	title.text = "CHAR_CREATE_TITLE"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 32)
	content.add_child(title)

	_preview = CharacterPreview.new()
	_preview.custom_minimum_size = Vector2(0, 150)
	content.add_child(_preview)

	var name_row := HBoxContainer.new()
	content.add_child(name_row)
	_name_edit = LineEdit.new()
	_name_edit.placeholder_text = "CHAR_NAME"
	_name_edit.max_length = 20
	_name_edit.custom_minimum_size.y = 56
	_name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name_edit.text = str(_names[randi() % _names.size()])
	name_row.add_child(_name_edit)
	var dice := Button.new()
	dice.text = "🎲"
	dice.custom_minimum_size = Vector2(56, 56)
	dice.pressed.connect(func() -> void: _name_edit.text = str(_names[randi() % _names.size()]))
	name_row.add_child(dice)

	var swatches := GridContainer.new()
	swatches.columns = 8
	swatches.add_theme_constant_override("h_separation", 4)
	content.add_child(swatches)
	for c: String in _colors:
		var b := Button.new()
		b.custom_minimum_size = Vector2(40, 44)
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(c)
		sb.set_corner_radius_all(6)
		b.add_theme_stylebox_override("normal", sb)
		b.add_theme_stylebox_override("hover", sb)
		b.add_theme_stylebox_override("pressed", sb)
		b.pressed.connect(func() -> void:
			_color = Color(c)
			_refresh())
		_swatches[b] = Color(c)
		swatches.add_child(b)

	content.add_child(_choice("CHAR_HEIGHT", ["CHAR_SHORT", "CHAR_MEDIUM", "CHAR_TALL"], func(i: int) -> void: _height = HEIGHTS[i]))
	content.add_child(_choice("CHAR_BUILD", ["CHAR_SLIM", "CHAR_MEDIUM", "CHAR_STOCKY"], func(i: int) -> void: _build = BUILDS[i]))

	add_button("CHAR_CREATE", _on_create)
	add_button("COMMON_CANCEL", func() -> void:
		cancelled.emit()
		queue_free())
	_refresh()


func _choice(label_key: String, options: Array, on_pick: Callable) -> Control:
	var row := HBoxContainer.new()
	var l := Label.new()
	l.text = label_key
	l.custom_minimum_size.x = 90
	row.add_child(l)
	var group := ButtonGroup.new()
	for i in options.size():
		var b := Button.new()
		b.text = options[i]
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = i == 1
		b.custom_minimum_size.y = 48
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(func() -> void:
			on_pick.call(i)
			_refresh())
		row.add_child(b)
	return row


func _refresh() -> void:
	for b: Button in _swatches:
		var sb := StyleBoxFlat.new()
		sb.bg_color = _swatches[b]
		sb.set_corner_radius_all(6)
		if _swatches[b].is_equal_approx(_color):
			sb.set_border_width_all(4)
			sb.border_color = Color.WHITE
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, sb)
	_preview.color = _color
	_preview.height_scale = _height
	_preview.build_scale = _build


func _on_create() -> void:
	var n := _name_edit.text.strip_edges()
	if n.is_empty():
		n = str(_names[0])
	created.emit({"name": n, "color": _color.to_html(false), "height": _height, "build": _build})
	queue_free()
