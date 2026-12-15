class_name DevMenu
extends WindowPanel
## Clickable developer menu (opened with the DEV button). Every button runs a
## console command, so menu and console stay in sync. Buttons whose command is
## not registered right now (e.g. world commands in the main menu) are disabled.
## Dev-only UI: texts are Polish literals, not translation keys.

## Sections: [title, [[label, command], ...]]
const SECTIONS := [
	["Przedmioty", [
		["Surowce i materiały T1 ×20", "give all_t1 20"],
		["Surowce i materiały T2 ×20", "give all_t2 20"],
		["Surowce i materiały T3 ×20", "give all_t3 20"],
		["Surowce i materiały T4 ×10", "give all_t4 10"],
		["Surowce i materiały T5 ×10", "give all_t5 10"],
		["Surowce i materiały T6 ×10", "give all_t6 10"],
		["Narzędzia T2", "give tools_t2"],
		["Narzędzia T3", "give tools_t3"],
		["Narzędzia T4", "give tools_t4"],
		["Narzędzia T5", "give tools_t5"],
		["Narzędzia T6", "give tools_t6"],
		["Wyczyść torbę", "clearbag"],
	]],
	["Świat", [
		["Odnów wszystkie surowce", "resetnodes"],
		["Teleport: start", "tp 0 6"],
		["Teleport: miasto", "tp 0 -24"],
		["Teleport: strefa T2", "tp 0 12"],
		["Teleport: strefa T3", "tp 45 25"],
	]],
	["Czas i postać", [
		["Czas ×1", "timescale 1"],
		["Czas ×5", "timescale 5"],
		["Czas ×20", "timescale 20"],
		["Czas ×100", "timescale 100"],
		["Pauza symulacji", "pause"],
		["Szybkość ×1", "speed 5.5"],
		["Szybkość ×3", "speed 16"],
	]],
	["Rynek", [
		["Otwórz rynek (pełna księga)", "market"],
		["+1000 srebra", "silver 1000"],
		["+10 000 srebra", "silver 10000"],
		["Przewiń czas o 1 h", "skiptime 60"],
		["Przewiń czas o 1 dzień", "skiptime 1440"],
		["Handlarze NPC: wł.", "traders on"],
		["Handlarze NPC: wył.", "traders off"],
		["Reset rynku", "marketreset"],
	]],
	["Symulowani gracze", [
		["Lista i inspektor agentów", "agentpanel"],
		["Statystyki gospodarki", "econ"],
		["Agenci: wł.", "agentsim on"],
		["Agenci: wył. (pauza)", "agentsim off"],
		["Pokaż agentów: wł.", "agentviews on"],
		["Pokaż agentów: wył.", "agentviews off"],
	]],
	["Walka", [
		["Nieśmiertelność: wł.", "god on"],
		["Nieśmiertelność: wył.", "god off"],
		["Ulecz (i wskrześ)", "heal"],
		["Miecz + płyty T2", "gear sword plate 2"],
		["Łuk + skóra T2", "gear bow leather 2"],
		["Kostur ognia + szata T2", "gear fire_staff cloth 2"],
		["Kostur światła + szata T2", "gear holy_staff cloth 2"],
		["Topór bojowy + płyta T2", "gear battleaxe plate 2"],
		["Młot + płyta T2", "gear hammer plate 2"],
		["Włócznia + skóra T2", "gear spear leather 2"],
		["Sztylet + skóra T2", "gear dagger leather 2"],
		["Kusza + skóra T2", "gear crossbow leather 2"],
		["Kostur mrozu + szata T2", "gear frost_staff cloth 2"],
		["Kostur natury + szata T2", "gear nature_staff cloth 2"],
		["Mikstura leczenia T3 (slot 1)", "potion heal 3 1"],
		["Mikstura siły T3 (slot 2)", "potion might 3 2"],
		["Mikstura oczyszczenia T2 (slot 1)", "potion cleanse 2 1"],
		["Mikstura szybkości T2 (slot 2)", "potion swift 2 2"],
		["Tarcza T2", "wear shield_t2"],
		["Księga T2", "wear book_t2"],
		["Pochodnia T2", "wear torch_t2"],
		["Peleryna T2", "wear cape_t2"],
		["Plecak T3", "wear backpack_t3"],
		["Miecz + płyty T6", "gear sword plate 6"],
		["Łuk + skóra T6", "gear bow leather 6"],
		["Do wilków T1", "tpcamp wolf 1"],
		["Do dzików T2", "tpcamp boar 2"],
		["Do bandytów T3", "tpcamp bandit 3"],
		["Do goblinów", "tpcamp goblin"],
		["Do jeleni", "tpcamp deer"],
		["Do zajęcy", "tpcamp hare"],
		["Do niedźwiedzi T4", "tpcamp bear 4"],
		["Do żubrów T5", "tpcamp wisent 5"],
		["Do hersztów T5", "tpcamp bandit_warrior 5"],
		["Zabij potwory obok", "killnear"],
		["Truchła do skórowania", "carcasses"],
		["Nóż do skórowania T6", "knife 6"],
	]],
	["Świat i sektory", [
		["Gdzie jestem (sektor)", "sector"],
		["Mapa świata (teleport)", "worldmap"],
		["Miasto (E4)", "tpsector E4"],
		["Las (E7)", "tpsector E7"],
		["Bagna (H5)", "tpsector H5"],
		["Śnieżne góry (B1)", "tpsector B1"],
		["Pustynia (A5)", "tpsector A5"],
		["Wyżyny (B4)", "tpsector B4"],
		["Dzikie obozy obok", "camps"],
		["Do ruin (najbliższe)", "tpruin"],
		["Do wozu przy drodze", "tpwagon"],
	]],
	["Miasta, wierzchowce, karawany", [
		["Do Świtogrodu", "tpcity dawnhold"],
		["Do Ciernigaju", "tpcity thornwood"],
		["Do Mroźnego Szczytu", "tpcity frostpeak"],
		["Do Bagnowca", "tpcity mirefen"],
		["Do Skalnej Strażnicy", "tpcity stonewatch"],
		["Do Piaskogrodu", "tpcity sunreach"],
		["Do banku (to miasto)", "goto bank"],
		["Do wolnej działki", "goto sw_yard"],
		["Układ miasta", "town"],
		["Stan rozbudowy miast", "growth"],
		["Do tablicy zleceń", "goto notice_board"],
		["Zlecenia (lista)", "contracts"],
		["Gildie (lista)", "guilds"],
		["Gildia (panel)", "guild panel"],
		["Siedziba gildii: wejdź", "seat enter"],
		["Siedziba gildii: wyjdź", "seat exit"],
		["Siedziba: surowce na poziom", "seat fill"],
		["Siedziba: dokończ budowę", "seat finish"],
		["Nowe zlecenia teraz", "contractsrefresh"],
		["Wypełnij moje zlecenia", "contractdone"],
		["Ukończ budowę (to miasto)", "build"],
		["Do placu budowy", "goto site"],
		["Ukończ wszystko + Cech", "build all"],
		["Huta +1 poziom", "upgrade smelter"],
		["Do huty", "goto smelter"],
		["Do zbrojowni (kuźnia)", "goto armory"],
		["Budynki: modele", "buildings models"],
		["Budynki: szare bryły", "buildings greybox"],
		["Grafika: stan", "gfx"],
		["Pora dnia: świt", "gfx time 5.5"],
		["Pora dnia: południe", "gfx time 12"],
		["Pora dnia: zmierzch", "gfx time 20"],
		["Pora dnia: noc", "gfx time 23"],
		["Pora dnia: wg zegara", "gfx clock"],
		["Mgła wł./wył.", "gfx fog"],
		["Trawa wł./wył.", "gfx grass"],
		["Tekstury gruntu wł./wył.", "gfx ground"],
		["Cienie wł./wył.", "gfx shadows"],
		["Jakość: niska", "gfx quality low"],
		["Jakość: średnia", "gfx quality medium"],
		["Jakość: wysoka", "gfx quality high"],
		["AO terenu wł./wył.", "gfx ao"],
		["SSAO wł./wył.", "gfx ssao"],
		["Promienie słońca wł./wył.", "gfx shafts"],
		["Cząsteczki biomów wł./wył.", "gfx particles"],
		["Korekcja kolorów wł./wył.", "gfx grade"],
		["Koń T1 (jazda)", "mount horse 1"],
		["Koń T4 (jazda)", "mount horse 4"],
		["Wół T3 (udźwig)", "mount ox 3"],
		["Karawany kupców", "caravans"],
	]],
	["Strefy, PK i specjalizacje", [
		["Gdzie jestem (strefa)", "zone"],
		["Do strefy żółtej", "tpzone yellow"],
		["Do strefy czerwonej", "tpzone red"],
		["Do czarnej strefy", "tpzone black"],
		["PK: pełne", "pk full"],
		["PK: bez gracza", "pk no_player"],
		["PK: wyłączone", "pk off"],
		["Rozbójnik obok mnie", "bandit"],
		["Walczący agenci", "fighters"],
		["Specjalizacje: wszystko 30", "mastery all 30"],
		["Specjalizacje: zeruj", "mastery all 0"],
		["Zużyj ekwipunek do 10%", "durability 10"],
		["Upuść worek (torba)", "sack"],
	]],
	["Postacie i drużyna", [
		["Lista postaci", "chars"],
		["Nowa postać (losowa)", "newchar"],
		["Zaproś najbliższego agenta", "invite near"],
		["Zaproś najbliższego (płatnie)", "invite near pay"],
		["Drużyna: stan", "party"],
		["Rozwiąż drużynę", "dismiss all"],
	]],
	["Wydajność (ścinki pod FPS)", [
		["Ścinki: wł.", "hitches on"],
		["Ścinki: wył.", "hitches off"],
		["Ścinki: wyczyść", "hitches clear"],
	]],
	["Zapis", [
		["Zapisz teraz", "save"],
		["Usuń zapis", "wipesave"],
	]],
]

