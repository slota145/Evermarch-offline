class_name Minimap
extends Control
## Round-cornered minimap in the HUD corner: the world around the player, turned
## with the camera (screen-up on the map = screen-up in the world), with markers
## for monsters, people, party members, cities and sacks. Tap = world map.

signal pressed

## Metres from the centre to the edge.
const RANGE := 60.0
const REDRAW := 0.1

var texture: Texture2D
var world: WorldState
var player: Node3D
## Returns the camera yaw (radians).
var yaw_of: Callable
## Returns the player's facing (world direction).
var facing_of: Callable
## Agents to show (Array of Agent), refreshed by the world.
var agents_of: Callable

var _redraw_left: float = 0.0
var _press_pos := Vector2.ZERO
var _pressing: bool = false


func _init() -> void:
	clip_contents = true
	mouse_filter = Control.MOUSE_FILTER_STOP


func _process(delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(delta)
	Perf.add("minimapa", p0)


func _timed_process(delta: float) -> void:
	_redraw_left -= delta
	if _redraw_left <= 0.0:
		_redraw_left = REDRAW
		queue_redraw()


func _gui_input(event: InputEvent) -> void:
	if (event is InputEventScreenTouch or (event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT)):
		if event.pressed:
			_pressing = true
			_press_pos = event.position
		elif _pressing:
			_pressing = false
			if event.position.distance_to(_press_pos) < 24.0:
				pressed.emit()
		accept_event()


## Screen-space rotation that turns world (x, z) so the camera's forward is up.
func _rotation() -> float:
	var yaw: float = yaw_of.call() if yaw_of.is_valid() else 0.0
	var up := MoveMath.input_to_world(Vector2(0, -1), yaw)
	return Vector2(0, -1).angle() - Vector2(up.x, up.z).angle()


func _draw() -> void:
	draw_rect(Rect2(Vector2.ZERO, size), Color(0.08, 0.1, 0.09, 0.9))
	if world == null or world.map == null or player == null:
		return
	var center := size / 2.0
	var ppm := (minf(size.x, size.y) / 2.0) / RANGE # pixels per metre
	var rot := _rotation()
	var p := player.global_position
	draw_set_transform(center, rot, Vector2.ONE)
	if texture:
		var s := ppm * MapImage.scale(world.map)
		var px := MapImage.to_pixel(world.map, p)
		draw_texture_rect(texture, Rect2(-px * s, texture.get_size() * s), false)
	# Markers (in rotated map space, metres * ppm relative to the player).
	for c: CityDef in world.data.cities.values():
		var v := Vector2(c.center.x - p.x, c.center.z - p.z) * ppm
		var hs := c.half_size * ppm
		draw_rect(Rect2(v - Vector2(hs, hs), Vector2(hs, hs) * 2.0), Color(0.85, 0.8, 0.65, 0.9), false, 2.0)
		if v.length() < (RANGE + c.half_size * 1.5) * ppm:
			for lot in c.lots:
				if c.lot_built(lot):
					var r: Rect2 = lot["rect"]
					draw_rect(Rect2(v + r.position * ppm, r.size * ppm), Color(0.62, 0.52, 0.4, 0.95))
			var mark := world.contracts.marker(c.id, world.player_inventory) if world.contracts else ""
			if not mark.is_empty() and c.stations.has(&"notice_board"):
				var bp := c.station_pos(&"notice_board")
				var q := Vector2(bp.x - p.x, bp.z - p.z) * ppm
				draw_set_transform(center + q.rotated(rot), 0.0, Vector2.ONE)
				draw_string(get_theme_default_font(), Vector2(-5, 7), mark, HORIZONTAL_ALIGNMENT_LEFT, -1, 20, Color("ffd23a"))
				draw_set_transform(center, rot, Vector2.ONE)
	# The entrance of the player's guild seat: a gold diamond, held on the rim when far.
	var own := world.guilds.player_guild() if world.guilds else null
	if own and own.has_entrance:
		var gv := Vector2(own.entrance.x - p.x, own.entrance.z - p.z) * ppm
		var rim := minf(size.x, size.y) / 2.0 - 9.0
		if gv.length() > rim:
			gv = gv.normalized() * rim
		draw_colored_polygon(PackedVector2Array([gv + Vector2(0, -7), gv + Vector2(6, 0), gv + Vector2(0, 7), gv + Vector2(-6, 0)]), Color("ffd36a"))
		draw_polyline(PackedVector2Array([gv + Vector2(0, -7), gv + Vector2(6, 0), gv + Vector2(0, 7), gv + Vector2(-6, 0), gv + Vector2(0, -7)]), Color("3a2a10"), 1.5)
	for sack in world.sacks:
		var sp: Vector3 = sack["pos"]
		_dot(Vector2(sp.x - p.x, sp.z - p.z) * ppm, Color("c08a4a"), 4.0)
	for m in world.monsters.monsters:
		var u: Combatant = m["unit"]
		if u.alive and absf(u.position.x - p.x) < RANGE * 1.5 and absf(u.position.z - p.z) < RANGE * 1.5:
			_dot(Vector2(u.position.x - p.x, u.position.z - p.z) * ppm, Color("e04a3a"), 3.0)
	if agents_of.is_valid():
		var t := GameClock.sim_time
		for a: Agent in agents_of.call():
			var ap := a.position_at(t)
			if absf(ap.x - p.x) > RANGE * 1.5 or absf(ap.z - p.z) > RANGE * 1.5:
				continue
			var col := Color("e8e8f0")
			if world.population.is_bandit(a):
				col = Color("ff7a6a")
			elif world.population.party.has(a.id):
				col = Color("ffd36a")
			elif a.owned:
				col = Color("9fd8ff")
			_dot(Vector2(ap.x - p.x, ap.z - p.z) * ppm, col, 2.5)
	# The player: an arrow along the facing direction.
	draw_set_transform(center, 0.0, Vector2.ONE)
	var f: Vector3 = facing_of.call() if facing_of.is_valid() else Vector3(0, 0, -1)
	var d := Vector2(f.x, f.z).rotated(rot).normalized()
	if d.length() < 0.1:
		d = Vector2(0, -1)
	var side := Vector2(-d.y, d.x)
	var pts := PackedVector2Array([d * 9.0, -d * 6.0 + side * 6.0, -d * 3.0, -d * 6.0 - side * 6.0])
	draw_colored_polygon(pts, Color("4fa3ff"))
	draw_polyline(PackedVector2Array([pts[0], pts[1], pts[2], pts[3], pts[0]]), Color.WHITE, 1.5)
	# North marker on the rim.
	var n := Vector2(0, -1).rotated(rot) * (minf(size.x, size.y) / 2.0 - 9.0)
	draw_string(get_theme_default_font(), n + Vector2(-5, 5), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, Color.WHITE)


func _dot(v: Vector2, color: Color, r: float) -> void:
	draw_circle(v, r + 1.0, Color(0, 0, 0, 0.6))
	draw_circle(v, r, color)
