class_name Materials
extends RefCounted
## Biblioteka materiałów. Modele z Blendera niosą tylko NAZWY materiałów (paleta w
## tools/blender/kit_common.py) — tutaj każda nazwa dostaje właściwy materiał Godota
## z teksturą nakładaną triplanarnie (bez rozwijania UV).

const TEX := "res://assets/textures/"

# nazwa: {a: albedo, n: normal, tile: rozmiar kafla w metrach, world: triplanar w układzie świata,
#         c: kolor/tinta, r: szorstkość, m: metaliczność, e: emisja, two: dwustronny}
const DEFS := {
	"sandstone": {"a": "sandstone_albedo.jpg", "n": "sandstone_normal.jpg", "tile": 7.0, "world": true, "r": 0.92},
	"sandstone_relief": {"a": "sandstone_relief_albedo.jpg", "n": "sandstone_relief_normal.jpg", "tile": 7.0, "world": true, "r": 0.9},
	"sandstone_dark": {"a": "sandstone_albedo.jpg", "n": "sandstone_normal.jpg", "tile": 7.0, "world": true, "c": Color(0.74, 0.68, 0.62), "r": 0.95},
	"limestone": {"a": "plaster_albedo.jpg", "n": "plaster_normal.jpg", "tile": 4.0, "world": true, "r": 0.85},
	"quartzite": {"a": "quartzite_albedo.jpg", "n": "sandstone_normal.jpg", "tile": 9.0, "world": true, "r": 0.85},
	"granite": {"a": "granite_albedo.jpg", "tile": 3.0, "world": true, "r": 0.5},
	"granite_relief": {"a": "granite_relief_albedo.jpg", "n": "granite_relief_normal.jpg", "tile": 3.2, "world": true, "r": 0.5},
	"granite_black": {"a": "granite_black_albedo.jpg", "tile": 1.5, "r": 0.42},
	"mudbrick": {"a": "mudbrick_albedo.jpg", "n": "mudbrick_normal.jpg", "tile": 3.2, "world": true, "r": 1.0},
	"plaster": {"a": "plaster_albedo.jpg", "n": "plaster_normal.jpg", "tile": 5.0, "world": true, "r": 0.9},
	"plaster_painted": {"a": "plaster_painted_albedo.jpg", "tile": 2.4, "world": true, "r": 0.88},
	"paving": {"a": "paving_albedo.jpg", "n": "paving_normal.jpg", "tile": 6.0, "world": true, "c": Color(0.80, 0.75, 0.66), "r": 0.9},
	"wood": {"a": "wood_albedo.jpg", "tile": 1.6, "r": 0.8},
	"wood_dark": {"a": "wood_albedo.jpg", "tile": 1.6, "c": Color(0.55, 0.5, 0.5), "r": 0.75},
	"reed": {"a": "reed_albedo.jpg", "tile": 1.2, "r": 0.95},
	"rope": {"c": Color(0.66, 0.56, 0.38), "r": 1.0},
	"gold": {"c": Color(1.0, 0.76, 0.26), "r": 0.28, "m": 1.0},
	"bronze": {"c": Color(0.62, 0.42, 0.22), "r": 0.42, "m": 1.0},
	"paint_blue": {"c": Color(0.10, 0.30, 0.62), "r": 0.8},
	"paint_red": {"c": Color(0.66, 0.16, 0.10), "r": 0.8},
	"paint_green": {"c": Color(0.16, 0.48, 0.28), "r": 0.8},
	"paint_yellow": {"c": Color(0.92, 0.72, 0.20), "r": 0.8},
	"paint_white": {"c": Color(0.95, 0.93, 0.88), "r": 0.8},
	"paint_black": {"c": Color(0.06, 0.06, 0.06), "r": 0.8},
	"linen": {"a": "linen_albedo.jpg", "tile": 0.8, "r": 0.95, "two": true},
	"cloth_red": {"a": "linen_albedo.jpg", "tile": 0.8, "c": Color(0.66, 0.15, 0.11), "r": 0.95, "two": true},
	"cloth_blue": {"a": "linen_albedo.jpg", "tile": 0.8, "c": Color(0.16, 0.28, 0.56), "r": 0.95, "two": true},
	"cloth_stripe": {"a": "cloth_stripe_albedo.jpg", "tile": 1.6, "r": 0.95, "two": true},
	"pottery": {"c": Color(0.66, 0.36, 0.22), "r": 0.85},
	"food": {"c": Color(0.78, 0.58, 0.30), "r": 0.9},
	"palm_trunk": {"a": "palm_trunk_albedo.jpg", "n": "palm_trunk_normal.jpg", "tile": 1.4, "r": 1.0},
	"palm_leaf": {"c": Color(0.25, 0.43, 0.17), "r": 0.75, "two": true},
	"leaf_dark": {"c": Color(0.17, 0.33, 0.14), "r": 0.85},
	"papyrus_green": {"c": Color(0.33, 0.53, 0.22), "r": 0.8, "two": true},
	"dark_void": {"c": Color(0.03, 0.025, 0.02), "r": 1.0},
	"fire": {"c": Color(1.0, 0.55, 0.12), "e": 3.5},
	"clay_tablet": {"c": Color(0.62, 0.50, 0.38), "r": 0.9},
	"hide": {"c": Color(0.78, 0.70, 0.60), "r": 0.9},
	"feather": {"c": Color(0.93, 0.91, 0.87), "r": 0.9, "two": true},
	# materiały terenu / świata (nie z palety Blendera)
	"sand": {"a": "sand_albedo.jpg", "n": "sand_normal.jpg", "tile": 14.0, "world": true, "c": Color(0.86, 0.78, 0.64), "r": 1.0},
	"silt": {"a": "silt_albedo.jpg", "tile": 9.0, "world": true, "r": 1.0},
	"field": {"a": "field_albedo.jpg", "tile": 11.0, "world": true, "c": Color(0.60, 0.68, 0.46), "r": 1.0},
	"road": {"a": "sand_albedo.jpg", "n": "sand_normal.jpg", "tile": 9.0, "world": true, "c": Color(0.70, 0.62, 0.52), "r": 1.0},
	"rock": {"a": "sand_albedo.jpg", "n": "sand_normal.jpg", "tile": 46.0, "world": true, "c": Color(0.84, 0.72, 0.56), "r": 1.0},
	"ceiling_stars": {"a": "ceiling_stars_albedo.jpg", "tile": 4.0, "world": true, "r": 0.9},
	"palace_floor": {"a": "palace_floor_albedo.jpg", "uv": true, "r": 0.85},
}