signal console_requested

var _buttons: Dictionary[Button, String] = {}
var _catalog: Dictionary = {}
var _cat: StringName = &""
var _group: StringName = &""
var _tier: int = 0 # 0 = every tier
var _selected: StringName = &""
var _cat_row: HFlowContainer
var _group_row: HFlowContainer
var _tier_row: HFlowContainer
var _item_flow: HFlowContainer
var _selected_label: Label
var _result: Label


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_title("Menu deweloperskie")
	var scroll := ScrollContainer.new()
	TouchScroll.attach(scroll)
	scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	body.add_child(scroll)
	var list := VBoxContainer.new()
	list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	list.add_theme_constant_override("separation", 6)
	scroll.add_child(list)

	for section: Array in SECTIONS:
		list.add_child(_header(section[0]))
		var flow := HFlowContainer.new()
		flow.add_theme_constant_override("h_separation", 6)
		flow.add_theme_constant_override("v_separation", 6)
		list.add_child(flow)
		for entry: Array in section[1]:
			flow.add_child(_command_button(entry[0], entry[1]))
		if section[0] == "Przedmioty":
			list.add_child(_item_browser())

	list.add_child(_header("Inne"))
	var other := HFlowContainer.new()
	other.add_theme_constant_override("h_separation", 6)
	list.add_child(other)
	var console_btn := Button.new()
	console_btn.text = "Konsola tekstowa"
	console_btn.custom_minimum_size.y = 52
	console_btn.pressed.connect(func() -> void:
		close()
		console_requested.emit())
	other.add_child(console_btn)

	_result = Label.new()
	_result.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_result.custom_minimum_size.y = 48
	_result.add_theme_color_override("font_color", Color("9fd"))
	body.add_child(_result)
	ScreenLayout.layout_changed.connect(_on_layout)
	_on_layout(ScreenLayout.is_portrait)


