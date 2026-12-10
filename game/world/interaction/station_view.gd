class_name StationView
extends StaticBody3D
## A crafting station building (greybox house with a roof and a sign). The node
## sits at the door (where the player stands); the building fills its lot.

const ROOF_COLOR := Color("5a4636")

var station_id: StringName


## `door`: point in front of the entrance (world); `rect`: the lot (world x, z).
## `interactive` false: a plain building (no station to use); `sign_text` replaces the station name.
func setup(id: StringName, door: Vector3, color: Color, rect: Rect2, height: float = 4.5, interactive: bool = true, sign_text: String = "") -> void:
	station_id = id
	if interactive:
		add_to_group(&"stations")
	position = door
	collision_layer = PhysicsLayers.WORLD | (PhysicsLayers.STATION if interactive else 0)
	var mid := rect.get_center()
	var offset := Vector3(mid.x - door.x, 0, mid.y - door.z)
	var size := Vector3(rect.size.x, height, rect.size.y)
	_box(size, offset + Vector3(0, height / 2, 0), color)
	_box(Vector3(size.x + 0.6, 0.5, size.z + 0.6), offset + Vector3(0, height + 0.25, 0), ROOF_COLOR)
	var shape := BoxShape3D.new()
	shape.size = size
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position = offset + Vector3(0, height / 2, 0)
	add_child(col)
	# Door: a dark panel on the side facing the street.
	var to_door := -offset
	var door_size := Vector3(1.6, 2.4, 0.1) if absf(to_door.z) > absf(to_door.x) else Vector3(0.1, 2.4, 1.6)
	var edge := Vector3(0, 0, signf(to_door.z) * (size.z / 2 + 0.05)) if absf(to_door.z) > absf(to_door.x) \
		else Vector3(signf(to_door.x) * (size.x / 2 + 0.05), 0, 0)
	_box(door_size, offset + edge + Vector3(0, 1.2, 0), Color("3a2a1e"))
	var sign := Label3D.new()
	sign.text = sign_text if not sign_text.is_empty() else "STATION_" + String(id).to_upper()
	sign.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	sign.font_size = 64
	sign.pixel_size = 0.012
	sign.outline_size = 10
	sign.modulate = Color("ffe9a8")
	sign.position = offset + Vector3(0, height + 1.3, 0)
	add_child(sign)


func _box(size: Vector3, pos: Vector3, color: Color) -> void:
	var mesh := BoxMesh.new()
	mesh.size = size
	var mat := StandardMaterial3D.new()
	mat.albedo_color = color
	mesh.material = mat
	var inst := MeshInstance3D.new()
	inst.mesh = mesh
	inst.position = pos
	add_child(inst)


func interaction_point() -> Vector3:
	return global_position
