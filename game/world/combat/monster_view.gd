class_name MonsterView
extends StaticBody3D
## Monster with name, health bar and a target ring: an animated model when the
## shape has one (data/visuals.json "monster_models"), else a greybox box / capsule.
## Pure presentation: follows its Combatant from the simulation.

const BAR_WIDTH := 1.2
## How long a dead animal with a death clip stays lying before it disappears.
const CORPSE_SECONDS := 6.0

var unit: Combatant
var def: MonsterDef
var tier: int = 1
var selected: bool = false:
	set(v):
		selected = v
		if _ring:
			_ring.visible = v and _dead_for < 0.0

var _body: Node3D
var _hp_back: MeshInstance3D
var _hp_fill: MeshInstance3D
var _shown_ratio: float = 1.0
var _label: Label3D
var _ring: MeshInstance3D
var _hit_flash: float = 0.0
var _flashing: bool = false
var _mat: StandardMaterial3D
## First material of each kind stays referenced for the whole game: Godot drops
## a shader's compiled pipelines with its last material, and recompiling them
## when the next monster shows up stuttered on phones.
static var _keep: Dictionary[String, Material] = {}
## {shape: {models: [file under res://assets/animals/], scale, anims: {idle, walk,
## run, attack, hit, death}}}; set by GameWorld from data/visuals.json.
static var models: Dictionary = {}
const MODEL_ROOT := "res://assets/animals/"

static var _scenes: Dictionary[String, PackedScene] = {}
## Where the player stands (CombatViews sets it every frame): a standing animal that
## has it within its alert range plays the alert clip and turns to watch.
static var watch: Vector3 = Vector3.INF

var _anim: AnimationPlayer
var _anims: Dictionary = {}
var _model_meshes: Array[MeshInstance3D] = []
var _last_pos: Vector3
var _speed: float = 0.0
var _hit_anim: float = 0.0
var _swing_anim: float = 0.0
var _special_anim: float = 0.0
var _was_casting: bool = false
var _special_strike: float = 0.0
var _alert_range: float = 0.0
var _alert: bool = false
var _idle_extra: Array = []
var _extra_in: float = 6.0
var _extra_anim: float = 0.0
## Its carcass still waits for a skinning knife (CombatViews sets it): the body keeps lying.
var skinnable: bool = false
## Seconds the skinned / rotted body has been sinking into the ground.
var _sink: float = 0.0
## Seconds since it died while this view watched (-1: alive, or was dead from the start).
var _dead_for: float = -1.0
var _seen_alive: bool = false


static func _hold(kind: String, m: Material) -> void:
	if not _keep.has(kind):
		_keep[kind] = m


func setup(u: Combatant, d: MonsterDef, t: int) -> void:
	unit = u
	def = d
	tier = t
	collision_layer = PhysicsLayers.MONSTER
	collision_mask = 0
	var s := 1.0 + 0.12 * (t - 1)
	_body = Node3D.new()
	_body.scale = Vector3.ONE * s
	add_child(_body)
	_mat = StandardMaterial3D.new()
	_mat.albedo_color = d.color.darkened(minf(0.5, 0.1 * (t - 1)))
	# Emission always on (black = no glow): toggling it would switch to another
	# shader and compile it on the first hit.
	_mat.emission_enabled = true
	_mat.emission = Color.BLACK
	_hold("body", _mat)
	var height := 1.0
	if models.has(String(d.shape)):
		height = _add_model(models[String(d.shape)], u)
	else:
		height = _add_greybox(d)
	var col := CollisionShape3D.new()
	var shape := CylinderShape3D.new()
	shape.radius = 0.7 * s
	shape.height = height * s + 0.4
	col.shape = shape
	col.position.y = shape.height / 2.0
	add_child(col)
	var top := height * s + 0.5
	_label = Label3D.new()
	_label.text = "%s T%d" % [tr(d.name_key()), t]
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 40
	_label.pixel_size = 0.01
	_label.outline_size = 8
	_label.modulate = Color("d8e8b0") if d.flee else Color("ffb0a0")
	_label.position.y = top + 0.3
	_label.visibility_range_end = 35.0
	add_child(_label)
	_hp_back = _bar(Color(0.1, 0.1, 0.1, 0.8), top, 0.0)
	_hp_fill = _bar(Color("d04030"), top, 0.001)
	_ring = MeshInstance3D.new()
	var ring := TorusMesh.new()
	ring.inner_radius = 0.75 * s
	ring.outer_radius = 0.9 * s
	var rm := StandardMaterial3D.new()
	rm.albedo_color = Color("ffd36a")
	rm.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	ring.material = rm
	_hold("ring", rm)
	_ring.mesh = ring
	_ring.position.y = 0.05
	_ring.visible = false
	add_child(_ring)


