class_name UiSkin
extends RefCounted
## Painted UI elements (game/assets/ui, cut from Gemini sheets by tools/ui/slice_ui.py)
## and their nine-patch margins. The global theme (main_theme.tres) is generated from
## these by tools/ui/build_theme.gd; code that needs a one-off style calls `style()`.

const DIR := "res://assets/ui/"
## Element -> nine-patch margins in texture pixels (left, top, right, bottom).
const MARGINS := {
	&"window_wood": Vector4(64, 64, 64, 64),
	&"panel_stone": Vector4(62, 62, 62, 62),
	&"card_parchment": Vector4(40, 40, 40, 40),
	&"plaque_wood": Vector4(50, 34, 50, 34),
	&"tooltip_dark": Vector4(26, 26, 26, 26),
	&"btn_gold": Vector4(54, 50, 54, 50),
	&"btn_wood": Vector4(54, 50, 54, 50),
	&"btn_green": Vector4(54, 50, 54, 50),
	&"btn_red": Vector4(54, 50, 54, 50),
	&"btn_stone": Vector4(54, 50, 54, 50),
	&"btn_steel": Vector4(54, 50, 54, 50),
	&"slot_stone": Vector4(56, 56, 56, 56),
	&"slot_gold": Vector4(56, 56, 56, 56),
	&"tab_active": Vector4(64, 48, 64, 30),
	&"tab_inactive": Vector4(64, 48, 64, 30),
	&"bar_frame": Vector4(34, 30, 34, 30),
	&"zone_banner": Vector4(60, 40, 60, 40),
	&"actionbar_frame": Vector4(62, 40, 62, 36),
	&"name_plate": Vector4(30, 26, 30, 26),
}
## Elements with an ornament in the middle of the top edge: its width (texture px)
## is kept, see NinePatchStyle.center_width.
const CENTER := {&"zone_banner": 70.0, &"actionbar_frame": 60.0}
## Default on-screen scale of a texture pixel.
const SCALE := 0.4


## Nine-patch style of one element; `content` = inner padding (logical px, all sides).
static func style(element: StringName, content: float = -1.0, scale: float = SCALE,
		tint: Color = Color.WHITE) -> NinePatchStyle:
	var sb := NinePatchStyle.new()
	sb.texture = load(DIR + String(element) + ".png")
	sb.margins = MARGINS.get(element, Vector4(32, 32, 32, 32))
	sb.draw_scale = scale
	sb.center_width = CENTER.get(element, 0.0)
	sb.modulate = tint
	if content < 0.0:
		content = minf(sb.margins.x, sb.margins.y) * scale * 0.8
	sb.set_content_margin_all(content)
	return sb


## On-screen scale of the iron bar frame (progress bars, HudBar).
const BAR_SCALE := 0.26
## Iron rim thickness of bar_frame.png in texture px: the fill starts inside it.
const BAR_INSET := 21.0


## ProgressBar background: the iron bar frame with its dark slot.
static func bar_background() -> NinePatchStyle:
	var sb := style(&"bar_frame", 0.0, BAR_SCALE)
	return sb


## ProgressBar fill drawn inside the iron rim. ProgressBar stretches the fill from
## x = 0 to ratio * (width - min width) + min width, so the content margins equal
## the inset: the visible part then grows from the rim's inner edge.
static func bar_fill(color: Color) -> NinePatchStyle:
	var sb := NinePatchStyle.new()
	var inset := BAR_INSET * BAR_SCALE
	sb.fill_color = color
	sb.fill_inset = inset
	sb.fill_highlight = 0.16
	sb.set_content_margin_all(inset)
	return sb

