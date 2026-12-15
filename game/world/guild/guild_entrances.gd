class_name GuildEntrances
extends Node3D
## The entrances of the guild seats in the world (M11b, greybox gatehouses with the
## guild's tag). Each is a StationView with the id `guild_entrance:<guild id>`; the
## player's own guild stands out in gold.

const COLOR_OWN := Color("c9a24a")
const COLOR_OTHER := Color("6f6a78")
const SIZE := Vector2(3.4, 2.6)

var world: WorldState
var _signature: String = ""


func setup(w: WorldState) -> void:
	world = w
	world.guilds.changed.connect(refresh)
	refresh()


func refresh() -> void:
	var parts := PackedStringArray()
	var own := world.guilds.player_guild()
	for id in GameData.sorted_ids(world.guilds.guilds.keys()):
		var g: Guild = world.guilds.guilds[id]
		if g.has_entrance:
			parts.append("%s %d %d %s %s" % [id, roundi(g.entrance.x * 10.0), roundi(g.entrance.z * 10.0), GuildRegistry.guild_name(g), g == own])
	var sig := "|".join(parts)
	if sig == _signature:
		return
	_signature = sig
	for c in get_children():
		c.queue_free()
	for id in GameData.sorted_ids(world.guilds.guilds.keys()):
		var g: Guild = world.guilds.guilds[id]
		if not g.has_entrance:
			continue
		var door := Ground.at(g.entrance)
		var view := StationView.new()
		view.setup(StringName("guild_entrance:%s" % id), door, COLOR_OWN if g == own else COLOR_OTHER,
			Rect2(g.entrance.x - SIZE.x / 2.0, g.entrance.z - SIZE.y - 0.8, SIZE.x, SIZE.y), 3.4, true,
			"[%s] %s" % [g.tag, GuildRegistry.guild_name(g)])
		add_child(view)