func open() -> void:
	super.open()
	_refresh_enabled()


func _on_layout(is_portrait: bool) -> void:
	set_body_size(Vector2(640, 1000) if is_portrait else Vector2(900, 600))


func _header(text_value: String) -> Label:
	var l := Label.new()
	l.text = text_value
	l.add_theme_font_size_override("font_size", 20)
	l.add_theme_color_override("font_color", Color("ffe9a8"))
	return l


func _command_button(label: String, command: String) -> Button:
	var b := Button.new()
	b.text = label
	b.custom_minimum_size.y = 52
	b.add_theme_font_size_override("font_size", 18)
	b.pressed.connect(_run.bind(command))
	_buttons[b] = command
	return b


## Item picker: category -> subcategory -> tier filter -> item, then +1/+10/+50.
func _item_browser() -> Control:
	_catalog = ItemCatalog.build(Data.gd.items)
	var box := VBoxContainer.new()
	box.add_theme_constant_override("separation", 6)
	_cat_row = _flow()
	_group_row = _flow()
	_tier_row = _flow()
	_item_flow = _flow()
	for r: Control in [_cat_row, _group_row, _tier_row, _item_flow]:
		box.add_child(r)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	_selected_label = Label.new()
	_selected_label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_selected_label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	row.add_child(_selected_label)
	for n in [1, 10, 50]:
		var b := Button.new()
		b.text = "+%d" % n
		b.custom_minimum_size = Vector2(72, 52)
		b.pressed.connect(func() -> void:
			if _selected != &"":
				_run("give %s %d" % [_selected, n]))
		_buttons[b] = "give"
		row.add_child(b)
	box.add_child(row)
	_pick_category(_catalog.keys()[0] if not _catalog.is_empty() else &"")
	return box


