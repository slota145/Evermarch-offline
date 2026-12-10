class_name MarketPanel
extends WindowPanel
## City market window: Buy / Sell / My orders / Pickup tabs, and an item view
## with price chart, order book and a buy/sell form (instant or order).
## Works in portrait and landscape. `dev_view` shows the full order book with owners.

enum Tab { BUY, SELL, ORDERS, CLAIMS }

const CATEGORIES: Array[StringName] = [&"", &"resource", &"refined", &"tool"]
const BOOK_LINES := 5
const REFRESH_SECONDS := 0.5

var market: CityMarket
var inventory: Inventory
var wallet: Wallet
var dev_view: bool = false

var _tab: Tab = Tab.BUY
var _tab_buttons: Array[Button] = []
var _silver: Label
var _category: StringName = &""
var _cat_row: HBoxContainer
var _list_scroll: ScrollContainer
var _list: VBoxContainer
var _status: Label
var _dirty: bool = false
var _refresh_left: float = 0.0

# Item view
var _item: StringName = &""
var _buying: bool = true
var _detail_scroll: ScrollContainer
var _detail: BoxContainer
var _d_title: Label
var _d_prices: Label
var _chart: PriceChart
var _book: Label
var _mode_buy: Button
var _mode_sell: Button
var _have: Label
var _amount: LineEdit
var _price: LineEdit
var _quote: Label
var _order_info: Label
var _instant_btn: Button
var _order_btn: Button
var _fees: Label


func _ready() -> void:
	_build()
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func bind(m: CityMarket, inv: Inventory, w: Wallet) -> void:
	if market and market.changed.is_connected(_mark_dirty):
		market.changed.disconnect(_mark_dirty)
	market = m
	inventory = inv
	wallet = w
	market.changed.connect(_mark_dirty)
	if not inv.changed.is_connected(_mark_dirty):
		inv.changed.connect(_mark_dirty)
		w.changed.connect(_mark_dirty)


## `tab` >= 0 opens that tab (the bank building opens the bank).
func open_market(m: CityMarket, inv: Inventory, w: Wallet, show_dev: bool = false, tab: int = -1) -> void:
	bind(m, inv, w)
	if tab >= 0:
		_tab = tab as Tab
	dev_view = show_dev
	_status.text = ""
	_item = &""
	open()
	_select_tab(_tab)


func _process(delta: float) -> void:
	if not visible or not _dirty:
		return
	_refresh_left -= delta
	if _refresh_left <= 0.0:
		_refresh()


func _mark_dirty() -> void:
	_dirty = true


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(680, 1140) if is_portrait else Vector2(1180, 580))
	_detail.vertical = is_portrait


# --- Build ---------------------------------------------------------------------

func _build() -> void:
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation", 6)
	body.add_child(top)
	var group := ButtonGroup.new()
	for t in Tab.values():
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = group
		b.custom_minimum_size = Vector2(0, 52)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.add_theme_font_size_override("font_size", 18)
		b.pressed.connect(_select_tab.bind(t))
		top.add_child(b)
		_tab_buttons.append(b)
	_silver = Label.new()
	_silver.add_theme_font_size_override("font_size", 20)
	_silver.add_theme_color_override("font_color", Color("e8e8f0"))
	_silver.custom_minimum_size.x = 150
	_silver.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	top.add_child(_silver)

	_cat_row = HBoxContainer.new()
	_cat_row.add_theme_constant_override("separation", 6)
	body.add_child(_cat_row)
	var cat_group := ButtonGroup.new()
	for c in CATEGORIES:
		var b := Button.new()
		b.toggle_mode = true
		b.button_group = cat_group
		b.button_pressed = c == _category
		b.text = "MARKET_CAT_ALL" if c == &"" else "CATEGORY_" + String(c).to_upper()
		b.custom_minimum_size = Vector2(0, 44)
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(func() -> void:
			_category = c
			_refresh())
		_cat_row.add_child(b)

	_list_scroll = ScrollContainer.new()
	TouchScroll.attach(_list_scroll)
	_list_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_list_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(_list_scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 6)
	_list_scroll.add_child(_list)

	_detail_scroll = ScrollContainer.new()
	TouchScroll.attach(_detail_scroll)
	_detail_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_detail_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(_detail_scroll)
	_detail = BoxContainer.new()
	_detail.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_detail.add_theme_constant_override("separation", 14)
	_detail_scroll.add_child(_detail)
	_build_detail()

	_status = Label.new()
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.custom_minimum_size.y = 28
	_status.add_theme_color_override("font_color", Color("b8e0a8"))
	body.add_child(_status)


