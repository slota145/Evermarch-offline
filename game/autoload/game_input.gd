extends Node
## Registers input actions (rebinding UI comes later).
## The on-screen joystick (HUD) presses the same move_* actions as the keyboard.

const ACTIONS := {
	"move_forward": [KEY_W, KEY_UP],
	"move_back": [KEY_S, KEY_DOWN],
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"camera_rotate_left": [KEY_Q],
	"camera_rotate_right": [KEY_E],
	"camera_zoom_in": [KEY_EQUAL, KEY_KP_ADD],
	"camera_zoom_out": [KEY_MINUS, KEY_KP_SUBTRACT],
	"pause_menu": [KEY_ESCAPE],
	"skill_1": [KEY_1],
	"skill_2": [KEY_2],
	"skill_3": [KEY_3],
	"skill_4": [KEY_4],
	"skill_5": [KEY_5],
	"skill_6": [KEY_6],
	"interact": [KEY_F],
	"bag": [KEY_I, KEY_B],
	"mount": [KEY_R],
	"potion_1": [KEY_7],
	"potion_2": [KEY_8],
	"world_map": [KEY_M],
	"skills": [KEY_K],
	"contracts": [KEY_J],
	"party": [KEY_P],
	"guild": [KEY_G],
}

func _ready() -> void:
	for action: String in ACTIONS:
		if not InputMap.has_action(action):
			InputMap.add_action(action)
		for keycode: Key in ACTIONS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = keycode
			InputMap.action_add_event(action, ev)


## Screen-space move input (x right, y back), length 0..1.
func get_move_input() -> Vector2:
	return Input.get_vector("move_left", "move_right", "move_forward", "move_back")


func is_touch_ui_enabled() -> bool:
	match Settings.data.joystick_mode:
		"on":
			return true
		"off":
			return false
	return DisplayServer.is_touchscreen_available()
