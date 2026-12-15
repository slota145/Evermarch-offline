class_name GuildPanel
extends WindowPanel
## The guild window (M11a; party window button / G). Without a guild: the guilds of the
## world (join one of the city the player stands in) and founding an own guild. In a
## guild, three tabs: overview (treasury, dues, chronicle), seat (M11b: entrance, fast
## travel, buildings, storehouse) and members (ranks, recruiting in the current city).

## The player asked to travel to the seat's entrance (the world scene moves them).
signal travel_requested

enum Tab { OVERVIEW, SEAT, MEMBERS }

const GOLD := Color("d9b25f")
const DIM := Color("a8a8a0")
const DEPOSITS: Array[int] = [100, 1000, 10000]
## Simulated players offered in the recruiting list.
const RECRUIT_MAX := 10

var world: WorldState
var _list: VBoxContainer
var _status: Label
var _name_text: String = ""
var _tag_text: String = ""
var _selected: StringName = &""
## Action waiting for a second tap ("leave" / "kick" / "hand").
var _confirm: String = ""
var _tab: int = Tab.OVERVIEW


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
	_status.add_theme_color_override("font_color", Color("ffd36a"))
	body.add_child(_status)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(860, 560))


func open_for(w: WorldState, tab: int = -1) -> void:
	if tab >= 0:
		_tab = tab
	if world != w:
		if world and world.guilds.changed.is_connected(refresh):
			world.guilds.changed.disconnect(refresh)
		world = w
		world.guilds.changed.connect(refresh)
	_status.text = ""
	_confirm = ""
	_selected = &""
	open()
	refresh()


func refresh() -> void:
	if not visible or world == null:
		return
	for c in _list.get_children():
		c.queue_free()
	var g := world.guilds.player_guild()
	if g:
		_build_guild(g)
	else:
		_build_outside()
	_dim_disabled(_list)


## The wooden button skin looks the same when disabled: fade what cannot be pressed.
func _dim_disabled(node: Node) -> void:
	for c in node.get_children():
		if c.is_queued_for_deletion():
			continue
		var b := c as Button
		if b and b.disabled and b.has_meta(&"action"):
			b.modulate.a = 0.4
		_dim_disabled(c)


## Dev / probe: scroll the window down by `px` and select the n-th listed member.
func show_at(px: int, member_index: int = -1, tab: int = -1) -> void:
	var g := world.guilds.player_guild()
	if tab >= 0:
		_tab = tab
		refresh()
	if g and member_index >= 0:
		_tab = Tab.MEMBERS
		var order := g.sorted_members()
		_selected = order[mini(member_index, order.size() - 1)]
		refresh()
	var scroll := _list.get_parent() as ScrollContainer
	for i in 2: # the rebuilt list gets its size a frame later
		await get_tree().process_frame
	scroll.scroll_vertical = px


func _say(result: String, ok_text: String, who: String = "") -> void:
	if result.is_empty():
		_status.text = ok_text
	else:
		_status.text = tr(result) % who if "%s" in tr(result) else tr(result)
	_confirm = ""
	refresh()


func _now() -> float:
	return world.sim_time


func _city() -> StringName:
	return world.city_at(world.player_position)


func _city_name(id: StringName) -> String:
	return tr(world.data.cities[id].name_key()) if world.data.cities.has(id) else String(id)


# --- Without a guild ---------------------------------------------------------------

