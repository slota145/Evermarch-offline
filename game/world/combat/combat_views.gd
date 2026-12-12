class_name CombatViews
extends Node3D
## Presentation of combat: monster views near the player, ground telegraphs,
## damage/heal numbers and effect texts (from CombatSystem events).

const VIEW_RADIUS := 60.0
const SCAN_SECONDS := 0.3
const MAX_NEW_PER_FRAME := 2

var world: WorldState
var focus: Node3D
var views: Dictionary[StringName, MonsterView] = {}
var selected_id: StringName = &""
var _scan_left: float = 0.0


func bind(w: WorldState, player: Node3D) -> void:
	world = w
	focus = player
	world.combat.event.connect(_on_event)


func _process(delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(delta)
	Perf.add("widoki potworów", p0)


func _timed_process(delta: float) -> void:
	if world == null:
		return
	_scan_left -= delta
	if _scan_left <= 0.0:
		_scan_left = SCAN_SECONDS
		_scan()
	MonsterView.watch = focus.global_position
	for v: MonsterView in views.values():
		v.selected = v.unit.id == selected_id
		v.skinnable = not v.unit.alive and not world.carcass_of(v.unit.id).is_empty()
		v.refresh(delta)


## Creates / frees monster views by distance. At most MAX_NEW_PER_FRAME new views
## per frame (a whole camp coming into range at once stuttered on phones); the
## rest follow on the next frames.
func _scan() -> void:
	var c := focus.global_position
	var created := 0
	for m in world.monsters.monsters:
		var u: Combatant = m["unit"]
		var near := Vector2(u.position.x - c.x, u.position.z - c.z).length() <= VIEW_RADIUS
		if near and not views.has(u.id) and created >= MAX_NEW_PER_FRAME:
			_scan_left = 0.0
		elif near and not views.has(u.id):
			created += 1
			var v := MonsterView.new()
			v.setup(u, m["def"], m["tier"])
			add_child(v)
			v.position = Vector3(u.position.x, 0, u.position.z)
			views[u.id] = v
		elif not near and views.has(u.id):
			views[u.id].queue_free()
			views.erase(u.id)


func pos_of(id: StringName) -> Vector3:
	if id == &"player":
		return focus.global_position
	if views.has(id):
		return views[id].global_position
	var u := world.combat.get_unit(id)
	return Ground.at(u.position) if u else Vector3.ZERO


func _on_event(e: Dictionary) -> void:
	var p0 := Perf.now()
	_handle(e)
	Perf.add("widok walki: " + str(e["type"]), p0)


func _handle(e: Dictionary) -> void:
	match str(e["type"]):
		"damage":
			var on_player: bool = e["id"] == &"player"
			var text := "-%d" % e["amount"]
			if int(e["absorbed"]) > 0:
				text += " (%d)" % e["absorbed"]
			var color := Color("ff6a5a") if on_player else (Color("fff3b0") if e["direct"] else Color("ffb070"))
			_float(e["id"], text, color, 1.8)
			if views.has(e["id"]):
				views[e["id"]].flash()
		"cast":
			if views.has(e["id"]):
				views[e["id"]].swing()
		"heal":
			if int(e["amount"]) > 0:
				_float(e["id"], "+%d" % e["amount"], Color("7dff8a"), 2.0)
		"effect":
			var key := "FX_" + str(e["effect"]).to_upper()
			_float(e["id"], tr(key), Color("c8d8ff"), 2.6)
		"telegraph":
			var t := TelegraphView.new()
			add_child(t)
			t.setup(e)
			if e["shape"] in [&"cone", &"line", &"self_circle"]:
				t.follow = _follower(e)
		"death":
			if e["id"] == selected_id:
				selected_id = &""


## Telegraph tracking for skills cast from the body (mirrors CombatSystem._follow_caster).
func _follower(e: Dictionary) -> Callable:
	var caster: StringName = e["id"]
	var target: StringName = e.get("target", &"")
	var aimed: bool = e.get("aimed", false)
	var dir0: Vector3 = e["dir"]
	return func() -> Array:
		var c: Combatant = world.combat.units.get(caster)
		if c == null or not c.alive:
			return []
		var o := Vector3(c.position.x, 0, c.position.z)
		var d := dir0
		var tg: Combatant = world.combat.units.get(target)
		if not aimed and tg and tg.alive:
			var v := Vector3(tg.position.x, 0, tg.position.z) - o
			if v.length() > 0.3:
				d = v.normalized()
		return [o, d]


func _float(id: StringName, text: String, color: Color, height: float) -> void:
	var p := pos_of(id)
	if p.distance_to(focus.global_position) > VIEW_RADIUS:
		return
	FloatingText.spawn(self, p + Vector3(randf_range(-0.3, 0.3), height, 0), text, color)
