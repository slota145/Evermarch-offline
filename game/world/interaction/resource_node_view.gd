class_name ResourceNodeView
extends StaticBody3D
## Visual + collider for a ResourceNodeState. Ore has three mining stages: its tier's
## own models from data/visuals.json "node_models" (tools/models/gen_node_ores.py), else
## the tinted assets/models/ore_node.glb (tools/models/gen_ore_node.py); trees use the models of their biome (data/visuals.json "node_models")
## and leave a stump; other shapes are still greybox and shrink to a stump when depleted.

const ORE_MODEL := "res://assets/models/ore_node.glb"
## Seconds for one breath of a pulsing vein glow (mythril).
const GLOW_PULSE_PERIOD := 2.6

## data/visuals.json "node_models": node id or shape -> {biome id or "default" -> decor_models kind}.
static var models: Dictionary = {}

var state: ResourceNodeState
## Biome id where the node stands (picks the look); set before setup().
var biome: String = ""
var _full: Node3D
var _stump: MeshInstance3D
## Ore only: crystals left after the first half of the charges is mined.
var _half: Node3D
## Ore with its own stage models: exactly one of full / half / mined out is shown.
var _staged := false
var _label: Label3D


func setup(node_state: ResourceNodeState) -> void:
	state = node_state
	add_to_group(&"resource_nodes")
	position = Ground.at(state.position)
	collision_layer = PhysicsLayers.WORLD | PhysicsLayers.RESOURCE_NODE
	var def := state.def
	# Higher tiers: darker, larger.
	var k := 0.25 - 0.12 * def.tier
	var color := def.color.lightened(k) if k >= 0.0 else def.color.darkened(minf(0.6, -k))
	var s := 0.9 + 0.1 * def.tier
	_full = Node3D.new()
	add_child(_full)
	var col_size: Vector3
	var staged := _build_staged_model(def) if def.shape in [&"ore", &"fiber", &"herb", &"rock"] else Vector3.ZERO
	match def.shape:
		_ when staged != Vector3.ZERO: # a model of its own with harvest stages
			col_size = staged
		&"tree" when _build_tree(def):
			col_size = Vector3(0.9, 3.0, 0.9) * (0.8 + 0.07 * def.tier)
		&"tree":
			var h := 3.0 + 0.7 * def.tier
			_add_box(_full, Vector3(0.7, h, 0.7) * Vector3(s, 1, s), Vector3(0, h / 2, 0), color.darkened(0.3))
			_add_box(_full, Vector3(2.2, 1.6, 2.2) * s, Vector3(0, h, 0), color)
			col_size = Vector3(0.9, h, 0.9) * Vector3(s, 1, s)
		&"ore":
			col_size = _build_ore(def)
		&"fiber": # a tuft of tall stalks
			for o: Vector3 in [Vector3(0, 0, 0), Vector3(0.35, 0, 0.2), Vector3(-0.3, 0, 0.25), Vector3(0.1, 0, -0.35), Vector3(-0.25, 0, -0.2)]:
				var h := (1.3 + 0.3 * absf(o.x + o.z)) * s
				_add_box(_full, Vector3(0.22, h, 0.22), o * s * 1.4 + Vector3(0, h / 2, 0), color)
				_add_box(_full, Vector3(0.38, 0.4, 0.38), o * s * 1.4 + Vector3(0, h, 0), color.lightened(0.3))
			col_size = Vector3(1.4, 1.5, 1.4) * s
		&"herb": # a low bush with flowers
			_add_box(_full, Vector3(1.4, 0.7, 1.4) * s, Vector3(0, 0.35 * s, 0), color)
			for o: Vector3 in [Vector3(0.4, 0.75, 0.3), Vector3(-0.35, 0.7, -0.4), Vector3(-0.15, 0.8, 0.4), Vector3(0.3, 0.72, -0.35)]:
				_add_box(_full, Vector3(0.3, 0.3, 0.3) * s, o * s, Color("d070c0").darkened(0.08 * def.tier))
			col_size = Vector3(1.4, 0.9, 1.4) * s
		_:
			_add_box(_full, Vector3(1.8, 1.2, 1.6) * s, Vector3(0, 0.6 * s, 0), color)
			col_size = Vector3(1.8, 1.2, 1.6) * s
	var shape := BoxShape3D.new()
	shape.size = col_size
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = col_size.y / 2
	add_child(col)

	if _half == null and _stump == null:
		_stump = _add_box(self, Vector3(0.9, 0.3, 0.9) * s, Vector3(0, 0.15, 0), color.darkened(0.5))
	_label = Label3D.new()
	_label.text = "T%d" % def.tier
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 40
	_label.outline_size = 8
	_label.position.y = col_size.y + 0.9
	_label.pixel_size = 0.008
	_label.visibility_range_end = 40.0
	if def.shape == &"tree" and _stump is MeshInstance3D and _stump.mesh is not BoxMesh:
		_label.position.y = 2.6 # by the trunk, readable through the crown
		_label.no_depth_test = true
	add_child(_label)
	state.changed.connect(_refresh)
	_refresh()
	# Only pulsing nodes (mythril veins, starflax hearts) tick; everything else stays process-free.
	set_process(def.glow > 0.0 and def.glow_pulse > 0.0)