func _bar(color: Color, y: float, z_offset: float) -> MeshInstance3D:
	var q := QuadMesh.new()
	q.size = Vector2(BAR_WIDTH, 0.12)
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.billboard_mode = BaseMaterial3D.BILLBOARD_ENABLED
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.render_priority = 1 if z_offset > 0.0 else 0
	m.no_depth_test = true
	q.material = m
	_hold("bar%d" % m.render_priority, m)
	var mi := MeshInstance3D.new()
	mi.mesh = q
	mi.position.y = y
	add_child(mi)
	return mi


func flash() -> void:
	_hit_flash = 0.15
	_hit_anim = 0.35


## The monster used a skill: its attack clip plays once, also for blows without a cast time.
func swing() -> void:
	if _anim == null:
		return
	var clip := str(_anims.get("attack", ""))
	if _anim.has_animation(clip):
		_swing_anim = _anim.get_animation(clip).length


## A skill with a cast time starts: the special clip (wind-up, blow, recovery) plays once,
## at the speed that lands its blow (`special_strike` seconds into the clip) when the cast ends.
func _start_special(cast_left: float) -> void:
	var clip := str(_anims.get("special", ""))
	if clip == "" or _special_strike <= 0.0 or not _anim.has_animation(clip):
		return
	var rate := _special_strike / cast_left
	_special_anim = _anim.get_animation(clip).length / rate
	_anim.play(clip, 0.1, rate)
	_anim.seek(0.0)


static func _flash_overlay() -> Material:
	if not _keep.has("flash"):
		var m := StandardMaterial3D.new()
		m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
		m.albedo_color = Color(1, 0.35, 0.25, 0.45)
		m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
		_keep["flash"] = m
	return _keep["flash"]


## Idle / walk / run by how fast the view moves; attack while casting; a short
## flinch when hit.
func _animate(delta: float) -> void:
	var moved := Vector2(unit.position.x - _last_pos.x, unit.position.z - _last_pos.z).length()
	_last_pos = unit.position
	if delta > 0.0:
		_speed = lerpf(_speed, moved / delta, minf(1.0, delta * 6.0))
	_hit_anim -= delta
	_swing_anim -= delta
	_special_anim -= delta
	var cast_left := unit.casting_until - GameClock.sim_time
	if cast_left > 0.0 and not _was_casting:
		_start_special(cast_left)
	_was_casting = cast_left > 0.0
	if _special_anim > 0.0:
		pass
	elif cast_left > 0.0 or _swing_anim > 0.0:
		_play("attack", 0.1)
	elif _hit_anim > 0.0 and _speed < 0.5:
		_play("hit", 0.1)
	elif _speed > 3.2:
		_play("run")
	elif _speed > 0.3:
		_play("walk")
	else:
		_idle(delta)
		return
	_alert = false
	_extra_anim = 0.0


## Standing: alert while the player is near, otherwise the idle loop with one of the
## extra clips (grazing, a howl...) played once every now and then.
func _idle(delta: float) -> void:
	var d := Vector2(unit.position.x - watch.x, unit.position.z - watch.z).length()
	_alert = _alert_range > 0.0 and d < _alert_range + (1.5 if _alert else 0.0)
	if _alert:
		_extra_anim = 0.0
		_play("alert", 0.35)
		return
	if _extra_anim > 0.0:
		_extra_anim -= delta
		return
	_extra_in -= delta
	if _extra_in <= 0.0 and not _idle_extra.is_empty():
		_extra_in = randf_range(8.0, 20.0)
		var clip := str(_idle_extra.pick_random())
		if _anim.has_animation(clip):
			_extra_anim = _anim.get_animation(clip).length
			_anim.play(clip, 0.3)
			return
	_play("idle", 0.3)