func _flow() -> HFlowContainer:
	var f := HFlowContainer.new()
	f.add_theme_constant_override("h_separation", 6)
	f.add_theme_constant_override("v_separation", 6)
	return f


func _pick_category(c: StringName) -> void:
	_cat = c
	var groups: Dictionary = _catalog.get(c, {})
	_group = groups.keys()[0] if not groups.is_empty() else &""
	_tier = 0
	_refresh_items()


func _refresh_items() -> void:
	var groups: Dictionary = _catalog.get(_cat, {})
	var ids: Array[StringName] = []
	if groups.has(_group):
		ids = groups[_group]
	var tiers := ItemCatalog.tiers_of(Data.gd.items, ids)
	if not tiers.has(_tier):
		_tier = 0
	var shown: Array[StringName] = []
	for id in ids:
		if _tier == 0 or Data.gd.items[id].tier == _tier:
			shown.append(id)
	if not shown.has(_selected):
		_selected = shown[0] if not shown.is_empty() else &""
	_fill(_cat_row, _catalog.keys(), _cat, _category_label, _pick_category)
	_fill(_group_row, groups.keys(), _group, _group_label, func(g: StringName) -> void:
		_group = g
		_refresh_items())
	var tier_keys: Array = [0]
	tier_keys.append_array(tiers)
	_fill(_tier_row, tier_keys, _tier, func(t: int) -> String: return "Wszystkie" if t == 0 else "T%d" % t,
		func(t: int) -> void:
			_tier = t
			_refresh_items())
	_fill(_item_flow, shown, _selected, Data.item_name, func(id: StringName) -> void:
		_selected = id
		_refresh_items())
	_selected_label.text = "Wybrany: " + (Data.item_name(_selected) if _selected != &"" else "-")


## Replaces the buttons of `row`: one toggle per key, `current` pressed.
func _fill(row: HFlowContainer, keys: Array, current: Variant, label: Callable, on_pick: Callable) -> void:
	for c in row.get_children():
		row.remove_child(c)
		c.queue_free()
	for k: Variant in keys:
		var b := Button.new()
		b.text = label.call(k)
		b.toggle_mode = true
		b.button_pressed = k == current
		b.custom_minimum_size.y = 48
		b.add_theme_font_size_override("font_size", 17)
		b.pressed.connect(func() -> void: on_pick.call.call_deferred(k))
		row.add_child(b)


func _category_label(c: StringName) -> String:
	return tr("CATEGORY_" + String(c).to_upper()).capitalize()


const ARMOR_LABELS := {&"cloth": "Szaty (tkanina)", &"leather": "Skórzane", &"plate": "Płytowe"}


func _group_label(g: StringName) -> String:
	if _cat == &"armor" and ARMOR_LABELS.has(g):
		return ARMOR_LABELS[g]
	var ids: Array[StringName] = _catalog[_cat][g]
	var re := RegEx.create_from_string("\\s*T\\d+$")
	return re.sub(Data.item_name(ids[0]), "")


func _run(command: String) -> void:
	if command == "market" or command == "agentpanel": # opens a window under this one
		close()
	var reply := DevConsole.run(command)
	_result.text = reply if not reply.is_empty() else "OK: " + command


func _refresh_enabled() -> void:
	for b: Button in _buttons:
		var name := DevCommandRegistry.tokenize(_buttons[b])[0]
		b.disabled = not DevConsole.registry.has(name)