## Glow pulse of the shared vein material: the first view to tick in a frame
## updates it for every vein of that type.
func _process(_delta: float) -> void:
	var def := state.def
	var frame := Engine.get_process_frames()
	if _pulse_frames.get(def.id, -1) == frame:
		return
	_pulse_frames[def.id] = frame
	var t := Time.get_ticks_msec() / 1000.0
	var wave := 0.5 + 0.5 * sin(t * TAU / GLOW_PULSE_PERIOD)
	var mat: StandardMaterial3D = _ore_mats.get(def.id)
	if mat != null:
		mat.emission_energy_multiplier = def.glow * (1.0 - def.glow_pulse * wave)
	for glow_mat: ShaderMaterial in _glow_mats.get(def.id, []):
		glow_mat.set_shader_parameter("glow", def.glow * (1.0 - def.glow_pulse * wave))


func interaction_point() -> Vector3:
	return global_position


func _refresh() -> void:
	var depleted := state.is_depleted()
	if _staged: # ore, stone or plant of its own model: full, half harvested or empty
		var full := state.charges * 2 > state.def.charges
		_full.visible = full and not depleted
		_half.visible = not full and not depleted
		_stump.visible = depleted
	elif _half != null: # ore: full > half mined > empty crater
		_full.visible = state.charges * 2 > state.def.charges
		_half.visible = not depleted
	else:
		_full.visible = not depleted
		_stump.visible = depleted
	_label.modulate = Color(1, 1, 1, 0.35) if depleted else Color.WHITE


## Shared box meshes (with their material) by size and colour: thousands of node
## views use a few dozen distinct boxes.
static var _boxes: Dictionary = {}


func _add_box(parent: Node3D, size: Vector3, pos: Vector3, color: Color) -> MeshInstance3D:
	var key := [size.snapped(Vector3.ONE * 0.01), color.to_html()]
	var mesh: BoxMesh = _boxes.get(key)
	if mesh == null:
		mesh = BoxMesh.new()
		mesh.size = size
		var mat := StandardMaterial3D.new()
		mat.albedo_color = color
		mesh.material = mat
		_boxes[key] = mesh
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos
	parent.add_child(inst)
	return inst


## A tree of this biome (bigger with the tier) and its stump; false when the data names no model.
func _build_tree(def: NodeDef) -> bool:
	var looks: Dictionary = models.get(String(def.id), models.get("tree", {})) # species per tier, else by biome
	var kind := str(looks.get(biome, looks.get("default", "")))
	if kind == "":
		return false
	var trees := SectorBuilder.model_meshes(kind)
	if trees.is_empty():
		return false
	var stumps := SectorBuilder.model_meshes(kind, "stumps")
	var model: Dictionary = SectorBuilder.decor_models.get(kind, {})
	var pick := absi(hash(state.uid)) % trees.size()
	var k := float(model.get("scale", 1.0)) * (0.8 + 0.07 * def.tier)
	var basis := Basis(Vector3.UP, float(absi(hash(state.uid)) / 7 % 360) * PI / 180.0).scaled(Vector3(k, k, k))
	var lift := Vector3(0, float(model.get("lift", 0.0)), 0)
	var tree := MeshInstance3D.new()
	tree.mesh = trees[pick]
	tree.transform = Transform3D(basis, lift)
	_full.add_child(tree)
	if pick < stumps.size():
		_stump = MeshInstance3D.new()
		_stump.mesh = stumps[pick]
		_stump.transform = Transform3D(basis, lift)
		add_child(_stump)
	return true


