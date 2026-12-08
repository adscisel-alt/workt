class_name WorldBase
extends Node3D
## Klasa bazowa „świata" (miejsca), w którym rozgrywają się scenariusze.
##
## Świat udostępnia scenariuszom:
##   * KOTWICE — nazwane punkty (pozycja + kierunek), np. "luksor_kolumnada"; scenariusz JSON
##     odwołuje się wyłącznie do nazw kotwic, nigdy do współrzędnych,
##   * GRAF ŚCIEŻEK — do wyznaczania świetlistego szlaku prowadzącego do celu,
##   * STREFY — nazwy miejsc wyświetlane przy wejściu na ich teren.
## Nowy świat = scena z węzłem głównym dziedziczącym po WorldBase i metodą build().

var anchors: Dictionary = {}        # nazwa -> {"pos": Vector3, "yaw": float (stopnie)}
var zones: Array = []               # [{name, subtitle, center: Vector3, radius}]
var path_nodes: Dictionary = {}     # nazwa -> Vector3
var path_edges: Dictionary = {}     # nazwa -> Array nazw sąsiadów
var body: StaticBody3D              # wspólne ciało statyczne na kolidery świata
var sun: DirectionalLight3D
var env: WorldEnvironment

var _mm_batches: Dictionary = {}    # nazwa modelu -> Array[Transform3D]


func _ready() -> void:
	body = StaticBody3D.new()
	body.name = "Kolizje"
	add_child(body)
	build()
	_flush_multimeshes()


func build() -> void:
	pass  # nadpisywane w świecie


func showcase_camera() -> Array:
	## [pozycja kamery, punkt, na który patrzy] — ujęcie tła menu głównego.
	return [Vector3(0, 30, 60), Vector3.ZERO]


# --------------------------------------------------------------------- kotwice
func add_anchor(anchor_name: String, pos: Vector3, yaw_deg := 0.0) -> void:
	anchors[anchor_name] = {"pos": pos, "yaw": yaw_deg}


func has_anchor(anchor_name: String) -> bool:
	return anchors.has(anchor_name)


func anchor_pos(anchor_name: String) -> Vector3:
	if not anchors.has(anchor_name):
		push_warning("Świat nie ma kotwicy „%s”." % anchor_name)
		return Vector3.ZERO
	return anchors[anchor_name]["pos"]


func anchor_yaw(anchor_name: String) -> float:
	return anchors.get(anchor_name, {}).get("yaw", 0.0)


func add_zone(zone_name: String, subtitle: String, center: Vector3, radius: float) -> void:
	zones.append({"name": zone_name, "subtitle": subtitle, "center": center, "radius": radius})


func zone_at(pos: Vector3) -> Dictionary:
	var best := {}
	var best_r := INF
	for z in zones:
		var d := Vector2(pos.x - z["center"].x, pos.z - z["center"].z).length()
		if d <= z["radius"] and z["radius"] < best_r:
			best = z
			best_r = z["radius"]
	return best


# ---------------------------------------------------------------- graf ścieżek
func add_path(points: Array) -> void:
	## points: kolejne [nazwa, Vector3] albo sama nazwa istniejącego węzła; łączy sąsiednie.
	var prev := ""
	for p in points:
		var n: String
		if typeof(p) == TYPE_ARRAY:
			n = p[0]
			path_nodes[n] = p[1]
		else:
			n = p
		if not path_edges.has(n):
			path_edges[n] = []
		if prev != "":
			if not path_edges[prev].has(n):
				path_edges[prev].append(n)
			if not path_edges[n].has(prev):
				path_edges[n].append(prev)
		prev = n


func _nearest_node(pos: Vector3) -> String:
	var best := ""
	var bd := INF
	for n in path_nodes:
		var d: float = pos.distance_squared_to(path_nodes[n])
		if d < bd:
			bd = d
			best = n
	return best


func find_route(from: Vector3, to: Vector3) -> PackedVector3Array:
	## Trasa po grafie ścieżek (Dijkstra) od pozycji gracza do celu.
	var out := PackedVector3Array()
	out.append(from)
	if path_nodes.is_empty():
		out.append(to)
		return out
	var a := _nearest_node(from)
	var b := _nearest_node(to)
	var dist := {a: 0.0}
	var prev := {}
	var open := [a]
	var done := {}
	while not open.is_empty():
		var cur: String = open[0]
		for n in open:
			if dist[n] < dist[cur]:
				cur = n
		open.erase(cur)
		if cur == b:
			break
		done[cur] = true
		for nb in path_edges.get(cur, []):
			if done.has(nb):
				continue
			var nd: float = dist[cur] + path_nodes[cur].distance_to(path_nodes[nb])
			if not dist.has(nb) or nd < dist[nb]:
				dist[nb] = nd
				prev[nb] = cur
				if not open.has(nb):
					open.append(nb)
	var chain: Array = [b]
	while prev.has(chain[0]):
		chain.push_front(prev[chain[0]])
	var pts: Array = []
	for n in chain:
		pts.append(path_nodes[n])
	# pomiń pierwszy węzeł, jeśli gracz jest już „za nim" (bliżej drugiego niż pierwszy od drugiego)
	while pts.size() >= 2 and from.distance_to(pts[1]) < pts[0].distance_to(pts[1]) + 2.0:
		pts.pop_front()
	# pomiń ostatni węzeł, jeśli cel leży bliżej przedostatniego
	while pts.size() >= 2 and to.distance_to(pts[pts.size() - 2]) < pts[pts.size() - 1].distance_to(pts[pts.size() - 2]):
		pts.pop_back()
	for p in pts:
		out.append(p)
	out.append(to)
	return out


