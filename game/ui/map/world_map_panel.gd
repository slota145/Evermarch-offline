class_name WorldMapPanel
extends WindowPanel
## World map: the whole world with sectors, cities, zones and the player. Tap a
## sector for its name, biome, zone and resource richness. Dev mode: teleport.

signal teleport_requested(pos: Vector3)

var world: WorldState
var dev: bool = false
var _view: MapView
var _info: Label
var _tp: Button
var _box: BoxContainer
var _picked := Vector3.INF


func _init() -> void:
	super._init()
	set_title(tr("MAP_TITLE"))
	_box = BoxContainer.new()
	_box.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_box.add_theme_constant_override("separation", 12)
	body.add_child(_box)
	_view = MapView.new()
	_view.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_view.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_view.picked.connect(_on_picked)
	_box.add_child(_view)
	var side := VBoxContainer.new()
	side.add_theme_constant_override("separation", 8)
	_box.add_child(side)
	_info = Label.new()
	_info.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_info.custom_minimum_size = Vector2(240, 0)
	_info.add_theme_font_size_override("font_size", 18)
	side.add_child(_info)
	_tp = Button.new()
	_tp.text = tr("MAP_TELEPORT")
	_tp.custom_minimum_size = Vector2(0, 52)
	_tp.pressed.connect(func() -> void:
		if _picked != Vector3.INF:
			teleport_requested.emit(_picked)
			close())
	side.add_child(_tp)


func _ready() -> void:
	ScreenLayout.layout_changed.connect(_layout)
	_layout(ScreenLayout.is_portrait)


func _layout(portrait: bool) -> void:
	_box.vertical = portrait
	var vp := get_viewport_rect().size
	set_body_size(Vector2(vp.x - 60, vp.y - 160) if portrait else Vector2(vp.x - 120, vp.y - 140))


func open_map(w: WorldState, tex: Texture2D, player_pos: Vector3, is_dev: bool) -> void:
	world = w
	dev = is_dev
	_view.world = w
	_view.texture = tex
	_view.player_pos = player_pos
	_on_picked(player_pos)
	_tp.visible = dev
	_layout(ScreenLayout.is_portrait)
	open()


func _on_picked(pos: Vector3) -> void:
	if world == null or world.map == null:
		return
	_picked = pos
	_view.selected = world.map.sector_at(pos)
	_view.queue_redraw()
	var map := world.map
	var s := map.sector_at(pos)
	var b := map.biome_of_sector(s)
	var lines := PackedStringArray()
	lines.append(tr("MAP_SECTOR") % WorldMap.sector_name(s))
	lines.append(tr("MAP_BIOME") % tr(WorldMap.biome_key(str(b.get("id", "")))))
	var tier := map.tier_of_sector(s)
	lines.append(tr("MAP_TIER") % tier)
	lines.append(tr("MAP_ZONE") % tr(ZoneMap.name_key(world.zones.zone_of_tier(tier))))
	var nodes: Dictionary = b.get("nodes", {})
	var total := 0.0
	for k: String in nodes:
		total += float(nodes[k])
	var parts := PackedStringArray()
	for k: String in nodes:
		parts.append("%s %d%%" % [tr("MAP_RES_" + k.to_upper()), roundi(100.0 * float(nodes[k]) / maxf(0.001, total))])
	lines.append(tr("MAP_RESOURCES") % ", ".join(parts))
	lines.append("")
	lines.append(tr("MAP_HINT"))
	_info.text = "\n".join(lines)


