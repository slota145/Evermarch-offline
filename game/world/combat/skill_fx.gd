class_name SkillFx
extends Node3D
## Visual effects of combat (presentation only, driven by CombatSystem events and
## Combatant state):
## - skills (combat.json "fx"): slash arcs, projectiles (arrows, orbs), bursts and
##   rings, beams, auras, dash trails; during casts falling meteors / arrow rain;
## - hit sparks, heals, deaths;
## - status markers on units: stun stars, slow ring, burning/bleeding, shield
##   bubble, healing over time, buffs.
## Quality (Settings fx_quality): "low" drops particles, keeps meshes and markers.

const VIEW_RADIUS := 45.0
const CHEST := 1.0
const PHYS_SPARK := Color("fff0c8")
const MAGIC_SPARK := Color("d0a0ff")

var world: WorldState
var views: CombatViews
## Last resolved skill per unit (dash trails take its colour).
var _last_skill: Dictionary[StringName, StringName] = {}
var _markers: Dictionary[StringName, StatusMarker] = {}


func bind(w: WorldState, v: CombatViews) -> void:
	world = w
	views = v
	world.combat.event.connect(_on_event)
	get_tree().create_timer(0.3, false).timeout.connect(_prewarm)


## Plays every kind of effect once, hidden under the ground next to the player:
## the GPU prepares their shaders now instead of stuttering on the first cast.
func _prewarm() -> void:
	if views == null or views.focus == null:
		return
	var p := views.focus.global_position + Vector3(0, -30.0, 0)
	var c := Color(1, 0.5, 0.2)
	_burst(p, 2.0, c, 1.0)
	_spark(p, c, 1.0)
	_heal(p)
	_death(p)
	_slash(p, Vector3(0, 0, -1), 2.0, 120.0, c)
	_beam(p, Vector3(0, 0, -1), 4.0, 1.0, c)
	_trail(p, p + Vector3(2, 0, 0), c)
	_projectile_to(p, p + Vector3(3, 0, 0), {}, c, 1.0)
	var orb := _sphere(0.45, c, 1.0)
	orb.material_override = keep_material()
	var parts := _particles(c, 8, 0.5, Vector3(0, 1, 0), 2.0, 0.25, false)
	(parts.mesh as BoxMesh).material = keep_material()
	orb.add_child(parts)
	orb.position = to_local(p)
	add_child(orb)
	get_tree().create_timer(0.6, false).timeout.connect(orb.queue_free)
	# A monster with health bar and target ring (their materials stay, see MonsterView._keep).
	if not world.data.monsters.is_empty():
		var u := Combatant.new()
		u.position = p
		u.hp = u.max_hp * 0.5
		var mv := MonsterView.new()
		mv.setup(u, world.data.monsters.values()[0], 1)
		mv.selected = true
		views.add_child(mv)
		mv.global_position = p
		for bar_mi: MeshInstance3D in [mv._hp_back, mv._hp_fill]:
			bar_mi.visible = true # bars ignore depth: almost transparent here
			((bar_mi.mesh as QuadMesh).material as StandardMaterial3D).albedo_color.a = 0.01
		get_tree().create_timer(0.6, false).timeout.connect(mv.queue_free)
	# Status markers (all kinds at once), under the ground as well.
	var marker := StatusMarker.new()
	marker.position = to_local(p)
	add_child(marker)
	marker.show_state({"stun": true, "slow": true, "bleed": true, "burn": true, "hot": true, "shield": true, "buff": true}, _high())
	get_tree().create_timer(0.6, false).timeout.connect(marker.queue_free)
	# Ground telegraphs and floating texts ignore depth, so they are shrunk to a
	# dot / made almost transparent. Texts also rasterize their glyphs now.
	for team: StringName in [&"player", &"monster"]:
		var tv := TelegraphView.new()
		views.add_child(tv)
		tv.setup({"shape": &"circle", "point": p, "radius": 1.0, "duration": 0.3, "team": team})
		tv.scale = Vector3.ONE * 0.001
		(tv.get_child(0) as MeshInstance3D).material_override = TelegraphView.keep_material()
	var digits := "-0123456789 ()+"
	for key in ["FX_STUN", "FX_SLOW", "FX_SHIELD", "FX_BUFF"]:
		digits += " " + tr(key)
	FloatingText.spawn(views, p, digits, Color(1, 1, 1, 0.01))
	var ft: Label3D = views.get_child(views.get_child_count() - 1)
	ft.outline_modulate = Color(0, 0, 0, 0.01)
	var bar := Label3D.new()
	bar.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	bar.font_size = 40
	bar.pixel_size = 0.01
	bar.outline_size = 6
	bar.text = "■□"
	views.add_child(bar)
	bar.global_position = p
	# Both label styles stay (almost invisible) for the whole game, so their
	# shaders are never freed and recompiled (see _shader_keep).
	bar.modulate = Color(1, 1, 1, 0.01)
	bar.outline_modulate = Color(0, 0, 0, 0.01)
	var keep := Label3D.new()
	keep.text = "0"
	keep.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	keep.no_depth_test = true
	keep.font_size = 48
	keep.pixel_size = 0.012
	keep.outline_size = 10
	keep.modulate = Color(1, 1, 1, 0.01)
	keep.outline_modulate = Color(0, 0, 0, 0.01)
	views.add_child(keep)
	keep.global_position = p
	# Agent name tags: rasterize their glyphs now (a crowd in town would do it in one frame).
	var glyphs := {}
	for n: Variant in world.data.agents.get("names", []):
		for ch in str(n):
			glyphs[ch] = true
	var names := Label3D.new()
	names.text = "★☠ " + "".join(PackedStringArray(glyphs.keys())) + " " + "".join(PackedStringArray(glyphs.keys())).to_upper()
	names.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	names.font_size = 48
	names.pixel_size = 0.01
	names.outline_size = 8
	names.modulate = Color(1, 1, 1, 0.01)
	names.outline_modulate = Color(0, 0, 0, 0.01)
	views.add_child(names)
	names.global_position = p
	get_tree().create_timer(0.6).timeout.connect(names.queue_free)


