class_name Station
extends Interactable
## Stacja wiedzy — świetlisty znacznik w świecie; po podejściu i naciśnięciu [E] otwiera kartę z opisem.

signal opened(station: Station)

var data: Dictionary = {}
var _icon: Node3D
var _beam: MeshInstance3D
var _mat_icon: StandardMaterial3D
var _mat_beam: StandardMaterial3D
var _t := 0.0

const COLOR_NEW := Color(1.0, 0.78, 0.30)
const COLOR_SEEN := Color(0.45, 0.75, 0.80)


func setup(station_data: Dictionary) -> void:
	data = station_data
	name = "Stacja_" + String(data["id"])
	radius = float(data.get("radius", 4.0))
	_mat_icon = StandardMaterial3D.new()
	_mat_icon.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_beam = StandardMaterial3D.new()
	_mat_beam.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	_mat_beam.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	_mat_beam.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	_mat_beam.cull_mode = BaseMaterial3D.CULL_DISABLED
	_mat_beam.no_depth_test = false

	_icon = Node3D.new()
	_icon.position.y = 2.3
	add_child(_icon)
	for dir in [1.0, -1.0]:                      # podwójny stożek = „klejnot"
		var mi := MeshInstance3D.new()
		var cm := CylinderMesh.new()
		cm.top_radius = 0.0
		cm.bottom_radius = 0.22
		cm.height = 0.34
		cm.radial_segments = 4
		mi.mesh = cm
		mi.position.y = 0.17 * dir
		mi.rotation_degrees.x = 0.0 if dir > 0 else 180.0
		mi.material_override = _mat_icon
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		_icon.add_child(mi)
	var ring := MeshInstance3D.new()
	var tm := TorusMesh.new()
	tm.inner_radius = 0.36
	tm.outer_radius = 0.41
	tm.rings = 24
	tm.ring_segments = 6
	ring.mesh = tm
	ring.material_override = _mat_icon
	ring.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_icon.add_child(ring)

	_beam = MeshInstance3D.new()
	var bm := CylinderMesh.new()
	bm.top_radius = 0.10
	bm.bottom_radius = 0.38
	bm.height = 26.0
	bm.radial_segments = 8
	bm.cap_top = false
	bm.cap_bottom = false
	_beam.mesh = bm
	_beam.position.y = 13.0
	_beam.material_override = _mat_beam
	_beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_beam)

	var disc := MeshInstance3D.new()                 # krąg na ziemi
	var dm := TorusMesh.new()
	dm.inner_radius = 0.9
	dm.outer_radius = 1.0
	dm.rings = 32
	dm.ring_segments = 4
	disc.mesh = dm
	disc.scale.y = 0.15
	disc.position.y = 0.06
	disc.material_override = _mat_icon
	disc.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(disc)
	refresh()


func refresh() -> void:
	var seen := Game.discovered.has(String(data["id"]))
	var c := COLOR_SEEN if seen else COLOR_NEW
	_mat_icon.albedo_color = c
	_mat_beam.albedo_color = Color(c.r, c.g, c.b, 0.05 if seen else 0.16)


func _process(delta: float) -> void:
	_t += delta
	_icon.rotation.y = _t * 1.2
	_icon.position.y = 2.3 + sin(_t * 1.7) * 0.12


func get_prompt() -> String:
	var verb := "Wróć do karty" if Game.discovered.has(String(data["id"])) else "Poznaj"
	return "%s: %s" % [verb, data.get("title", "")]


func interact(_player: Node3D) -> void:
	opened.emit(self)
