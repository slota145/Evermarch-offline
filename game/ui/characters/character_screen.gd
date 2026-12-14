class_name CharacterScreen
extends Control
## Main-menu character screen (concept-art/ui/character_select_reference.jpg): the
## character on a podium in a tavern, the list of characters (or the creator) on the
## left, the selected character's equipment on a parchment card on the right, and a
## big "Enter world" button. In portrait the list sits on top and the card is hidden.
## Rows come from WorldState.summaries_from_save(), or in game (pause menu → Characters)
## from WorldState.character_summaries(): then the main button switches to the selected
## character, and an inactive one gets its activity buttons and a delete button.

signal play_requested(id: StringName)
signal create_requested(look: Dictionary)
signal activity_changed(id: StringName, activity: StringName)
signal delete_requested(id: StringName)
signal closed

const TEXT_DARK := Color("3a2510")
const TEXT_DIM := Color("b9a98a")
const HEIGHTS := [0.9, 1.0, 1.1]
const BUILDS := [0.85, 1.0, 1.2]
## Equipment card: 3 x 3 grid, "" = gap.
const CARD_SLOTS: Array[StringName] = [&"head", &"chest", &"hands", &"weapon", &"feet", &"offhand", &"back", &"mount", &""]

var _rows: Array[Dictionary] = []
var _max_slots := 4
var _creating := false
## The creator was opened straight from the menu (cancel closes the screen).
var _create_only := false
var _selected := 0
## Opened from the pause menu while the world runs.
var _in_game := false

var _stage: CharacterStage
var _ui: Control
var _name_edit: LineEdit
var _colors: Array = []
var _names: Array = []
var _look := {"name": "", "color": "", "height": 1.0, "build": 1.0, "portrait": 1}


## `create`: open the creator first (a new world has no characters yet).
## `in_game`: opened from the pause menu (switch, activities, delete).
func setup(rows: Array[Dictionary], max_slots: int, create: bool, in_game: bool = false) -> void:
	_rows = rows
	_max_slots = max_slots
	_creating = create
	_create_only = create
	_in_game = in_game
	for i in _rows.size():
		if _rows[i].get("active", false):
			_selected = i


## New rows (after an activity change or a delete), keeping the selected character.
func refresh(rows: Array[Dictionary]) -> void:
	var id: Variant = _rows[_selected]["id"] if _selected < _rows.size() else null
	_rows = rows
	_selected = 0
	for i in _rows.size():
		if _rows[i]["id"] == id or (id == null and _rows[i].get("active", false)):
			_selected = i
	_build()


func _ready() -> void:
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	process_mode = Node.PROCESS_MODE_ALWAYS # the game is paused under the pause menu
	var cfg: Dictionary = Data.gd.rules.get("characters", {})
	_colors = cfg.get("colors", ["3d6fb6"])
	_names = cfg.get("default_names", ["Wędrowiec"])
	_look["color"] = str(_colors[0])
	_look["name"] = str(_names[randi() % _names.size()])
	_look["portrait"] = randi() % PlayerCharacter.PORTRAITS + 1
	_look["city"] = str(Data.gd.rules.get("start_city", ""))
	_stage = CharacterStage.new()
	add_child(_stage)
	ScreenLayout.layout_changed.connect(func(_p: bool) -> void: _build())
	_build()


