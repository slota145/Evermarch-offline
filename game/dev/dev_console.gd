extends CanvasLayer
## Developer mode: FPS overlay + command console.
## Active in debug builds or exports with the "dev" feature tag.
## The "DEV" button opens the clickable DevMenu; ` or F1 toggles the text console.
## Systems add their own commands via DevConsole.register(...).

const TOGGLE_KEYS: Array[Key] = [KEY_QUOTELEFT, KEY_F1]

var enabled: bool = OS.is_debug_build() or OS.has_feature("dev")
var registry := DevCommandRegistry.new()

var _stats_label: Label
var _toggle_button: Button
var _panel: PanelContainer
var _output: RichTextLabel
var _input_line: LineEdit
var _history: PackedStringArray = []
var _history_index: int = -1
var _menu: DevMenu


func _ready() -> void:
	layer = 100
	process_mode = Node.PROCESS_MODE_ALWAYS
	if not enabled:
		set_process(false)
		set_process_input(false)
		return
	_build_ui()
	_register_builtin_commands()
	Log.line_logged.connect(_on_line_logged)
	ScreenLayout.layout_changed.connect(_on_layout_changed)
	_on_layout_changed(ScreenLayout.is_portrait)
	for line in Log.lines:
		_output.append_text(line + "\n")
	EventBus.dev_mode_changed.emit(true)


func register(name: String, handler: Callable, help: String = "", usage: String = "") -> void:
	registry.register(name, handler, help, usage)


func unregister(name: String) -> void:
	registry.unregister(name)


func is_open() -> bool:
	return _panel != null and _panel.visible


func toggle() -> void:
	if not enabled:
		return
	_panel.visible = not _panel.visible
	if _panel.visible:
		_input_line.grab_focus()
	else:
		_input_line.release_focus()


func open_menu() -> void:
	if _menu.visible:
		_menu.close()
	else:
		_panel.visible = false
		_menu.open()


## Runs a command, echoes it in the console and returns the reply.
func run(line: String) -> String:
	_output.append_text("[color=#9fd]> %s[/color]\n" % line)
	var reply := registry.execute(line)
	if not reply.is_empty():
		_output.append_text(reply + "\n")
	return reply


func _process(_delta: float) -> void:
	_stats_label.text = "%d FPS | %s | tick %d x%.1f%s" % [
		Engine.get_frames_per_second(),
		BuildInfo.full_version(),
		GameClock.tick,
		GameClock.time_scale,
		" PAUSED" if GameClock.paused else "",
	]


func _input(event: InputEvent) -> void:
	var key := event as InputEventKey
	if key == null or not key.pressed or key.echo:
		return
	if key.keycode in TOGGLE_KEYS:
		toggle()
		get_viewport().set_input_as_handled()
	elif is_open() and _input_line.has_focus():
		if key.keycode == KEY_UP:
			_browse_history(1)
			get_viewport().set_input_as_handled()
		elif key.keycode == KEY_DOWN:
			_browse_history(-1)
			get_viewport().set_input_as_handled()


# --- UI --------------------------------------------------------------------

func _build_ui() -> void:
	var root := Control.new()
	root.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	root.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(root)

	# Top-center, so it doesn't cover HUD corners.
	_stats_label = Label.new()
	_stats_label.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_stats_label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_stats_label.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_stats_label.offset_top = 2
	_stats_label.add_theme_font_size_override("font_size", 14)
	_stats_label.add_theme_color_override("font_outline_color", Color.BLACK)
	_stats_label.add_theme_constant_override("outline_size", 4)
	_stats_label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	root.add_child(_stats_label)

	var hitches := HitchMonitor.new()
	hitches.set_anchors_and_offsets_preset(Control.PRESET_TOP_WIDE)
	hitches.offset_left = 8
	hitches.offset_right = -8
	hitches.offset_top = 66
	hitches.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	hitches.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	root.add_child(hitches)

	_toggle_button = Button.new()
	_toggle_button.text = "DEV"
	_toggle_button.focus_mode = Control.FOCUS_NONE
	_toggle_button.custom_minimum_size = Vector2(64, 40)
	_toggle_button.set_anchors_preset(Control.PRESET_CENTER_TOP)
	_toggle_button.offset_left = -32
	_toggle_button.offset_right = 32
	_toggle_button.offset_top = 26
	_toggle_button.offset_bottom = 62
	_toggle_button.modulate.a = 0.7
	_toggle_button.pressed.connect(open_menu)
	root.add_child(_toggle_button)

	_menu = DevMenu.new()
	_menu.console_requested.connect(toggle)
	root.add_child(_menu)

	_panel = PanelContainer.new()
	_panel.visible = false
	root.add_child(_panel)

	var box := VBoxContainer.new()
	_panel.add_child(box)

	_output = RichTextLabel.new()
	TouchScroll.attach(_output)
	_output.bbcode_enabled = true
	_output.scroll_following = true
	_output.selection_enabled = true
	_output.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_output.add_theme_font_size_override("normal_font_size", 14)
	box.add_child(_output)

	var row := HBoxContainer.new()
	box.add_child(row)
	_input_line = LineEdit.new()
	_input_line.placeholder_text = "command (help)"
	_input_line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_input_line.custom_minimum_size.y = 44
	_input_line.text_submitted.connect(_on_submitted)
	row.add_child(_input_line)
	var close := Button.new()
	close.text = "X"
	close.custom_minimum_size = Vector2(44, 44)
	close.pressed.connect(toggle)
	row.add_child(close)


