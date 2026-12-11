extends SceneTree
## Generates game/ui/theme/main_theme.tres (the project-wide theme) from the painted
## UI elements in UiSkin. Run after changing a texture or a margin:
##   godot --headless --path game -s ../tools/ui/build_theme.gd

const OUT := "res://ui/theme/main_theme.tres"
const TEXT := Color("efe3c6")      # warm cream body text
const TEXT_DIM := Color("9a8f7a")
const TEXT_DARK := Color("3a2510") # on parchment / gold
const OUTLINE := Color(0.08, 0.05, 0.03, 0.9)
const GOLD := Color("e8c36a")


func _init() -> void:
	var th := Theme.new()
	th.default_font_size = 22
	th.set_color("font_color", "Label", TEXT)

	var panel := UiSkin.style(&"panel_stone", 22.0)
	th.set_stylebox("panel", "PanelContainer", panel)
	th.set_stylebox("panel", "Panel", panel)

	_button(th, "Button", &"btn_wood")
	for v: Array in [["ButtonGold", &"btn_gold"], ["ButtonGreen", &"btn_green"],
			["ButtonRed", &"btn_red"], ["ButtonSteel", &"btn_steel"], ["ButtonStone", &"btn_stone"]]:
		th.set_type_variation(v[0], "Button")
		_button(th, v[0], v[1])
	# Check boxes inherit Button styles; they should not sit on a button plate.
	for t in ["CheckBox", "CheckButton"]:
		for st in ["normal", "hover", "pressed", "disabled", "hover_pressed", "focus"]:
			th.set_stylebox(st, t, StyleBoxEmpty.new())

	var tip := UiSkin.style(&"tooltip_dark", 10.0)
	for t in ["TooltipPanel", "PopupPanel", "PopupMenu"]:
		th.set_stylebox("panel", t, tip)
	th.set_color("font_color", "TooltipLabel", TEXT)

	var sel := UiSkin.style(&"tab_active", 0.0, 0.32)
	var unsel := UiSkin.style(&"tab_inactive", 0.0, 0.32)
	for sb: StyleBox in [sel, unsel]:
		sb.content_margin_left = 22.0
		sb.content_margin_right = 22.0
		sb.content_margin_top = 10.0
		sb.content_margin_bottom = 8.0
	var hov: NinePatchStyle = unsel.duplicate()
	hov.modulate = Color(1.15, 1.15, 1.15)
	for t in ["TabContainer", "TabBar"]:
		th.set_stylebox("tab_selected", t, sel)
		th.set_stylebox("tab_unselected", t, unsel)
		th.set_stylebox("tab_hovered", t, hov)
		th.set_stylebox("tab_disabled", t, unsel)
		th.set_color("font_selected_color", t, TEXT_DARK)
		th.set_color("font_unselected_color", t, Color("d8c8a8"))
		th.set_color("font_hovered_color", t, TEXT)
	th.set_stylebox("panel", "TabContainer", panel)

	var edit := StyleBoxFlat.new()
	edit.bg_color = Color("241c15")
	edit.border_color = Color("7a5e36")
	edit.set_border_width_all(2)
	edit.set_corner_radius_all(4)
	edit.set_content_margin_all(8.0)
	var edit_focus: StyleBoxFlat = edit.duplicate()
	edit_focus.border_color = GOLD
	th.set_stylebox("normal", "LineEdit", edit)
	th.set_stylebox("focus", "LineEdit", edit_focus)
	th.set_stylebox("read_only", "LineEdit", edit)
	th.set_color("font_color", "LineEdit", TEXT)

	# Progress bars: the painted iron frame with a gold fill inside the rim.
	th.set_stylebox("background", "ProgressBar", UiSkin.bar_background())
	th.set_stylebox("fill", "ProgressBar", UiSkin.bar_fill(Color("d9a93c")))
	th.set_color("font_color", "ProgressBar", Color("f4ead2"))
	th.set_color("font_outline_color", "ProgressBar", OUTLINE)
	th.set_constant("outline_size", "ProgressBar", 4)
	th.set_font_size("font_size", "ProgressBar", 14)

	# Window and section titles: gold with a dark outline.
	th.set_type_variation("HeaderLabel", "Label")
	th.set_color("font_color", "HeaderLabel", GOLD)
	th.set_color("font_outline_color", "HeaderLabel", OUTLINE)
	th.set_constant("outline_size", "HeaderLabel", 6)
	th.set_font_size("font_size", "HeaderLabel", 28)

	var err := ResourceSaver.save(th, OUT)
	print("saved %s (%s)" % [OUT, error_string(err)])
	quit(err)


func _button(th: Theme, type: String, element: StringName) -> void:
	var n := UiSkin.style(element, 0.0)
	n.content_margin_left = 22.0
	n.content_margin_right = 22.0
	n.content_margin_top = 10.0
	n.content_margin_bottom = 12.0
	var hover: NinePatchStyle = n.duplicate()
	hover.modulate = Color(1.15, 1.15, 1.15)
	var pressed: NinePatchStyle = n.duplicate()
	pressed.modulate = Color(0.78, 0.78, 0.78)
	var disabled: NinePatchStyle = n.duplicate()
	disabled.modulate = Color(0.5, 0.5, 0.5, 0.85)
	th.set_stylebox("normal", type, n)
	th.set_stylebox("hover", type, hover)
	th.set_stylebox("pressed", type, pressed)
	th.set_stylebox("hover_pressed", type, pressed)
	th.set_stylebox("disabled", type, disabled)
	th.set_stylebox("focus", type, StyleBoxEmpty.new())
	th.set_color("font_color", type, TEXT)
	th.set_color("font_hover_color", type, Color.WHITE)
	th.set_color("font_pressed_color", type, TEXT)
	th.set_color("font_hover_pressed_color", type, TEXT)
	th.set_color("font_disabled_color", type, TEXT_DIM)
	th.set_color("font_outline_color", type, OUTLINE)
	th.set_constant("outline_size", type, 5)