func _build() -> void:
	if _ui:
		_ui.queue_free()
	_ui = Control.new()
	_ui.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_ui)
	_ui.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var portrait := ScreenLayout.is_portrait
	_ui.add_child(_title_plaque("CHAR_CREATE_TITLE" if _creating else "CHAR_SELECT_TITLE"))

	var left := PanelContainer.new()
	_ui.add_child(left)
	if portrait:
		_anchor(left, Vector4(0, 0, 1, 0), Vector4(20, 92, -20, 92))
		left.grow_vertical = Control.GROW_DIRECTION_END
	else:
		_anchor(left, Vector4(0, 0, 0, 1), Vector4(20, 92, 370, -110))
	left.add_child(_creator() if _creating else _list(portrait))

	if _creating:
		var cities := PanelContainer.new()
		cities.add_theme_stylebox_override("panel", UiSkin.style(&"card_parchment", 18.0, 0.5))
		_ui.add_child(cities)
		if portrait:
			_anchor(cities, Vector4(0, 1, 1, 1), Vector4(20, -440, -20, -190))
			cities.grow_vertical = Control.GROW_DIRECTION_BEGIN
		else:
			_anchor(cities, Vector4(1, 0, 1, 1), Vector4(-390, 92, -20, -110))
		cities.add_child(_city_picker(portrait))
	if not _creating and not portrait:
		var card := PanelContainer.new()
		card.add_theme_stylebox_override("panel", UiSkin.style(&"card_parchment", 26.0, 0.5))
		_ui.add_child(card)
		_anchor(card, Vector4(1, 0, 1, 1), Vector4(-370, 92, -20, -110))
		card.add_child(_equipment_card())

	var main := Button.new()
	main.theme_type_variation = &"ButtonGold"
	main.text = "CHAR_CREATE" if _creating else "CHAR_ENTER_WORLD"
	main.add_theme_font_size_override("font_size", 28)
	main.disabled = not _creating and _rows.is_empty()
	if _in_game and not _creating and not _rows.is_empty():
		var playing: bool = _rows[_selected].get("active", false)
		main.text = "CHAR_PLAYING" if playing else "CHAR_PLAY"
		main.disabled = playing
	main.pressed.connect(_on_main)
	_ui.add_child(main)
	var back := Button.new()
	back.theme_type_variation = &"ButtonSteel"
	back.text = "COMMON_CANCEL" if _creating else "COMMON_BACK"
	back.pressed.connect(_on_back)
	_ui.add_child(back)
	if portrait:
		_anchor(main, Vector4(0.5, 1, 0.5, 1), Vector4(-180, -176, 180, -100))
		_anchor(back, Vector4(0.5, 1, 0.5, 1), Vector4(-120, -88, 120, -28))
	else:
		_anchor(main, Vector4(0.5, 1, 0.5, 1), Vector4(-170, -96, 170, -22))
		_anchor(back, Vector4(0, 1, 0, 1), Vector4(20, -86, 230, -26))
	_show_selected()


func _title_plaque(key: String) -> Control:
	var plaque := PanelContainer.new()
	var sb := UiSkin.style(&"plaque_wood", 0.0, 0.45)
	sb.content_margin_left = 40.0
	sb.content_margin_right = 40.0
	sb.content_margin_top = 8.0
	sb.content_margin_bottom = 10.0
	plaque.add_theme_stylebox_override("panel", sb)
	var l := Label.new()
	l.text = key
	l.theme_type_variation = &"HeaderLabel"
	l.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	plaque.add_child(l)
	_anchor(plaque, Vector4(0.5, 0, 0.5, 0), Vector4(-190, 14, 190, 76))
	return plaque


## Anchors (left, top, right, bottom) and offsets in the same order.
func _anchor(c: Control, a: Vector4, o: Vector4) -> void:
	c.anchor_left = a.x
	c.anchor_top = a.y
	c.anchor_right = a.z
	c.anchor_bottom = a.w
	c.offset_left = o.x
	c.offset_top = o.y
	c.offset_right = o.z
	c.offset_bottom = o.w


# --- character list ---

func _list(portrait: bool) -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 8)
	var head := Label.new()
	head.text = tr("CHAR_LIST_TITLE") % [_rows.size(), _max_slots]
	head.theme_type_variation = &"HeaderLabel"
	head.add_theme_font_size_override("font_size", 24)
	v.add_child(head)
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	if portrait:
		# Every card and the "new" button without scrolling (up to 4 rows).
		scroll.custom_minimum_size.y = mini(_rows.size(), 4) * 84 + (70 if _rows.size() < 4 else 0)
	v.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 6)
	scroll.add_child(list)
	for i in _rows.size():
		list.add_child(_card(i))
	var add := Button.new()
	add.text = "CHAR_NEW"
	add.custom_minimum_size.y = 64
	add.disabled = _rows.size() >= _max_slots
	add.pressed.connect(func() -> void:
		_creating = true
		_build())
	list.add_child(add)
	if _in_game and not _rows.is_empty():
		v.add_child(_selected_actions(portrait))
	return v