func _high() -> bool:
	return Settings.data.fx_quality == "high"


func _near(p: Vector3) -> bool:
	var f := views.focus.global_position
	return Vector2(p.x - f.x, p.z - f.z).length() <= VIEW_RADIUS


func _pos(id: StringName) -> Vector3:
	return Ground.at(views.pos_of(id))


func _on_event(e: Dictionary) -> void:
	var p0 := Perf.now()
	_handle(e)
	Perf.add("efekty: " + str(e["type"]), p0)


func _handle(e: Dictionary) -> void:
	match str(e["type"]):
		"hit":
			_skill(e)
		"telegraph":
			_pre(e)
		"damage":
			if int(e["amount"]) > 0 or int(e["absorbed"]) > 0:
				var p := _pos(e["id"])
				if _near(p):
					_spark(p + Vector3(0, CHEST, 0), PHYS_SPARK if e["kind"] == "phys" else MAGIC_SPARK, 1.0 if e["direct"] else 0.5)
		"heal":
			if int(e["amount"]) > 0:
				var p := _pos(e["id"])
				if _near(p):
					_heal(p)
		"death":
			var p := _pos(e["id"])
			if _near(p):
				_death(p)
		"dash":
			var from: Vector3 = e.get("from", e["to"])
			if _near(from):
				var sk: SkillDef = world.data.skills.get(_last_skill.get(e["id"], &""))
				_trail(Ground.at(from), Ground.at(e["to"]), _color(sk.fx if sk else {}, Color("d0dcff")))


# --- Skills ---------------------------------------------------------------------

func _color(fx: Dictionary, default: Color) -> Color:
	return Color.from_string(str(fx.get("color", "")), default)


