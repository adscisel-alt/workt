class_name Puppet
extends Node3D
## Postać ludzka składana z części i animowana w kodzie (obroty stawów): chód/bieg, postawa
## stojąca, siedząca, gest mowy, ukłon, trzymanie rekwizytu.
##
## Części (głowy, peruki, korony, torsy, szaty, kończyny) pochodzą z biblioteki wymodelowanej
## w Blenderze: assets/people/parts.glb (generator: tools/blender/kit_people.py). Każda część jest
## barwiona wg NAZW MATERIAŁÓW (skin, garment, hair, gold…), więc jeden zestaw siatek obsługuje
## wszystkie wyglądy. Gdy biblioteki lub części brak, używana jest prosta bryła zastępcza.
##
## Wygląd opisuje słownik „look" (albo nazwa zestawu z LOOKS). Postać patrzy w stronę -Z.
## Gdy istnieje res://assets/tripo/postacie/<look>.glb (model z Tripo, najlepiej z rigiem
## i animacjami), zostanie użyty zamiast brył — patrz docs/TRIPO.md.

const SKIN_TONES := [Color(0.60, 0.40, 0.27), Color(0.54, 0.35, 0.23), Color(0.66, 0.46, 0.31), Color(0.48, 0.31, 0.21)]
const LINEN := Color(0.94, 0.92, 0.85)
const HAIR := Color(0.05, 0.045, 0.04)
const GOLD := Color(0.95, 0.74, 0.25)
const PARTS_PATH := "res://assets/people/parts.glb"
const METAL_MATERIALS := ["gold", "stripe_a"]

## Gotowe zestawy wyglądu. Pola: skin (indeks lub Color), garment, garment_color, torso (odsłonięty/okryty),
## hair, collar, beard, crown, scale, hold (model w prawej dłoni), hold_left, trim (kolory lamówek).
const LOOKS := {
	"pisarz": {"garment": "kilt_mid", "hair": "bob", "collar": "none", "sash": true},
	"urzednik": {"garment": "kilt_long", "hair": "long", "collar": "gold", "hold": "staff"},
	"kaplan": {"garment": "kilt_long", "hair": "bald", "collar": "none", "sash": true, "skin": 2},
	"arcykaplan": {"garment": "kilt_long", "hair": "bald", "collar": "gold", "sash": true, "sash_color": Color(0.80, 0.62, 0.30), "hold": "staff"},
	"wezyr": {"garment": "vizier", "hair": "long", "collar": "none", "hold": "staff", "skin": 2},
	"mitanni": {"garment": "robe", "garment_color": Color(0.90, 0.86, 0.76), "trim": [Color(0.14, 0.28, 0.58), Color(0.66, 0.16, 0.12)], "hair": "headband", "beard": true, "skin": Color(0.74, 0.56, 0.42)},
	"mitanni_sluga": {"garment": "robe", "garment_color": Color(0.72, 0.60, 0.44), "trim": [Color(0.55, 0.18, 0.14)], "hair": "headband", "beard": true, "skin": Color(0.72, 0.54, 0.40)},
	"robotnik": {"garment": "kilt_short", "hair": "short", "collar": "none", "skin": 3},
	"mieszczanin": {"garment": "kilt_mid", "hair": "short", "collar": "none"},
	"kupiec": {"garment": "kilt_long", "hair": "bob", "collar": "blue", "skin": 1},
	"kobieta": {"garment": "dress", "hair": "tripartite", "collar": "blue", "skin": 2, "sex": "f"},
	"zolnierz": {"garment": "kilt_short", "hair": "cap", "collar": "none", "hold": "spear", "hold_left": "shield", "skin": 1},
	"wachlarzowy": {"garment": "kilt_mid", "hair": "bob", "collar": "gold", "hold": "fan_ostrich"},
	"przewoznik": {"garment": "kilt_short", "hair": "cap", "collar": "none", "skin": 3},
	"faraon": {"garment": "kilt_royal", "hair": "khepresh", "collar": "gold", "armlets": true, "skin": 0},
	"krolowa": {"garment": "dress", "hair": "tripartite", "crown": "plumes", "collar": "gold", "armlets": true, "skin": 2, "sex": "f"},
}

