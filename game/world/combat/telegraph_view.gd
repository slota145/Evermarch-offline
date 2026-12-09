class_name TelegraphView
extends Node3D
## Ground marker of an area attack: outline plus a fill that grows until the hit
## lands (circle, cone or line). Also used as the aim indicator while dragging a
## skill button (`duration` 0 = stays until freed, no fill animation).

const ENEMY := Color(1.0, 0.35, 0.2)
const FRIEND := Color(0.35, 0.65, 1.0)

var duration: float = 1.0
var _fill: MeshInstance3D
var _elapsed: float = 0.0
var _is_rect: bool = false
var _shape: StringName = &"circle"
## Optional: returns [origin, dir] each frame so a body-cast telegraph follows its caster.
var follow: Callable


## `e`: combat telegraph event (shape, origin, point, dir, radius, reach, angle, width, duration, team).
func setup(e: Dictionary) -> void:
	duration = float(e.get("duration", 0.0))
	var color := FRIEND if e.get("team", &"player") == &"player" else ENEMY
	var shape := StringName(str(e.get("shape", "circle")))
	_shape = shape
	var dir: Vector3 = e.get("dir", Vector3(0, 0, -1))
	var outline: Mesh
	var fill: Mesh
	match shape:
		&"cone":
			position = e["origin"]
			outline = _fan(float(e["reach"]), float(e["angle"]))
			fill = _fan(float(e["reach"]), float(e["angle"]))
			rotation.y = atan2(-dir.x, -dir.z)
		&"line":
			position = e["origin"]
			outline = _rect(float(e["reach"]), float(e["width"]))
			fill = _rect(float(e["reach"]), float(e["width"]))
			rotation.y = atan2(-dir.x, -dir.z)
		_:
			position = e["point"] if shape == &"circle" else e["origin"]
			var r := float(e["radius"]) if float(e.get("radius", 0.0)) > 0.0 else 1.2
			outline = _disc(r)
			fill = _disc(r)
	position.y = Ground.height(position.x, position.z) + 0.06
	var o := MeshInstance3D.new()
	o.mesh = outline
	o.material_override = _mat(color, 0.22)
	add_child(o)
	if duration > 0.0:
		_fill = MeshInstance3D.new()
		_fill.mesh = fill
		_fill.material_override = _mat(color, 0.4)
		_fill.position.y = 0.01
		_fill.scale = Vector3(0.01, 1, 0.01) if shape != &"line" else Vector3(1, 1, 0.01)
		add_child(_fill)


## Moves an aim indicator (shape kept): circle at `point`, cone/line from `origin` along `dir`.
func place(origin: Vector3, point: Vector3, dir: Vector3) -> void:
	if _shape == &"cone" or _shape == &"line":
		position = Ground.at(origin, 0.06)
		if dir.length_squared() > 0.0:
			rotation.y = atan2(-dir.x, -dir.z)
	elif _shape == &"circle":
		position = Ground.at(point, 0.06)
	else:
		position = Ground.at(origin, 0.06)


func _process(delta: float) -> void:
	if duration <= 0.0:
		return
	if follow.is_valid():
		var f: Array = follow.call()
		if f.size() == 2:
			place(f[0], f[0], f[1])
	_elapsed += delta * GameClock.time_scale
	var k := clampf(_elapsed / duration, 0.01, 1.0)
	if _fill:
		_fill.scale = Vector3(1, 1, k) if _is_rect else Vector3(k, 1, k)
	if _elapsed >= duration + 0.1:
		queue_free()


## Keeps the telegraph shader (and its pipelines) alive between telegraphs
## (SkillFx's prewarm draws it once; see SkillFx.keep_material).
static var _shader_keep: StandardMaterial3D


static func keep_material() -> StandardMaterial3D:
	if _shader_keep == null:
		_shader_keep = _make_mat(Color.WHITE, 0.01)
	return _shader_keep


func _mat(color: Color, alpha: float) -> StandardMaterial3D:
	return _make_mat(color, alpha)


static func _make_mat(color: Color, alpha: float) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_color = Color(color, alpha)
	m.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.no_depth_test = true # stays visible on slopes
	return m


static var _fan_cache: Dictionary[Vector2, ArrayMesh] = {}


## Flat disc (fan) in the XZ plane, pointing -Z; full circle for angle 360 (shared mesh).
func _fan(radius: float, angle_deg: float) -> ArrayMesh:
	var key := Vector2(radius, angle_deg)
	if not _fan_cache.has(key):
		if _fan_cache.size() > 256:
			_fan_cache.clear()
		_fan_cache[key] = _build_fan(radius, angle_deg)
	return _fan_cache[key]


static func _build_fan(radius: float, angle_deg: float) -> ArrayMesh:
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var steps := maxi(8, int(angle_deg / 8.0))
	var half := deg_to_rad(angle_deg) / 2.0
	for i in steps:
		var a0 := -half + 2.0 * half * i / steps
		var a1 := -half + 2.0 * half * (i + 1) / steps
		st.add_vertex(Vector3.ZERO)
		st.add_vertex(Vector3(sin(a0), 0, -cos(a0)) * radius)
		st.add_vertex(Vector3(sin(a1), 0, -cos(a1)) * radius)
	return st.commit()


func _disc(radius: float) -> ArrayMesh:
	return _fan(radius, 360.0)


## Rectangle from the origin along -Z (length) with `width`.
func _rect(length: float, width: float) -> ArrayMesh:
	_is_rect = true
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var w := width / 2.0
	var a := Vector3(-w, 0, 0)
	var b := Vector3(w, 0, 0)
	var c := Vector3(w, 0, -length)
	var d := Vector3(-w, 0, -length)
	for v in [a, b, c, a, c, d]:
		st.add_vertex(v)
	return st.commit()