func _build_outside() -> void:
	var reg := world.guilds
	var here := _city()
	set_title(tr("GUILD_TITLE"))
	_list.add_child(_label(tr("GUILD_NONE"), 18, DIM))
	_list.add_child(_label(tr("GUILD_FOUND_SITE"), 16, Color("e8b070")))
	_list.add_child(_label(tr("GUILD_FOUND_HEADER") % reg.found_cost(), 22, GOLD))
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	var name_edit := LineEdit.new()
	name_edit.placeholder_text = tr("GUILD_FOUND_NAME")
	name_edit.text = _name_text
	name_edit.max_length = int((world.data.guilds.get("name_length", [3, 24]) as Array)[1])
	name_edit.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_edit.custom_minimum_size.y = 52
	name_edit.text_changed.connect(func(t: String) -> void: _name_text = t)
	row.add_child(name_edit)
	var tag_edit := LineEdit.new()
	tag_edit.placeholder_text = tr("GUILD_FOUND_TAG")
	tag_edit.text = _tag_text
	tag_edit.max_length = int((world.data.guilds.get("tag_length", [2, 4]) as Array)[1])
	tag_edit.custom_minimum_size = Vector2(110, 52)
	tag_edit.text_changed.connect(func(t: String) -> void: _tag_text = t)
	row.add_child(tag_edit)
	var found := _button(tr("GUILD_FOUND"), func() -> void:
		var shown := _name_text.strip_edges()
		var home := here if here != &"" else world.nearest_city(world.player_position)
		_say(reg.found(_name_text, _tag_text, home, _now(), world.player_position), tr("GUILD_FOUNDED") % shown))
	row.add_child(found)
	_list.add_child(row)
	_list.add_child(_label(tr("GUILD_LIST"), 22, GOLD))
	var all: Array[Guild] = []
	all.assign(reg.guilds.values())
	# The guilds of this city first, then by renown.
	all.sort_custom(func(a: Guild, b: Guild) -> bool:
		if (a.city == here) != (b.city == here):
			return a.city == here
		var ra := reg.renown(a, _now())
		var rb := reg.renown(b, _now())
		return ra > rb if ra != rb else String(a.id) < String(b.id))
	for g in all:
		_list.add_child(_guild_row(g, here))


func _guild_row(g: Guild, here: StringName) -> Control:
	var reg := world.guilds
	var panel := PanelContainer.new()
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	panel.add_child(row)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.add_theme_constant_override("separation", 0)
	row.add_child(col)
	col.add_child(_label("[%s] %s" % [g.tag, GuildRegistry.guild_name(g)], 20, Color("ffd36a")))
	col.add_child(_label(tr("GUILD_ROW_MASTER") % [_city_name(g.city), reg.member_name(g.master())], 16, Color("c8c8c0")))
	col.add_child(_label(tr("GUILD_ROW") % [g.members.size(), reg.max_members(g), roundi(reg.renown(g, _now())),
		roundi(g.dues * 100.0)], 16, DIM))
	var b := _button(tr("GUILD_JOIN"), func() -> void:
		_say(reg.join(g.id, _now(), here), tr("GUILD_JOINED") % GuildRegistry.guild_name(g)))
	b.disabled = g.city != here
	row.add_child(b)
	return panel


# --- In a guild --------------------------------------------------------------------

func _build_guild(g: Guild) -> void:
	var reg := world.guilds
	var rank := g.rank_of(Guild.PLAYER)
	var master := rank == Guild.MASTER
	set_title("[%s] %s" % [g.tag, GuildRegistry.guild_name(g)])
	var tabs := HBoxContainer.new()
	tabs.add_theme_constant_override("separation", 6)
	for k: int in [Tab.OVERVIEW, Tab.SEAT, Tab.MEMBERS]:
		var tb := _button(tr(["GUILD_TAB_OVERVIEW", "GUILD_TAB_SEAT", "GUILD_TAB_MEMBERS"][k]), func() -> void:
			_tab = k
			_confirm = ""
			refresh())
		tb.toggle_mode = true
		tb.button_pressed = k == _tab
		tb.modulate = Color.WHITE if k == _tab else Color(0.68, 0.68, 0.68)
		tb.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		tb.custom_minimum_size.x = 0
		tabs.add_child(tb)
	_list.add_child(tabs)
	match _tab:
		Tab.SEAT:
			_build_seat(g)
		Tab.MEMBERS:
			_build_members(g)
		_:
			_build_overview(g)