var look: Dictionary = {}
var move_speed := 0.0            # m/s — ustawia sterownik (gracz/NPC); steruje animacją chodu
var talking := false
var seated := false
var seat_height := 0.5

var _phase := 0.0
var _t := 0.0
var _bow := 0.0
var _bow_target := 0.0
var _hips: Node3D
var _spine: Node3D
var _neck: Node3D
var _sh_l: Node3D
var _sh_r: Node3D
var _el_l: Node3D
var _el_r: Node3D
var _hip_l: Node3D
var _hip_r: Node3D
var _knee_l: Node3D
var _knee_r: Node3D
var _hand_l: Node3D
var _hand_r: Node3D
var _item_l: Node3D
var _item_r: Node3D
var _custom: Node3D              # model z Tripo (zamiast brył)
var _custom_anim: AnimationPlayer
var _skin: Color
var _long_garment := false
var _garment: Node3D
var _garment_part := ""
var _seat_drape: Node3D          # długa szata w pozycji siedzącej: część na udach + część zwisająca z kolan
const HIP_HEIGHT := 0.94          # wysokość bioder nad ziemią w postawie stojącej

var _tint: Dictionary = {}       # nazwa materiału części -> kolor dla tej postaci

static var _mesh_cache: Dictionary = {}
static var _parts: Dictionary = {}          # nazwa części -> Mesh (z parts.glb)
static var _parts_loaded := false


static func create(look_def) -> Puppet:
	var p := Puppet.new()
	var d: Dictionary = {}
	var look_name := ""
	if typeof(look_def) == TYPE_STRING:
		look_name = look_def
		d = LOOKS.get(look_def, LOOKS["mieszczanin"]).duplicate(true)
	elif typeof(look_def) == TYPE_DICTIONARY:
		look_name = String(look_def.get("base", ""))
		d = LOOKS.get(look_name, {}).duplicate(true)
		for k in look_def:
			d[k] = look_def[k]
	p.look = d
	p._build(look_name)
	return p