func _skill(e: Dictionary) -> void:
	var sk: SkillDef = world.data.skills.get(e["skill"])
	if sk == null or sk.fx.is_empty():
		return
	_last_skill[e["id"]] = sk.id
	var caster := _pos(e["id"])
	if not _near(caster):
		return
	var fx := sk.fx
	var color := _color(fx, Color.WHITE)
	var size := float(fx.get("size", 1.0))
	var dir: Vector3 = e["dir"]
	var targets: Array = e["targets"]
	match str(fx.get("type")):
		"slash":
			var reach := sk.reach if sk.shape == &"cone" else 1.4 * size
			var angle := sk.angle if sk.shape == &"cone" else 120.0
			_slash(caster, dir, reach, angle, color)
		"projectile":
			for tid: StringName in targets:
				_projectile(caster, tid, fx, color, size)
			if targets.is_empty():
				var point: Vector3 = e["point"]
				_projectile_to(caster, Ground.at(point, CHEST), fx, color, size)
		"burst":
			var center: Vector3 = caster if sk.shape == &"self_circle" or sk.shape == &"self" else e["point"]
			var r := sk.radius if sk.radius > 0.0 else 1.5 * size
			_burst(Ground.at(center), r, color, size)
			if bool(fx.get("spin", false)):
				_slash(caster, dir, r, 360.0, color)
		"beam":
			var origin: Vector3 = e["origin"]
			_beam(Ground.at(origin), dir, sk.reach, sk.width, color)
		"aura":
			_aura(e["id"], color, size)
		"dash":
			if bool(fx.get("impact", false)) and not targets.is_empty():
				_spark(_pos(targets[0]) + Vector3(0, CHEST, 0), color, 1.6)
	# Pure self skills (heals, shields, buffs) of other types still get a small aura.
	if sk.shape == &"self" and str(fx.get("type")) != "aura" and str(fx.get("type")) != "dash":
		_aura(e["id"], color, 0.7)


## Effects while a skill is being cast (fall: a meteor drops; rain: arrows fall).
func _pre(e: Dictionary) -> void:
	var sk: SkillDef = world.data.skills.get(e.get("skill", &""))
	if sk == null:
		return
	var point: Vector3 = Ground.at(e["point"])
	if not _near(point):
		return
	var color := _color(sk.fx, Color.WHITE)
	var dur := float(e.get("duration", 0.5))
	match str(sk.fx.get("pre", "")):
		"fall":
			var size := float(sk.fx.get("size", 1.0))
			var orb := _sphere(0.45 * size, color, 1.0)
			add_child(orb)
			orb.position = point + Vector3(3.0, 14.0, -2.0)
			var t := orb.create_tween()
			t.tween_property(orb, "position", point + Vector3(0, 0.3, 0), dur).set_ease(Tween.EASE_IN).set_trans(Tween.TRANS_QUAD)
			t.tween_callback(orb.queue_free)
			if _high():
				orb.add_child(_particles(color, 24, 0.5, Vector3(0, 1, 0), 2.0, 0.25, false))
		"rain":
			var n := 14 if _high() else 6
			for i in n:
				var a := randf() * TAU
				var r := sqrt(randf()) * sk.radius
				var p := Ground.at(Vector3(point.x + cos(a) * r, 0.0, point.z + sin(a) * r))
				var arrow := _box(Vector3(0.05, 0.9, 0.05), color, 1.0)
				add_child(arrow)
				arrow.position = p + Vector3(0, 10.0, 0)
				var t := arrow.create_tween()
				t.tween_interval(dur * randf_range(0.3, 0.8))
				t.tween_property(arrow, "position", p + Vector3(0, 0.4, 0), dur * 0.35).set_ease(Tween.EASE_IN)
				t.tween_callback(arrow.queue_free)


func _slash(at: Vector3, dir: Vector3, reach: float, angle: float, color: Color) -> void:
	var arc := MeshInstance3D.new()
	arc.mesh = _arc_mesh(maxf(0.3, reach * 0.35), reach, angle)
	var mat := _mat(color, 0.95)
	arc.material_override = mat
	arc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(arc)
	arc.position = at + Vector3(0, CHEST * 0.9, 0)
	var yaw := atan2(-dir.x, -dir.z)
	arc.rotation.y = yaw + (0.5 if angle < 300.0 else 0.0)
	arc.scale = Vector3.ONE * 0.7
	var t := arc.create_tween().set_parallel()
	t.tween_property(arc, "rotation:y", yaw - (0.5 if angle < 300.0 else TAU * 0.5), 0.25)
	t.tween_property(arc, "scale", Vector3.ONE, 0.25)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.35).set_ease(Tween.EASE_IN)
	t.chain().tween_callback(arc.queue_free)


func _projectile(from: Vector3, target: StringName, fx: Dictionary, color: Color, size: float) -> void:
	_projectile_to(from, _pos(target) + Vector3(0, CHEST, 0), fx, color, size)


