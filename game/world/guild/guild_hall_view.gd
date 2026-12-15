class_name GuildHallView
extends Node3D
## The instanced seat of the player's guild (M11b, greybox): a walled yard far outside
## the world map, so nothing of the world is around. Buildings stand on fixed lots and
## grow with their level; a lot under construction gets a scaffold. Everything that can
## be used is a StationView: `guild_exit` (the gate back to the world), `guild_store`
## (the storehouse) and `guild_b_<building>` (opens the guild window).

## Half size of the walled yard and of the ground around it (m).
const YARD := 17.0
const GROUND := 160.0
## How far outside the map the yard lies.
const AWAY := 700.0
const WALL_H := 3.2
const COLOR_GROUND := Color("4f6b3c")
const COLOR_YARD := Color("8a7f68")
const COLOR_WALL := Color("6e5a40")
const COLOR_STORE := Color("7d6a4c")
const COLOR_GATE := Color("5a4a36")
## Lots (yard coordinates, +z = south, the gate is in the south wall): rect, the point
## in front of the door and the way the door looks.
const LOTS := {
	&"hall": {"rect": Rect2(-7, -16, 14, 9), "door": Vector3(0, 0, -5.6), "front": Vector3(0, 0, 1)},
	&"quarters": {"rect": Rect2(-16, -5, 8, 10), "door": Vector3(-6.6, 0, 0), "front": Vector3(1, 0, 0)},
	&"waygate": {"rect": Rect2(8, -5, 8, 8), "door": Vector3(6.6, 0, -1.0), "front": Vector3(-1, 0, 0)},
}
const STORE := {"rect": Rect2(9, 7, 7, 6), "door": Vector3(7.6, 0, 10.0), "front": Vector3(-1, 0, 0)}
const FREE_PLOTS: Array[Rect2] = [Rect2(-16, 7, 7, 6)]

var origin := Vector3.ZERO
var _root: Node3D
var _blocked: Array[Rect2] = []
var _signature: String = ""


## Where the yard of a guild lies: outside the map, on the side of the guild's city
## (so the light and the air are those of its land).
static func origin_for(map: WorldMap, city: CityDef) -> Vector3:
	if map == null:
		return Vector3(4000, 0, -4000)
	var mid := map.bounds.get_center()
	var dir := Vector2(city.center.x - mid.x, city.center.z - mid.y) if city else Vector2(1, 0)
	if dir.length() < 1.0:
		dir = Vector2(1, 0)
	dir = dir.normalized()
	# Leave the map through the nearer pair of edges.
	var reach := minf(map.bounds.size.x / 2.0 / maxf(0.001, absf(dir.x)), map.bounds.size.y / 2.0 / maxf(0.001, absf(dir.y)))
	var p := mid + dir * (reach + AWAY)
	return Vector3(p.x, 0, p.y)


## The flat ground of the instance (world x, z).
func ground_rect() -> Rect2:
	return Rect2(origin.x - GROUND, origin.z - GROUND, GROUND * 2.0, GROUND * 2.0)


## Where the player appears: just inside the gate.
func spawn_point() -> Vector3:
	return origin + Vector3(0, 0, YARD - 6.0)


static func signature_of(world: WorldState, g: Guild) -> String:
	var parts := PackedStringArray([String(g.id), GuildRegistry.guild_name(g), str(g.build.get("id", "")), str(g.build.get("level", 0))])
	for id in world.guilds.seats.building_ids():
		parts.append("%s%d" % [id, world.guilds.seats.level(g, id)])
	return "|".join(parts)