# ---------------------------------------------------------------------- budowa
func _build(look_name: String) -> void:
	var s: float = float(look.get("scale", 1.0))
	scale = Vector3.ONE * s
	var custom_path := "res://assets/tripo/postacie/%s.glb" % look_name
	if look_name != "" and ResourceLoader.exists(custom_path):
		_custom = (load(custom_path) as PackedScene).instantiate()
		_custom.rotation_degrees.y = 180.0     # modele z potoku Tripo patrzą w +Z
		add_child(_custom)
		_custom_anim = _find_anim(_custom)
		return

	var skin = look.get("skin", 0)
	_skin = skin if typeof(skin) == TYPE_COLOR else SKIN_TONES[int(skin) % SKIN_TONES.size()]
	var garment: String = look.get("garment", "kilt_mid")
	var gcol: Color = look.get("garment_color", LINEN)
	var trims: Array = look.get("trim", [])
	var female: bool = look.get("sex", "m") == "f"
	_long_garment = garment in ["kilt_long", "vizier", "dress", "robe"]
	_load_parts()
	_tint = {
		"skin": _skin, "garment": gcol, "garment_shade": gcol.darkened(0.10),
		"trim1": trims[0] if trims.size() > 0 else Color(0.14, 0.28, 0.58),
		"trim2": trims[1] if trims.size() > 1 else (trims[0] if trims.size() > 0 else Color(0.66, 0.16, 0.12)),
		"hair": HAIR, "gold": GOLD, "linen": LINEN,
		"eye_white": Color(0.93, 0.91, 0.86), "eye_dark": Color(0.04, 0.03, 0.03),
		"lips": _skin.lerp(Color(0.55, 0.20, 0.16), 0.35), "sandal": Color(0.5, 0.38, 0.2),
		"collar_a": Color(0.16, 0.36, 0.66), "collar_b": Color(0.16, 0.56, 0.52),
		"crown_blue": Color(0.10, 0.25, 0.62), "crown_red": Color(0.72, 0.18, 0.12),
		"stripe_a": Color(0.92, 0.75, 0.28), "stripe_b": Color(0.14, 0.26, 0.58),
	}

	_hips = _node(self, Vector3(0, HIP_HEIGHT, 0))
	_spine = _node(_hips, Vector3.ZERO)

	# tułów
	var torso_col := _skin
	if garment in ["robe", "dress"]:
		torso_col = gcol
	var torso_ok := false
	if female and garment == "dress":
		torso_ok = _model(_spine, "torso_f") != null
	if not torso_ok:
		torso_ok = _model(_spine, "torso_m", {"skin": torso_col}) != null
	if not torso_ok:
		var torso := _part(_spine, _capsule(0.15, 0.56), Vector3(0, 0.27, 0), torso_col)
		torso.scale = Vector3(1.28, 1.0, 0.82)
	if _model(_spine, "neck") == null:
		_part(_spine, _cyl(0.05, 0.055, 0.09), Vector3(0, 0.56, 0), _skin)                # szyja
	if look.get("sash", false):
		var sash_col: Color = look.get("sash_color", LINEN)
		if _model(_spine, "sash", {}, sash_col) == null:
			var sash := _part(_spine, _box(Vector3(0.09, 0.62, 0.30)), Vector3(0.0, 0.27, 0.0), sash_col)
			sash.rotation_degrees = Vector3(0, 0, 38)
			sash.scale = Vector3(1, 1, 0.92)

	# szata / spódniczka — na własnym węźle, żeby przy siadaniu układała się na udach
	_garment = _node(_hips, Vector3.ZERO)
	var garment_part: String = {"vizier": "robe_vizier"}.get(garment, garment)
	_garment_part = garment_part
	if _model(_garment, garment_part) != null:
		if garment == "vizier":
			_model(_spine, "vizier_straps")
		elif garment == "robe" and trims.size() > 0:
			_model(_spine, "robe_band")
	else:
		match garment:
			"kilt_short":
				_part(_garment, _cyl(0.175, 0.215, 0.34), Vector3(0, -0.13, 0), gcol)
			"kilt_mid":
				_part(_garment, _cyl(0.175, 0.225, 0.46), Vector3(0, -0.19, 0), gcol)
				_part(_garment, _box(Vector3(0.10, 0.34, 0.03)), Vector3(0, -0.2, -0.215), gcol.darkened(0.06)).rotation_degrees.x = -4
			"kilt_royal":
				_part(_garment, _cyl(0.175, 0.225, 0.46), Vector3(0, -0.19, 0), gcol)
				_part(_garment, _box(Vector3(0.12, 0.40, 0.03)), Vector3(0, -0.2, -0.22), GOLD, true)
				_part(_garment, _cyl(0.18, 0.18, 0.05), Vector3(0, 0.04, 0), GOLD, true)
			"kilt_long":
				_part(_garment, _cyl(0.175, 0.25, 0.78), Vector3(0, -0.35, 0), gcol)
			"vizier":
				_part(_garment, _cyl(0.19, 0.26, 1.16), Vector3(0, -0.16, 0), gcol)               # szata od piersi do kostek
				for sx in [-1.0, 1.0]:
					_part(_spine, _box(Vector3(0.025, 0.2, 0.025)), Vector3(0.07 * sx, 0.48, -0.1), gcol).rotation_degrees.z = 14 * sx
			"dress":
				_part(_garment, _cyl(0.17, 0.2, 0.80), Vector3(0, -0.36, 0), gcol)
			"robe":
				_part(_garment, _cyl(0.19, 0.27, 0.82), Vector3(0, -0.36, 0), gcol)
				for i in trims.size():
					_part(_garment, _cyl(0.262 - 0.012 * i, 0.275 - 0.012 * i, 0.05), Vector3(0, -0.74 + 0.16 * i, 0), trims[i])
				if trims.size() > 0:
					var band := _part(_spine, _box(Vector3(0.07, 0.6, 0.29)), Vector3(0, 0.27, 0), trims[0])
					band.rotation_degrees.z = -34

	# kołnierz (wesech)
	var collar: String = look.get("collar", "none")
	if collar != "none":
		var collar_tint := {"collar_a": GOLD, "collar_b": Color(0.10, 0.38, 0.44)} if collar == "gold" else {"collar_a": Color(0.16, 0.36, 0.66), "collar_b": Color(0.90, 0.88, 0.80)}
		if _model(_spine, "collar", collar_tint) == null:
			var cc := GOLD if collar == "gold" else Color(0.16, 0.36, 0.66)
			var cm := _part(_spine, _cyl(0.085, 0.205, 0.07), Vector3(0, 0.5, 0), cc, collar == "gold")
			cm.scale = Vector3(1.1, 1.0, 0.86)

	# głowa
	_neck = _node(_spine, Vector3(0, 0.62, 0))
	var head_ok := false
	if female:
		head_ok = _model(_neck, "head_f") != null
	if not head_ok:
		head_ok = _model(_neck, "head_m") != null
	if not head_ok:
		var head := _part(_neck, _sphere(0.105), Vector3(0, 0.07, 0), _skin)
		head.scale = Vector3(0.94, 1.12, 1.0)
		for sx in [-1.0, 1.0]:
			_part(_neck, _sphere(0.013), Vector3(0.04 * sx, 0.085, -0.094), Color(0.03, 0.03, 0.03))   # oczy
		_part(_neck, _box(Vector3(0.022, 0.035, 0.03)), Vector3(0, 0.055, -0.105), _skin.darkened(0.08))  # nos
	_build_hair(look.get("hair", "short"))
	if look.get("beard", false):
		if _model(_neck, "beard") == null:
			var b := _part(_neck, _sphere(0.085), Vector3(0, 0.0, -0.04), HAIR)
			b.scale = Vector3(0.95, 0.9, 0.8)
	if look.has("crown"):
		_build_crown(look["crown"])

	# ręce
	var sleeve := gcol if garment == "robe" else _skin
	_sh_l = _node(_spine, Vector3(-0.215, 0.47, 0))
	_sh_r = _node(_spine, Vector3(0.215, 0.47, 0))
	for sh in [_sh_l, _sh_r]:
		if _model(sh, "arm_upper", {"skin": sleeve}) == null:
			_part(sh, _capsule(0.05, 0.31), Vector3(0, -0.14, 0), sleeve)
		if look.get("armlets", false):
			if _model(sh, "armlet") == null:
				_part(sh, _cyl(0.056, 0.056, 0.04), Vector3(0, -0.12, 0), GOLD, true)
	_el_l = _node(_sh_l, Vector3(0, -0.29, 0))
	_el_r = _node(_sh_r, Vector3(0, -0.29, 0))
	for el in [_el_l, _el_r]:
		if _model(el, "arm_lower") == null:
			_part(el, _capsule(0.042, 0.29), Vector3(0, -0.13, 0), _skin)
	_hand_l = _node(_el_l, Vector3(0, -0.29, 0))
	_hand_r = _node(_el_r, Vector3(0, -0.29, 0))
	if _model(_hand_l, "hand_l") == null:
		_part(_hand_l, _sphere(0.048), Vector3.ZERO, _skin)
	if _model(_hand_r, "hand_r") == null:
		_part(_hand_r, _sphere(0.048), Vector3.ZERO, _skin)
	_item_l = _node(_hand_l, Vector3.ZERO)
	_item_r = _node(_hand_r, Vector3.ZERO)

	# nogi
	_hip_l = _node(_hips, Vector3(-0.09, -0.02, 0))
	_hip_r = _node(_hips, Vector3(0.09, -0.02, 0))
	for hp in [_hip_l, _hip_r]:
		if _model(hp, "leg_upper") == null:
			_part(hp, _capsule(0.07, 0.46), Vector3(0, -0.21, 0), _skin)
	_knee_l = _node(_hip_l, Vector3(0, -0.44, 0))
	_knee_r = _node(_hip_r, Vector3(0, -0.44, 0))
	for kn in [_knee_l, _knee_r]:
		if _model(kn, "leg_lower") == null:
			_part(kn, _capsule(0.055, 0.44), Vector3(0, -0.2, 0), _skin)
			_part(kn, _box(Vector3(0.09, 0.05, 0.22)), Vector3(0, -0.445, -0.05), _skin.darkened(0.1))   # stopa
			_part(kn, _box(Vector3(0.1, 0.015, 0.25)), Vector3(0, -0.475, -0.05), Color(0.5, 0.38, 0.2))  # sandał

	if look.has("hold"):
		hold(look["hold"], "right")
	if look.has("hold_left"):
		hold(look["hold_left"], "left")