func _on_layout_changed(is_portrait: bool) -> void:
	# Portrait: console takes the top 55% of the screen; landscape: top 60%, full width.
	_panel.anchor_left = 0.0
	_panel.anchor_right = 1.0
	_panel.anchor_top = 0.0
	_panel.anchor_bottom = 0.55 if is_portrait else 0.6
	_panel.offset_left = 4
	_panel.offset_right = -4
	_panel.offset_top = 66
	_panel.offset_bottom = 0


func _on_submitted(text: String) -> void:
	_input_line.clear()
	if text.strip_edges().is_empty():
		return
	_history.append(text)
	_history_index = -1
	run(text)


func _browse_history(direction: int) -> void:
	if _history.is_empty():
		return
	_history_index = clampi(_history_index + direction, -1, _history.size() - 1)
	_input_line.text = "" if _history_index < 0 else _history[_history.size() - 1 - _history_index]
	_input_line.caret_column = _input_line.text.length()


func _on_line_logged(line: String, level: Log.Level) -> void:
	var colors: Array[String] = ["#888", "#ddd", "#fd6", "#f66"]
	_output.append_text("[color=%s]%s[/color]\n" % [colors[level], line])


# --- Built-in commands -------------------------------------------------------

func _register_builtin_commands() -> void:
	register("help", _cmd_help, "List commands or show help for one", "[command]")
	register("clear", _cmd_clear, "Clear console output")
	register("version", _cmd_version, "Show game version")
	register("timescale", _cmd_timescale, "Get/set simulation speed (0-1000)", "[value]")
	register("pause", _cmd_pause, "Toggle simulation pause")
	register("fps", _cmd_fps, "Get/set max FPS (0 = unlimited)", "[value]")
	register("quit", _cmd_quit, "Quit the game")


func _cmd_help(args: PackedStringArray) -> String:
	if args.size() > 0:
		var h := registry.get_help(args[0])
		return h if not h.is_empty() else "Unknown command: %s" % args[0]
	var lines := PackedStringArray()
	for n in registry.names():
		lines.append(registry.get_help(n))
	return "\n".join(lines)


func _cmd_timescale(args: PackedStringArray) -> String:
	if args.is_empty():
		return "timescale = %.2f" % GameClock.time_scale
	if not args[0].is_valid_float():
		return "Usage: timescale <number>"
	GameClock.time_scale = args[0].to_float()
	return "timescale = %.2f" % GameClock.time_scale


func _cmd_fps(args: PackedStringArray) -> String:
	if args.is_empty() or not args[0].is_valid_int():
		return "max_fps = %d" % Engine.max_fps
	Engine.max_fps = maxi(0, args[0].to_int())
	return "max_fps = %d" % Engine.max_fps


func _cmd_clear(_args: PackedStringArray) -> String:
	_output.clear()
	return ""


func _cmd_version(_args: PackedStringArray) -> String:
	return BuildInfo.full_version()


func _cmd_pause(_args: PackedStringArray) -> String:
	GameClock.paused = not GameClock.paused
	return "Simulation paused" if GameClock.paused else "Simulation resumed"


func _cmd_quit(_args: PackedStringArray) -> String:
	get_tree().quit()
	return ""