func _build_detail() -> void:
	var left := VBoxContainer.new()
	left.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.add_theme_constant_override("separation", 6)
	_detail.add_child(left)
	var head := HBoxContainer.new()
	left.add_child(head)
	var back := Button.new()
	back.text = "MARKET_BACK"
	back.custom_minimum_size = Vector2(110, 48)
	back.pressed.connect(func() -> void:
		_item = &""
		_refresh())
	head.add_child(back)
	_d_title = Label.new()
	_d_title.add_theme_font_size_override("font_size", 24)
	_d_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_d_title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	head.add_child(_d_title)
	_d_prices = _small_label()
	left.add_child(_d_prices)
	_chart = PriceChart.new()
	_chart.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	left.add_child(_chart)
	_book = _small_label()
	_book.add_theme_font_size_override("font_size", 16)
	left.add_child(_book)

	var right := VBoxContainer.new()
	right.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation", 8)
	_detail.add_child(right)
	var modes := HBoxContainer.new()
	right.add_child(modes)
	var mode_group := ButtonGroup.new()
	_mode_buy = _toggle("MARKET_MODE_BUY", mode_group, _set_mode.bind(true))
	modes.add_child(_mode_buy)
	_mode_sell = _toggle("MARKET_MODE_SELL", mode_group, _set_mode.bind(false))
	modes.add_child(_mode_sell)
	_have = _small_label()
	right.add_child(_have)

	right.add_child(_caption("MARKET_AMOUNT"))
	var arow := HBoxContainer.new()
	right.add_child(arow)
	for d in [-10, -1]:
		arow.add_child(_step_button("%d" % d, _add_amount.bind(d)))
	_amount = _number_edit()
	arow.add_child(_amount)
	for d in [1, 10]:
		arow.add_child(_step_button("+%d" % d, _add_amount.bind(d)))
	arow.add_child(_step_button(tr("MARKET_MAX"), _max_amount))

	right.add_child(_caption("MARKET_PRICE"))
	var prow := HBoxContainer.new()
	right.add_child(prow)
	prow.add_child(_step_button("−", _add_price.bind(-1)))
	_price = _number_edit()
	prow.add_child(_price)
	prow.add_child(_step_button("+", _add_price.bind(1)))
	prow.add_child(_step_button(tr("MARKET_BEST"), _best_price))

	_quote = _small_label()
	right.add_child(_quote)
	_order_info = _small_label()
	right.add_child(_order_info)
	var actions := HBoxContainer.new()
	actions.add_theme_constant_override("separation", 8)
	right.add_child(actions)
	_instant_btn = Button.new()
	_instant_btn.custom_minimum_size.y = 60
	_instant_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_instant_btn.pressed.connect(_do_instant)
	actions.add_child(_instant_btn)
	_order_btn = Button.new()
	_order_btn.text = "MARKET_PLACE_ORDER"
	_order_btn.custom_minimum_size.y = 60
	_order_btn.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_order_btn.pressed.connect(_do_order)
	actions.add_child(_order_btn)
	_fees = _small_label()
	_fees.add_theme_color_override("font_color", Color(1, 1, 1, 0.55))
	right.add_child(_fees)
	_amount.text_changed.connect(func(_t: String) -> void: _refresh_form())
	_price.text_changed.connect(func(_t: String) -> void: _refresh_form())