func _build_hair(kind: String) -> void:
	var part: String = {"khepresh": "crown_khepresh", "nemes": "crown_nemes"}.get(kind, "hair_" + kind)
	if kind == "bald" or _model(_neck, part) != null:
		return
	match kind:
		"short":
			var h := _part(_neck, _sphere(0.11), Vector3(0, 0.095, 0.012), HAIR)
			h.scale = Vector3(0.96, 0.95, 1.0)
		"bob":
			var h := _part(_neck, _sphere(0.118), Vector3(0, 0.1, 0.015), HAIR)
			h.scale = Vector3(1.0, 0.98, 1.02)
			_part(_neck, _box(Vector3(0.235, 0.15, 0.13)), Vector3(0, 0.01, 0.045), HAIR)
		"long":
			var h := _part(_neck, _sphere(0.12), Vector3(0, 0.1, 0.015), HAIR)
			h.scale = Vector3(1.02, 0.98, 1.04)
			_part(_neck, _box(Vector3(0.26, 0.24, 0.15)), Vector3(0, -0.03, 0.05), HAIR)
		"tripartite":
			var h := _part(_neck, _sphere(0.122), Vector3(0, 0.1, 0.015), HAIR)
			h.scale = Vector3(1.04, 0.98, 1.05)
			_part(_neck, _box(Vector3(0.25, 0.32, 0.10)), Vector3(0, -0.07, 0.075), HAIR)
			for sx in [-1.0, 1.0]:
				_part(_neck, _box(Vector3(0.06, 0.3, 0.07)), Vector3(0.105 * sx, -0.08, -0.05), HAIR)
			_part(_neck, _cyl(0.123, 0.123, 0.02), Vector3(0, 0.13, 0.012), GOLD, true)
		"cap":
			var h := _part(_neck, _sphere(0.114), Vector3(0, 0.1, 0.012), LINEN.darkened(0.05))
			h.scale = Vector3(1.0, 0.92, 1.03)
			_part(_neck, _box(Vector3(0.2, 0.1, 0.05)), Vector3(0, 0.03, 0.1), LINEN.darkened(0.05))
		"headband":
			var h := _part(_neck, _sphere(0.118), Vector3(0, 0.1, 0.015), HAIR)
			h.scale = Vector3(1.0, 0.98, 1.03)
			_part(_neck, _box(Vector3(0.22, 0.22, 0.12)), Vector3(0, -0.02, 0.06), HAIR)
			_part(_neck, _cyl(0.121, 0.121, 0.025), Vector3(0, 0.135, 0.012), Color(0.86, 0.82, 0.7))
		"khepresh":
			# błękitna korona (chepresz) z ureuszem
			var blue := Color(0.10, 0.25, 0.62)
			var c := _part(_neck, _sphere(0.135), Vector3(0, 0.15, 0.03), blue)
			c.scale = Vector3(1.0, 1.25, 1.12)
			_part(_neck, _cyl(0.118, 0.112, 0.05), Vector3(0, 0.105, 0.005), GOLD, true)
			_part(_neck, _capsule(0.012, 0.09), Vector3(0, 0.18, -0.125), GOLD, true)
		"nemes":
			var stripe := Color(0.92, 0.75, 0.28)
			var c := _part(_neck, _sphere(0.125), Vector3(0, 0.11, 0.01), stripe)
			c.scale = Vector3(1.1, 0.95, 1.05)
			_part(_neck, _box(Vector3(0.3, 0.26, 0.06)), Vector3(0, -0.02, 0.07), Color(0.14, 0.26, 0.58))
			for sx in [-1.0, 1.0]:
				_part(_neck, _box(Vector3(0.07, 0.3, 0.05)), Vector3(0.11 * sx, -0.09, -0.04), stripe)
			_part(_neck, _capsule(0.012, 0.07), Vector3(0, 0.17, -0.115), GOLD, true)


