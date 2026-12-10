class_name InventoryPanel
extends WindowPanel
## The player's bag: worn equipment, slot grid, weight, details of the selected item
## (equip / take off) and the skill choice window.

signal skills_pressed

var inventory: Inventory
var equipment: Equipment
var _equip_slots: Array[ItemSlot] = []
var _equip_selected: int = -1
var _action_row: HBoxContainer
var _action_btn: Button
var _potion_btns: Array[Button] = []
var _summary: Label
var _grid: GridContainer
var _details: Label
var _slots: Array[ItemSlot] = []
var _selected: int = -1


func _ready() -> void:
	set_title(tr("BAG_TITLE"))
	var eq_row := HFlowContainer.new()
	eq_row.add_theme_constant_override("h_separation", 6)
	eq_row.add_theme_constant_override("v_separation", 6)
	body.add_child(eq_row)
	for i in Equipment.SLOTS.size():
		var s := ItemSlot.new()
		s.custom_minimum_size = Vector2(72, 72)
		s.pressed.connect(_select_equip.bind(i))
		eq_row.add_child(s)
		_equip_slots.append(s)
	var skills_btn := Button.new()
	skills_btn.text = "BAG_SKILLS"
	skills_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	skills_btn.custom_minimum_size = Vector2(120, 72)
	skills_btn.pressed.connect(func() -> void: skills_pressed.emit())
	eq_row.add_child(skills_btn)
	_summary = Label.new()
	body.add_child(_summary)
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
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
	_action_row = HBoxContainer.new()
	body.add_child(_action_row)
	_action_btn = Button.new()
	_action_btn.custom_minimum_size = Vector2(200, 56)
	_action_btn.pressed.connect(_on_action)
	_action_row.add_child(_action_btn)
	for i in 2:
		var pb := Button.new()
		pb.custom_minimum_size = Vector2(150, 56)
		pb.pressed.connect(_assign_potion.bind(i))
		_action_row.add_child(pb)
		_potion_btns.append(pb)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func bind(inv: Inventory) -> void:
	inventory = inv
	_build_slots()
	inv.changed.connect(_refresh)
	_refresh()


## One widget per bag slot (the count changes with a backpack).
func _build_slots() -> void:
	for s in _slots:
		s.queue_free()
	_slots.clear()
	for i in inventory.slots.size():
		var s := ItemSlot.new()
		s.pressed.connect(_select.bind(i))
		_grid.add_child(s)
		_slots.append(s)
	if _selected >= _slots.size():
		_selected = -1


func bind_equipment(eq: Equipment) -> void:
	equipment = eq
	eq.changed.connect(_refresh)
	_refresh()


func open() -> void:
	super.open()
	_refresh()


func _on_layout(is_portrait: bool) -> void:
	_grid.columns = 6 if is_portrait else 8
	set_body_size(Vector2(600, 1000) if is_portrait else Vector2(820, 640))


func _select(i: int) -> void:
	_selected = i
	_equip_selected = -1
	_refresh_details()


func _select_equip(i: int) -> void:
	_equip_selected = i
	_selected = -1
	_refresh_details()


func _on_action() -> void:
	var err := ""
	if _equip_selected >= 0:
		err = equipment.unequip(Equipment.SLOTS[_equip_selected], inventory)
	elif _selected >= 0 and not inventory.slots[_selected].is_empty():
		err = equipment.equip(inventory.slots[_selected]["id"], inventory)
		_selected = -1
	if not err.is_empty():
		_details.text = tr(err)
	_refresh()


func _assign_potion(index: int) -> void:
	if equipment == null or _selected < 0 or inventory.slots[_selected].is_empty():
		return
	var err := equipment.set_potion(index, inventory.slots[_selected]["id"])
	if not err.is_empty():
		_details.text = tr(err)
	_refresh()


func _refresh() -> void:
	if inventory == null or not visible:
		return
	set_title(tr("BAG_TITLE"))
	if _slots.size() != inventory.slots.size():
		_build_slots()
	for i in _slots.size():
		_slots[i].show_slot(inventory.slots[i])
	if equipment:
		for i in Equipment.SLOTS.size():
			var id := equipment.item_in(Equipment.SLOTS[i])
			_equip_slots[i].show_slot({"id": id, "count": 1} if id != &"" else {})
			_equip_slots[i].show_durability(equipment.durability_of(Equipment.SLOTS[i]))
			if id == &"":
				_equip_slots[i].show_placeholder(tr("EQUIP_SLOT_" + String(Equipment.SLOTS[i]).to_upper()))
	_summary.text = tr("BAG_SUMMARY") % [inventory.used_slots(), inventory.slots.size(), inventory.total_weight(), inventory.total_capacity()]
	if inventory.load_ratio() > 1.0:
		_summary.add_theme_color_override("font_color", Color("ff8a6a"))
	else:
		_summary.remove_theme_color_override("font_color")
	_refresh_details()


func _refresh_details() -> void:
	_action_row.visible = false
	_action_btn.visible = true
	for pb in _potion_btns:
		pb.visible = false
	if equipment and _equip_selected >= 0:
		var eid := equipment.item_in(Equipment.SLOTS[_equip_selected])
		if eid == &"":
			_details.text = tr("EQUIP_EMPTY")
			return
		var edef := Data.gd.item(eid)
		var dur := equipment.durability_of(Equipment.SLOTS[_equip_selected])
		_details.text = "%s  ·  T%d  ·  %s  ·  %s\n%s%s" % [Data.item_name(eid), edef.tier, tr("EQUIP_WORN"),
			tr("EQUIP_DURABILITY") % floori(dur), tr("EQUIP_BROKEN") + "\n" if dur <= 0.0 else "", SkillText.gear(Data.gd, edef)]
		_action_btn.text = "EQUIP_TAKE_OFF"
		_action_row.visible = true
		return
	if _selected < 0 or _selected >= inventory.slots.size() or inventory.slots[_selected].is_empty():
		_details.text = tr("BAG_HINT")
		return
	var slot := inventory.slots[_selected]
	var def := Data.gd.item(slot["id"])
	_details.text = "%s  ·  T%d  ·  %s ×%d  ·  %.1f kg" % [
		Data.item_name(def.id), def.tier, tr("CATEGORY_" + String(def.category).to_upper()),
		slot["count"], def.weight * int(slot["count"])]
	if equipment and def.category == &"potion":
		_details.text += "\n" + SkillText.potion(Data.gd, def)
		_action_btn.visible = false
		for i in _potion_btns.size():
			_potion_btns[i].visible = true
			_potion_btns[i].text = ("● " if equipment.potions[i] == def.id else "") + tr("BAG_POTION_SLOT") % (i + 1)
		_action_row.visible = true
		return
	if equipment and def.equip_slot() != &"":
		_details.text += "\n" + SkillText.gear(Data.gd, def)
		var need := Mastery.required_level(Data.gd, def.tier)
		if need > 0 and equipment.mastery:
			var have := equipment.mastery.level(Mastery.type_of(def))
			_details.text += "\n" + tr("EQUIP_REQUIRES") % [tr("MASTERY_" + String(Mastery.type_of(def)).to_upper()), need, have]
		if equipment.bag_wear.has(def.id):
			_details.text += "\n" + tr("EQUIP_DURABILITY") % floori(equipment.bag_wear[def.id])
		_action_btn.text = "EQUIP_PUT_ON"
		_action_row.visible = true
