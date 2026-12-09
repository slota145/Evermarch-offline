class_name StationView
extends StaticBody3D
## A crafting station building (greybox house with a sign).

var station_id: StringName


func setup(id: StringName, pos: Vector3, color: Color) -> void:
	station_id = id
	add_to_group(&"stations")
	position = pos
	collision_layer = PhysicsLayers.WORLD | PhysicsLayers.STATION
	var size := Vector3(4, 3.5, 4)
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position.y = size.y / 2
	add_child(inst)
	var shape := BoxShape3D.new()
	shape.size = size
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = size.y / 2
	add_child(col)
	var sign := Label3D.new()
	sign.text = "STATION_" + String(id).to_upper()
	sign.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sign.font_size = 64
	sign.pixel_size = 0.012
	sign.outline_size = 10
	sign.modulate = Color("ffe9a8")
	sign.position.y = size.y + 0.8
	add_child(sign)


func interaction_point() -> Vector3:
	return global_position