func _build_crown(kind: String) -> void:
	if _model(_neck, "crown_" + kind) != null:
		return
	if kind == "plumes":
		# modius z dwoma wysokimi piórami i tarczą słoneczną
		_part(_neck, _cyl(0.075, 0.085, 0.07), Vector3(0, 0.235, 0.01), GOLD, true)
		for sx in [-1.0, 1.0]:
			var pl := _part(_neck, _box(Vector3(0.05, 0.34, 0.012)), Vector3(0.032 * sx, 0.44, 0.012), GOLD, true)
			pl.rotation_degrees.z = -3.0 * sx
		var disc := _part(_neck, _cyl(0.05, 0.05, 0.012), Vector3(0, 0.33, -0.01), Color(0.85, 0.25, 0.12))
		disc.rotation_degrees.x = 90


# ------------------------------------------------------- części z biblioteki
static func _load_parts() -> void:
	if _parts_loaded:
		return
	_parts_loaded = true
	if not ResourceLoader.exists(PARTS_PATH):
		return
	var scene: Node = (load(PARTS_PATH) as PackedScene).instantiate()
	_collect_parts(scene)
	scene.free()


static func _collect_parts(n: Node) -> void:
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		_parts[String(n.name)] = (n as MeshInstance3D).mesh
	for c in n.get_children():
		_collect_parts(c)


