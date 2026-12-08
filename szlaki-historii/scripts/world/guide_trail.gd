class_name GuideTrail
extends Node3D
## Świetlisty szlak prowadzący gracza do bieżącego celu (rząd płynących punktów na ziemi)
## oraz słup światła nad samym celem.

const SPACING := 2.6
const MAX_DOTS := 34

var enabled := true
var _mmi: MultiMeshInstance3D
var _beam: MeshInstance3D
var _route := PackedVector3Array()
var _t := 0.0
var _refresh := 0.0


func _ready() -> void:
	top_level = true
	var mm := MultiMesh.new()
	mm.transform_format = MultiMesh.TRANSFORM_3D
	var q := SphereMesh.new()
	q.radius = 0.13
	q.height = 0.12
	q.radial_segments = 8
	q.rings = 3
	var m := StandardMaterial3D.new()
	m.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	m.albedo_color = Color(1.0, 0.86, 0.45)
	q.material = m
	mm.mesh = q
	mm.instance_count = MAX_DOTS
	mm.visible_instance_count = 0
	_mmi = MultiMeshInstance3D.new()
	_mmi.multimesh = mm
	_mmi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(_mmi)

	_beam = MeshInstance3D.new()
	var bm := CylinderMesh.new()
	bm.top_radius = 0.25
	bm.bottom_radius = 0.7
	bm.height = 40.0
	bm.radial_segments = 10
	bm.cap_top = false
	bm.cap_bottom = false
	var bmat := StandardMaterial3D.new()
	bmat.shading_mode = BaseMaterial3D.SHADING_MODE_UNSHADED
	bmat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
	bmat.blend_mode = BaseMaterial3D.BLEND_MODE_ADD
	bmat.cull_mode = BaseMaterial3D.CULL_DISABLED
	bmat.albedo_color = Color(1.0, 0.92, 0.6, 0.20)
	bm.material = bmat
	_beam.mesh = bm
	_beam.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	_beam.visible = false
	add_child(_beam)


func update_trail(delta: float, world: WorldBase, from: Vector3, target) -> void:
	## target: Vector3 albo null (brak celu).
	_t += delta
	_refresh -= delta
	var mm := _mmi.multimesh
	if not enabled or target == null:
		mm.visible_instance_count = 0
		_beam.visible = false
		return
	var tpos: Vector3 = target
	_beam.visible = from.distance_to(tpos) > 6.0
	_beam.global_position = Vector3(tpos.x, 20.0, tpos.z)
	if _refresh <= 0.0:
		_refresh = 0.35
		_route = world.find_route(from, tpos)
	if _route.size() < 2:
		mm.visible_instance_count = 0
		return
	var offset := fmod(_t * 2.2, SPACING)
	var d := 3.0 + offset                     # zaczynamy 3 m przed graczem
	var count := 0
	var seg := 0
	var seg_start := 0.0
	var p0 := Vector3(from.x, 0, from.z)
	var pts: Array = [p0]
	for i in range(1, _route.size()):
		pts.append(Vector3(_route[i].x, _route[i].y, _route[i].z))
	while count < MAX_DOTS and seg < pts.size() - 1:
		var a: Vector3 = pts[seg]
		var b: Vector3 = pts[seg + 1]
		var seg_len := Vector2(b.x - a.x, b.z - a.z).length()
		if d > seg_start + seg_len:
			seg_start += seg_len
			seg += 1
			continue
		var f := (d - seg_start) / maxf(seg_len, 0.001)
		var p := a.lerp(b, f)
		var pulse := 0.75 + 0.25 * sin(_t * 4.0 - float(count) * 0.6)
		var fade := 1.0 - float(count) / float(MAX_DOTS)
		var sc := pulse * (0.5 + 0.5 * fade)
		mm.set_instance_transform(count, Transform3D(Basis().scaled(Vector3(sc, sc, sc)), Vector3(p.x, maxf(p.y, 0.0) + 0.12, p.z)))
		count += 1
		d += SPACING
	mm.visible_instance_count = count