## Ore or plant of a tier with its own models (full / half harvested / empty); the collider
## size, or zero when the data names no model for this node and biome.
func _build_staged_model(def: NodeDef) -> Vector3:
	var looks: Dictionary = models.get(String(def.id), {})
	var kind := str(looks.get(biome, looks.get("default", "")))
	if kind == "":
		return Vector3.ZERO
	var stages: Array = []
	for list: String in ["models", "half", "stumps"]:
		stages.append(SectorBuilder.model_meshes(kind, list))
	var count := (stages[0] as Array).size()
	if count == 0 or (stages[1] as Array).size() != count or (stages[2] as Array).size() != count:
		return Vector3.ZERO
	var model: Dictionary = SectorBuilder.decor_models.get(kind, {})
	var pick := absi(hash(state.uid)) % count
	var k := float(model.get("scale", 1.0))
	var basis := Basis(Vector3.UP, float(absi(hash(state.uid)) / 7 % 360) * PI / 180.0).scaled(Vector3(k, k, k))
	var parts: Array[MeshInstance3D] = []
	for i in 3:
		var inst := MeshInstance3D.new()
		inst.mesh = stages[i][pick]
		inst.transform = Transform3D(basis, Vector3.ZERO)
		parts.append(inst)
	if def.glow > 0.0 and not _glow_mats.has(def.id): # surfaces named "Glow" shine (mythril)
		var lit: Array[ShaderMaterial] = []
		for stage: Array in stages:
			for mesh: Mesh in stage:
				for s in mesh.get_surface_count():
					var mat := mesh.surface_get_material(s) as ShaderMaterial
					if mat != null and mat.resource_name == "Glow" and not lit.has(mat):
						mat.set_shader_parameter("glow", def.glow)
						lit.append(mat)
		_glow_mats[def.id] = lit
	_full.add_child(parts[0])
	_half = parts[1]
	_stump = parts[2]
	_staged = true
	add_child(_half)
	add_child(_stump)
	var aabb := parts[0].get_aabb()
	return Vector3(aabb.size.x * 0.75, aabb.size.y, aabb.size.z * 0.75) * k


## Ore model parts by name ("Medium_OreA"...), loaded once and shared by all views.
static var _ore_meshes: Dictionary = {}
static var _rock_mat: StandardMaterial3D
static var _ore_mats: Dictionary = {} # node id -> StandardMaterial3D
static var _glow_mats: Dictionary = {} # node id -> Array[ShaderMaterial] of glowing model surfaces
static var _pulse_frames: Dictionary = {} # node id -> last frame its glow was updated


## Adds the ore model (size by tier: T1-2 small, T3-4 medium, T5+ large); returns
## the collider size.
func _build_ore(def: NodeDef) -> Vector3:
	if _ore_meshes.is_empty():
		var scene := (load(ORE_MODEL) as PackedScene).instantiate()
		for mi: Node in scene.find_children("*", "MeshInstance3D", true, false):
			_ore_meshes[String(mi.name)] = (mi as MeshInstance3D).mesh
		scene.free()
	var size := "Small" if def.tier <= 2 else ("Medium" if def.tier <= 4 else "Large")
	var model := Node3D.new()
	# Stable per-node yaw so neighbouring veins don't look stamped.
	model.rotation.y = float(hash(state.uid) % 360) * PI / 180.0
	# Read well from the top-down camera; the second tier of each size pair is a bit bigger.
	var k := 1.2 + 0.08 * ((def.tier - 1) % 2)
	model.scale = Vector3(k, k, k)
	add_child(model)
	_full = _add_part(model, size + "_OreA", _ore_material(def))
	_half = _add_part(model, size + "_OreB", _ore_material(def))
	_add_part(model, size + "_Chips", _ore_material(def))
	var base := _add_part(model, size + "_Base", _rock_material())
	var aabb := base.get_aabb().merge((_full as MeshInstance3D).get_aabb())
	return Vector3(aabb.size.x * 0.8, aabb.size.y, aabb.size.z * 0.8) * k


func _add_part(parent: Node3D, part: String, mat: Material) -> MeshInstance3D:
	var inst := MeshInstance3D.new()
	inst.mesh = _ore_meshes.get(part)
	inst.material_override = mat
	parent.add_child(inst)
	return inst


static func _rock_material() -> StandardMaterial3D:
	if _rock_mat == null:
		_rock_mat = StandardMaterial3D.new()
		_rock_mat.vertex_color_use_as_albedo = true
		_rock_mat.vertex_color_is_srgb = true
		_rock_mat.roughness = 0.95
	return _rock_mat


## Ore tinted with its metal's colour from the data (copper, iron, cobalt...).
static func _ore_material(def: NodeDef) -> StandardMaterial3D:
	var mat: StandardMaterial3D = _ore_mats.get(def.id)
	if mat == null:
		mat = StandardMaterial3D.new()
		mat.vertex_color_use_as_albedo = true
		mat.vertex_color_is_srgb = true
		# Hue from the data colour, brightness kept near 1 so the painted shading survives.
		var c := def.color
		var peak := maxf(c.r, maxf(c.g, c.b))
		var k := (0.75 + 0.5 * peak) / maxf(peak, 0.01)
		mat.albedo_color = Color(c.r * k, c.g * k, c.b * k)
		mat.metallic = 0.35
		mat.roughness = 0.45
		if def.glow > 0.0: # e.g. mythril: a soft light of its own, cheap (no light node)
			mat.emission_enabled = true
			mat.emission = c
			mat.emission_energy_multiplier = def.glow
		_ore_mats[def.id] = mat
	return mat