## In game: what the selected inactive character does, and deleting it.
func _selected_actions(portrait: bool) -> Control:
	var r := _rows[_selected]
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	if r.get("active", false):
		var l := Label.new()
		l.text = "CHAR_ACTIVE"
		l.add_theme_color_override("font_color", TEXT_DIM)
		v.add_child(l)
	else:
		var head := Label.new()
		head.text = tr("CHAR_ACTIVITY") % str(r["name"])
		head.clip_text = true
		head.add_theme_color_override("font_color", TEXT_DIM)
		v.add_child(head)
		var grid := GridContainer.new()
		grid.columns = 3
		grid.add_theme_constant_override("h_separation", 4)
		grid.add_theme_constant_override("v_separation", 4)
		v.add_child(grid)
		for act in PlayerCharacter.ACTIVITIES:
			var b := Button.new()
			b.text = "ACT_SHORT_" + String(act).to_upper()
			b.custom_minimum_size.y = 48
			b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			b.clip_text = true
			b.add_theme_font_size_override("font_size", 16)
			b.theme_type_variation = &"ButtonGold" if r["activity"] == act else &"ButtonStone"
			b.pressed.connect(func() -> void: activity_changed.emit(r["id"], act))
			grid.add_child(b)
		var del := Button.new()
		del.text = "CHAR_DELETE"
		del.theme_type_variation = &"ButtonRed"
		del.custom_minimum_size.y = 48
		del.pressed.connect(func() -> void: _confirm_delete(r))
		v.add_child(del)
	if not portrait and r.get("active", false):
		# Room for the hint only when the activity buttons are not shown.
		var hint := Label.new()
		hint.text = "CHAR_LIST_HINT"
		hint.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		hint.add_theme_font_size_override("font_size", 14)
		hint.add_theme_color_override("font_color", TEXT_DIM)
		v.add_child(hint)
	return v


func _confirm_delete(r: Dictionary) -> void:
	var confirm := OverlayMenu.new()
	confirm.process_mode = Node.PROCESS_MODE_ALWAYS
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


func _card(i: int) -> Control:
	var r := _rows[i]
	var b := Button.new()
	b.custom_minimum_size.y = 78
	b.theme_type_variation = &"ButtonGold" if i == _selected else &"ButtonStone"
	b.pressed.connect(func() -> void:
		if _selected == i:
			play_requested.emit(r["id"]) # second tap plays
			return
		_selected = i
		_build())
	var h := HBoxContainer.new()
	h.mouse_filter = Control.MOUSE_FILTER_IGNORE
	h.add_theme_constant_override("separation", 10)
	b.add_child(h)
	h.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	h.offset_left = 14
	h.offset_right = -14
	var face := PortraitFrame.new()
	face.portrait = Data.portrait(int(r.get("portrait", 1)))
	face.custom_minimum_size = Vector2(64, 64)
	face.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	h.add_child(face)
	var info := VBoxContainer.new()
	info.mouse_filter = Control.MOUSE_FILTER_IGNORE
	info.alignment = BoxContainer.ALIGNMENT_CENTER
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	h.add_child(info)
	var name_l := Label.new()
	name_l.text = str(r["name"])
	name_l.add_theme_color_override("font_outline_color", Color(0.08, 0.05, 0.03))
	name_l.add_theme_constant_override("outline_size", 5)
	name_l.clip_text = true
	info.add_child(name_l)
	var sub := Label.new()
	var tier := _top_tier(r.get("equipment", {}))
	var what: String = tr("CHAR_LAST_PLAYED") if r.get("active", false) else tr("ACT_" + String(r["activity"]).to_upper())
	if _in_game:
		if r.get("active", false):
			what = tr("CHAR_PLAYING")
		elif r["activity"] != &"rest" and not str(r.get("status", "")).is_empty():
			what += " · " + str(r["status"])
	sub.text = ("T%d · " % tier if tier > 0 else "") + what
	if r.get("home", &"") != &"":
		sub.text = tr("CITY_" + String(r["home"]).to_upper()) + " · " + sub.text
	sub.add_theme_font_size_override("font_size", 15)
	sub.add_theme_color_override("font_color", Color("f3e6c8") if i == _selected else TEXT_DIM)
	sub.add_theme_color_override("font_outline_color", Color(0.08, 0.05, 0.03))
	sub.add_theme_constant_override("outline_size", 4)
	sub.clip_text = true
	info.add_child(sub)
	return b


func _top_tier(equipment: Dictionary) -> int:
	var best := 0
	for slot: String in equipment:
		var def := Data.gd.item(StringName(str(equipment[slot])))
		if def:
			best = maxi(best, def.tier)
	return best


