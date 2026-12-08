class_name Kit
extends RefCounted
## Dostęp do zestawu modeli 3D.
##
## Kolejność wyszukiwania modelu „nazwa":
##   1. res://assets/tripo/<nazwa>.glb  — model wygenerowany w Tripo 3D (z własnymi teksturami),
##   2. res://assets/kit/<nazwa>.glb    — model proceduralny z Blendera (materiały podmieniane po nazwie).
## Dzięki temu wystarczy wrzucić plik do assets/tripo/, aby zastąpił element zastępczy w całej grze.

const KIT_DIR := "res://assets/kit/"
const TRIPO_DIR := "res://assets/tripo/"

static var _scenes: Dictionary = {}
static var _meshes: Dictionary = {}
static var _shapes: Dictionary = {}
static var _missing: Dictionary = {}


static func is_tripo(name: String) -> bool:
	return ResourceLoader.exists(TRIPO_DIR + name + ".glb")


static func path_of(name: String) -> String:
	if is_tripo(name):
		return TRIPO_DIR + name + ".glb"
	if ResourceLoader.exists(KIT_DIR + name + ".glb"):
		return KIT_DIR + name + ".glb"
	return ""


static func has(name: String) -> bool:
	return path_of(name) != ""


static func _scene(name: String) -> PackedScene:
	if _scenes.has(name):
		return _scenes[name]
	var p := path_of(name)
	var s: PackedScene = null
	if p != "":
		s = load(p)
	elif not _missing.has(name):
		_missing[name] = true
		push_warning("Brak modelu „%s” (assets/kit lub assets/tripo) — używam bryły zastępczej." % name)
	_scenes[name] = s
	return s


static func instance(name: String) -> Node3D:
	## Nowa instancja modelu (z materiałami z biblioteki). Gdy modelu brak — szary prostopadłościan.
	var s := _scene(name)
	if s == null:
		var ph := MeshInstance3D.new()
		var bm := BoxMesh.new()
		bm.size = Vector3(1, 2, 1)
		ph.mesh = bm
		ph.position.y = 1.0
		ph.material_override = Materials.color_mat(Color(0.8, 0.2, 0.8))
		var root := Node3D.new()
		root.add_child(ph)
		root.name = name
		return root
	var n: Node3D = s.instantiate()
	n.name = name
	if not is_tripo(name):
		Materials.apply_to(n)
	return n


static func _first_mesh_instance(n: Node) -> MeshInstance3D:
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		return n
	for c in n.get_children():
		var r := _first_mesh_instance(c)
		if r:
			return r
	return null


static func mesh(name: String) -> Mesh:
	## Siatka modelu (pierwsza w pliku) z materiałami z biblioteki — do MultiMesh (kolumnady, palmy).
	if _meshes.has(name):
		return _meshes[name]
	var result: Mesh = null
	var s := _scene(name)
	if s:
		var n := s.instantiate()
		var mi := _first_mesh_instance(n)
		if mi:
			var m: Mesh = mi.mesh.duplicate()
			if not is_tripo(name):
				for i in m.get_surface_count():
					var src := m.surface_get_material(i)
					if src and Materials.has(src.resource_name):
						m.surface_set_material(i, Materials.get_mat(src.resource_name))
			result = m
		n.free()
	if result == null:
		var bm := BoxMesh.new()
		bm.size = Vector3(1, 2, 1)
		result = bm
	_meshes[name] = result
	return result


static func trimesh_shape(name: String) -> Shape3D:
	## Dokładny kształt kolizji (z siatki) — dla brył z otworami: bramy, pylony, łodzie.
	if _shapes.has(name):
		return _shapes[name]
	var m := mesh(name)
	var shape: Shape3D = m.create_trimesh_shape()
	_shapes[name] = shape
	return shape


static func aabb(name: String) -> AABB:
	return mesh(name).get_aabb()
