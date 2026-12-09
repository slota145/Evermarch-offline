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
		["Narzędzia T2", "give tools_t2"],
		["Narzędzia T3", "give tools_t3"],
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
		["Do wilków T1", "tpcamp wolf 1"],
		["Do dzików T2", "tpcamp boar 2"],
		["Do bandytów T3", "tpcamp bandit 3"],
		["Zabij potwory obok", "killnear"],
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
	["Zapis", [
		["Zapisz teraz", "save"],
		["Usuń zapis", "wipesave"],
	]],
]

signal console_requested

var _buttons: Dictionary[Button, String] = {}
var _item_picker: OptionButton
var _item_ids: Array[StringName] = []
var _result: Label


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	set_title("Menu deweloperskie")
	var scroll := ScrollContainer.new()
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
			list.add_child(_item_row())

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


func _item_row() -> Control:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 6)
	_item_picker = OptionButton.new()
	_item_picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_item_picker.custom_minimum_size.y = 52
	_item_picker.add_theme_font_size_override("font_size", 18)
	var ids: Array[StringName] = []
	ids.assign(Data.gd.items.keys())
	ids.sort_custom(func(a: StringName, b: StringName) -> bool: return String(a) < String(b))
	for id in ids:
		_item_picker.add_item(Data.item_name(id))
		_item_ids.append(id)
	row.add_child(_item_picker)
	for n in [1, 10, 50]:
		var b := Button.new()
		b.text = "+%d" % n
		b.custom_minimum_size = Vector2(64, 52)
		b.pressed.connect(func() -> void: _run("give %s %d" % [_item_ids[_item_picker.selected], n]))
		_buttons[b] = "give"
		row.add_child(b)
	return row


func _run(command: String) -> void:
	if command == "market" or command == "agentpanel": # opens a window under this one
		close()
	var reply := DevConsole.run(command)
	_result.text = reply if not reply.is_empty() else "OK: " + command


func _refresh_enabled() -> void:
	for b: Button in _buttons:
		var name := DevCommandRegistry.tokenize(_buttons[b])[0]
		b.disabled = not DevConsole.registry.has(name)