func _small_label() -> Label:
	var l := Label.new()
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", 17)
	return l


func _caption(key: String) -> Label:
	var l := Label.new()
	l.text = key
	l.add_theme_font_size_override("font_size", 16)
	l.add_theme_color_override("font_color", Color("ffe9a8"))
	return l


func _toggle(key: String, group: ButtonGroup, cb: Callable) -> Button:
	var b := Button.new()
	b.text = key
	b.toggle_mode = true
	b.button_group = group
	b.custom_minimum_size = Vector2(0, 52)
	b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	b.pressed.connect(cb)
	return b


func _step_button(label: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = label
	b.custom_minimum_size = Vector2(56, 52)
	b.pressed.connect(cb)
	return b


func _number_edit() -> LineEdit:
	var e := LineEdit.new()
	e.virtual_keyboard_type = LineEdit.KEYBOARD_TYPE_NUMBER
	e.alignment = HORIZONTAL_ALIGNMENT_CENTER
	e.custom_minimum_size = Vector2(90, 52)
	e.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	e.select_all_on_focus = true
	return e


# --- Tabs / lists --------------------------------------------------------------

func _select_tab(t: Tab) -> void:
	_tab = t
	_item = &""
	_tab_buttons[t].button_pressed = true
	_refresh()


func _refresh() -> void:
	_dirty = false
	_refresh_left = REFRESH_SECONDS
	if market == null or not visible:
		return
	set_title(tr("MARKET_TITLE") % tr(market.city.name_key()) + ("  [DEV]" if dev_view else ""))
	_silver.text = tr("HUD_SILVER") % wallet.silver
	_tab_buttons[Tab.BUY].text = tr("MARKET_TAB_BUY")
	_tab_buttons[Tab.SELL].text = tr("MARKET_TAB_SELL")
	_tab_buttons[Tab.ORDERS].text = tr("MARKET_TAB_ORDERS") % market.player_orders().size()
	_tab_buttons[Tab.CLAIMS].text = tr("MARKET_TAB_CLAIMS") % market.claims_count()
	var in_detail := _item != &""
	_detail_scroll.visible = in_detail
	_list_scroll.visible = not in_detail
	_cat_row.visible = not in_detail and _tab == Tab.BUY
	if in_detail:
		_refresh_detail()
		return
	for c in _list.get_children():
		c.queue_free()
	match _tab:
		Tab.BUY:
			for id in _sorted_items(func(def: ItemDef) -> bool: return _category == &"" or def.category == _category):
				_list.add_child(_item_row(id, _row_prices(id)))
		Tab.SELL:
			var ids := _sorted_items(func(def: ItemDef) -> bool: return inventory.count_of(def.id) > 0)
			if ids.is_empty():
				_list.add_child(_note("MARKET_EMPTY_BAG"))
			for id in ids:
				var s := market.stats(id)
				_list.add_child(_item_row(id, tr("MARKET_ROW_SELL") % [inventory.count_of(id), _p(s["best_buy"])]))
		Tab.ORDERS:
			_build_orders()
		Tab.CLAIMS:
			_build_claims()


func _sorted_items(filter: Callable) -> Array[StringName]:
	var defs: Array[ItemDef] = []
	for def: ItemDef in Data.gd.items.values():
		if filter.call(def):
			defs.append(def)
	defs.sort_custom(func(a: ItemDef, b: ItemDef) -> bool:
		var ca := CATEGORIES.find(a.category)
		var cb := CATEGORIES.find(b.category)
		if ca != cb:
			return ca < cb
		if a.tier != b.tier:
			return a.tier < b.tier
		return String(a.id) < String(b.id))
	var out: Array[StringName] = []
	for d in defs:
		out.append(d.id)
	return out


func _row_prices(id: StringName) -> String:
	var s := market.stats(id)
	return tr("MARKET_ROW_BUY") % [_p(s["best_sell"]), _p(s["best_buy"])]


func _p(price: int) -> String:
	return str(price) if price > 0 else "—"


func _item_row(id: StringName, info: String) -> Control:
	var b := Button.new()
	b.custom_minimum_size.y = 60
	b.pressed.connect(_open_item.bind(id))
	var row := HBoxContainer.new()
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 12
	row.offset_right = -12
	b.add_child(row)
	var icon := ItemSlot.small_icon(id, 48)
	if icon:
		row.add_child(icon)
	var name_l := Label.new()
	name_l.text = Data.item_name(id)
	name_l.add_theme_font_size_override("font_size", 20)
	name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(name_l)
	var info_l := Label.new()
	info_l.text = info
	info_l.add_theme_font_size_override("font_size", 16)
	info_l.add_theme_color_override("font_color", Color("d8d0b0"))
	info_l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(info_l)
	for l: Label in [name_l, info_l]:
		l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		l.size_flags_vertical = Control.SIZE_FILL
	return b


func _note(key: String) -> Label:
	var l := Label.new()
	l.text = key
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_color_override("font_color", Color(1, 1, 1, 0.6))
	return l


func _build_orders() -> void:
	var orders := market.player_orders()
	if orders.is_empty():
		_list.add_child(_note("MARKET_NO_ORDERS"))
	for o in orders:
		var panel := PanelContainer.new()
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 8)
		panel.add_child(row)
		var l := Label.new()
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		l.text = tr("MARKET_ORDER_ROW_BUY" if o.is_buy() else "MARKET_ORDER_ROW_SELL") % [
			Data.item_name(o.item), o.price, o.amount, o.initial, format_duration(o.expires - market.now)]
		row.add_child(l)
		var show := Button.new()
		show.text = "MARKET_SHOW"
		show.custom_minimum_size = Vector2(100, 52)
		show.pressed.connect(_open_item.bind(o.item))
		row.add_child(show)
		var cancel := Button.new()
		cancel.text = "MARKET_CANCEL"
		cancel.custom_minimum_size = Vector2(110, 52)
		cancel.pressed.connect(_cancel_order.bind(o.id))
		row.add_child(cancel)
		_list.add_child(panel)