func _equipment_card() -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	var head := Label.new()
	head.text = "CHAR_EQUIPMENT"
	head.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.add_theme_font_size_override("font_size", 26)
	head.add_theme_color_override("font_color", TEXT_DARK)
	v.add_child(head)
	var eq: Dictionary = _rows[_selected].get("equipment", {}) if not _rows.is_empty() else {}
	var grid := GridContainer.new()
	grid.columns = 3
	grid.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
	v.add_child(grid)
	for slot in CARD_SLOTS:
		if slot == &"":
			var gap := Control.new()
			gap.custom_minimum_size = Vector2(88, 88)
			grid.add_child(gap)
			continue
		var s := ItemSlot.new()
		s.mouse_filter = Control.MOUSE_FILTER_IGNORE
		grid.add_child(s)
		var id := str(eq.get(String(slot), ""))
		if id != "" and Data.gd.item(StringName(id)):
			s.show_slot({"id": StringName(id), "count": 1})
		else:
			s.show_slot({})
			s.show_placeholder(tr("EQUIP_SLOT_" + String(slot).to_upper()))
	var tier := _top_tier(eq)
	var info := Label.new()
	info.text = tr("CHAR_TOP_TIER") % tier if tier > 0 else tr("CHAR_NO_GEAR")
	info.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	info.add_theme_font_size_override("font_size", 18)
	info.add_theme_color_override("font_color", TEXT_DARK)
	v.add_child(info)
	return v


func _show_selected() -> void:
	_stage.reset_turn()
	if _creating or _rows.is_empty():
		_stage.set_look(float(_look["height"]), float(_look["build"]))
		# A new character wears the starting gear (as in WorldState.add_character).
		var eq := Equipment.new(Data.gd)
		for id: Variant in Data.gd.combat.get("start_gear", []):
			eq.wear(StringName(str(id)))
		_stage.set_equipment(eq.to_dict())
		return
	var r := _rows[_selected]
	_stage.set_look(float(r.get("height", 1.0)), float(r.get("build", 1.0)))
	_stage.set_equipment(r.get("equipment", {}))


# --- creator ---

func _creator() -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 10)
	var name_row := HBoxContainer.new()
	v.add_child(name_row)
	_name_edit = LineEdit.new()
	_name_edit.placeholder_text = "CHAR_NAME"
	_name_edit.max_length = 20
	_name_edit.custom_minimum_size.y = 56
	_name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_name_edit.text = str(_look["name"])
	_name_edit.text_changed.connect(func(t: String) -> void: _look["name"] = t)
	name_row.add_child(_name_edit)
	var dice := Button.new()
	dice.text = "🎲"
	dice.custom_minimum_size = Vector2(64, 56)
	dice.pressed.connect(func() -> void:
		_look["name"] = str(_names[randi() % _names.size()])
		_name_edit.text = _look["name"])
	name_row.add_child(dice)

	var faces := GridContainer.new()
	faces.columns = 6
	faces.add_theme_constant_override("h_separation", 4)
	faces.add_theme_constant_override("v_separation", 2)
	v.add_child(faces)
	for i in range(1, PlayerCharacter.PORTRAITS + 1):
		var chosen := int(_look["portrait"]) == i
		var fb := Button.new()
		fb.flat = true
		fb.custom_minimum_size = Vector2(58, 58)
		for st in ["normal", "hover", "pressed", "focus"]:
			fb.add_theme_stylebox_override(st, StyleBoxEmpty.new())
		var face := PortraitFrame.new()
		face.portrait = Data.portrait(i)
		face.show_ring = chosen
		face.modulate = Color.WHITE if chosen else Color(0.75, 0.72, 0.68)
		fb.add_child(face)
		face.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		fb.pressed.connect(func() -> void:
			_look["portrait"] = i
			_build())
		faces.add_child(fb)

	var swatches := GridContainer.new()
	swatches.columns = 8
	swatches.add_theme_constant_override("h_separation", 4)
	swatches.add_theme_constant_override("v_separation", 4)
	v.add_child(swatches)
	for c: String in _colors:
		var b := Button.new()
		b.custom_minimum_size = Vector2(34, 40)
		var sb := StyleBoxFlat.new()
		sb.bg_color = Color(c)
		sb.set_corner_radius_all(6)
		if Color(c).is_equal_approx(Color(str(_look["color"]))):
			sb.set_border_width_all(3)
			sb.border_color = Color("e8c36a")
		for st in ["normal", "hover", "pressed"]:
			b.add_theme_stylebox_override(st, sb)
		b.pressed.connect(func() -> void:
			_look["color"] = c
			_build())
		swatches.add_child(b)

	v.add_child(_choice("CHAR_HEIGHT", ["CHAR_SHORT", "CHAR_MEDIUM", "CHAR_TALL"], HEIGHTS, "height"))
	v.add_child(_choice("CHAR_BUILD", ["CHAR_SLIM", "CHAR_MEDIUM", "CHAR_STOCKY"], BUILDS, "build"))
	return v