## The map drawing (fitted, keeps aspect). Emits the world point that was tapped.
class MapView:
	extends Control

	signal picked(pos: Vector3)

	var world: WorldState
	var texture: Texture2D
	var player_pos := Vector3.ZERO
	var selected := Vector2i(-1, -1)

	func _init() -> void:
		mouse_filter = Control.MOUSE_FILTER_STOP
		custom_minimum_size = Vector2(220, 220)

	func _rect() -> Rect2:
		var side := minf(size.x, size.y)
		return Rect2((size - Vector2(side, side)) / 2.0, Vector2(side, side))

	func _gui_input(event: InputEvent) -> void:
		var tap: bool = (event is InputEventScreenTouch and not event.pressed) \
			or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT and not event.pressed)
		if tap and world and world.map:
			var r := _rect()
			var k: Vector2 = (event.position - r.position) / r.size
			if k.x >= 0.0 and k.y >= 0.0 and k.x <= 1.0 and k.y <= 1.0:
				var b := world.map.bounds
				picked.emit(Vector3(b.position.x + k.x * b.size.x, 0, b.position.y + k.y * b.size.y))
			accept_event()

	func _draw() -> void:
		var r := _rect()
		draw_rect(r, Color(0.1, 0.12, 0.11))
		if world == null or world.map == null:
			return
		if texture:
			draw_texture_rect(texture, r, false)
		var map := world.map
		var cell := r.size / Vector2(map.sectors)
		var font := get_theme_default_font()
		for sy in map.sectors.y:
			for sx in map.sectors.x:
				var cr := Rect2(r.position + Vector2(sx, sy) * cell, cell)
				draw_rect(cr, Color(1, 1, 1, 0.18), false, 1.0)
				var tier := map.tier_of_sector(Vector2i(sx, sy))
				var zone := world.zones.zone_of_tier(tier)
				var zc := Color("c9a6ff") if zone == ZoneMap.BLACK else world.zones.color(zone).lightened(0.25)
				if cell.x > 34.0:
					draw_string(font, cr.position + Vector2(3, 13), WorldMap.sector_name(Vector2i(sx, sy)),
						HORIZONTAL_ALIGNMENT_LEFT, -1, 11, Color(1, 1, 1, 0.55))
				draw_string_outline(font, cr.end - Vector2(cell.x * 0.5 + 9, 5), "T%d" % tier,
					HORIZONTAL_ALIGNMENT_LEFT, -1, 13 if cell.x > 34.0 else 10, 3, Color(0, 0, 0, 0.7))
				draw_string(font, cr.end - Vector2(cell.x * 0.5 + 9, 5), "T%d" % tier,
					HORIZONTAL_ALIGNMENT_LEFT, -1, 13 if cell.x > 34.0 else 10, zc)
		if selected.x >= 0:
			draw_rect(Rect2(r.position + Vector2(selected) * cell, cell), Color("ffd36a"), false, 3.0)
		var k := r.size / world.map.bounds.size
		for c: CityDef in world.data.cities.values():
			var p := r.position + (Vector2(c.center.x, c.center.z) - map.bounds.position) * k
			draw_rect(Rect2(p - Vector2(6, 6), Vector2(12, 12)), Color("f0e0b0"))
			draw_rect(Rect2(p - Vector2(6, 6), Vector2(12, 12)), Color.BLACK, false, 1.5)
			draw_string(font, p + Vector2(9, 5), tr("CITY_" + String(c.id).to_upper()), HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color.WHITE)
		# Guild seat entrances: the player's guild in gold with its tag.
		var own := world.guilds.player_guild() if world.guilds else null
		for g: Guild in world.guilds.guilds.values() if world.guilds else []:
			if not g.has_entrance:
				continue
			var gp := r.position + (Vector2(g.entrance.x, g.entrance.z) - map.bounds.position) * k
			var d := 7.0 if g == own else 4.0
			var pts := PackedVector2Array([gp + Vector2(0, -d), gp + Vector2(d, 0), gp + Vector2(0, d), gp + Vector2(-d, 0)])
			draw_colored_polygon(pts, Color("ffd36a") if g == own else Color(0.75, 0.75, 0.85, 0.9))
			if g == own:
				draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), Color.BLACK, 1.5)
				draw_string_outline(font, gp + Vector2(10, 5), "[%s]" % g.tag, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, 3, Color(0, 0, 0, 0.8))
				draw_string(font, gp + Vector2(10, 5), "[%s]" % g.tag, HORIZONTAL_ALIGNMENT_LEFT, -1, 14, Color("ffd36a"))
		var pp := r.position + (Vector2(player_pos.x, player_pos.z) - map.bounds.position) * k
		draw_circle(pp, 8.0, Color.WHITE)
		draw_circle(pp, 6.0, Color("4fa3ff"))