## Bank tab: the player's storage in this city (orders deliver here too) and the bag,
## with buttons moving goods either way.
func _build_claims() -> void:
	_list.add_child(_note("BANK_HINT"))
	if market.claims.is_empty():
		_list.add_child(_note("MARKET_NO_CLAIMS"))
	else:
		_build_storage()
	var bag := _sorted_items(func(def: ItemDef) -> bool: return inventory.count_of(def.id) > 0)
	if bag.is_empty():
		return
	var head := Label.new()
	head.text = "BANK_BAG"
	head.add_theme_font_size_override("font_size", 22)
	head.add_theme_color_override("font_color", Color("d9b25f"))
	_list.add_child(head)
	for id in bag:
		_list.add_child(_bank_row(id, inventory.count_of(id), "BANK_STORE", func() -> void:
			var n := market.store_item_of(MarketOrder.PLAYER, id, inventory.count_of(id), inventory)
			_status.text = tr("BANK_STORED") % [n, Data.item_name(id)]
			_refresh()))


func _bank_row(id: StringName, count: int, action: String, on_press: Callable) -> Control:
	var row := HBoxContainer.new()
	var l := Label.new()
	l.text = "%s  ×%d" % [Data.item_name(id), count]
	l.add_theme_font_size_override("font_size", 20)
	l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	l.clip_text = true
	row.add_child(l)
	var b := Button.new()
	b.text = action
	b.custom_minimum_size = Vector2(130, 52)
	b.pressed.connect(on_press)
	row.add_child(b)
	return row