func refresh(delta: float) -> void:
	if not unit.alive:
		_lie_dead(delta)
		return
	if _dead_for >= 0.0 or not visible:
		_dead_for = -1.0
		visible = true
		_label.visible = true
		collision_layer = PhysicsLayers.MONSTER
		position = Ground.at(unit.position)
		_play("idle", 0.0)
	_seen_alive = true
	var p := Ground.at(unit.position)
	position = position.lerp(p, minf(1.0, delta * 15.0)) if position.distance_to(p) < 4.0 else p
	var f := unit.facing
	if _alert:
		f = Vector3(watch.x - unit.position.x, 0.0, watch.z - unit.position.z)
	if f.length_squared() > 0.0:
		rotation.y = lerp_angle(rotation.y, atan2(-f.x, -f.z), minf(1.0, delta * (4.0 if _alert else 10.0)))
	var ratio := unit.hp_ratio()
	var show_bar := ratio < 0.999 or selected
	_hp_back.visible = show_bar
	_hp_fill.visible = show_bar
	if show_bar and absf(ratio - _shown_ratio) > 0.002:
		# Billboard materials ignore node scale: resize the quad itself, anchored left.
		_shown_ratio = ratio
		var q := _hp_fill.mesh as QuadMesh
		q.size.x = maxf(0.001, BAR_WIDTH * ratio)
		q.center_offset.x = -BAR_WIDTH * 0.5 * (1.0 - ratio)
	_hit_flash -= delta
	if (_hit_flash > 0.0) != _flashing:
		_flashing = _hit_flash > 0.0
		_mat.emission = Color(1, 0.4, 0.3) if _flashing else Color.BLACK
		for mi in _model_meshes:
			mi.material_overlay = _flash_overlay() if _flashing else null
	if _anim:
		_animate(delta)
	# Casting a special: crouch a bit (windup).
	if _anim:
		return
	_body.scale.y = (1.0 + 0.12 * (tier - 1)) * (0.85 if unit.casting_until > GameClock.sim_time else 1.0)


## Dead: a model with a death clip falls and lies for CORPSE_SECONDS, or as long as its
## carcass waits to be skinned, then sinks into the ground (no bars, no name, cannot be
## picked: the CarcassView is tapped instead); the others vanish at once.
func _lie_dead(delta: float) -> void:
	var has_death := _anim != null and _anim.has_animation(str(_anims.get("death", "")))
	if not _seen_alive and skinnable and has_death and _dead_for < 0.0:
		# Came into view already dead: lying where it fell, the fall already over.
		visible = true
		_seen_alive = true
		position = Ground.at(unit.position)
		_lie_dead(0.0)
		_anim.seek(_anim.current_animation_length, true)
		return
	if not visible:
		return
	if not _seen_alive or not has_death:
		visible = false
		return
	if _dead_for < 0.0:
		_sink = 0.0
		_dead_for = 0.0
		_label.visible = false
		_hp_back.visible = false
		_hp_fill.visible = false
		_ring.visible = false
		collision_layer = 0
		_flashing = false
		for mi in _model_meshes:
			mi.material_overlay = null
		_anim.play(str(_anims["death"]), 0.1)
	_dead_for += delta
	if _dead_for > CORPSE_SECONDS and not skinnable:
		_sink += delta
		position.y -= delta * 0.5
		if _sink > 1.6:
			visible = false


func _add_greybox(d: MonsterDef) -> float:
	var mesh: Mesh
	var height := 1.0
	match d.shape:
		&"wolf":
			var b := BoxMesh.new()
			b.size = Vector3(0.55, 0.6, 1.2)
			mesh = b
			height = 0.6
		&"boar":
			var b := BoxMesh.new()
			b.size = Vector3(0.85, 0.8, 1.35)
			mesh = b
			height = 0.8
		&"bear":
			var b := BoxMesh.new()
			b.size = Vector3(1.1, 1.1, 1.8)
			mesh = b
			height = 1.1
		&"deer":
			var b := BoxMesh.new()
			b.size = Vector3(0.45, 0.7, 1.15)
			mesh = b
			height = 1.15
		_:
			var c := CapsuleMesh.new()
			c.radius = 0.38
			c.height = 1.75
			mesh = c
			height = 1.75
	mesh.surface_set_material(0, _mat)
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position.y = height / 2.0
	_body.add_child(mi)
	var head := MeshInstance3D.new() # facing marker
	var hb := BoxMesh.new()
	hb.size = Vector3(0.3, 0.25, 0.3)
	var hm := StandardMaterial3D.new()
	hm.albedo_color = Color("e8d8b0") if d.shape != &"bandit" else Color("3a2a22")
	hb.material = hm
	_hold("head", hm)
	head.mesh = hb
	head.position = Vector3(0, height * 0.8, -0.55 if d.shape != &"bandit" else -0.3)
	_body.add_child(head)
	return height


