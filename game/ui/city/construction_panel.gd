class_name ConstructionPanel
extends WindowPanel
## The construction board of a city (M10b): the current project, goods still needed,
## what the city pays, and buttons delivering goods from the bag. Below: the city's
## finished buildings and their effects.

var world: WorldState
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


func open_for(w: WorldState) -> void:
	world = w
	_status.text = ""
	open()
	refresh()


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(820, 560))


func refresh() -> void:
	if not visible or world == null:
		return
	var m := world.local_market()
	if m == null:
		return
	var g := m.growth
	set_title(tr("BUILD_TITLE") % [tr(m.city.name_key()), g.level(), g.max_level()])
	for c in _list.get_children():
		c.queue_free()
	var p := g.current()
	if p.is_empty():
		_list.add_child(_label(tr("BUILD_ALL_DONE"), 22, Color("d9b25f")))
	else:
		if p.get("kind") == &"upgrade":
			_list.add_child(_label(tr("BUILD_UPGRADE_NOW") % [_station_name(p["station"]), int(p["level"])], 24, Color("d9b25f")))
			_list.add_child(_label(_upgrade_text(g, int(p["level"])), 19, Color("b9d98a")))
		else:
			_list.add_child(_label(tr("BUILD_NOW") % tr("BUILDING_" + String(p["id"]).to_upper()), 24, Color("d9b25f")))
			_list.add_child(_label(_effects_text(p), 19, Color("b9d98a")))
		var bar := ProgressBar.new()
		bar.custom_minimum_size = Vector2(0, 26)
		bar.value = g.progress() * 100.0
		_list.add_child(bar)
		_list.add_child(_label(tr("BUILD_HINT"), 17, Color("a8a8a0")))
		for id in GameData.sorted_ids((p["cost"] as Dictionary).keys()):
			_list.add_child(_cost_row(g, id, p["cost"][id]))
	if g.upgrades_unlocked():
		_add_workshops(g, p)
	if not g.built.is_empty():
		_list.add_child(_label(tr("BUILD_DONE_LIST"), 22, Color("d9b25f")))
		for id in g.built:
			var done := g.project(id)
			_list.add_child(_label("• %s: %s" % [tr("BUILDING_" + String(id).to_upper()), _effects_text(done)], 19, Color.WHITE))


## The city's workshops with their levels; "Choose" picks the next one to upgrade.
func _add_workshops(g: CityGrowth, cur: Dictionary) -> void:
	_list.add_child(_label(tr("BUILD_WORKSHOPS"), 22, Color("d9b25f")))
	var can := g.upgradable()
	for st in g.upgrade_stations():
		var panel := PanelContainer.new()
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 10)
		panel.add_child(row)
		var l := Label.new()
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.add_theme_font_size_override("font_size", 19)
		l.text = tr("BUILD_WORKSHOP_ROW") % [_station_name(st), g.station_level(st), g.max_station_level(),
			roundi((1.0 - g.time_mult(st)) * 100.0), roundi(g.craft_return(st) * 100.0)]
		row.add_child(l)
		if can.has(st):
			var b := Button.new()
			var chosen: bool = cur.get("station") == st
			b.text = tr("BUILD_CHOSEN") if chosen else tr("BUILD_CHOOSE")
			b.disabled = chosen
			b.custom_minimum_size = Vector2(150, 56)
			b.pressed.connect(_choose.bind(st))
			row.add_child(b)
		_list.add_child(panel)


func _choose(st: StringName) -> void:
	var m := world.local_market()
	if m == null:
		return
	var err := m.growth.choose_upgrade(st)
	_status.text = tr(err) if not err.is_empty() else ""
	refresh()


func _station_name(st: StringName) -> String:
	return tr("STATION_" + String(st).to_upper())


func _upgrade_text(g: CityGrowth, lvl: int) -> String:
	var ld := g.upgrade_level_data(lvl)
	return tr("BUILD_FX_UPGRADE") % [roundi((1.0 - float(ld.get("time_mult", 1.0))) * 100.0), roundi(float(ld.get("craft_return", 0.0)) * 100.0)]


func _cost_row(g: CityGrowth, id: StringName, need: int) -> Control:
	var panel := PanelContainer.new()
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	var left := g.remaining(id)
	var have := world.player_inventory.count_of(id)
	var l := Label.new()
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", 19)
	l.text = tr("BUILD_ROW") % [Data.item_name(id), need - left, need, g.price(id), have]
	row.add_child(l)
	var n := mini(have, left)
	var b := Button.new()
	b.text = tr("BUILD_DELIVER") % n if n > 0 else tr("BUILD_DELIVER_NONE")
	b.custom_minimum_size = Vector2(150, 56)
	b.disabled = n <= 0
	b.pressed.connect(_deliver.bind(id, n))
	row.add_child(b)
	return panel


func _deliver(id: StringName, n: int) -> void:
	var r := world.deliver_to_project(id, n)
	if not str(r["error"]).is_empty():
		_status.text = tr(r["error"])
	else:
		_status.text = tr("BUILD_DELIVERED") % [r["delivered"], Data.item_name(id), r["silver"]]
	refresh()


func _effects_text(p: Dictionary) -> String:
	var parts := PackedStringArray()
	var e: Dictionary = p.get("effects", {})
	for k: String in e:
		var v := float(e[k])
		match k:
			"agents":
				parts.append(tr("BUILD_FX_AGENTS") % roundi(v))
			"hp_regen_ooc_mult":
				parts.append(tr("BUILD_FX_REGEN") % v)
			"market_fee_mult":
				parts.append(tr("BUILD_FX_FEES") % roundi((1.0 - v) * 100.0))
			"craft_return":
				parts.append(tr("BUILD_FX_RETURN") % roundi(v * 100.0))
	return ", ".join(parts)


func _label(text: String, size_px: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	return l
