class_name AgentPanel
extends WindowPanel
## Dev: list of simulated players and an inspector (task, wallet, bag, orders,
## price beliefs, log) plus economy totals. Texts are Polish literals (dev-only UI).

signal teleport_requested(agent_id: StringName)

const FILTERS := ["Wszyscy", "Online", "Zbieracze", "Rzemieślnicy"]
const REFRESH_SECONDS := 1.0

var world: WorldState
var _filter: int = 0
var _selected: StringName = &""
var _summary: Label
var _filter_row: HBoxContainer
var _scroll: ScrollContainer
var _list: VBoxContainer
var _detail_box: VBoxContainer
var _detail: Label
var _refresh_left: float = 0.0


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_summary = Label.new()
	_summary.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_summary.add_theme_font_size_override("font_size", 16)
	body.add_child(_summary)
	_filter_row = HBoxContainer.new()
	body.add_child(_filter_row)
	var group := ButtonGroup.new()
	for i in FILTERS.size():
		var b := Button.new()
		b.text = FILTERS[i]
		b.toggle_mode = true
		b.button_group = group
		b.button_pressed = i == 0
		b.custom_minimum_size.y = 48
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(func() -> void:
			_filter = i
			_refresh())
		_filter_row.add_child(b)
	_scroll = ScrollContainer.new()
	TouchScroll.attach(_scroll)
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(_scroll)
	_list = VBoxContainer.new()
	_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(_list)
	_detail_box = VBoxContainer.new()
	_detail_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	body.add_child(_detail_box)
	var bar := HBoxContainer.new()
	_detail_box.add_child(bar)
	for entry: Array in [["← Lista", _back], ["Teleportuj do agenta", _teleport]]:
		var b := Button.new()
		b.text = entry[0]
		b.custom_minimum_size.y = 52
		b.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		b.pressed.connect(entry[1])
		bar.add_child(b)
	var dscroll := ScrollContainer.new()
	TouchScroll.attach(dscroll)
	dscroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	dscroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_detail_box.add_child(dscroll)
	_detail = Label.new()
	_detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_detail.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_detail.add_theme_font_size_override("font_size", 16)
	dscroll.add_child(_detail)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func open_for(w: WorldState, agent_id: StringName = &"") -> void:
	world = w
	_selected = agent_id
	set_title("Symulowani gracze")
	open()
	_refresh()


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(680, 1140) if is_portrait else Vector2(1100, 600))


func _process(delta: float) -> void:
	if not visible:
		return
	_refresh_left -= delta
	if _refresh_left <= 0.0:
		_refresh()


func _refresh() -> void:
	_refresh_left = REFRESH_SECONDS
	if world == null:
		return
	_summary.text = economy_summary(world)
	var detail := _selected != &"" and world.population.by_id.has(_selected)
	_detail_box.visible = detail
	_scroll.visible = not detail
	_filter_row.visible = not detail
	if detail:
		_detail.text = world.population.describe(world.population.by_id[_selected], GameClock.sim_time)
		return
	for c in _list.get_children():
		c.queue_free()
	for a in world.population.agents:
		if (_filter == 1 and not a.online) or (_filter == 2 and a.kind != &"gather") or (_filter == 3 and a.kind != &"craft"):
			continue
		var b := Button.new()
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.custom_minimum_size.y = 48
		b.add_theme_font_size_override("font_size", 16)
		b.text = "%s · %s T%d · %s · %d srebra" % [a.display_name, a.profession, a.tier, world.population.describe_task(a), a.wallet.silver]
		b.pressed.connect(func() -> void:
			_selected = a.id
			_refresh())
		_list.add_child(b)


func _back() -> void:
	_selected = &""
	_refresh()


func _teleport() -> void:
	if _selected != &"":
		teleport_requested.emit(_selected)
		close()


## Economy totals (also used by the `econ` console command).
static func economy_summary(w: WorldState) -> String:
	var online := 0
	for a in w.population.agents:
		if a.online:
			online += 1
	var lines := PackedStringArray()
	lines.append("Agenci: %d (online %d) · ich srebro: %d · dzień %d" % [
		w.population.agents.size(), online, w.population.total_silver(), floori(w.sim_time / 86400.0)])
	var p := w.population.totals
	lines.append("Zebrano %d · wytworzono %d · zepsute narzędzia %d · utrzymanie −%d · praca dorywcza +%d" % [
		p["gathered"], p["crafted"], p["tools_broken"], p["upkeep"], p["wages"]])
	if not w.virtual.groups.is_empty():
		var v := w.virtual.totals
		lines.append("Wirtualni gracze (inne sesje): %d w %d grupach · srebro %d · wytworzyli %d · zmiany zawodu %d · utrzymanie −%d · monety z przygód +%d · zużyty sprzęt %d" % [
			w.virtual.groups.reduce(func(s: int, g: VirtualGroup) -> int: return s + g.members, 0), w.virtual.groups.size(),
			w.virtual.total_silver(), v["made"], v["moved"], v["upkeep"], v.get("coins", 0), v.get("gear_used", 0)])
	if not w.guilds.guilds.is_empty():
		lines.append("Gildie: %d · skarbce razem %d srebra" % [w.guilds.guilds.size(), w.guilds.total_silver()])
	for m: CityMarket in w.markets.values():
		var t := m.totals
		lines.append("Rynek %s: transakcje %d · obrót %d · miasto zapłaciło +%d · opłaty −%d · podatki −%d · warsztaty −%d · spalone %d · skarbiec %d (%d%%, wpływy %d)" % [
			m.city.id, t["trades"], t["volume"], t["city_paid"], t["fees"], t["taxes"], t.get("station_fees", 0), t.get("burned", 0),
			m.treasury, roundi(m.treasury_fill() * 100.0), t.get("treasury_in", 0)])
	return "\n".join(lines)