static var _cache: Dictionary = {}


static func has(name: String) -> bool:
	return DEFS.has(name)


static func get_mat(name: String) -> Material:
	if _cache.has(name):
		return _cache[name]
	if not DEFS.has(name):
		push_warning("Nieznany materiał: %s" % name)
		name = "sandstone"
		if _cache.has(name):
			return _cache[name]
	var d: Dictionary = DEFS[name]
	var m := StandardMaterial3D.new()
	m.resource_name = name
	m.albedo_color = d.get("c", Color.WHITE)
	m.roughness = d.get("r", 0.85)
	m.metallic = d.get("m", 0.0)
	if d.has("m"):
		m.metallic_specular = 0.6
	if d.has("a"):
		m.albedo_texture = load(TEX + d["a"])
	if d.has("n"):
		m.normal_enabled = true
		m.normal_texture = load(TEX + d["n"])
		m.normal_scale = 0.9
	if d.has("a") and not d.get("uv", false):
		m.uv1_triplanar = true
		m.uv1_world_triplanar = d.get("world", false)
		var s: float = 1.0 / float(d.get("tile", 4.0))
		m.uv1_scale = Vector3(s, s, s)
		m.uv1_triplanar_sharpness = 4.0
	if d.has("e"):
		m.emission_enabled = true
		m.emission = d["c"]
		m.emission_energy_multiplier = d["e"]
	if d.get("two", false):
		m.cull_mode = BaseMaterial3D.CULL_DISABLED
	m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS_ANISOTROPIC
	_cache[name] = m
	return m


static func color_mat(color: Color, roughness := 0.85, metallic := 0.0) -> StandardMaterial3D:
	## Prosty materiał jednobarwny (postacie, drobne elementy) — buforowany po kolorze.
	var key := "c:%s:%.2f:%.2f" % [color.to_html(), roughness, metallic]
	if _cache.has(key):
		return _cache[key]
	var m := StandardMaterial3D.new()
	m.albedo_color = color
	m.roughness = roughness
	m.metallic = metallic
	_cache[key] = m
	return m


static func apply_to(node: Node) -> void:
	## Podmienia w poddrzewie materiały o nazwach z palety na materiały z biblioteki.
	if node is MeshInstance3D:
		var mi := node as MeshInstance3D
		if mi.mesh:
			for i in mi.mesh.get_surface_count():
				var src := mi.mesh.surface_get_material(i)
				if src and DEFS.has(src.resource_name):
					mi.set_surface_override_material(i, get_mat(src.resource_name))
	for c in node.get_children():
		apply_to(c)
