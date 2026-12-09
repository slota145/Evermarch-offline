class_name ResourceNodeView
extends StaticBody3D
## Greybox visual + collider for a ResourceNodeState. Shrinks to a stump when depleted.

var state: ResourceNodeState
var _full: Node3D
var _stump: MeshInstance3D
var _label: Label3D


func setup(node_state: ResourceNodeState) -> void:
	state = node_state
	add_to_group(&"resource_nodes")
	position = Ground.at(state.position)
	collision_layer = PhysicsLayers.WORLD | PhysicsLayers.RESOURCE_NODE
	var def := state.def
	# Higher tiers: darker, larger.
	var color := def.color.lightened(0.25 - 0.15 * def.tier)
	var s := 0.85 + 0.15 * def.tier
	_full = Node3D.new()
	add_child(_full)
	var col_size: Vector3
	match def.shape:
		&"tree":
			var h := 3.0 + def.tier
			_add_box(_full, Vector3(0.7, h, 0.7) * Vector3(s, 1, s), Vector3(0, h / 2, 0), color.darkened(0.3))
			_add_box(_full, Vector3(2.2, 1.6, 2.2) * s, Vector3(0, h, 0), color)
			col_size = Vector3(0.9, h, 0.9) * Vector3(s, 1, s)
		&"ore":
			_add_box(_full, Vector3(1.6, 1.1, 1.6) * s, Vector3(0, 0.55 * s, 0), Color("6d6a64"))
			for o: Vector3 in [Vector3(0.45, 0.8, 0.3), Vector3(-0.35, 0.6, -0.4), Vector3(0.1, 1.05, -0.1)]:
				_add_box(_full, Vector3(0.45, 0.35, 0.45) * s, o * s, color)
			col_size = Vector3(1.6, 1.2, 1.6) * s
		_:
			_add_box(_full, Vector3(1.8, 1.2, 1.6) * s, Vector3(0, 0.6 * s, 0), color)
			col_size = Vector3(1.8, 1.2, 1.6) * s
	var shape := BoxShape3D.new()
	shape.size = col_size
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = col_size.y / 2
	add_child(col)

	_stump = _add_box(self, Vector3(0.9, 0.3, 0.9) * s, Vector3(0, 0.15, 0), color.darkened(0.5))
	_label = Label3D.new()
	_label.text = "T%d" % def.tier
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 40
	_label.outline_size = 8
	_label.position.y = col_size.y + 0.9
	_label.pixel_size = 0.008
	_label.visibility_range_end = 40.0
	add_child(_label)
	state.changed.connect(_refresh)
	_refresh()


func interaction_point() -> Vector3:
	return global_position


func _refresh() -> void:
	var depleted := state.is_depleted()
	_full.visible = not depleted
	_stump.visible = depleted
	_label.modulate = Color(1, 1, 1, 0.35) if depleted else Color.WHITE


func _add_box(parent: Node3D, size: Vector3, pos: Vector3, color: Color) -> MeshInstance3D:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos
	parent.add_child(inst)
	return inst
