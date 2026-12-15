class_name MemberCard
extends WindowPanel
## Card of a simulated player or one of the player's own characters (tap in the
## world / party bar): invite to the party (agents may want silver per hour),
## take or buy from a member's bag, dismiss, or switch to an own character.

signal switch_requested(id: StringName)

const REFRESH_SECONDS := 1.0

var world: WorldState
var agent_id: StringName = &""
var _info: Label
var _result: Label
var _actions: VBoxContainer
var _refresh_left: float = 0.0
var _pay_choice: int = 0
var _shown_key: String = ""


func _ready() -> void:
	_info = Label.new()
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	body.add_child(_info)
	_result = Label.new()
	_result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_result.add_theme_color_override("font_color", Color("ffd36a"))
	body.add_child(_result)
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	_actions = VBoxContainer.new()
	_actions.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_actions.add_theme_constant_override("separation", 8)
	scroll.add_child(_actions)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(560, 720) if is_portrait else Vector2(640, 520))


func open_for(w: WorldState, id: StringName) -> void:
	world = w
	agent_id = id
	_result.text = ""
	_pay_choice = 0
	_shown_key = ""
	open()
	_refresh()


func _process(delta: float) -> void:
	if not visible or world == null:
		return
	_refresh_left -= delta
	if _refresh_left <= 0.0:
		_refresh_left = REFRESH_SECONDS
		_refresh()


func _agent() -> Agent:
	return world.population.by_id.get(agent_id) if world else null


func _refresh() -> void:
	var a := _agent()
	if a == null:
		close()
		return
	var pop := world.population
	set_title(a.display_name)
	var in_party := pop.party.has(a.id)
	var lines := PackedStringArray()
	if a.owned:
		var ch := world.character(a.id)
		lines.append(tr("CARD_OWN") % tr("ACT_" + String(ch.activity if ch else &"rest").to_upper()))
	else:
		lines.append(tr("CARD_AGENT") % [tr("PROF_" + String(a.profession).to_upper()), a.tier])
	lines.append(tr("CARD_STATUS") % pop.describe_task(a))
	if in_party and int(pop.party_pay.get(a.id, 0)) > 0:
		lines.append(tr("CARD_WAGE") % pop.party_pay[a.id])
	lines.append(tr("CARD_BAG") % [a.inventory.total_weight(), a.inventory.total_capacity()])
	var reg := world.guilds
	var guild := reg.guild_of(Guild.PLAYER if a.owned else a.id)
	lines.append(tr("GUILD_CARD") % ["[%s] %s" % [guild.tag, GuildRegistry.guild_name(guild)],
		tr(GuildRegistry.rank_key(guild.rank_of(Guild.PLAYER if a.owned else a.id)))] if guild else tr("GUILD_CARD_NONE"))
	_info.text = "\n".join(lines)
	# Rebuild buttons only when the situation or the member's bag changes.
	var key := "%s|%d|%d|%s|%s" % [in_party, pop.party.size(), a.inventory.used_slots(), reg.of_member.get(a.id, &""),
		GuildPanel.outlook_key(reg.invite_chance(a, world.sim_time)) if _can_recruit(a) else ""]
	if in_party:
		for id in _bag_items(a):
			key += "|%s%d" % [id, a.inventory.count_of(id)]
	if key != _shown_key:
		_shown_key = key
		_build_actions(a, in_party)


