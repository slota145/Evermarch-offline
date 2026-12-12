class_name CarcassView
extends StaticBody3D
## Collider and label of a carcass to skin (WorldState.carcasses, D-344). The animal itself
## stays lying as its MonsterView; this only makes the spot tappable and reachable with Action.

var carcass: Dictionary = {}
var _label: Label3D


func setup(c: Dictionary) -> void:
	carcass = c
	add_to_group(&"carcasses")
	collision_layer = PhysicsLayers.RESOURCE_NODE
	collision_mask = 0
	position = Ground.at(c["pos"])
	var shape := CylinderShape3D.new()
	shape.radius = 0.9
	shape.height = 1.0
	var col := CollisionShape3D.new()
	col.shape = shape
	col.position.y = 0.5
	add_child(col)
	_label = Label3D.new()
	_label.text = tr("CARCASS_LABEL")
	_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
	_label.font_size = 28
	_label.pixel_size = 0.01
	_label.outline_size = 8
	_label.modulate = Color("e8d2a8")
	_label.position.y = 1.4
	_label.visibility_range_end = 25.0
	add_child(_label)