func _model(parent: Node3D, part: String, tint_override: Dictionary = {}, all_color = null) -> MeshInstance3D:
	## Wstawia część z biblioteki i barwi jej powierzchnie wg nazw materiałów. Zwraca null, gdy części brak.
	## tint_override: kolory tylko dla tej części; all_color: jeden kolor dla wszystkich powierzchni.
	if not _parts.has(part):
		return null
	var mesh: Mesh = _parts[part]
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.name = part
	for i in mesh.get_surface_count():
		var src := mesh.surface_get_material(i)
		var mat_name := String(src.resource_name) if src else ""
		var color: Color = Color(0.8, 0.2, 0.8)
		if all_color != null:
			color = all_color
		elif tint_override.has(mat_name):
			color = tint_override[mat_name]
		elif _tint.has(mat_name):
			color = _tint[mat_name]
		elif src is BaseMaterial3D:
			color = (src as BaseMaterial3D).albedo_color
		var metal: bool = all_color == null and (mat_name in METAL_MATERIALS or color.is_equal_approx(GOLD))
		mi.set_surface_override_material(i, Materials.color_mat(color, 0.35 if metal else 0.85, 1.0 if metal else 0.0))
	parent.add_child(mi)
	return mi


func _find_anim(n: Node) -> AnimationPlayer:
	if n is AnimationPlayer:
		return n
	for c in n.get_children():
		var r := _find_anim(c)
		if r:
			return r
	return null


# --------------------------------------------------------------- cegiełki siatek
func _node(parent: Node3D, pos: Vector3) -> Node3D:
	var n := Node3D.new()
	n.position = pos
	parent.add_child(n)
	return n


func _part(parent: Node3D, mesh: Mesh, pos: Vector3, color: Color, metal := false) -> MeshInstance3D:
	var mi := MeshInstance3D.new()
	mi.mesh = mesh
	mi.position = pos
	mi.material_override = Materials.color_mat(color, 0.35 if metal else 0.85, 1.0 if metal else 0.0)
	parent.add_child(mi)
	return mi


static func _capsule(r: float, h: float) -> Mesh:
	var key := "cap:%.3f:%.3f" % [r, h]
	if not _mesh_cache.has(key):
		var m := CapsuleMesh.new()
		m.radius = r
		m.height = h
		m.radial_segments = 10
		m.rings = 3
		_mesh_cache[key] = m
	return _mesh_cache[key]