func _build_overview(g: Guild) -> void:
	var reg := world.guilds
	var rank := g.rank_of(Guild.PLAYER)
	var master := rank == Guild.MASTER
	_list.add_child(_label(tr("GUILD_INFO_CITY") % [_city_name(g.city), tr(GuildRegistry.rank_key(rank))], 18, Color("e8e8f0")))
	_list.add_child(_label(tr("GUILD_INFO_MEMBERS") % [g.members.size(), reg.max_members(g), roundi(reg.renown(g, _now()))], 18, Color("e8e8f0")))
	_list.add_child(_label(tr("GUILD_INFO_TREASURY") % [g.treasury.silver, reg.player_balance(g)], 18, Color("e8e8f0")))
	var money := HFlowContainer.new()
	money.add_theme_constant_override("h_separation", 8)
	for amount in DEPOSITS:
		var b := _button(tr("GUILD_DEPOSIT") % amount, func() -> void: _say(reg.deposit(amount, _now()), ""))
		b.disabled = not world.player_wallet.can_pay(amount)
		money.add_child(b)
	if master and reg.player_balance(g) > 0:
		var all := reg.player_balance(g)
		money.add_child(_button(tr("GUILD_WITHDRAW") % all, func() -> void: _say(reg.withdraw(all, _now()), "")))
	_list.add_child(money)
	var dues := HBoxContainer.new()
	dues.add_theme_constant_override("separation", 8)
	var dues_l := _label(tr("GUILD_INFO_DUES") % roundi(g.dues * 100.0), 18, Color("e8e8f0"))
	dues_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	dues.add_child(dues_l)
	if master:
		var minus := _button("−", func() -> void: _say(reg.set_dues(g.dues - reg.dues_step()), ""))
		minus.custom_minimum_size.x = 64
		minus.disabled = g.dues <= 0.0001
		dues.add_child(minus)
		var plus := _button("+", func() -> void: _say(reg.set_dues(g.dues + reg.dues_step()), ""))
		plus.custom_minimum_size.x = 64
		plus.disabled = g.dues >= reg.max_dues() - 0.0001
		dues.add_child(plus)
	_list.add_child(dues)
	if master:
		_list.add_child(_label(tr("GUILD_DUES_HINT") % roundi(float(world.data.guilds.get("dues", {}).get("tolerance", 0.05)) * 100.0), 15, DIM))
	_build_chronicle(g, master)


func _build_members(g: Guild) -> void:
	var rank := g.rank_of(Guild.PLAYER)
	var master := rank == Guild.MASTER
	_list.add_child(_label("%s (%d)" % [tr("GUILD_MEMBERS"), g.members.size()], 22, GOLD))
	if not g.has(_selected):
		_selected = &""
	for m in g.sorted_members():
		_list.add_child(_member_row(g, m, master))
		if master and m == _selected and m != Guild.PLAYER:
			_list.add_child(_member_actions(g, m))

	if rank >= Guild.OFFICER:
		_build_recruiting(g)


func _build_chronicle(g: Guild, master: bool) -> void:
	var reg := world.guilds
	if not g.log.is_empty():
		_list.add_child(_label(tr("GUILD_LOG"), 22, GOLD))
		for i in range(g.log.size() - 1, -1, -1):
			_list.add_child(_label(_log_line(g.log[i]), 16, Color("c8c8c0")))

	var solo := master and g.members.size() == 1
	var leave_key := "GUILD_DISBAND" if master else "GUILD_LEAVE"
	var leave := _button(tr("GUILD_CONFIRM") if _confirm == "leave" else tr(leave_key), func() -> void:
		if _confirm != "leave":
			_confirm = "leave"
			refresh()
		elif master:
			_say(reg.disband(_now()), tr("GUILD_DISBANDED"))
		else:
			_say(reg.leave(_now()), tr("GUILD_LEFT")))
	leave.modulate = Color(1.0, 0.75, 0.7) if not solo else Color.WHITE
	_list.add_child(leave)


func _member_row(g: Guild, m: StringName, master: bool) -> Control:
	var reg := world.guilds
	var e := g.members[m]
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, 62)
	b.toggle_mode = master and m != Guild.PLAYER
	b.button_pressed = b.toggle_mode and m == _selected
	b.disabled = not b.toggle_mode
	b.pressed.connect(func() -> void:
		_selected = &"" if _selected == m else m
		_confirm = ""
		refresh())
	var row := HBoxContainer.new()
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 12
	row.offset_right = -12
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(row)
	var a: Agent = world.population.by_id.get(m)
	var name_l := _label(reg.member_name(m), 19, Color("9fd8ff") if m == Guild.PLAYER else Color("ffd36a"))
	name_l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	name_l.autowrap_mode = TextServer.AUTOWRAP_OFF
	name_l.clip_text = true
	name_l.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	row.add_child(name_l)
	var sub := tr("GUILD_MEMBER_SUB_YOU") % [reg.member_tier(m), g.contribution(m)]
	if a:
		sub = tr("GUILD_MEMBER_SUB") % [tr("PROF_" + String(a.profession).to_upper()), reg.member_tier(m), g.contribution(m)]
	var side := _label("%s\n%s" % [tr(GuildRegistry.rank_key(int(e["rank"]))), sub], 15, Color("c8c8c0"))
	side.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	side.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	side.autowrap_mode = TextServer.AUTOWRAP_OFF
	row.add_child(side)
	return b