func _build_storage() -> void:
	var take := Button.new()
	take.text = "MARKET_CLAIM_ALL"
	take.custom_minimum_size.y = 56
	take.pressed.connect(func() -> void:
		var n := market.take_claims(inventory)
		_status.text = tr("MARKET_CLAIMED") % n if n > 0 else tr("GATHER_ERR_BAG_FULL")
		_refresh())
	_list.add_child(take)
	for id in _sorted_items(func(def: ItemDef) -> bool: return market.claims.has(def.id)):
		_list.add_child(_bank_row(id, market.claims[id], "BANK_TAKE", func() -> void:
			var n := market.take_item_of(MarketOrder.PLAYER, id, market.claims.get(id, 0), inventory)
			_status.text = tr("MARKET_CLAIMED") % n if n > 0 else tr("GATHER_ERR_BAG_FULL")
			_refresh()))


func _cancel_order(id: int) -> void:
	if market.cancel_player_order(id, inventory):
		_status.text = tr("MARKET_CANCELLED")
	_refresh()


# --- Item view -----------------------------------------------------------------

func _open_item(id: StringName) -> void:
	_item = id
	var have := inventory.count_of(id)
	_buying = _tab != Tab.SELL and not (_tab == Tab.ORDERS and _has_player_sell(id))
	(_mode_buy if _buying else _mode_sell).button_pressed = true
	_amount.text = str(clampi(have, 1, 10) if not _buying else 1)
	_best_price()
	_detail_scroll.scroll_vertical = 0
	_refresh()


func _has_player_sell(id: StringName) -> bool:
	for o in market.player_orders():
		if o.item == id and not o.is_buy():
			return true
	return false


func _set_mode(buying: bool) -> void:
	_buying = buying
	if not buying:
		_amount.text = str(clampi(_amount_value(), 1, maxi(1, inventory.count_of(_item))))
	_best_price()
	_refresh_form()


func _refresh_detail() -> void:
	_d_title.text = Data.item_name(_item)
	var s := market.stats(_item)
	_d_prices.text = tr("MARKET_LAST") % [_p(s["last"]), _p(roundi(s["avg"]))]
	_chart.show_history(market.history.get(_item), market.now)
	_book.text = _book_text()
	_refresh_form()


func _book_text() -> String:
	var lines := PackedStringArray()
	var limit := 1000 if dev_view else BOOK_LINES
	var sells: Array = market.book.orders(_item, false)
	var buys: Array = market.book.orders(_item, true)
	lines.append(tr("MARKET_BOOK_SELLS") + (" (%d)" % sells.size()))
	var shown := sells.slice(0, mini(limit, sells.size()))
	shown.reverse()
	for o: MarketOrder in shown:
		lines.append(_book_line(o))
	if sells.is_empty():
		lines.append("   —")
	lines.append(tr("MARKET_BOOK_BUYS") + (" (%d)" % buys.size()))
	for o: MarketOrder in buys.slice(0, mini(limit, buys.size())):
		lines.append(_book_line(o))
	if buys.is_empty():
		lines.append("   —")
	return "\n".join(lines)


func _book_line(o: MarketOrder) -> String:
	var line := "   " + tr("MARKET_BOOK_LINE") % [o.price, o.amount]
	if o.is_player():
		line += "   ★ " + tr("MARKET_YOU")
	if dev_view:
		line += "   [%s, #%d, %s]" % [o.owner, o.id, format_duration(o.expires - market.now)]
	return line