func _projectile_to(from: Vector3, to: Vector3, fx: Dictionary, color: Color, size: float) -> void:
	var start := from + Vector3(0, CHEST * 1.1, 0)
	var dist := start.distance_to(to)
	var dur := clampf(dist / float(fx.get("speed", 25.0)), 0.05, 0.6)
	var node: Node3D
	if str(fx.get("shape", "orb")) == "arrow":
		node = _box(Vector3(0.1, 0.1, 1.0), color, 1.0)
	else:
		node = _sphere(0.22 * size, color, 1.0)
		var glow := _sphere(0.45 * size, color, 0.35)
		node.add_child(glow)
		if _high():
			node.add_child(_particles(color, 16, 0.3, Vector3.ZERO, 0.3, 0.12 * size, false))
	node.position = start
	add_child(node)
	if start.distance_to(to) > 0.01:
		node.look_at_from_position(start, to, Vector3.UP)
	var t := node.create_tween()
	t.tween_property(node, "position", to, dur)
	t.tween_callback(func() -> void:
		_spark(to, color, 0.8 * size)
		node.queue_free())


func _burst(center: Vector3, radius: float, color: Color, size: float) -> void:
	var ring := MeshInstance3D.new()
	ring.mesh = _arc_mesh(radius * 0.8, radius, 360.0)
	var mat := _mat(color, 0.9)
	ring.material_override = mat
	add_child(ring)
	ring.position = center + Vector3(0, 0.08, 0)
	ring.scale = Vector3(0.2, 1, 0.2)
	var flash := MeshInstance3D.new()
	flash.mesh = _arc_mesh(0.0, radius, 360.0)
	var fmat := _mat(color, 0.55)
	flash.material_override = fmat
	add_child(flash)
	flash.position = center + Vector3(0, 0.06, 0)
	var t := ring.create_tween().set_parallel()
	t.tween_property(ring, "scale", Vector3.ONE, 0.25).set_ease(Tween.EASE_OUT)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.6).set_ease(Tween.EASE_IN)
	t.tween_property(fmat, "albedo_color:a", 0.0, 0.45)
	t.chain().tween_callback(func() -> void:
		ring.queue_free()
		flash.queue_free())
	if _high():
		var p := _particles(color, int(20 * size), 0.6, Vector3(0, 1, 0), 4.0 * size, 0.18, true)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
		p.emission_ring_radius = radius * 0.8
		p.emission_ring_inner_radius = 0.0
		p.emission_ring_height = 0.1
		p.emission_ring_axis = Vector3.UP
		_one_shot(p, center + Vector3(0, 0.2, 0))


func _beam(origin: Vector3, dir: Vector3, reach: float, width: float, color: Color) -> void:
	var beam := _box(Vector3(width * 0.7, 0.5, reach), color, 0.7)
	add_child(beam)
	beam.position = origin + dir * reach * 0.5 + Vector3(0, 0.3, 0)
	beam.rotation.y = atan2(-dir.x, -dir.z)
	var mat: StandardMaterial3D = beam.material_override
	var t := beam.create_tween().set_parallel()
	t.tween_property(beam, "scale:y", 2.0, 0.3)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.5).set_ease(Tween.EASE_IN)
	t.chain().tween_callback(beam.queue_free)
	if _high():
		var p := _particles(color, 26, 0.6, Vector3(0, 1, 0), 3.0, 0.2, true)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_BOX
		p.emission_box_extents = Vector3(width * 0.35, 0.1, reach * 0.5)
		p.rotation.y = beam.rotation.y
		_one_shot(p, beam.position)


func _aura(id: StringName, color: Color, size: float) -> void:
	var at := _pos(id)
	var col := MeshInstance3D.new()
	var cyl := CylinderMesh.new()
	cyl.top_radius = 0.75 * size
	cyl.bottom_radius = 0.75 * size
	cyl.height = 2.0
	cyl.cap_top = false
	cyl.cap_bottom = false
	col.mesh = cyl
	var mat := _mat(color, 0.45)
	col.material_override = mat
	add_child(col)
	col.position = at + Vector3(0, 1.0, 0)
	col.scale = Vector3(0.6, 0.2, 0.6)
	var ring := MeshInstance3D.new()
	ring.mesh = _arc_mesh(0.7 * size, 0.95 * size, 360.0)
	var rmat := _mat(color, 0.8)
	ring.material_override = rmat
	add_child(ring)
	ring.position = at + Vector3(0, 0.08, 0)
	var t := col.create_tween().set_parallel()
	t.tween_property(col, "scale", Vector3.ONE, 0.35).set_ease(Tween.EASE_OUT)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.7)
	t.tween_property(rmat, "albedo_color:a", 0.0, 0.7)
	t.tween_property(ring, "scale", Vector3.ONE * 1.4, 0.7)
	t.chain().tween_callback(func() -> void:
		col.queue_free()
		ring.queue_free())
	if _high():
		var p := _particles(color, int(16 * size), 0.9, Vector3(0, 1, 0), 2.0, 0.1, true)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_RING
		p.emission_ring_radius = 0.7 * size
		p.emission_ring_inner_radius = 0.5 * size
		p.emission_ring_height = 0.1
		p.emission_ring_axis = Vector3.UP
		p.gravity = Vector3(0, 1.5, 0)
		_one_shot(p, at + Vector3(0, 0.2, 0))


