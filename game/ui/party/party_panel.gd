class_name PartyPanel
extends WindowPanel
## The party window (HUD shortcut / P): members with portrait, what they do and
## their wage, plus simulated players nearby to invite. Tapping a row opens the
## member card (take items, dismiss, invite, switch character).

signal member_pressed(id: StringName)
## The "Guild" button at the top (the guild window has no HUD shortcut of its own yet).
signal guild_pressed

const REFRESH_SECONDS := 1.0
## Simulated players within this distance (m) are listed as "nearby".
const NEARBY_RADIUS := 45.0
const NEARBY_MAX := 8

var world: WorldState
var _list: VBoxContainer
var _refresh_left: float = 0.0
## Rows are rebuilt only when who is listed changes (so a tap is never lost);
## otherwise their texts are refreshed in place.
var _shown_key: String = ""
var _updaters: Array[Callable] = []
var _guild_button: Button


## Portrait of a member: own characters use their chosen one, simulated players
## get a stable one derived from their id.
static func portrait_of(w: WorldState, id: StringName) -> Texture2D:
	var ch := w.character(id)
	if ch:
		return Data.portrait(ch.portrait)
	return Data.portrait(absi(hash(String(id))) % PlayerCharacter.PORTRAITS + 1)


func _ready() -> void:
	_guild_button = Button.new()
	_guild_button.auto_translate_mode = Node.AUTO_TRANSLATE_MODE_DISABLED
	_guild_button.focus_mode = Control.FOCUS_NONE
	_guild_button.custom_minimum_size.y = 52
	_guild_button.pressed.connect(func() -> void: guild_pressed.emit())
	body.add_child(_guild_button)
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_list.add_theme_constant_override("separation", 6)
	scroll.add_child(_list)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(620, 900) if is_portrait else Vector2(760, 560))


func open_for(w: WorldState) -> void:
	world = w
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


func _refresh() -> void:
	var pop := world.population
	set_title(tr("PARTY_TITLE") % [pop.party.size() + 1, pop.max_party_size()])
	var guild := world.guilds.player_guild()
	_guild_button.text = "%s: [%s] %s" % [tr("GUILD_BUTTON"), guild.tag, GuildRegistry.guild_name(guild)] if guild else tr("GUILD_BUTTON")
	var near := _nearby()
	var key := ",".join(pop.party) + "|" + ",".join(near.map(func(a: Agent) -> String: return String(a.id)))
	if key == _shown_key:
		for u in _updaters:
			u.call()
		return
	_shown_key = key
	_updaters.clear()
	for c in _list.get_children():
		c.queue_free()
	if pop.party.is_empty():
		_list.add_child(_note("PARTY_EMPTY"))
	for id in pop.party:
		var a: Agent = pop.by_id.get(id)
		if a:
			_list.add_child(_row(a, true))
	_list.add_child(_header(tr("PARTY_NEARBY")))
	if near.is_empty():
		_list.add_child(_note("PARTY_NEARBY_NONE"))
	for a in near:
		_list.add_child(_row(a, false))


## Simulated players (and own characters) walking near the player, closest first.
func _nearby() -> Array[Agent]:
	var pop := world.population
	var me := world.active_character()
	var here := world.player_position
	var t := world.sim_time
	var found: Array[Agent] = []
	var dist: Dictionary[StringName, float] = {}
	for a: Agent in pop.agents:
		if not a.in_world or not a.online or pop.party.has(a.id) or (me and a.id == me.id):
			continue
		var p := a.position_at(t)
		var d := Vector2(p.x - here.x, p.z - here.z).length()
		if d <= NEARBY_RADIUS:
			found.append(a)
			dist[a.id] = d
	found.sort_custom(func(x: Agent, y: Agent) -> bool: return dist[x.id] < dist[y.id])
	return found.slice(0, NEARBY_MAX)


func _row(a: Agent, member: bool) -> Control:
	var pop := world.population
	var b := Button.new()
	b.focus_mode = Control.FOCUS_NONE
	b.custom_minimum_size = Vector2(0, 84)
	b.pressed.connect(func() -> void: member_pressed.emit(a.id))
	var row := HBoxContainer.new()
	row.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	row.offset_left = 10
	row.offset_right = -12
	row.add_theme_constant_override("separation", 12)
	row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	b.add_child(row)
	var pf := PortraitFrame.new()
	pf.portrait = portrait_of(world, a.id)
	pf.custom_minimum_size = Vector2(70, 70)
	pf.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	pf.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(pf)
	var col := VBoxContainer.new()
	col.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	col.alignment = BoxContainer.ALIGNMENT_CENTER
	col.add_theme_constant_override("separation", 0)
	col.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(col)
	var ch := world.character(a.id)
	col.add_child(_text(a.display_name, 20, ch.color.lightened(0.3) if ch else Color("ffd36a")))
	var who_l := _text("", 15, Color("c8c8c0"))
	col.add_child(who_l)
	var status_l := _text("", 15, Color("a8a8a0"))
	col.add_child(status_l)
	var side := VBoxContainer.new()
	side.alignment = BoxContainer.ALIGNMENT_CENTER
	side.custom_minimum_size.x = 130
	side.mouse_filter = Control.MOUSE_FILTER_IGNORE
	row.add_child(side)
	var top_l := _text("", 15, Color("e8e8f0"))
	var bottom_l := _text("", 15, Color("a8a8a0"))
	for l in [top_l, bottom_l]:
		l.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		side.add_child(l)
	var update := func() -> void:
		var c := world.character(a.id)
		who_l.text = tr("CARD_OWN") % tr("ACT_" + String(c.activity).to_upper()) if c \
			else tr("CARD_AGENT") % [tr("PROF_" + String(a.profession).to_upper()), a.tier]
		status_l.text = tr("CARD_STATUS") % pop.describe_task(a)
		if member:
			var pay := int(pop.party_pay.get(a.id, 0))
			top_l.text = tr("CARD_PAY_FREE") if pay == 0 else tr("CARD_PAY_HOUR") % pay
			bottom_l.text = tr("PARTY_BAG_SHORT") % [a.inventory.total_weight(), a.inventory.total_capacity()]
		else:
			var d := a.position_at(world.sim_time) - world.player_position
			top_l.text = ""
			bottom_l.text = tr("PARTY_DISTANCE") % Vector2(d.x, d.z).length()
	top_l.visible = member
	update.call()
	_updaters.append(update)
	return b


func _text(t: String, size_px: int, color: Color) -> Label:
	var l := Label.new()
	l.text = t
	l.clip_text = true
	l.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	l.add_theme_font_size_override("font_size", size_px)
	l.add_theme_color_override("font_color", color)
	l.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return l


func _header(t: String) -> Label:
	var l := _text(t, 22, Color("d9b25f"))
	l.clip_text = false
	return l


func _note(key: String) -> Label:
	var l := Label.new()
	l.text = key
	l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	l.add_theme_color_override("font_color", Color("a8a8a0"))
	return l