func _refresh_form() -> void:
	if _item == &"" or market == null:
		return
	var amount := _amount_value()
	var price := _price_value()
	var have := inventory.count_of(_item)
	_have.text = tr("MARKET_HAVE") % [have, wallet.silver]
	var q := market.book.quote(_item, _buying, amount)
	var qn: int = q["amount"]
	if _buying:
		_quote.text = tr("MARKET_Q_BUY") % [qn, q["total"]] if qn > 0 else tr("MARKET_Q_NONE_BUY")
		_instant_btn.text = tr("MARKET_INSTANT_BUY") % qn if qn > 0 else tr("MARKET_INSTANT_BUY") % 0
		_instant_btn.disabled = qn == 0 or not wallet.can_pay(q["total"])
		var total := amount * price
		var fee := market.fee_for(total)
		_order_info.text = tr("MARKET_ORDER_BUY") % [amount, price, total, fee]
		_order_btn.disabled = amount <= 0 or not wallet.can_pay(total + fee)
	else:
		var net: int = q["total"] - market.tax_for(q["total"])
		_quote.text = tr("MARKET_Q_SELL") % [qn, net] if qn > 0 else tr("MARKET_Q_NONE_SELL")
		_instant_btn.text = tr("MARKET_INSTANT_SELL") % qn
		_instant_btn.disabled = qn == 0 or have < 1
		var total := amount * price
		_order_info.text = tr("MARKET_ORDER_SELL") % [amount, price, total, market.fee_for(total), market.tax_for(total)]
		_order_btn.disabled = amount <= 0 or have < amount or not wallet.can_pay(market.fee_for(total))
	_fees.text = tr("MARKET_FEES_INFO") % [market.setup_fee * 100.0, market.sales_tax * 100.0, roundi(market.player_order_life / 3600.0)]


func _amount_value() -> int:
	return maxi(0, _amount.text.to_int())


func _price_value() -> int:
	return maxi(1, _price.text.to_int())


func _add_amount(d: int) -> void:
	_amount.text = str(maxi(1, _amount_value() + d))
	_refresh_form()


func _max_amount() -> void:
	if _buying:
		_amount.text = str(maxi(1, wallet.silver / maxi(1, _price_value())))
	else:
		_amount.text = str(maxi(1, inventory.count_of(_item)))
	_refresh_form()


func _add_price(d: int) -> void:
	_price.text = str(maxi(1, _price_value() + d))
	_refresh_form()


## Competitive price: outbid the best buyer / undercut the best seller, without crossing.
func _best_price() -> void:
	var s := market.stats(_item)
	var bb: int = s["best_buy"]
	var bs: int = s["best_sell"]
	var fallback := maxi(1, roundi(s["avg"])) if s["avg"] > 0 else Data.gd.item(_item).value
	var p: int
	if _buying:
		p = bb + 1 if bb > 0 else fallback
		if bs > 0:
			p = mini(p, bs)
	else:
		p = bs - 1 if bs > 0 else fallback
		if bb > 0:
			p = maxi(p, bb)
	_price.text = str(maxi(1, p))
	_refresh_form()


func _do_instant() -> void:
	var amount := _amount_value()
	var q := market.book.quote(_item, _buying, amount)
	if int(q["amount"]) <= 0:
		return
	var r: Dictionary
	if _buying:
		r = market.player_buy(inventory, _item, q["amount"], q["worst_price"], true)
	else:
		r = market.player_sell(inventory, _item, mini(q["amount"], inventory.count_of(_item)), q["worst_price"], true)
	_show_result(r)


func _do_order() -> void:
	var r: Dictionary
	if _buying:
		r = market.player_buy(inventory, _item, _amount_value(), _price_value(), false)
	else:
		r = market.player_sell(inventory, _item, _amount_value(), _price_value(), false)
	_show_result(r)


func _show_result(r: Dictionary) -> void:
	if not str(r["error"]).is_empty():
		_status.text = tr(r["error"])
		_status.add_theme_color_override("font_color", Color("e0a898"))
		return
	_status.add_theme_color_override("font_color", Color("b8e0a8"))
	var parts := PackedStringArray()
	if int(r["filled"]) > 0:
		parts.append(tr("MARKET_BOUGHT" if _buying else "MARKET_SOLD") % [r["filled"], Data.item_name(_item), r["silver"]])
	if int(r["listed"]) > 0:
		parts.append(tr("MARKET_LISTED") % [r["listed"], r["fee"]])
	_status.text = "  ".join(parts)
	_refresh()


## "2 h 05 min" / "12 min" / "<1 min".
static func format_duration(seconds: float) -> String:
	var m := floori(maxf(0.0, seconds) / 60.0)
	if m < 1:
		return "<1 min"
	if m < 60:
		return "%d min" % m
	return "%d h %02d min" % [m / 60, m % 60]
