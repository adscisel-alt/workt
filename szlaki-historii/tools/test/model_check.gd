extends Node
## Gablota kontrolna: każdy model z assets/tripo obok swojego odpowiednika z assets/kit.
## Po lewej model zastępczy (z Blendera), po prawej model z Tripo. Czerwona strzałka na ziemi
## pokazuje PRZÓD (+Z). Jeśli model z Tripo patrzy w inną stronę — ustaw yaw_fix w manifeście.
## Postać obok to wzorzec skali (1,72 m).
##
##   godot --rendering-driver opengl3 --path . -- --no_menu --run=res://tools/test/model_check.gd --out=/sciezka [nazwa=sphinx_human]
var main: Node
var args: Dictionary


func _names() -> Array:
	var out: Array = []
	var dir := DirAccess.open("res://assets/tripo")
	if dir:
		for f in dir.get_files():
			if f.ends_with(".glb"):
				out.append(f.get_basename())
	out.sort()
	return out


func _ready() -> void:
	var out_dir: String = args.get("out", "user://gablota")
	DirAccess.make_dir_recursive_absolute(out_dir)
	var root := Node3D.new()
	add_child(root)
	var env := WorldEnvironment.new()
	var e := Environment.new()
	e.background_mode = Environment.BG_COLOR
	e.background_color = Color(0.62, 0.70, 0.80)
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.75, 0.75, 0.78)
	e.ambient_light_energy = 0.45
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	env.environment = e
	root.add_child(env)
	var sun := DirectionalLight3D.new()
	sun.shadow_enabled = true
	sun.light_energy = 0.9
	root.add_child(sun)
	sun.look_at_from_position(Vector3(-4, 8, 6), Vector3.ZERO)
	var cam := Camera3D.new()
	cam.fov = 40.0
	cam.far = 500.0
	root.add_child(cam)
	cam.current = true
	var stage := Node3D.new()
	root.add_child(stage)

	var names := _names()
	if args.has("nazwa"):
		names = [args["nazwa"]]
	if names.is_empty():
		print("GABLOTA brak plików w assets/tripo")
	for model_name in names:
		for c in stage.get_children():
			c.queue_free()
		await get_tree().process_frame
		var size: Vector3 = Vector3(1, 2, 1)
		var kit_path := Kit.KIT_DIR + String(model_name) + ".glb"
		var gap := 1.0
		var tripo: Node3D = (load(Kit.TRIPO_DIR + String(model_name) + ".glb") as PackedScene).instantiate()
		var kit: Node3D = null
		if ResourceLoader.exists(kit_path):
			kit = (load(kit_path) as PackedScene).instantiate()
			Materials.apply_to(kit)
			var mi := Kit._first_mesh_instance(kit)
			if mi:
				size = mi.mesh.get_aabb().size
		var half := maxf(size.x, 0.6) * 0.5 + gap
		if kit:
			kit.position.x = -half
			stage.add_child(kit)
		tripo.position.x = half
		stage.add_child(tripo)
		var ground := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(maxf(size.x * 4 + 8, 12), maxf(size.z * 3 + 8, 12))
		ground.mesh = pm
		ground.material_override = Materials.color_mat(Color(0.55, 0.52, 0.47))
		stage.add_child(ground)
		for x in ([-half, half] if kit else [half]):
			var arrow := MeshInstance3D.new()
			var prism := PrismMesh.new()
			prism.size = Vector3(maxf(size.x * 0.25, 0.3), maxf(size.z * 0.3, 0.5), 0.02)
			arrow.mesh = prism
			arrow.material_override = Materials.color_mat(Color(0.85, 0.1, 0.1))
			arrow.rotation_degrees.x = 90          # wierzchołek graniastosłupa ku +Z
			arrow.position = Vector3(x, 0.02, size.z * 0.5 + prism.size.y * 0.5 + 0.3)
			stage.add_child(arrow)
		var ref := Puppet.create("pisarz")
		ref.position = Vector3(0, 0, size.z * 0.5)
		ref.rotation.y = PI                       # twarzą ku +Z (ku kamerze)
		stage.add_child(ref)
		var reach := maxf(maxf(size.y, size.z), size.x * 2.0 + 2.0)
		cam.global_position = Vector3(reach * 0.9, size.y * 0.75 + 1.0, reach * 1.9 + 2.0)
		cam.look_at(Vector3(0, size.y * 0.42, 0))
		await get_tree().create_timer(0.5).timeout
		get_viewport().get_texture().get_image().save_png("%s/%s.png" % [out_dir, String(model_name).replace("/", "_")])
		print("GABLOTA ", model_name, "  wzorzec: ", size)
	get_tree().quit()
