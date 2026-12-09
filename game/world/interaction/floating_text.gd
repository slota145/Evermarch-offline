class_name FloatingText
extends Label3D
## "+3 Iron Ore" text that rises and fades, then frees itself.

const DURATION := 1.3
const RISE := 1.6


static func spawn(parent: Node, pos: Vector3, text_value: String, color: Color = Color("fff3b0")) -> void:
	var ft := FloatingText.new()
	ft.text = text_value
	ft.modulate = color
	parent.add_child(ft)
	ft.global_position = pos


func _ready() -> void:
	billboard = BaseMaterial3D.BILLBOARD_ENABLED
	no_depth_test = true
	font_size = 48
	pixel_size = 0.012
	outline_size = 10
	var tw := create_tween().set_parallel()
	tw.tween_property(self, "position:y", position.y + RISE, DURATION).set_ease(Tween.EASE_OUT)
	tw.tween_property(self, "modulate:a", 0.0, DURATION).set_delay(DURATION * 0.4)
	tw.chain().tween_callback(queue_free)
