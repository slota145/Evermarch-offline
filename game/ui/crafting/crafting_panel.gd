class_name CraftingPanel
extends WindowPanel
## Recipes of one station; craft ×1 or as many as possible.
## Crafting is instant for now (recipe "time" is reserved for later).

signal crafted(item_id: StringName, count: int)
## The armory offers repairs of worn gear.
signal repair_requested

## Repair price of the active character's gear (set by the world; 0 = nothing to repair).
var repair_cost: Callable
## Share of inputs returned in this city (craft guild); set by the world.
var return_rate: Callable

var inventory: Inventory
var station: StringName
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
	body.add_child(_status)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func bind(inv: Inventory) -> void:
	inventory = inv
	inv.changed.connect(_rebuild)


func open_station(id: StringName) -> void:
	station = id
	_status.text = ""
	open()
	_rebuild()


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(820, 560))


func _rebuild() -> void:
	if not visible:
		return
	set_title(tr("STATION_" + String(station).to_upper()))
	for c in _list.get_children():
		c.queue_free()
	if station == &"armory" and repair_cost.is_valid():
		_list.add_child(_make_repair_row(int(repair_cost.call())))
	var rate: float = return_rate.call() if return_rate.is_valid() else 0.0
	if rate > 0.0:
		var note := Label.new()
		note.text = tr("CRAFT_GUILD_NOTE") % roundi(rate * 100.0)
		note.add_theme_color_override("font_color", Color("b9d98a"))
		note.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		_list.add_child(note)
	for r in Data.gd.recipes_for_station(station):
		_list.add_child(_make_row(r))


func _make_repair_row(cost: int) -> Control:
	var panel := PanelContainer.new()
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	var l := Label.new()
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", 20)
	l.text = tr("REPAIR_ROW") % cost if cost > 0 else tr("REPAIR_NOTHING")
	row.add_child(l)
	var b := Button.new()
	b.text = "REPAIR_BUTTON"
	b.custom_minimum_size = Vector2(140, 56)
	b.disabled = cost <= 0
	b.pressed.connect(func() -> void: repair_requested.emit())
	row.add_child(b)
	return panel


## Rebuilds the list (e.g. after a repair).
func refresh() -> void:
	_rebuild()


func _make_row(r: RecipeDef) -> Control:
	var panel := PanelContainer.new()
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	var info := VBoxContainer.new()
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(info)
	var out_id: StringName = r.outputs.keys()[0]
	var title := Label.new()
	title.text = "%s ×%d" % [Data.item_name(out_id), r.outputs[out_id]]
	title.add_theme_font_size_override("font_size", 22)
	info.add_child(title)
	var inputs := Label.new()
	inputs.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var parts := PackedStringArray()
	var ok := true
	for id: StringName in r.inputs:
		var have := inventory.count_of(id)
		ok = ok and have >= r.inputs[id]
		parts.append("%d× %s (%d)" % [r.inputs[id], Data.item_name(id), have])
	inputs.text = ", ".join(parts)
	inputs.add_theme_font_size_override("font_size", 16)
	inputs.add_theme_color_override("font_color", Color("b8e0a8") if ok else Color("e0a898"))
	info.add_child(inputs)
	var max_n := Crafting.max_craftable(inventory, r)
	var one := Button.new()
	one.text = "×1"
	one.custom_minimum_size = Vector2(72, 56)
	one.disabled = max_n < 1
	one.pressed.connect(_craft.bind(r, 1))
	row.add_child(one)
	var all := Button.new()
	all.text = "×%d" % max_n if max_n > 1 else tr("CRAFT_MAX")
	all.custom_minimum_size = Vector2(88, 56)
	all.disabled = max_n < 2
	all.pressed.connect(_craft.bind(r, max_n))
	row.add_child(all)
	return panel


func _craft(r: RecipeDef, times: int) -> void:
	var rate: float = return_rate.call() if return_rate.is_valid() else 0.0
	var before := {}
	for id: StringName in r.inputs:
		before[id] = inventory.count_of(id)
	var err := Crafting.craft(inventory, r, times, rate, randf())
	if not err.is_empty():
		_status.text = tr(err)
		return
	var out_id: StringName = r.outputs.keys()[0]
	_status.text = tr("CRAFT_DONE") % ["%d× %s" % [r.outputs[out_id] * times, Data.item_name(out_id)]]
	if rate > 0.0:
		var back := 0
		for id: StringName in r.inputs:
			back += inventory.count_of(id) - (int(before[id]) - r.inputs[id] * times)
		if back > 0:
			_status.text += "  " + tr("CRAFT_RETURNED") % back
	crafted.emit(out_id, r.outputs[out_id] * times)