# ------------------------------------------------------------ budowanie świata
func block(pos: Vector3, size: Vector3, material := "sandstone", collide := true, yaw_deg := 0.0, parent: Node3D = null) -> MeshInstance3D:
	## Prostopadłościan: pos = środek PODSTAWY. Do posadzek, architrawów, murów, nabrzeży.
	var mi := MeshInstance3D.new()
	var bm := BoxMesh.new()
	bm.size = size
	mi.mesh = bm
	mi.material_override = Materials.get_mat(material)
	mi.position = pos + Vector3(0, size.y * 0.5, 0)
	mi.rotation_degrees.y = yaw_deg
	(parent if parent else self).add_child(mi)
	if collide:
		collider_box(pos + Vector3(0, size.y * 0.5, 0), size, yaw_deg)
	return mi


func collider_box(center: Vector3, size: Vector3, yaw_deg := 0.0) -> void:
	var cs := CollisionShape3D.new()
	var sh := BoxShape3D.new()
	sh.size = size
	cs.shape = sh
	cs.position = center
	cs.rotation_degrees.y = yaw_deg
	body.add_child(cs)


func ramp(center: Vector3, run: float, rise: float, width: float, yaw_deg := 0.0, material := "paving") -> void:
	## Pochylnia (klin) z kolizją — do pokonywania progów i podestów, na które postać nie wejdzie „z marszu".
	## center: środek podstawy; przy yaw 0 dolna krawędź leży po stronie +X, górna po stronie -X.
	var mi := MeshInstance3D.new()
	var pm := PrismMesh.new()
	pm.left_to_right = 0.0
	pm.size = Vector3(run, rise, width)
	mi.mesh = pm
	mi.material_override = Materials.get_mat(material)
	mi.position = center + Vector3(0, rise * 0.5, 0)
	mi.rotation_degrees.y = yaw_deg
	add_child(mi)
	var cs := CollisionShape3D.new()
	var sh := ConvexPolygonShape3D.new()
	var hx := run * 0.5
	var hz := width * 0.5
	sh.points = PackedVector3Array([
		Vector3(-hx, 0, -hz), Vector3(-hx, 0, hz), Vector3(hx, 0, -hz), Vector3(hx, 0, hz),
		Vector3(-hx, rise, -hz), Vector3(-hx, rise, hz)])
	cs.shape = sh
	cs.position = center
	cs.rotation_degrees.y = yaw_deg
	body.add_child(cs)


func collider_cylinder(base: Vector3, radius: float, height: float) -> void:
	var cs := CollisionShape3D.new()
	var sh := CylinderShape3D.new()
	sh.radius = radius
	sh.height = height
	cs.shape = sh
	cs.position = base + Vector3(0, height * 0.5, 0)
	body.add_child(cs)


func spawn(model: String, pos: Vector3, yaw_deg := 0.0, scale_f := 1.0, collision := "none", parent: Node3D = null) -> Node3D:
	## Pojedyncza instancja modelu. collision: "none" | "trimesh" | "box" (prostopadłościan z AABB).
	var n := Kit.instance(model)
	n.position = pos
	n.rotation_degrees.y = yaw_deg
	n.scale = Vector3.ONE * scale_f
	(parent if parent else self).add_child(n)
	if collision == "trimesh" and Kit.has(model):
		var cs := CollisionShape3D.new()
		cs.shape = Kit.trimesh_shape(model)
		cs.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)).scaled(Vector3.ONE * scale_f), pos)
		body.add_child(cs)
	elif collision == "box":
		var bb := Kit.aabb(model)
		var cs := CollisionShape3D.new()
		var sh := BoxShape3D.new()
		sh.size = bb.size * scale_f
		cs.shape = sh
		cs.transform = Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)), pos + Basis(Vector3.UP, deg_to_rad(yaw_deg)) * (bb.get_center() * scale_f))
		body.add_child(cs)
	return n


func batch(model: String, pos: Vector3, yaw_deg := 0.0, scale_f := 1.0, collider_radius := 0.0, collider_height := 0.0) -> void:
	## Dodaje instancję do zbiorczego MultiMesh danego modelu (kolumny, palmy, sfinksy).
	## collider_radius > 0 dodaje walec kolizji.
	var t := Transform3D(Basis(Vector3.UP, deg_to_rad(yaw_deg)).scaled(Vector3.ONE * scale_f), pos)
	if not _mm_batches.has(model):
		_mm_batches[model] = []
	_mm_batches[model].append(t)
	if collider_radius > 0.0:
		collider_cylinder(pos, collider_radius, collider_height if collider_height > 0.0 else 3.0)


func _flush_multimeshes() -> void:
	for model in _mm_batches:
		var list: Array = _mm_batches[model]
		var mm := MultiMesh.new()
		mm.transform_format = MultiMesh.TRANSFORM_3D
		mm.mesh = Kit.mesh(model)
		mm.instance_count = list.size()
		for i in list.size():
			mm.set_instance_transform(i, list[i])
		var mmi := MultiMeshInstance3D.new()
		mmi.name = "MM_" + model
		mmi.multimesh = mm
		add_child(mmi)
	_mm_batches.clear()


func ground_patch(center: Vector3, size: Vector2, material: String, height := 0.02) -> MeshInstance3D:
	## Płaski płat terenu (droga, pole, posadzka) tuż nad gruntem.
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = size
	mi.mesh = pm
	mi.material_override = Materials.get_mat(material)
	mi.position = center + Vector3(0, height, 0)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)
	return mi
