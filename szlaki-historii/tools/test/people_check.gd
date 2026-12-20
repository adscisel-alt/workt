extends Node
## Przegląd postaci: wszystkie wyglądy (Puppet.LOOKS) w szeregu, z przodu, z tyłu, w zbliżeniach
## oraz w ruchu, w ukłonie i na siedząco. Służy do oceny części z assets/people/parts.glb.
##
##   godot --rendering-driver opengl3 --path . -- --no_menu --run=res://tools/test/people_check.gd --out=/sciezka
var main: Node
var args: Dictionary
var _out := ""
var _cam: Camera3D


func _shot(shot_name: String, from: Vector3, to: Vector3, fov := 30.0) -> void:
	_cam.fov = fov
	_cam.global_position = from
	_cam.look_at(to)
	await get_tree().create_timer(0.35).timeout
	get_viewport().get_texture().get_image().save_png("%s/%s.png" % [_out, shot_name])
	print("POSTACIE ", shot_name)


func _ready() -> void:
	_out = args.get("out", "user://postacie")
	DirAccess.make_dir_recursive_absolute(_out)
	var root := Node3D.new()
	add_child(root)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.62, 0.70, 0.80)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.75, 0.75, 0.78)
	e.ambient_light_energy = 0.42
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.light_energy = 0.8
	root.add_child(sun)
	sun.look_at_from_position(Vector3(-3, 6, 7), Vector3.ZERO)
	_cam = Camera3D.new()
	_cam.far = 200.0
	root.add_child(_cam)
	_cam.current = true
	var ground := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(60, 30)
	ground.mesh = pm
	ground.material_override = Materials.color_mat(Color(0.40, 0.37, 0.33))
	root.add_child(ground)

	# szereg: wszystkie wyglądy twarzą ku +Z (ku kamerze)
	var names: Array = Puppet.LOOKS.keys()
	var step := 0.95
	var x0 := -step * (names.size() - 1) * 0.5
	var puppets: Array = []
	for i in names.size():
		var p := Puppet.create(names[i])
		p.position = Vector3(x0 + step * i, 0, 0)
		p.rotation.y = PI
		root.add_child(p)
		puppets.append(p)
	print("POSTACIE części w bibliotece: ", Puppet._parts.size(), "  wyglądy: ", names)
	await get_tree().create_timer(0.4).timeout

	var w: float = step * names.size()
	await _shot("szereg_przod", Vector3(0, 1.5, w * 1.05), Vector3(0, 0.95, 0), 36.0)
	await _shot("szereg_tyl", Vector3(0, 1.5, -w * 1.05), Vector3(0, 0.95, 0), 36.0)
	# czwórki z bliska
	var g := 0
	for i in range(0, names.size(), 4):
		var cx: float = x0 + step * (i + 1.5)
		await _shot("grupa_%d_przod" % g, Vector3(cx + 0.6, 1.45, 4.3), Vector3(cx, 0.98, 0), 30.0)
		await _shot("grupa_%d_bok" % g, Vector3(cx + 3.4, 1.5, 2.6), Vector3(cx, 0.98, 0), 30.0)
		await _shot("grupa_%d_glowy" % g, Vector3(cx, 1.62, 2.3), Vector3(cx, 1.55, 0), 30.0)
		g += 1

	# ruch, ukłon, siad
	for i in puppets.size():
		var p: Puppet = puppets[i]
		match i % 4:
			0: p.move_speed = 4.2
			1: p.move_speed = 8.6
			2: p.bow(5.0)
			3: p.sit(0.5)
	await get_tree().create_timer(1.37).timeout
	for half in 2:
		var hx: float = x0 + step * (names.size() * (0.25 + 0.5 * half) - 0.5)
		await _shot("akcje_%d_przod" % half, Vector3(hx + 0.8, 1.5, 8.6), Vector3(hx, 0.9, 0), 30.0)
		await _shot("akcje_%d_bok" % half, Vector3(hx + 6.2, 1.7, 5.6), Vector3(hx, 0.9, 0), 30.0)
	get_tree().quit()
