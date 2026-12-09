class_name SackView
extends Node3D
## A dropped bag on the ground (WorldState.sacks). Walking over it picks it up.

var sack_id: int = -1
var _label: Label3D
var _t: float = 0.0


func setup(sack: Dictionary) -> void:
	sack_id = int(sack["id"])
	position = Ground.at(sack["pos"])
	var mesh := SphereMesh.new()
	mesh.radius = 0.4
	mesh.height = 0.6
	var mat := StandardMaterial3D.new()
	mat.albedo_color = Color("8a6a3a")
	mesh.material = mat
	var m := MeshInstance3D.new()
	m.mesh = mesh
	m.position.y = 0.3
	add_child(m)
	var tie := MeshInstance3D.new()
	var tm := CylinderMesh.new()
	tm.top_radius = 0.08
	tm.bottom_radius = 0.15
	tm.height = 0.25
	var tmat := StandardMaterial3D.new()
	tmat.albedo_color = Color("6a4a2a")
	tm.material = tmat
	tie.mesh = tm
	tie.position.y = 0.65
	add_child(tie)
	_label = Label3D.new()
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 40
	_label.pixel_size = 0.01
	_label.outline_size = 8
	_label.modulate = Color("ffd98a")
	_label.position.y = 1.3
	_label.visibility_range_end = 35.0
	add_child(_label)
	update_items(sack)


func update_items(sack: Dictionary) -> void:
	var n := 0
	for id: StringName in sack["items"]:
		n += int(sack["items"][id])
	_label.text = tr("SACK_LABEL") % n


func _process(delta: float) -> void:
	_t += delta
	_label.position.y = 1.3 + sin(_t * 2.0) * 0.08
