class_name InventoryPanel
extends WindowPanel
## The player's bag: slot grid, weight, and details of the selected item.

var inventory: Inventory
var _summary: Label
var _grid: GridContainer
var _details: Label
var _slots: Array[ItemSlot] = []
var _selected: int = -1


func _ready() -> void:
	set_title(tr("BAG_TITLE"))
	_summary = Label.new()
	body.add_child(_summary)
	var scroll := ScrollContainer.new()
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	_grid = GridContainer.new()
	_grid.add_theme_constant_override("h_separation", 6)
	_grid.add_theme_constant_override("v_separation", 6)
	scroll.add_child(_grid)
	_details = Label.new()
	_details.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_details.custom_minimum_size.y = 60
	body.add_child(_details)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func bind(inv: Inventory) -> void:
	inventory = inv
	for s in _slots:
		s.queue_free()
	_slots.clear()
	for i in inv.slots.size():
		var s := ItemSlot.new()
		s.pressed.connect(_select.bind(i))
		_grid.add_child(s)
		_slots.append(s)
	inv.changed.connect(_refresh)
	_refresh()


func open() -> void:
	super.open()
	_refresh()


func _on_layout(is_portrait: bool) -> void:
	_grid.columns = 6 if is_portrait else 8
	set_body_size(Vector2(600, 900) if is_portrait else Vector2(780, 560))


func _select(i: int) -> void:
	_selected = i
	_refresh_details()


func _refresh() -> void:
	if inventory == null or not visible:
		return
	set_title(tr("BAG_TITLE"))
	for i in _slots.size():
		_slots[i].show_slot(inventory.slots[i])
	_summary.text = tr("BAG_SUMMARY") % [inventory.used_slots(), inventory.slots.size(), inventory.total_weight(), inventory.capacity]
	if inventory.load_ratio() > 1.0:
		_summary.add_theme_color_override("font_color", Color("ff8a6a"))
	else:
		_summary.remove_theme_color_override("font_color")
	_refresh_details()


func _refresh_details() -> void:
	if _selected < 0 or _selected >= inventory.slots.size() or inventory.slots[_selected].is_empty():
		_details.text = tr("BAG_HINT")
		return
	var slot := inventory.slots[_selected]
	var def := Data.gd.item(slot["id"])
	_details.text = "%s  ·  T%d  ·  %s ×%d  ·  %.1f kg" % [
		Data.item_name(def.id), def.tier, tr("CATEGORY_" + String(def.category).to_upper()),
		slot["count"], def.weight * int(slot["count"])]