func _trail(from: Vector3, to: Vector3, color: Color) -> void:
	var a := Vector3(from.x, CHEST, from.z)
	var b := Vector3(to.x, CHEST, to.z)
	var len := a.distance_to(b)
	if len < 0.2:
		return
	var trail := _box(Vector3(0.5, 1.2, len), color, 0.45)
	add_child(trail)
	trail.position = (a + b) * 0.5
	trail.look_at_from_position(trail.position, b, Vector3.UP)
	var mat: StandardMaterial3D = trail.material_override
	var t := trail.create_tween().set_parallel()
	t.tween_property(trail, "scale:x", 0.1, 0.35)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.35)
	t.chain().tween_callback(trail.queue_free)


func _spark(at: Vector3, color: Color, size: float) -> void:
	if _high():
		_one_shot(_particles(color, int(12 * size) + 3, 0.4, Vector3.ZERO, 4.5, 0.11 * maxf(1.0, size), true), at)
	else:
		var s := _sphere(0.25 * size, color, 0.8)
		add_child(s)
		s.position = at
		var mat: StandardMaterial3D = s.material_override
		var t := s.create_tween().set_parallel()
		t.tween_property(s, "scale", Vector3.ONE * 1.8, 0.15)
		t.tween_property(mat, "albedo_color:a", 0.0, 0.15)
		t.chain().tween_callback(s.queue_free)


func _heal(at: Vector3) -> void:
	var color := Color("7dff8a")
	if _high():
		var p := _particles(color, 10, 0.8, Vector3(0, 1, 0), 1.5, 0.09, true)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.5
		p.gravity = Vector3(0, 2.0, 0)
		_one_shot(p, at + Vector3(0, CHEST, 0))
	else:
		_spark(at + Vector3(0, CHEST, 0), color, 0.8)


func _death(at: Vector3) -> void:
	var color := Color("9a9aa0")
	var puff := _sphere(0.6, color, 0.6)
	add_child(puff)
	puff.position = at + Vector3(0, 0.6, 0)
	var mat: StandardMaterial3D = puff.material_override
	var t := puff.create_tween().set_parallel()
	t.tween_property(puff, "scale", Vector3(2.4, 0.6, 2.4), 0.5)
	t.tween_property(mat, "albedo_color:a", 0.0, 0.5)
	t.chain().tween_callback(puff.queue_free)
	if _high():
		var p := _particles(color, 18, 0.8, Vector3(0, 1, 0), 2.5, 0.16, true)
		p.emission_shape = CPUParticles3D.EMISSION_SHAPE_SPHERE
		p.emission_sphere_radius = 0.5
		_one_shot(p, at + Vector3(0, 0.6, 0))


# --- Status markers -----------------------------------------------------------------

func _process(_delta: float) -> void:
	var p0 := Perf.now()
	_timed_process(_delta)
	Perf.add("znaczniki statusów", p0)


func _timed_process(_delta: float) -> void:
	if world == null:
		return
	var t := world.combat.now
	var seen: Dictionary[StringName, bool] = {}
	var f := views.focus.global_position
	for u: Combatant in world.combat.awake():
		if not u.alive or (u.effects.is_empty() and u.shield <= 0.0):
			continue
		if Vector2(u.position.x - f.x, u.position.z - f.z).length_squared() > VIEW_RADIUS * VIEW_RADIUS * 1.2:
			continue
		var st := StatusMarker.state_of(u, t)
		if st.is_empty():
			continue
		var p := _pos(u.id)
		if not _near(p):
			continue
		seen[u.id] = true
		var m: StatusMarker = _markers.get(u.id)
		if m == null:
			m = StatusMarker.new()
			add_child(m)
			_markers[u.id] = m
		m.position = p
		m.show_state(st, _high())
	for id: StringName in _markers.keys():
		if not seen.has(id):
			_markers[id].queue_free()
			_markers.erase(id)


