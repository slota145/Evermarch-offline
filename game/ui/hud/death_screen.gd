class_name DeathScreen
extends OverlayMenu
## "You died" screen: respawn in town after a short wait.

signal respawn_pressed

var _wait: float = 0.0
var _info: Label
var _details: Label
var _button: Button


func _ready() -> void:
	var title := Label.new()
	title.text = "DEATH_TITLE"
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 44)
	title.add_theme_color_override("font_color", Color("ff7a6a"))
	content.add_child(title)
	_info = Label.new()
	_info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	content.add_child(_info)
	_details = Label.new()
	_details.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_details.add_theme_color_override("font_color", Color("e8d8c0"))
	content.add_child(_details)
	_button = add_button("DEATH_RESPAWN", func() -> void:
		hide()
		respawn_pressed.emit())
	hide()


## `details`: what was lost (zone, durability, bag).
func open(wait_seconds: float, details: String = "") -> void:
	_wait = wait_seconds
	_details.text = details
	_details.visible = not details.is_empty()
	show()
	_update()


func _process(delta: float) -> void:
	if visible and _wait > 0.0:
		_wait -= delta
		_update()


func _update() -> void:
	_button.disabled = _wait > 0.0
	_info.text = tr("DEATH_WAIT") % ceilf(_wait) if _wait > 0.0 else tr("DEATH_READY")