## Where the new character starts (D-384): city buttons and what the city offers.
func _city_picker(portrait: bool) -> Control:
	var v := VBoxContainer.new()
	v.add_theme_constant_override("separation", 6)
	var head := Label.new()
	head.text = "CHAR_START_CITY"
	head.add_theme_font_size_override("font_size", 22)
	head.add_theme_color_override("font_color", TEXT_DARK)
	v.add_child(head)
	var grid := GridContainer.new()
	grid.columns = 3 if portrait else 2
	grid.add_theme_constant_override("h_separation", 6)
	grid.add_theme_constant_override("v_separation", 6)
	v.add_child(grid)
	for id: StringName in GameData.sorted_ids(Data.gd.cities.keys()):
		var b := Button.new()
		b.text = "CITY_" + String(id).to_upper()
		b.custom_minimum_size = Vector2(0, 48)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.add_theme_font_size_override("font_size", 17)
		b.clip_text = true
		b.theme_type_variation = &"ButtonGold" if String(id) == str(_look["city"]) else &"ButtonStone"
		b.pressed.connect(func() -> void:
			_look["city"] = String(id)
			_build())
		grid.add_child(b)
	var city: CityDef = Data.gd.cities.get(StringName(str(_look["city"])))
	if city:
		var info: Dictionary = city.start_info
		var res := PackedStringArray()
		for k: Variant in info.get("resources", []):
			res.append(tr("RES_" + str(k).to_upper()))
		var l := Label.new()
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.add_theme_font_size_override("font_size", 17)
		l.add_theme_color_override("font_color", TEXT_DARK)
		var biome := tr("BIOME_" + str(info.get("biome", "")).to_upper())
		var mood := tr("CHAR_START_EASY") if int(info.get("difficulty", 1)) <= 1 else tr("CHAR_START_HARDER")
		var desc := tr("CITY_DESC_" + String(city.id).to_upper())
		if portrait: # short: the stage needs the room
			l.add_theme_font_size_override("font_size", 16)
			l.text = "%s · %s · %s\n%s" % [biome, mood, ", ".join(res), desc]
		else:
			l.text = "%s · %s\n%s: %s\n%s" % [biome, mood, tr("CHAR_START_RESOURCES"), ", ".join(res), desc]
		v.add_child(l)
	return v


func _choice(label_key: String, options: Array, values: Array, key: String) -> Control:
	var v := VBoxContainer.new()
	var l := Label.new()
	l.text = label_key
	l.add_theme_color_override("font_color", TEXT_DIM)
	v.add_child(l)
	var row := HBoxContainer.new()
	v.add_child(row)
	for i in options.size():
		var b := Button.new()
		b.text = options[i]
		b.custom_minimum_size.y = 52
		b.add_theme_font_size_override("font_size", 18)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.theme_type_variation = &"ButtonGold" if is_equal_approx(float(_look[key]), float(values[i])) else &"ButtonStone"
		b.pressed.connect(func() -> void:
			_look[key] = values[i]
			_build())
		row.add_child(b)
	return v


# --- actions ---

func _on_main() -> void:
	if _creating:
		var n := str(_look["name"]).strip_edges()
		if n.is_empty():
			n = str(_names[0])
		create_requested.emit({"name": n, "color": Color(str(_look["color"])).to_html(false),
				"height": _look["height"], "build": _look["build"], "portrait": _look["portrait"], "city": _look["city"]})
	elif not _rows.is_empty():
		play_requested.emit(_rows[_selected]["id"])


func _on_back() -> void:
	if _creating and not _create_only:
		_creating = false
		_build()
		return
	closed.emit()
	queue_free()


func _unhandled_input(event: InputEvent) -> void:
	if event.is_action_pressed("pause_menu"):
		_on_back()
		get_viewport().set_input_as_handled()