## (Re)builds the yard for the guild's current buildings. Returns false when nothing changed.
func build(world: WorldState, g: Guild) -> bool:
	var sig := signature_of(world, g)
	if sig == _signature and _root:
		return false
	_signature = sig
	if _root:
		_root.queue_free()
	_root = Node3D.new()
	_root.name = "Yard"
	add_child(_root)
	position = origin
	_blocked.clear()
	var seats := world.guilds.seats
	var ground := StandardMaterial3D.new()
	ground.albedo_color = COLOR_GROUND
	TownBuilder._add_slab(_root, Vector3(GROUND * 2.0, 0.1, GROUND * 2.0), Vector3(0, -0.1, 0), ground)
	var paving := StandardMaterial3D.new()
	paving.albedo_color = COLOR_YARD
	TownBuilder._add_slab(_root, Vector3(YARD * 2.0, 0.06, YARD * 2.0), Vector3(0, -0.02, 0), paving)
	_build_walls()
	# The gate back to the world.
	var gate := StationView.new()
	gate.setup(&"guild_exit", Vector3(0, 0, YARD - 1.6), COLOR_GATE, Rect2(-2.2, YARD - 0.7, 4.4, 1.4), WALL_H + 0.6, true, tr("GUILD_SEAT_EXIT"))
	_root.add_child(gate)
	# The storehouse.
	var store := StationView.new()
	store.setup(&"guild_store", STORE["door"], COLOR_STORE, STORE["rect"], 3.6, true, tr("GUILD_SEAT_STORE"))
	_root.add_child(store)
	_blocked.append(STORE["rect"])
	for id in seats.building_ids():
		if not LOTS.has(id):
			continue
		var lot: Dictionary = LOTS[id]
		var rect: Rect2 = lot["rect"]
		var lvl := seats.level(g, id)
		var building: bool = g.build.get("id", &"") == id
		var title := tr(GuildSeats.name_key(id))
		var height := 3.2 + lvl * 1.1
		if lvl > 0:
			var view := StationView.new()
			view.setup(StringName("guild_b_%s" % id), lot["door"], seats.building(id)["color"], rect, height, true,
				tr("GUILD_SEAT_SIGN") % [title, lvl])
			_root.add_child(view)
			_blocked.append(rect)
		else:
			TownBuilder._add_plot(_root, rect)
			_add_board(StringName("guild_b_%s" % id), lot["door"], lot["front"], tr("GUILD_SEAT_SIGN_NONE") % title)
		if building:
			TownBuilder._add_scaffold(_root, rect, height + 1.1)
			if lvl == 0:
				_blocked.append(rect)
	for rect in FREE_PLOTS:
		TownBuilder._add_plot(_root, rect)
	return true


func _build_walls() -> void:
	var t := 0.6
	var full := YARD * 2.0 + t
	for z: float in [-YARD, YARD]:
		if z > 0.0: # the south wall leaves room for the gate
			for s: float in [-1.0, 1.0]:
				var length := YARD - 2.2 + t / 2.0
				TownBuilder._add_block(_root, Vector3(length, WALL_H, t), Vector3(s * (2.2 + length / 2.0), WALL_H / 2.0, z), COLOR_WALL)
		else:
			TownBuilder._add_block(_root, Vector3(full, WALL_H, t), Vector3(0, WALL_H / 2.0, z), COLOR_WALL)
	for x: float in [-YARD, YARD]:
		TownBuilder._add_block(_root, Vector3(t, WALL_H, full), Vector3(x, WALL_H / 2.0, 0), COLOR_WALL)
	for corner: Vector3 in [Vector3(-YARD, 0, -YARD), Vector3(YARD, 0, -YARD), Vector3(-YARD, 0, YARD), Vector3(YARD, 0, YARD)]:
		TownBuilder._add_block(_root, Vector3(1.6, WALL_H + 1.2, 1.6), corner + Vector3(0, (WALL_H + 1.2) / 2.0, 0), COLOR_WALL.darkened(0.15))


## A board in front of an empty lot (opens the guild window).
func _add_board(id: StringName, door: Vector3, front: Vector3, text: String) -> void:
	var side := Vector3(-front.z, 0, front.x)
	var mid := door - front * 1.3
	var size := side.abs() * 2.2 + front.abs() * 0.3
	var board := StationView.new()
	board.setup(id, door, Color("c8a46a"), Rect2(Vector2(mid.x - size.x / 2.0, mid.z - size.z / 2.0), Vector2(size.x, size.z)), 1.8, true, text)
	_root.add_child(board)


## Whether the player can stand at world point `pos`: inside the walls, not in a building.
func is_walkable(pos: Vector3) -> bool:
	var p := Vector2(pos.x - origin.x, pos.z - origin.z)
	if absf(p.x) > YARD - 1.0 or absf(p.y) > YARD - 1.0:
		return false
	for r in _blocked:
		if r.grow(0.5).has_point(p):
			return false
	return true