# --- Helpers -------------------------------------------------------------------------

## Unshaded, see-through material (own instance: effects fade it). Plain alpha
## blending: additive light vanishes on the bright greybox ground.
static func _mat(color: Color, alpha: float) -> StandardMaterial3D:
	var m := _new_mat()
	m.albedo_color = Color(color.r, color.g, color.b, alpha)
	return m


## One effect material stays referenced for the whole game and is drawn by the
## prewarm: Godot drops a shader's compiled pipelines with its last material, so
## otherwise every new effect would compile them again (a stutter on phones).
static var _shader_keep: StandardMaterial3D


static func keep_material() -> StandardMaterial3D:
	if _shader_keep == null:
		_shader_keep = _new_mat()
	return _shader_keep


static func _new_mat() -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.no_depth_test = false
	return m


static func _sphere(radius: float, color: Color, alpha: float) -> MeshInstance3D:
	var s := SphereMesh.new()
	s.radius = radius
	s.height = radius * 2.0
	s.radial_segments = 12
	s.rings = 6
	var m := MeshInstance3D.new()
	m.mesh = s
	m.material_override = _mat(color, alpha)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return m


static func _box(size: Vector3, color: Color, alpha: float) -> MeshInstance3D:
	var b := BoxMesh.new()
	b.size = size
	var m := MeshInstance3D.new()
	m.mesh = b
	m.material_override = _mat(color, alpha)
	m.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	return m


static var _arc_cache: Dictionary[Vector3, ArrayMesh] = {}


## Flat ring sector on the XZ plane (forward = -Z), `angle` in degrees. Shared
## (effects only change their own materials and transforms).
static func _arc_mesh(inner: float, outer: float, angle: float) -> ArrayMesh:
	var key := Vector3(inner, outer, angle)
	if not _arc_cache.has(key):
		if _arc_cache.size() > 256:
			_arc_cache.clear()
		_arc_cache[key] = _build_arc(inner, outer, angle)
	return _arc_cache[key]


static func _build_arc(inner: float, outer: float, angle: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var steps := maxi(6, int(angle / 10.0))
	var half := deg_to_rad(angle) / 2.0
	for i in steps:
		var a0 := -half + deg_to_rad(angle) * i / steps
		var a1 := -half + deg_to_rad(angle) * (i + 1) / steps
		var o0 := Vector3(sin(a0), 0, -cos(a0))
		var o1 := Vector3(sin(a1), 0, -cos(a1))
		st.add_vertex(o0 * inner)
		st.add_vertex(o0 * outer)
		st.add_vertex(o1 * outer)
		st.add_vertex(o0 * inner)
		st.add_vertex(o1 * outer)
		st.add_vertex(o1 * inner)
	return st.commit()


static func _particles(color: Color, amount: int, lifetime: float, direction: Vector3, velocity: float, size: float, one_shot: bool) -> CPUParticles3D:
	var p := CPUParticles3D.new()
	p.amount = maxi(1, amount)
	p.lifetime = lifetime
	p.one_shot = one_shot
	p.explosiveness = 0.9 if one_shot else 0.0
	p.direction = direction if direction != Vector3.ZERO else Vector3.UP
	p.spread = 180.0 if direction == Vector3.ZERO else 35.0
	p.initial_velocity_min = velocity * 0.5
	p.initial_velocity_max = velocity
	p.gravity = Vector3(0, -6.0, 0) if one_shot else Vector3.ZERO
	p.scale_amount_min = 0.6
	p.scale_amount_max = 1.0
	var curve := Curve.new()
	curve.add_point(Vector2(0, 1))
	curve.add_point(Vector2(1, 0))
	p.scale_amount_curve = curve
	var mesh := BoxMesh.new()
	mesh.size = Vector3.ONE * size
	mesh.material = _mat(color, 1.0)
	p.mesh = mesh
	p.local_coords = false
	return p


## Placed before entering the tree: particles emitted on the first frame would
## otherwise start at the world origin.
func _one_shot(p: CPUParticles3D, at: Vector3) -> void:
	p.position = to_local(at)
	add_child(p)
	p.emitting = true
	get_tree().create_timer(p.lifetime + 0.2, false).timeout.connect(p.queue_free)
