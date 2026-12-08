class_name InputSetup
extends RefCounted
## Rejestruje akcje sterowania w kodzie (klawiatura + mysz + pad), żeby nie zależeć od ustawień edytora.

const KEYS := {
	"move_forward": [KEY_W, KEY_UP],
	"move_back": [KEY_S, KEY_DOWN],
	"move_left": [KEY_A, KEY_LEFT],
	"move_right": [KEY_D, KEY_RIGHT],
	"sprint": [KEY_SHIFT],
	"interact": [KEY_E, KEY_ENTER],
	"codex": [KEY_TAB],
	"pause": [KEY_ESCAPE],
	"toggle_guide": [KEY_G],
	"photo_mode": [KEY_P],
	"dialog_next": [KEY_SPACE, KEY_E, KEY_ENTER],
	"choice_1": [KEY_1], "choice_2": [KEY_2], "choice_3": [KEY_3], "choice_4": [KEY_4],
}

const PAD_BUTTONS := {
	"interact": [JOY_BUTTON_A],
	"dialog_next": [JOY_BUTTON_A],
	"sprint": [JOY_BUTTON_RIGHT_SHOULDER, JOY_BUTTON_LEFT_STICK],
	"codex": [JOY_BUTTON_Y],
	"pause": [JOY_BUTTON_START],
	"toggle_guide": [JOY_BUTTON_DPAD_UP],
	"choice_1": [JOY_BUTTON_DPAD_LEFT], "choice_2": [JOY_BUTTON_DPAD_DOWN], "choice_3": [JOY_BUTTON_DPAD_RIGHT],
}

const PAD_AXES := {
	"move_forward": [JOY_AXIS_LEFT_Y, -1.0],
	"move_back": [JOY_AXIS_LEFT_Y, 1.0],
	"move_left": [JOY_AXIS_LEFT_X, -1.0],
	"move_right": [JOY_AXIS_LEFT_X, 1.0],
}

static var _done := false


static func ensure() -> void:
	if _done:
		return
	_done = true
	for action in KEYS:
		if not InputMap.has_action(action):
			InputMap.add_action(action, 0.3)
		for key in KEYS[action]:
			var ev := InputEventKey.new()
			ev.physical_keycode = key
			InputMap.action_add_event(action, ev)
	for action in PAD_BUTTONS:
		for b in PAD_BUTTONS[action]:
			var ev := InputEventJoypadButton.new()
			ev.button_index = b
			InputMap.action_add_event(action, ev)
	for action in PAD_AXES:
		var ev := InputEventJoypadMotion.new()
		ev.axis = PAD_AXES[action][0]
		ev.axis_value = PAD_AXES[action][1]
		InputMap.action_add_event(action, ev)


static func key_hint(action: String) -> String:
	## Krótka nazwa pierwszego klawisza akcji — do podpowiedzi na ekranie.
	if KEYS.has(action):
		return OS.get_keycode_string(KEYS[action][0])
	return "?"
