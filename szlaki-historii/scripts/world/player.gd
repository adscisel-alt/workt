class_name Player
extends CharacterBody3D
## Postać gracza: sterowanie WASD względem kamery, bieg, kamera trzecioosobowa na wysięgniku,
## wykrywanie najbliższego obiektu interakcji.

signal focus_changed(target: Interactable)

const WALK_SPEED := 4.2
const RUN_SPEED := 8.6
const ACCEL := 14.0
const GRAVITY := 22.0
const MOUSE_SENS := 0.0026
const PAD_SENS := 2.6

var puppet: Puppet
var focus: Interactable = null
var controls_enabled := true

var _yaw: Node3D
var _pitch: Node3D
var _arm: SpringArm3D
var camera: Camera3D
var _cam_yaw := 0.0
var _cam_pitch := -0.22
var _zoom := 4.6


func _ready() -> void:
	collision_layer = 2
	collision_mask = 1
	floor_snap_length = 0.6
	floor_max_angle = deg_to_rad(48.0)
	var cs := CollisionShape3D.new()
	var cap := CapsuleShape3D.new()
	cap.radius = 0.34
	cap.height = 1.74
	cs.shape = cap
	cs.position.y = 0.87
	add_child(cs)

	if puppet == null:
		setup_look("pisarz")

	_yaw = Node3D.new()
	_yaw.top_level = true
	add_child(_yaw)
	_pitch = Node3D.new()
	_yaw.add_child(_pitch)
	_arm = SpringArm3D.new()
	var probe := SphereShape3D.new()
	probe.radius = 0.28
	_arm.shape = probe
	_arm.spring_length = _zoom
	_arm.margin = 0.15
	_arm.collision_mask = 1
	_arm.position = Vector3(0.45, 0.0, 0.0)          # lekko zza prawego ramienia
	_pitch.add_child(_arm)
	camera = Camera3D.new()
	camera.fov = 66.0
	camera.near = 0.12
	camera.far = 1800.0
	_arm.add_child(camera)
	camera.current = true
	_apply_camera(1.0)


func setup_look(look_def) -> void:
	if puppet:
		puppet.queue_free()
	puppet = Puppet.create(look_def)
	add_child(puppet)


func teleport(pos: Vector3, heading_deg := 0.0) -> void:
	## heading_deg — kierunek kompasowy (0 = północ, 90 = wschód).
	global_position = pos
	velocity = Vector3.ZERO
	var yaw := -deg_to_rad(heading_deg)
	puppet.rotation.y = yaw
	_cam_yaw = yaw
	_cam_pitch = -0.2
	_apply_camera(1.0)
	reset_physics_interpolation()


func camera_heading() -> float:
	## Kierunek patrzenia kamery jako azymut w radianach (0 = północ/-Z, rośnie ku wschodowi).
	return -_cam_yaw


func look_towards(target: Vector3) -> void:
	var d := target - global_position
	_cam_yaw = atan2(-d.x, -d.z)


func _unhandled_input(event: InputEvent) -> void:
	if not _can_control():
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		_cam_yaw -= event.relative.x * MOUSE_SENS
		_cam_pitch = clampf(_cam_pitch - event.relative.y * MOUSE_SENS, -1.2, 0.55)
	elif event is InputEventMouseButton and event.pressed:
		if event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom = maxf(1.6, _zoom - 0.4)
		elif event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom = minf(9.0, _zoom + 0.4)
	elif event.is_action_pressed("interact") and focus and focus.can_interact():
		focus.interact(self)
		get_viewport().set_input_as_handled()


func _can_control() -> bool:
	return controls_enabled and Game.ui_lock == 0


func _physics_process(delta: float) -> void:
	var input := Vector2.ZERO
	var run := false
	if _can_control():
		input = Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		run = Input.is_action_pressed("sprint")
		var look := Vector2(Input.get_joy_axis(0, JOY_AXIS_RIGHT_X), Input.get_joy_axis(0, JOY_AXIS_RIGHT_Y))
		if look.length() > 0.2:
			_cam_yaw -= look.x * PAD_SENS * delta
			_cam_pitch = clampf(_cam_pitch - look.y * PAD_SENS * 0.7 * delta, -1.2, 0.55)

	var basis_yaw := Basis(Vector3.UP, _cam_yaw)
	var dir := basis_yaw * Vector3(input.x, 0, input.y)
	var target_speed := (RUN_SPEED if run else WALK_SPEED) * minf(input.length(), 1.0)
	var horiz := Vector3(velocity.x, 0, velocity.z)
	horiz = horiz.move_toward(dir.normalized() * target_speed if dir.length() > 0.01 else Vector3.ZERO, ACCEL * delta)
	velocity.x = horiz.x
	velocity.z = horiz.z
	if is_on_floor():
		velocity.y = -1.0
	else:
		velocity.y -= GRAVITY * delta
	move_and_slide()

	var speed := Vector2(velocity.x, velocity.z).length()
	puppet.move_speed = speed
	if speed > 0.3:
		var want := atan2(-velocity.x, -velocity.z)
		puppet.rotation.y = lerp_angle(puppet.rotation.y, want, clampf(delta * 10.0, 0.0, 1.0))
	_apply_camera(clampf(delta * 18.0, 0.0, 1.0))
	_update_focus()


func _apply_camera(t: float) -> void:
	if _yaw == null:
		return
	var pivot := global_position + Vector3(0, 1.62, 0)
	_yaw.global_position = _yaw.global_position.lerp(pivot, t) if t < 1.0 else pivot
	_yaw.rotation = Vector3(0, _cam_yaw, 0)
	_pitch.rotation = Vector3(_cam_pitch, 0, 0)
	_arm.spring_length = lerpf(_arm.spring_length, _zoom, t)


func _update_focus() -> void:
	var best: Interactable = null
	var best_d := INF
	if _can_control():
		for n in get_tree().get_nodes_in_group("interactable"):
			var it := n as Interactable
			if it == null or not it.can_interact():
				continue
			var d := it.focus_position().distance_to(global_position)
			if d <= it.radius and d < best_d:
				best = it
				best_d = d
	if best != focus:
		focus = best
		focus_changed.emit(focus)