func _member_actions(g: Guild, m: StringName) -> Control:
	var reg := world.guilds
	var rank := g.rank_of(m)
	var box := HFlowContainer.new()
	box.add_theme_constant_override("h_separation", 8)
	var up := _button(tr("GUILD_PROMOTE"), func() -> void: _say(reg.set_rank(m, rank + 1, _now()), ""))
	up.disabled = rank >= Guild.OFFICER
	box.add_child(up)
	var down := _button(tr("GUILD_DEMOTE"), func() -> void: _say(reg.set_rank(m, rank - 1, _now()), ""))
	down.disabled = rank <= Guild.RECRUIT
	box.add_child(down)
	box.add_child(_confirm_button("kick", "GUILD_KICK", func() -> void: _say(reg.kick(m, _now()), "")))
	box.add_child(_confirm_button("hand", "GUILD_HAND_OVER", func() -> void: _say(reg.hand_over(m, _now()), "")))
	return box


func _build_recruiting(g: Guild) -> void:
	var reg := world.guilds
	var here := _city()
	if here == &"":
		_list.add_child(_label(tr("GUILD_RECRUIT_NEED_CITY"), 17, DIM))
		return
	_list.add_child(_label(tr("GUILD_RECRUIT") % _city_name(here), 22, GOLD))
	var found: Array[Agent] = []
	var chance: Dictionary[StringName, float] = {}
	for a in world.population.agents:
		if a.city != here or a.owned or not a.online or g.has(a.id):
			continue
		var c := reg.invite_chance(a, _now())
		if c > 0.0:
			found.append(a)
			chance[a.id] = c
	found.sort_custom(func(x: Agent, y: Agent) -> bool:
		if x.tier != y.tier:
			return x.tier > y.tier
		return chance[x.id] > chance[y.id] if chance[x.id] != chance[y.id] else String(x.id) < String(y.id))
	if found.is_empty():
		_list.add_child(_label(tr("GUILD_RECRUIT_NONE"), 17, DIM))
	for a in found.slice(0, RECRUIT_MAX):
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation", 10)
		var l := _label("%s\n%s T%d · %s" % [a.display_name, tr("PROF_" + String(a.profession).to_upper()), a.tier,
			tr(outlook_key(chance[a.id]))], 17, Color("e8e8f0"))
		l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		row.add_child(l)
		var b := _button(tr("GUILD_INVITE"), func() -> void:
			_say(reg.invite(a.id, _now()), tr("GUILD_INVITED") % a.display_name, a.display_name))
		b.disabled = reg.refusals.get(a.id, -1.0) > _now() or g.members.size() >= reg.max_members()
		row.add_child(b)
		_list.add_child(row)


## How a simulated player looks at an invitation with this chance.
static func outlook_key(chance: float) -> String:
	if chance >= 0.6:
		return "GUILD_OUTLOOK_HIGH"
	if chance >= 0.3:
		return "GUILD_OUTLOOK_MID"
	return "GUILD_OUTLOOK_LOW" if chance > 0.0 else "GUILD_OUTLOOK_NONE"


## A chronicle entry as text (rank keys among the arguments are translated).
static func describe_entry(key: String, args: Array) -> String:
	var shown := []
	for v: Variant in args:
		if v is String and ((v as String).begins_with("GUILD_RANK_") or (v as String).begins_with("GUILD_BUILDING_") \
				or (v as String).begins_with("ITEM_")):
			shown.append(TranslationServer.translate(v))
		elif v is float:
			shown.append(int(v))
		else:
			shown.append(v)
	var text := TranslationServer.translate(key)
	return text % shown if not shown.is_empty() else text


func _log_line(e: Dictionary) -> String:
	return tr("GUILD_LOG_DAY") % [floori(float(e["t"]) / 86400.0), describe_entry(str(e["key"]), e["args"])]


# --- The seat (M11b) -----------------------------------------------------------------