func _build_actions(a: Agent, in_party: bool) -> void:
	for c in _actions.get_children():
		c.queue_free()
	var pop := world.population
	if in_party:
		var items := _bag_items(a)
		if items.is_empty():
			_actions.add_child(_label("CARD_BAG_EMPTY"))
		for id: StringName in items:
			var n := a.inventory.count_of(id)
			var price := pop.member_price(a, id)
			var row := HBoxContainer.new()
			var l := Label.new()
			l.text = "%s × %d" % [Data.item_name(id), n]
			l.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			row.add_child(l)
			var b := Button.new()
			b.text = tr("CARD_TAKE") if price == 0 else tr("CARD_BUY") % (price * n)
			b.custom_minimum_size = Vector2(150, 52)
			b.pressed.connect(func() -> void: _take(id, n))
			row.add_child(b)
			_actions.add_child(row)
		_actions.add_child(_button("CARD_DISMISS", func() -> void:
			pop.leave_party(a.id, GameClock.sim_time)
			_refresh()))
	else:
		if not a.owned:
			var wage := pop.expected_wage(a)
			var offers: Array[int] = [0, wage / 2, wage]
			var row := HBoxContainer.new()
			var l := Label.new()
			l.text = "CARD_PAY"
			row.add_child(l)
			var opt := OptionButton.new()
			opt.custom_minimum_size.y = 52
			opt.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			for i in offers.size():
				opt.add_item(tr("CARD_PAY_FREE") if offers[i] == 0 else tr("CARD_PAY_HOUR") % offers[i], i)
			opt.selected = _pay_choice
			opt.item_selected.connect(func(i: int) -> void: _pay_choice = i)
			row.add_child(opt)
			_actions.add_child(row)
			_actions.add_child(_button("CARD_INVITE", func() -> void: _invite(offers[_pay_choice])))
		else:
			_actions.add_child(_button("CARD_INVITE", func() -> void: _invite(0)))
			_actions.add_child(_button("CARD_SWITCH", func() -> void:
				close()
				switch_requested.emit(a.id)))
	if pop.party.size() + 1 >= pop.max_party_size() and not in_party:
		_actions.add_child(_label("PARTY_FULL"))
	if _can_recruit(a):
		var chance := world.guilds.invite_chance(a, world.sim_time)
		var b := _button("", _invite_guild)
		b.auto_translate_mode = Node.AUTO_TRANSLATE_MODE_DISABLED
		b.text = tr("GUILD_INVITE_CARD") % tr(GuildPanel.outlook_key(chance))
		b.disabled = chance <= 0.0 or world.guilds.refusals.get(a.id, -1.0) > world.sim_time
		_actions.add_child(b)


## The player may invite this simulated player to the guild (officer or master, not a member yet).
func _can_recruit(a: Agent) -> bool:
	var g := world.guilds.player_guild()
	return g != null and not a.owned and not g.has(a.id) and g.rank_of(Guild.PLAYER) >= Guild.OFFICER


func _invite_guild() -> void:
	var a := _agent()
	var err := world.guilds.invite(agent_id, world.sim_time)
	if err.is_empty():
		_result.text = tr("GUILD_INVITED") % a.display_name
	else:
		_result.text = tr(err) % a.display_name if "%s" in tr(err) else tr(err)
	_shown_key = ""
	_refresh()


func _invite(pay: int) -> void:
	var err := world.population.invite(agent_id, pay, GameClock.sim_time)
	if err.is_empty():
		_result.text = tr("PARTY_JOINED") % _agent().display_name
	else:
		_result.text = tr(err) % _agent().display_name if "%s" in tr(err) else tr(err)
	_shown_key = ""
	_refresh()


func _take(item: StringName, n: int) -> void:
	var r := world.population.take_from_member(agent_id, item, n, world.player_inventory, world.player_wallet)
	if str(r["error"]).is_empty():
		_result.text = tr("CARD_TOOK") % [r["moved"], Data.item_name(item)] + ("" if int(r["silver"]) == 0 else tr("CARD_PAID") % r["silver"])
	else:
		_result.text = tr(str(r["error"]))
	_refresh()


func _bag_items(a: Agent) -> Array[StringName]:
	var out: Array[StringName] = []
	for slot in a.inventory.slots:
		if not slot.is_empty() and not out.has(slot["id"]):
			out.append(slot["id"])
	return out


func _button(key: String, cb: Callable) -> Button:
	var b := Button.new()
	b.text = key
	b.custom_minimum_size.y = 56
	b.pressed.connect(cb)
	return b


func _label(key: String) -> Label:
	var l := Label.new()
	l.text = key
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	return l
