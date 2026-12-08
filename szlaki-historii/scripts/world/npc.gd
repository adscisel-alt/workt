class_name Npc
extends Interactable
## Postać niezależna: rozmowa (dialog wybierany wg flag), opcjonalny patrol między kotwicami.

signal talk_requested(npc: Npc, dialogue_id: String)

var data: Dictionary = {}
var puppet: Puppet
var _label: Label3D
var _patrol: Array = []          # punkty Vector3
var _patrol_i := 0
var _wait := 0.0
var _home_yaw := 0.0
var _player: Node3D
var in_dialogue := false


func setup(npc_data: Dictionary, world: WorldBase) -> void:
	data = npc_data
	name = "Npc_" + String(data.get("id", "tlo"))
	radius = float(data.get("radius", 3.2))
	puppet = Puppet.create(data.get("look", "mieszczanin"))
	add_child(puppet)
	if data.get("pose", "") == "sit":
		puppet.sit(float(data.get("seat_height", 0.5)))
	_home_yaw = -deg_to_rad(float(data.get("heading", world.anchor_yaw(String(data.get("anchor", ""))))))
	rotation.y = _home_yaw
	if data.has("name") and not data.get("ambient", false):
		_label = Label3D.new()
		_label.text = String(data["name"])
		_label.billboard = BaseMaterial3D.BILLBOARD_ENABLED
		_label.no_depth_test = false
		_label.fixed_size = false
		_label.pixel_size = 0.0045
		_label.font_size = 52
		_label.outline_size = 14
		_label.modulate = Color(1.0, 0.9, 0.62)
		_label.outline_modulate = Color(0.08, 0.05, 0.02, 0.9)
		_label.position.y = 2.15 * float(puppet.scale.y) + (0.35 if puppet.look.has("crown") else 0.0)
		_label.visible = false
		add_child(_label)
	for a in data.get("patrol", []):
		_patrol.append(world.anchor_pos(String(a)) if typeof(a) == TYPE_STRING else a)
	if not _patrol.is_empty():
		_patrol.push_front(position)
	refresh()


func refresh() -> void:
	## Widoczność zależna od flag: show_when / hide_when.
	var show: bool = Game.check(data.get("show_when", [])) and not (data.has("hide_when") and Game.check(data["hide_when"]))
	visible = show
	enabled = show


func has_dialogue() -> bool:
	return pick_dialogue() != ""


func pick_dialogue() -> String:
	for ref in data.get("dialogues", []):
		if Game.check(ref.get("if", [])):
			return String(ref["id"])
	return ""


func can_interact() -> bool:
	return enabled and visible and not in_dialogue and has_dialogue()


func get_prompt() -> String:
	return "Rozmawiaj: %s" % data.get("name", "")


func interact(player: Node3D) -> void:
	_player = player
	var d := pick_dialogue()
	if d != "":
		talk_requested.emit(self, d)


func face(target: Vector3, delta: float, speed := 6.0) -> void:
	var dir := target - global_position
	dir.y = 0
	if dir.length() < 0.05:
		return
	rotation.y = lerp_angle(rotation.y, atan2(-dir.x, -dir.z), clampf(delta * speed, 0.0, 1.0))


func _process(delta: float) -> void:
	if not visible:
		return
	var cam := get_viewport().get_camera_3d()
	if _label and cam:
		_label.visible = cam.global_position.distance_to(global_position) < 16.0
	if in_dialogue and _player:
		puppet.move_speed = 0.0
		if not puppet.seated:
			face(_player.global_position, delta)
		return
	if _patrol.size() >= 2:
		if _wait > 0.0:
			_wait -= delta
			puppet.move_speed = 0.0
			return
		var target: Vector3 = _patrol[_patrol_i]
		var to := target - global_position
		to.y = 0
		if to.length() < 0.3:
			_patrol_i = (_patrol_i + 1) % _patrol.size()
			_wait = randf_range(1.5, 5.0)
			return
		var sp: float = float(data.get("speed", 1.3))
		global_position += to.normalized() * sp * delta
		puppet.move_speed = sp
		face(target, delta, 5.0)
	elif not puppet.seated:
		rotation.y = lerp_angle(rotation.y, _home_yaw, clampf(delta * 2.0, 0.0, 1.0))
