class_name ItemSlot
extends Button
## One bag slot: the item's painted icon (or, without one, its name) on a tile
## coloured by category, with tier and count.

const CATEGORY_COLORS := {
	&"resource": Color("4a5d3a"),
	&"refined": Color("5a4a6d"),
	&"tool": Color("6d5a3a"),
	&"weapon": Color("7a3a3a"),
	&"armor": Color("3a4f6d"),
	&"mount": Color("6d4a30"),
	&"offhand": Color("5a3a6d"),
	&"back": Color("3a6d5f"),
	&"potion": Color("6d3a52"),
}

## On-screen size of a slot-texture pixel (frame ~17 px wide on an 88 px slot).
const SLOT_SCALE := 0.3

var item_id: StringName = &""
var _icon: TextureRect
var _tier: Label
var _name: Label
var _count: Label


func _init() -> void:
	custom_minimum_size = Vector2(88, 88)
	focus_mode = Control.FOCUS_NONE
	clip_contents = true
	_icon = TextureRect.new()
	_icon.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	add_child(_icon)
	_icon.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_icon.offset_left = 9
	_icon.offset_top = 9
	_icon.offset_right = -9
	_icon.offset_bottom = -9
	_name = _label(Rect2(4, 18, -4, -18), 14, HORIZONTAL_ALIGNMENT_CENTER)
	_name.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_name.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_tier = _label(Rect2(4, 2, -4, 20), 14, HORIZONTAL_ALIGNMENT_LEFT)
	_tier.anchor_bottom = 0.0
	_count = _label(Rect2(4, -22, -5, -2), 16, HORIZONTAL_ALIGNMENT_RIGHT)
	_count.anchor_top = 1.0


## Label stretched over the slot; `offsets` = left, top, right, bottom offsets.
func _label(offsets: Rect2, font_size: int, align: HorizontalAlignment) -> Label:
	var l := Label.new()
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	l.add_theme_font_size_override("font_size", font_size)
	l.add_theme_color_override("font_outline_color", Color.BLACK)
	l.add_theme_constant_override("outline_size", 4)
	l.horizontal_alignment = align
	add_child(l)
	l.anchor_right = 1.0
	l.anchor_bottom = 1.0
	l.offset_left = offsets.position.x
	l.offset_top = offsets.position.y
	l.offset_right = offsets.size.x
	l.offset_bottom = offsets.size.y
	l.clip_text = true
	return l


func show_slot(slot: Dictionary) -> void:
	if slot.is_empty():
		item_id = &""
		_name.text = ""
		_tier.text = ""
		_count.text = ""
		_icon.texture = null
		tooltip_text = ""
		_set_bg(Color(0.15, 0.17, 0.16, 0.9))
		return
	item_id = slot["id"]
	_name.modulate = Color.WHITE
	var def := Data.gd.item(item_id)
	_icon.texture = Data.item_icon(item_id)
	# With an icon the name moves to the tooltip (details show it on tap anyway).
	_name.text = "" if _icon.texture else Data.item_name(item_id)
	tooltip_text = Data.item_name(item_id)
	_tier.text = "T%d" % def.tier
	_count.text = str(slot["count"]) if def.max_stack > 1 else ""
	var cat: Color = CATEGORY_COLORS.get(def.category, Color("444444"))
	# Painted icons read best on a calm dark tile; name-only tiles brighten with tier.
	_set_bg(cat.darkened(0.35) if _icon.texture else cat.lightened(0.08 * (def.tier - 1)))


## Durability of a worn item (shown when below 100 %; red when broken).
func show_durability(pct: float) -> void:
	if pct >= 100.0:
		_count.remove_theme_color_override("font_color")
		return
	_count.text = "%d%%" % floori(pct)
	_count.add_theme_color_override("font_color", Color("ff5a4a") if pct <= 0.0 else (Color("ffb060") if pct < 30.0 else Color("e8e8e8")))


## Empty equipment slot with a label (e.g. "Weapon").
func show_placeholder(text_value: String) -> void:
	_icon.texture = null
	_name.text = text_value
	_name.modulate = Color(1, 1, 1, 0.45)


## Stone frame (gold when pressed) around a flat tile in the category colour.
func _set_bg(color: Color) -> void:
	for state in ["normal", "hover", "pressed"]:
		var sb := UiSkin.style(&"slot_gold" if state == "pressed" else &"slot_stone", 0.0, SLOT_SCALE)
		sb.draw_center = false
		sb.fill_color = color.lightened(0.1) if state == "hover" else color
		sb.fill_inset = 8.0
		if state == "hover":
			sb.modulate = Color(1.15, 1.15, 1.15)
		add_theme_stylebox_override(state, sb)


## Square icon for list rows (market, crafting), or null when the item has no icon yet.
static func small_icon(id: StringName, px: int) -> TextureRect:
	var tex := Data.item_icon(id)
	if tex == null:
		return null
	var r := TextureRect.new()
	r.texture = tex
	r.mouse_filter = Control.MOUSE_FILTER_IGNORE
	r.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	r.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	r.custom_minimum_size = Vector2(px, px)
	r.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	return r
