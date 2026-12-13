class_name CraftingPanel
extends WindowPanel
## Recipes of one station; craft ×1 or as many as possible. Crafting takes time
## (M10d): the world runs the job, the panel shows its progress and can stop it.

## The player asked to craft `times` batches (the world starts the job).
signal craft_requested(recipe: StringName, times: int)
signal cancel_requested
## The armory offers repairs of worn gear.
signal repair_requested

## Repair price of the active character's gear (set by the world; 0 = nothing to repair).
var repair_cost: Callable
## Share of inputs returned / time multiplier of a station in this city (guild,
## workshop level); set by the world: func(station) -> float.
var return_rate: Callable
var time_mult: Callable
## (recipe id) -> silver the station charges per batch (D-378).
var station_fee: Callable
## () -> the player's silver.
var silver: Callable
## Workshop level of a station here: func(station) -> int.
var station_level: Callable

var busy: bool = false
var _progress_box: HBoxContainer
var _bar: ProgressBar
var _bar_label: Label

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
	_progress_box = HBoxContainer.new()
	_progress_box.add_theme_constant_override("separation", 10)
	_progress_box.visible = false
	body.add_child(_progress_box)
	var bar_stack := VBoxContainer.new()
	bar_stack.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_progress_box.add_child(bar_stack)
	_bar_label = Label.new()
	_bar_label.add_theme_font_size_override("font_size", 18)
	bar_stack.add_child(_bar_label)
	_bar = ProgressBar.new()
	_bar.max_value = 1.0
	_bar.show_percentage = false
	_bar.custom_minimum_size = Vector2(0, 24)
	bar_stack.add_child(_bar)
	var stop := Button.new()
	stop.text = "CRAFT_CANCEL"
	stop.custom_minimum_size = Vector2(140, 56)
	stop.pressed.connect(func() -> void: cancel_requested.emit())
	_progress_box.add_child(stop)
	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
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
	var lvl: int = station_level.call(station) if station_level.is_valid() else 1
	var title := tr("STATION_" + String(station).to_upper())
	set_title(title + (" (" + tr("STATION_LEVEL") % lvl + ")" if lvl > 1 else ""))
	for c in _list.get_children():
		c.queue_free()
	if station == &"armory" and repair_cost.is_valid():
		_list.add_child(_make_repair_row(int(repair_cost.call())))
	var rate: float = return_rate.call(station) if return_rate.is_valid() else 0.0
	var mult: float = time_mult.call(station) if time_mult.is_valid() else 1.0
	if rate > 0.0 or mult < 1.0:
		var note := Label.new()
		note.text = tr("CRAFT_GUILD_NOTE") % roundi(rate * 100.0)
		if mult < 1.0:
			note.text += "  " + tr("CRAFT_FASTER_NOTE") % roundi((1.0 - mult) * 100.0)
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
	var out_id: StringName = r.outputs.keys()[0]
	var icon := ItemSlot.small_icon(out_id, 64)
	if icon:
		row.add_child(icon)
	var info := VBoxContainer.new()
	info.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(info)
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
	var secs: float = r.time * (time_mult.call(station) if time_mult.is_valid() else 1.0)
	var fee: int = station_fee.call(r.id) if station_fee.is_valid() else 0
	var time_l := Label.new()
	time_l.text = tr("CRAFT_TIME") % ("%.1f" % secs)
	if fee > 0:
		time_l.text += "  ·  " + tr("CRAFT_FEE") % fee
	time_l.add_theme_font_size_override("font_size", 14)
	time_l.add_theme_color_override("font_color", Color("a0a8b8"))
	info.add_child(time_l)
	var max_n := Crafting.max_craftable(inventory, r)
	if fee > 0 and silver.is_valid():
		max_n = mini(max_n, floori(float(silver.call()) / fee))
	var one := Button.new()
	one.text = "×1"
	one.custom_minimum_size = Vector2(72, 56)
	one.disabled = max_n < 1 or busy
	one.pressed.connect(_craft.bind(r, 1))
	row.add_child(one)
	var all := Button.new()
	all.text = "×%d" % max_n if max_n > 1 else tr("CRAFT_MAX")
	all.custom_minimum_size = Vector2(88, 56)
	all.disabled = max_n < 2 or busy
	all.pressed.connect(_craft.bind(r, max_n))
	row.add_child(all)
	return panel


func _craft(r: RecipeDef, times: int) -> void:
	_status.text = ""
	craft_requested.emit(r.id, times)


## Shows the running job (fraction of the current batch, batches done / total) or hides it.
func show_progress(active: bool, fraction: float = 0.0, done: int = 0, total: int = 0, item: StringName = &"") -> void:
	if active != busy:
		busy = active
		_rebuild()
	_progress_box.visible = active
	if active:
		_bar.value = fraction
		_bar_label.text = tr("CRAFT_PROGRESS") % [Data.item_name(item), done, total]


## Text under the list (a result or an error key).
func set_status(text: String) -> void:
	_status.text = text