## Animated model (first MeshInstance3D surfaces get the hit flash overlay).
## Returns its height for the bars and the collision shape.
func _add_model(m: Dictionary, u: Combatant) -> float:
	var files: Array = m.get("models", [])
	var scene := _scene(str(files[absi(hash(u.id)) % files.size()]))
	var model := scene.instantiate() as Node3D
	model.scale = Vector3.ONE * float(m.get("scale", 1.0))
	model.rotation.y = PI # models look along +Z, views along -Z
	_body.add_child(model)
	if m.has("outfit"):
		_dress(model, m["outfit"], u.id)
	_find(model)
	if bool(m.get("vertex_colors", false)):
		for mi in _model_meshes:
			var armor := m.has("armor_tint") and Outfit.is_armor(mi.name)
			if bool(m.get("character", false)):
				mi.material_override = CharacterModel.paint_of(mi.name, str(m.get("armor_tint", "")))
			else:
				mi.material_override = _painted(str(m.get("armor_tint" if armor else "tint", "")))
	var held: Array = m.get("held", [])
	if not held.is_empty(): # a weapon in the right fist of the player's model (CharacterModel.PLACES)
		var sk := model.find_children("*", "Skeleton3D", true, false)
		var mi := CharacterModel.attach(sk[0] as Skeleton3D, CharacterModel.HAND) if not sk.is_empty() else null
		if mi:
			mi.mesh = CharacterModel.item_mesh(Outfit.weapon_node(StringName(str(held[absi(hash(u.id)) % held.size()])), tier))
	_anims = m.get("anims", {})
	_special_strike = float(m.get("special_strike", 0.0))
	_idle_extra = m.get("idle_extra", [])
	_alert_range = float(m.get("alert_range", 0.0)) if _anims.has("alert") else 0.0
	_extra_in = randf_range(3.0, 15.0)
	_last_pos = u.position
	_play("idle")
	var aabb := AABB()
	for mi in _model_meshes:
		aabb = aabb.merge(mi.get_aabb())
	return clampf(aabb.size.y * float(m.get("scale", 1.0)), 0.6, 2.5)


## A model made of named pieces (the goblin): keeps the pieces every monster
## shows plus one choice per slot, drawn from the monster's own id so that it
## looks the same every time it is shown.
static func _dress(model: Node3D, outfit: Dictionary, id: Variant) -> void:
	var worn: Dictionary[String, bool] = {}
	for n: Variant in outfit.get("always", []):
		worn[str(n)] = true
	var rng := RandomNumberGenerator.new()
	rng.seed = hash(id)
	var slots: Dictionary = outfit.get("slots", {})
	for slot: String in slots:
		var choices: Array = slots[slot]
		if choices.is_empty():
			continue
		for n: Variant in choices[rng.randi() % choices.size()]:
			worn[str(n)] = true
	for piece in model.find_children("*", "MeshInstance3D", true, false):
		if not worn.has(String(piece.name)):
			piece.get_parent().remove_child(piece)
			piece.free()


## One material for all models painted in vertex colours (tools/models/gen_animals.py).
## tint: a colour the whole model is multiplied by (a pale model burns out in the game's sun).
static func _painted(tint: String = "") -> Material:
	var key := "painted" + tint
	if not _keep.has(key):
		var m := StandardMaterial3D.new()
		m.vertex_color_use_as_albedo = true
		m.roughness = 0.95
		if tint != "":
			m.albedo_color = Color(tint)
		_keep[key] = m
	return _keep[key]


## Loads every animal model once at the start (loading one when the first
## monster of a kind comes into view stuttered).
static func preload_models() -> void:
	for shape: String in models:
		for f: Variant in (models[shape] as Dictionary).get("models", []):
			_scene(str(f))


static func _scene(file: String) -> PackedScene:
	if not _scenes.has(file):
		_scenes[file] = load((MODEL_ROOT + file).simplify_path())
	return _scenes[file]


func _find(n: Node) -> void:
	if n is AnimationPlayer and _anim == null:
		_anim = n
	if n is MeshInstance3D:
		_model_meshes.append(n)
	for c in n.get_children():
		_find(c)


func _play(kind: String, blend: float = 0.2) -> void:
	if _anim == null:
		return
	var clip := str(_anims.get(kind, ""))
	if clip == "" or not _anim.has_animation(clip):
		return
	if _anim.current_animation != clip:
		var a := _anim.get_animation(clip)
		if kind in ["idle", "walk", "run", "alert"] and a.loop_mode == Animation.LOOP_NONE:
			a.loop_mode = Animation.LOOP_LINEAR # imported clips don't loop
		_anim.play(clip, blend)
