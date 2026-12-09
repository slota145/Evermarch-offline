class_name CharacterList
extends OverlayMenu
## Character slots of the world: play one, create a new one, and (in game) set what
## inactive characters do or delete them. Rows come from
## WorldState.character_summaries() or WorldState.summaries_from_save().

signal play_requested(id: StringName)
signal create_requested(look: Dictionary)
signal activity_changed(id: StringName, activity: StringName)
signal delete_requested(id: StringName)
signal closed

var _rows: Array[Dictionary] = []
var _in_game: bool = false
var _max_slots: int = 4
var _list: VBoxContainer


## `in_game`: the world is running (activities and delete are available).
func setup(rows: Array[Dictionary], in_game: bool, max_slots: int) -> void:
	_rows = rows
	_in_game = in_game
	_max_slots = max_slots
	if is_node_ready():
		_build()


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	content.custom_minimum_size.x = 420
	_build()


func _build() -> void:
	for c in content.get_children():
		c.queue_free()
	var title := Label.new()
	title.text = tr("CHAR_LIST_TITLE") % [_rows.size(), _max_slots]
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size", 30)
	content.add_child(title)
	var hint := Label.new()
	hint.text = "CHAR_LIST_HINT" if _in_game else "CHAR_LIST_HINT_MENU"
	hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	hint.add_theme_font_size_override("font_size", 15)
	hint.add_theme_color_override("font_color", Color("a9b8ae"))
	content.add_child(hint)
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.custom_minimum_size.y = 300
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	content.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 10)
	scroll.add_child(_list)
	for r in _rows:
		_list.add_child(_row(r))
	var create := add_button("CHAR_NEW", _open_creator)
	create.disabled = _rows.size() >= _max_slots
	add_button("COMMON_CLOSE", _close)


func _row(r: Dictionary) -> Control:
	var panel := PanelContainer.new()
	var v := VBoxContainer.new()
	panel.add_child(v)
	var top := HBoxContainer.new()
	v.add_child(top)
	var preview := CharacterPreview.new()
	preview.custom_minimum_size = Vector2(36, 56)
	preview.color = r["color"]
	top.add_child(preview)
	var info := VBoxContainer.new()
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	top.add_child(info)
	var name_l := Label.new()
	name_l.text = str(r["name"])
	name_l.add_theme_font_size_override("font_size", 22)
	info.add_child(name_l)
	var status := Label.new()
	status.add_theme_font_size_override("font_size", 15)
	status.add_theme_color_override("font_color", Color("a9b8ae"))
	if r["active"]:
		status.text = "CHAR_ACTIVE"
	else:
		status.text = tr("ACT_" + String(r["activity"]).to_upper()) + ("" if str(r["status"]).is_empty() else " · " + str(r["status"]))
	info.add_child(status)
	var play := Button.new()
	play.text = "CHAR_PLAY" if not (r["active"] and _in_game) else "CHAR_PLAYING"
	play.disabled = r["active"] and _in_game
	play.custom_minimum_size = Vector2(100, 56)
	play.pressed.connect(func() -> void: play_requested.emit(r["id"]))
	top.add_child(play)
	if _in_game and not r["active"]:
		var bottom := HBoxContainer.new()
		v.add_child(bottom)
		var act := OptionButton.new()
		act.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		act.custom_minimum_size.y = 48
		for i in PlayerCharacter.ACTIVITIES.size():
			act.add_item(tr("ACT_" + String(PlayerCharacter.ACTIVITIES[i]).to_upper()), i)
		act.selected = maxi(0, PlayerCharacter.ACTIVITIES.find(r["activity"]))
		act.item_selected.connect(func(i: int) -> void: activity_changed.emit(r["id"], PlayerCharacter.ACTIVITIES[i]))
		bottom.add_child(act)
		var del := Button.new()
		del.text = "CHAR_DELETE"
		del.custom_minimum_size = Vector2(90, 48)
		del.pressed.connect(func() -> void: _confirm_delete(r))
		bottom.add_child(del)
	return panel


func _open_creator() -> void:
	var c := CharacterCreator.new()
	c.process_mode = Node.PROCESS_MODE_ALWAYS
	c.created.connect(func(look: Dictionary) -> void: create_requested.emit(look))
	c.cancelled.connect(func() -> void: content.show())
	content.hide()
	add_child(c)


func _confirm_delete(r: Dictionary) -> void:
	var confirm := OverlayMenu.new()
	confirm.process_mode = Node.PROCESS_MODE_ALWAYS
	content.hide()
	confirm.tree_exited.connect(func() -> void: content.show())
	add_child(confirm)
	var l := Label.new()
	l.text = tr("CHAR_DELETE_CONFIRM") % r["name"]
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	confirm.content.add_child(l)
	confirm.add_button("COMMON_YES", func() -> void:
		confirm.queue_free()
		delete_requested.emit(r["id"]))
	confirm.add_button("COMMON_NO", confirm.queue_free)


func _close() -> void:
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause_menu") and content.visible:
		_close()
		get_viewport().set_input_as_handled()