static func _sphere(r: float) -> Mesh:
	var key := "sph:%.3f" % r
	if not _mesh_cache.has(key):
		var m := SphereMesh.new()
		m.radius = r
		m.height = r * 2.0
		m.radial_segments = 12
		m.rings = 6
		_mesh_cache[key] = m
	return _mesh_cache[key]


static func _cyl(top: float, bottom: float, h: float) -> Mesh:
	var key := "cyl:%.3f:%.3f:%.3f" % [top, bottom, h]
	if not _mesh_cache.has(key):
		var m := CylinderMesh.new()
		m.top_radius = top
		m.bottom_radius = bottom
		m.height = h
		m.radial_segments = 12
		m.rings = 1
		_mesh_cache[key] = m
	return _mesh_cache[key]


static func _box(size: Vector3) -> Mesh:
	var key := "box:%s" % size
	if not _mesh_cache.has(key):
		var m := BoxMesh.new()
		m.size = size
		_mesh_cache[key] = m
	return _mesh_cache[key]


# ---------------------------------------------------------------------- akcje
func hold(model: String, hand := "right") -> void:
	## Wkłada rekwizyt z zestawu (np. "staff", "spear", "fan_ostrich", "clay_tablet") do dłoni.
	if _custom:
		return
	var slot := _item_r if hand == "right" else _item_l
	for c in slot.get_children():
		c.queue_free()
	if model == "":
		return
	var n := Kit.instance(model)
	slot.add_child(n)
	if model == "shield":
		n.rotation_degrees.y = 90.0 if hand == "left" else -90.0
		n.position = Vector3(-0.06 if hand == "left" else 0.06, 0.1, 0)


func bow(duration := 1.6) -> void:
	## Głęboki ukłon (powitanie dostojnika, audiencja).
	_bow_target = 1.0
	await get_tree().create_timer(duration).timeout
	_bow_target = 0.0


func sit(height := 0.5) -> void:
	seated = true
	seat_height = height


func is_holding_pole() -> bool:
	return look.has("hold") and String(look["hold"]) in ["staff", "spear", "fan_ostrich"]