func _build_seat(g: Guild) -> void:
	var reg := world.guilds
	var seats := reg.seats
	var master := g.rank_of(Guild.PLAYER) == Guild.MASTER
	var here := world.player_position
	_list.add_child(_label(tr("GUILD_SEAT_HEADER"), 22, GOLD))
	if world.in_hall:
		_list.add_child(_label(tr("GUILD_SEAT_INSIDE"), 18, Color("e8e8f0")))
	elif g.has_entrance:
		var sector := WorldMap.sector_name(world.map.sector_at(g.entrance)) if world.map else "-"
		_list.add_child(_label(tr("GUILD_SEAT_AT") % [sector, roundi(Vector2(here.x - g.entrance.x, here.z - g.entrance.z).length())], 18, Color("e8e8f0")))
	else:
		_list.add_child(_label(tr("GUILD_SEAT_NONE"), 18, Color("e8b070")))
	var row := HFlowContainer.new()
	row.add_theme_constant_override("h_separation", 8)
	row.add_theme_constant_override("v_separation", 6)
	if g.has_entrance and not world.in_hall:
		var wait := seats.travel_wait(_now())
		var fee := seats.travel_fee(g, here, world.player_inventory)
		var text := tr("GUILD_TRAVEL_WAIT") % ceili(wait / 60.0) if wait > 0.0 else tr("GUILD_TRAVEL_FEE") % fee if fee > 0 else tr("GUILD_TRAVEL")
		var go := _button(text, func() -> void:
			close()
			travel_requested.emit())
		go.disabled = not seats.travel_error(g, here, world.player_inventory, world.player_wallet, _now()).is_empty()
		row.add_child(go)
	if master and not world.in_hall:
		var site_err := seats.site_error(g, here)
		var cost := seats.move_cost(g)
		var place := _confirm_button("place", tr("GUILD_SEAT_MOVE") % cost if g.has_entrance else tr("GUILD_SEAT_PLACE"), func() -> void:
			_say(seats.place_entrance(world.player_position, _now()), tr("GUILD_SEAT_PLACED")))
		place.disabled = not site_err.is_empty() or not g.treasury.can_pay(cost)
		row.add_child(place)
		if not site_err.is_empty():
			_list.add_child(_label(tr(site_err), 15, DIM))
	if row.get_child_count() > 0:
		_list.add_child(row)
	else:
		row.free()
	if g.has_entrance:
		_list.add_child(_label(tr("GUILD_TRAVEL_HINT") % roundi(float(world.data.guild_buildings.get("travel", {}).get("free_kg", 0.0))), 15, DIM))

	_list.add_child(_label(tr("GUILD_BUILDINGS"), 22, GOLD))
	_list.add_child(_label(tr("GUILD_BUILDINGS_HINT") % g.treasury.silver, 15, DIM))
	for id in seats.building_ids():
		_list.add_child(_building_card(g, id, master))

	_list.add_child(_label(tr("GUILD_STORE"), 22, GOLD))
	if g.stock.is_empty():
		_list.add_child(_label(tr("GUILD_STORE_EMPTY"), 16, DIM))
	else:
		var parts := PackedStringArray()
		for item in GameData.sorted_ids(g.stock.keys()):
			parts.append("%s %d" % [Data.item_name(item), g.stock[item]])
		_list.add_child(_label(tr("GUILD_STORE_HAS") % ", ".join(parts), 16, Color("c8c8c0")))
	var want := seats.wanted(g)
	if not want.is_empty():
		_list.add_child(_label(tr("GUILD_STORE_WANTED"), 18, Color("e8e8f0")))
		for item in GameData.sorted_ids(want.keys()):
			var have := world.player_inventory.count_of(item)
			var line := HBoxContainer.new()
			line.add_theme_constant_override("separation", 8)
			var l := _label(tr("GUILD_STORE_ROW") % [Data.item_name(item), want[item], have], 16, Color("c8c8c0"))
			l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			line.add_child(l)
			var n := mini(have, want[item])
			if n > 0:
				var give := _button(tr("GUILD_STORE_GIVE") % n, func() -> void:
					var given := seats.donate(world.player_inventory, item, n, _now())
					_say("", tr("GUILD_STORE_GIVEN") % [given, Data.item_name(item)]))
				give.disabled = not world.in_hall
				line.add_child(give)
			_list.add_child(line)
	_list.add_child(_label(tr("GUILD_STORE_HINT"), 15, DIM))


