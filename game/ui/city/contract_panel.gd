class_name ContractPanel
extends WindowPanel
## The notice board (M10c): the player's contracts (turn in here when they belong to
## this city), the city's offers, and what residents did lately.

var world: WorldState
## Opened from the HUD away from a notice board: only the player's own contracts,
## nothing can be accepted or handed in.
var remote := false
var _list: VBoxContainer
var _status: Label


func _ready() -> void:
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 8)
	scroll.add_child(_list)
	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_child(_status)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func open_for(w: WorldState, from_hud: bool = false) -> void:
	world = w
	remote = from_hud
	_status.text = ""
	open()
	refresh()


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(820, 560))


func refresh() -> void:
	if not visible or world == null:
		return
	var board := world.contracts
	var city := world.nearest_city(world.player_position)
	if remote:
		set_title(tr("HUD_CONTRACTS"))
		city = &""
	else:
		set_title(tr("CONTRACT_TITLE") % tr(world.data.cities[city].name_key()))
	for c in _list.get_children():
		c.queue_free()
	_list.add_child(_label(tr("CONTRACT_MINE") % [board.active.size(), board.max_accepted()], 22, Color("d9b25f")))
	if board.active.is_empty():
		_list.add_child(_label(tr("CONTRACT_NONE_MINE"), 18, Color("a8a8a0")))
	for c in board.active:
		_list.add_child(_row(c, true, city))
	if remote:
		_list.add_child(_label(tr("CONTRACT_REMOTE_HINT"), 17, Color("a8a8a0")))
		return
	_list.add_child(_label(tr("CONTRACT_OFFERS"), 22, Color("d9b25f")))
	var offers: Array = board.offers.get(city, [])
	if offers.is_empty():
		_list.add_child(_label(tr("CONTRACT_NONE_OFFERS"), 18, Color("a8a8a0")))
	for c: Dictionary in offers:
		_list.add_child(_row(c, false, city))
	var recent := board.log.filter(func(e: Dictionary) -> bool: return e["city"] == city)
	if not recent.is_empty():
		_list.add_child(_label(tr("CONTRACT_RESIDENTS"), 20, Color("d9b25f")))
		for e: Dictionary in recent:
			_list.add_child(_label("• %s: %s" % [e["name"], describe(e["contract"])], 17, Color("c8c8c0")))


## "Deliver 40 × Plank T2" / "Hunt 6 × Wolf (T2+)".
static func describe(c: Dictionary) -> String:
	if c["type"] == "deliver":
		return TranslationServer.translate("CONTRACT_DELIVER") % [int(c["count"]), Data.item_name(c["item"])]
	return TranslationServer.translate("CONTRACT_HUNT") % [int(c["count"]), TranslationServer.translate("MONSTER_" + String(c["monster"]).to_upper()), int(c["tier"])]


func _row(c: Dictionary, mine: bool, city: StringName) -> Control:
	var board := world.contracts
	var panel := PanelContainer.new()
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	var l := Label.new()
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", 19)
	var text := "%s\n%s" % [describe(c), tr("CONTRACT_REWARD") % int(c["reward"])]
	if mine:
		text += "  ·  " + tr("CONTRACT_PROGRESS") % [int(c["progress"]), int(c["count"])]
		if c["city"] != city:
			text += "\n" + tr("CONTRACT_IN_CITY") % tr(world.data.cities[c["city"]].name_key())
		var left := float(c["expires"]) - world.sim_time
		text += "\n" + tr("CONTRACT_TIME_LEFT") % [int(left / 3600.0), int(fmod(left, 3600.0) / 60.0)]
	l.text = text
	row.add_child(l)
	var col := VBoxContainer.new()
	row.add_child(col)
	if mine:
		var here: bool = c["city"] == city
		var b := Button.new()
		b.custom_minimum_size = Vector2(150, 52)
		if c["type"] == "deliver":
			var n := mini(world.player_inventory.count_of(c["item"]), int(c["count"]) - int(c["progress"]))
			b.text = tr("CONTRACT_HAND_IN") % n
			b.disabled = not here or n <= 0
		else:
			b.text = "CONTRACT_CLAIM"
			b.disabled = not here or not board.is_ready(c)
		b.pressed.connect(_turn_in.bind(int(c["id"])))
		col.add_child(b)
		var drop := Button.new()
		drop.text = "CONTRACT_ABANDON"
		drop.custom_minimum_size = Vector2(150, 44)
		drop.pressed.connect(func() -> void:
			board.abandon(int(c["id"]))
			refresh())
		col.add_child(drop)
	else:
		var b := Button.new()
		b.text = "CONTRACT_ACCEPT"
		b.custom_minimum_size = Vector2(150, 52)
		b.disabled = board.active.size() >= board.max_accepted()
		b.pressed.connect(func() -> void:
			var err := world.accept_contract(int(c["id"]))
			_status.text = tr(err) if not err.is_empty() else tr("CONTRACT_ACCEPTED")
			refresh())
		col.add_child(b)
	return panel


func _turn_in(id: int) -> void:
	var r := world.turn_in_contract(id)
	if not str(r["error"]).is_empty():
		_status.text = tr(r["error"])
	elif int(r["reward"]) > 0:
		_status.text = tr("CONTRACT_DONE") % int(r["reward"])
	else:
		_status.text = tr("CONTRACT_HANDED") % int(r["delivered"])
	refresh()


func _label(text: String, size_px: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	return l