# ------------------------------------------------------------------- animacja
func _process(delta: float) -> void:
	_t += delta
	if _custom:
		_animate_custom()
		return
	_bow = move_toward(_bow, _bow_target, delta * 2.2)
	var amp: float = clampf(move_speed / 3.2, 0.0, 1.0)
	var run: float = clampf((move_speed - 4.5) / 3.0, 0.0, 1.0)
	_phase += delta * (4.2 + move_speed * 1.45) * (1.0 if amp > 0.01 else 0.0)
	var s := sin(_phase)
	var leg_amp := (0.24 if _long_garment else 0.55) + run * (0.06 if _long_garment else 0.3)
	var knee_amp := (0.38 if _long_garment else 0.7) + run * (0.2 if _long_garment else 0.5)

	if seated:
		_hips.position.y = seat_height + 0.1
		for hp in [_hip_l, _hip_r]:
			hp.rotation.x = PI * 0.5
		for kn in [_knee_l, _knee_r]:
			kn.rotation.x = -PI * 0.5
		_spine.rotation.x = sin(_t * 0.9) * 0.008
		_sh_l.rotation.x = 0.42
		_sh_r.rotation.x = 0.42 + (0.3 + sin(_t * 2.4) * 0.12 if talking else 0.0)
		_el_l.rotation.x = 0.95
		_el_r.rotation.x = 0.95 + (0.4 if talking else 0.0)
		_neck.rotation.y = sin(_t * 0.4) * 0.08
		_drape_seated(true)
		return
	_drape_seated(false)

	_hips.position.y = HIP_HEIGHT + absf(cos(_phase)) * 0.03 * amp - 0.04 * _bow
	_hip_l.rotation.x = s * leg_amp * amp
	_hip_r.rotation.x = -s * leg_amp * amp
	_knee_l.rotation.x = -maxf(0.0, -cos(_phase)) * knee_amp * amp
	_knee_r.rotation.x = -maxf(0.0, cos(_phase)) * knee_amp * amp
	_spine.rotation.x = -0.06 * amp - 0.12 * run + sin(_t * 1.3) * 0.01 - 0.75 * _bow
	_spine.rotation.y = s * 0.07 * amp
	_neck.rotation.x = 0.3 * _bow
	_neck.rotation.y = sin(_t * 0.37 + _phase * 0.0) * 0.1 * (1.0 - amp)

	var arm := 0.5 + run * 0.4
	var lx := -s * arm * amp + sin(_t * 1.1) * 0.02
	var rx := s * arm * amp + sin(_t * 1.1 + 1.0) * 0.02
	var el_l := 0.12 + (0.35 + run * 0.8) * amp
	var el_r := el_l
	if talking and amp < 0.1:
		rx = 0.55 + sin(_t * 2.6) * 0.22
		el_r = 1.0 + sin(_t * 1.9) * 0.3
		lx = 0.1 + sin(_t * 1.7) * 0.08
		el_l = 0.5
	if _item_r.get_child_count() > 0:
		if is_holding_pole():
			rx = 0.38
			el_r = 0.85
		else:
			rx = 0.5
			el_r = 1.25
	if _item_l.get_child_count() > 0:
		lx = 0.3
		el_l = 1.2
	if _bow > 0.01:
		rx = lerpf(rx, 0.9, _bow)
		lx = lerpf(lx, 0.9, _bow)
		el_r = lerpf(el_r, 0.4, _bow)
		el_l = lerpf(el_l, 0.4, _bow)
	_sh_l.rotation.x = lx
	_sh_r.rotation.x = rx
	_sh_l.rotation.z = -0.07
	_sh_r.rotation.z = 0.07
	_el_l.rotation.x = el_l
	_el_r.rotation.x = el_r
	# rekwizyty trzymane pionowo względem postaci
	if _item_r.get_child_count() > 0:
		_item_r.global_basis = global_basis
	if _item_l.get_child_count() > 0:
		_item_l.global_basis = global_basis


func _drape_seated(on: bool) -> void:
	## Sztywna szata nie zgina się w biodrach, więc na siedząco: krótka spódniczka kładzie się na udach,
	## a długa jest zastępowana dwiema skróconymi kopiami — na udach i od kolan w dół.
	if not _long_garment:
		_garment.rotation.x = 1.2 if on else 0.0
		return
	_garment.visible = not on
	if _seat_drape:
		_seat_drape.visible = on
	if not on or _seat_drape:
		return
	_seat_drape = _node(_hips, Vector3.ZERO)
	var part := "kilt_long" if _garment_part == "robe_vizier" else _garment_part
	var lap := _node(_seat_drape, Vector3(0, 0.02, 0.03))
	lap.rotation.x = PI * 0.5
	lap.scale = Vector3(0.92, 0.62, 0.8)
	var fall := _node(_seat_drape, Vector3(0, 0.0, -0.45))
	fall.scale = Vector3(1.0, 0.66, 0.9)
	for holder in [lap, fall]:
		if _model(holder, part) == null:
			_part(holder, _cyl(0.17, 0.22, 0.8), Vector3(0, -0.36, 0), _tint.get("garment", LINEN))


func _animate_custom() -> void:
	## Model zewnętrzny (Tripo): odtwarza animacje, jeśli plik je zawiera. Nazwy są dopasowywane
	## po fragmentach: walk / run / idle (wielkość liter bez znaczenia).
	if _custom_anim == null:
		return
	var want := "idle"
	if move_speed > 4.5:
		want = "run"
	elif move_speed > 0.2:
		want = "walk"
	var pick := ""
	for a in _custom_anim.get_animation_list():
		if String(a).to_lower().contains(want):
			pick = a
			break
	if pick == "" and want == "run":
		for a in _custom_anim.get_animation_list():
			if String(a).to_lower().contains("walk"):
				pick = a
				break
	if pick != "" and _custom_anim.current_animation != pick:
		_custom_anim.play(pick, 0.2)