func _building_card(g: Guild, id: StringName, master: bool) -> Control:
	var seats := world.guilds.seats
	var lvl := seats.level(g, id)
	var top := seats.max_level(id)
	var panel := PanelContainer.new()
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation", 2)
	panel.add_child(col)
	col.add_child(_label(tr("GUILD_BUILDING_ROW") % [tr(GuildSeats.name_key(id)), lvl, top], 20, Color("ffd36a")))
	if lvl > 0:
		col.add_child(_label(tr("GUILD_BUILD_NOW") % _effects_text(id, lvl), 16, Color("c8c8c0")))
	if g.build.get("id", &"") == id:
		var minutes := ceili(maxf(0.0, float(g.build["until"]) - _now()) / 60.0)
		col.add_child(_label(tr("GUILD_BUILD_PROGRESS") % [int(g.build["level"]), minutes / 60, minutes % 60], 16, Color("9fd8ff")))
		return panel
	if lvl >= top:
		col.add_child(_label(tr("GUILD_BUILD_ERR_MAX"), 16, DIM))
		return panel
	var ld := seats.level_data(id, lvl + 1)
	col.add_child(_label(tr("GUILD_BUILD_NEXT") % _effects_text(id, lvl + 1), 16, Color("c8c8c0")))
	var goods := PackedStringArray()
	for item: StringName in ld["cost"]:
		goods.append("%s %d/%d" % [Data.item_name(item), mini(g.stock.get(item, 0), ld["cost"][item]), ld["cost"][item]])
	col.add_child(_label(tr("GUILD_BUILD_COST") % [int(ld["silver"]), roundi(float(ld["hours"])), ", ".join(goods)], 16, Color("e8e8f0")))
	var err := seats.build_error(g, id)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 8)
	var why := _label("" if err.is_empty() else tr(err), 15, Color("e8b070"))
	why.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(why)
	if master:
		var b := _button(tr("GUILD_BUILD_START") % (lvl + 1), func() -> void:
			_say(seats.start_build(id, _now()), tr("GUILD_BUILD_STARTED")))
		b.disabled = not err.is_empty()
		row.add_child(b)
	col.add_child(row)
	return panel


## What level `lvl` of a building gives, as a short list.
func _effects_text(id: StringName, lvl: int) -> String:
	var fx: Dictionary = world.guilds.seats.level_data(id, lvl).get("effects", {})
	var parts := PackedStringArray()
	if fx.has("max_members"):
		parts.append(tr("GUILD_FX_MEMBERS") % int(fx["max_members"]))
	if fx.has("party_wage_mult"):
		parts.append(tr("GUILD_FX_WAGE") % roundi(float(fx["party_wage_mult"]) * 100.0))
	if fx.has("seat_regen_mult"):
		parts.append(tr("GUILD_FX_REGEN") % roundi(float(fx["seat_regen_mult"])))
	if fx.has("travel_cooldown_mult"):
		var base := float(world.data.guild_buildings.get("travel", {}).get("cooldown_seconds", 600.0))
		parts.append(tr("GUILD_FX_COOLDOWN") % roundi(base * float(fx["travel_cooldown_mult"]) / 60.0))
	if fx.has("travel_fee_mult"):
		parts.append(tr("GUILD_FX_FEE") % roundi(float(fx["travel_fee_mult"]) * 100.0))
	return ", ".join(parts)


# --- Small parts -------------------------------------------------------------------

func _confirm_button(what: String, key: String, cb: Callable) -> Button:
	return _button(tr("GUILD_CONFIRM") if _confirm == what else tr(key), func() -> void:
		if _confirm == what:
			cb.call()
		else:
			_confirm = what
			refresh())


func _button(text_value: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = text_value
	b.auto_translate_mode = Node.AUTO_TRANSLATE_MODE_DISABLED
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(130, 52)
	b.set_meta(&"action", true)
	b.pressed.connect(cb)
	return b


func _label(text_value: String, size_px: int, color: Color) -> Label:
	var l := Label.new()
	l.text = text_value
	l.auto_translate_mode = Node.AUTO_TRANSLATE_MODE_DISABLED
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l
