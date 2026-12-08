extends WorldBase
## TEBY (Waset) za panowania Amenhotepa III, ok. połowy XIV w. p.n.e.
##
## Świat jest SKOMPRESOWANY: zachowuje wzajemne położenie i orientację miejsc (Nil płynie na
## północ; świątynie na wschodnim brzegu; pałac Malkata i Kolosy na zachodnim), ale odległości
## między zespołami są wielokrotnie skrócone (w rzeczywistości Luksor–Karnak to ok. 2,7 km).
## Same budowle mają rozmiary zbliżone do rzeczywistych.
##
## Układ współrzędnych: +X = wschód, -Z = północ. Modele z zestawu: yaw 0 → przód ku +Z (południe).
##
## Stan zabudowy odpowiada czasom Amenhotepa III: w Luksorze NIE MA jeszcze pylonu, dziedzińca
## i obelisków Ramzesa II, a w Karnaku — Wielkiej Sali Hypostylowej (Seti I / Ramzes II).
## Zastrzeżenia co do rekonstrukcji: docs/RZETELNOSC.md.

const NILE_E := -70.0         # krawędź wschodniego brzegu
const NILE_W := -190.0        # krawędź zachodniego brzegu
const LUX := Vector3(0, 0, 0) # oś Luksoru: x = 0, wejście od północy
const KAR_Z := -170.0         # oś główna Karnaku (wschód–zachód)
const MAL_Z := 120.0          # oś pałacu Malkata

var _rng := RandomNumberGenerator.new()
var _bank_gaps_e: Array = []  # przerwy w niewidzialnej barierze brzegu (nabrzeża) [z0, z1]
var _houses: Array = []


func showcase_camera() -> Array:
	return [Vector3(-34, 15, 196), Vector3(2, 9, 262)]


func build() -> void:
	_rng.seed = 1352
	_environment()
	_terrain()
	_luxor()
	_processional_way()
	_karnak()
	_west_bank()
	_malkata()
	_vegetation()
	_river_traffic()
	_population()
	_paths()
	_zones()


# ============================================================ niebo i światło
func _environment() -> void:
	var sky_mat := ProceduralSkyMaterial.new()
	sky_mat.sky_top_color = Color(0.17, 0.38, 0.74)
	sky_mat.sky_horizon_color = Color(0.80, 0.80, 0.74)
	sky_mat.sky_curve = 0.12
	sky_mat.ground_bottom_color = Color(0.52, 0.44, 0.32)
	sky_mat.ground_horizon_color = Color(0.80, 0.78, 0.70)
	sky_mat.sun_angle_max = 28.0
	sky_mat.sun_curve = 0.12
	var sky := Sky.new()
	sky.sky_material = sky_mat
	var e := Environment.new()
	e.background_mode = Environment.BG_SKY
	e.sky = sky
	e.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	e.ambient_light_color = Color(0.72, 0.72, 0.76)      # cienie lekko chłodne, ale nie niebieskie
	e.ambient_light_energy = 0.62
	e.reflected_light_source = Environment.REFLECTION_SOURCE_SKY
	e.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	e.tonemap_white = 2.6
	e.fog_enabled = true
	e.fog_light_color = Color(0.86, 0.80, 0.68)
	e.fog_density = 0.0011
	e.fog_sky_affect = 0.15
	e.glow_enabled = true
	e.glow_intensity = 0.35
	e.glow_bloom = 0.05
	e.ssao_enabled = true            # tylko Forward+/Mobile; w Compatibility ignorowane
	env = WorldEnvironment.new()
	env.environment = e
	add_child(env)

	sun = DirectionalLight3D.new()
	sun.light_color = Color(1.0, 0.95, 0.84)
	sun.light_energy = 1.12
	sun.shadow_enabled = true
	sun.directional_shadow_mode = DirectionalLight3D.SHADOW_PARALLEL_4_SPLITS
	sun.directional_shadow_max_distance = 260.0
	sun.shadow_bias = 0.06
	sun.shadow_normal_bias = 1.5
	add_child(sun)
	# słońce na północnym zachodzie, wysoko — oświetla fasady północne (Luksor) i zachodnie (Karnak)
	sun.look_at_from_position(Vector3(-0.62, 1.05, -0.5) * 100.0, Vector3.ZERO)


func bank_of(pos: Vector3) -> String:
	## Brzeg Nilu, na którym leży punkt („wschod" / „zachod") — przydatne w testach i logice przepraw.
	return "wschod" if pos.x > (NILE_E + NILE_W) * 0.5 else "zachod"


# ===================================================================== teren
func _land(x0: float, x1: float, z0: float, z1: float, material := "sand") -> void:
	var size := Vector2(absf(x1 - x0), absf(z1 - z0))
	var c := Vector3((x0 + x1) * 0.5, 0, (z0 + z1) * 0.5)
	ground_patch(c, size, material, 0.0)
	collider_box(c + Vector3(0, -1.0, 0), Vector3(size.x, 2.0, size.y))


func _wall_invisible(a: Vector3, b: Vector3) -> void:
	var d := b - a
	collider_box((a + b) * 0.5 + Vector3(0, 2.0, 0), Vector3(d.length(), 6.0, 0.6), rad_to_deg(atan2(-d.z, d.x)))


func _water(x0: float, x1: float, z0: float, z1: float, y := -0.55) -> void:
	var mi := MeshInstance3D.new()
	var pm := PlaneMesh.new()
	pm.size = Vector2(absf(x1 - x0), absf(z1 - z0))
	mi.mesh = pm
	var sm := ShaderMaterial.new()
	sm.shader = load("res://assets/shaders/water.gdshader")
	sm.set_shader_parameter("normal_a", load("res://assets/textures/water_normal_a.jpg"))
	sm.set_shader_parameter("normal_b", load("res://assets/textures/water_normal_b.jpg"))
	mi.material_override = sm
	mi.position = Vector3((x0 + x1) * 0.5, y, (z0 + z1) * 0.5)
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


func _terrain() -> void:
	# brzeg wschodni i zachodni (z wycięciem na basen portowy Birket Habu)
	_land(NILE_E, 1300, -1000, 1000)
	_land(-1300, NILE_W, -1000, 85)
	_land(-1300, NILE_W, 155, 1000)
	_land(-1300, -262, 85, 155)
	# dno i woda
	ground_patch(Vector3(-150, -2.2, 0), Vector2(260, 2000), "silt", 0.0)
	_water(-264, NILE_E + 2, -1000, 1000)
	# skarpy brzegowe (muł)
	for side in [[NILE_E, 1.0], [NILE_W, -1.0]]:
		var mi := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(9, 2000)
		mi.mesh = pm
		mi.material_override = Materials.get_mat("silt")
		mi.position = Vector3(side[0] - side[1] * 4.3, -0.9, 0)
		mi.rotation_degrees.z = 12.5 * side[1]
		add_child(mi)
	# pas pól uprawnych nad rzeką
	ground_patch(Vector3(-52, 0, 30), Vector2(34, 300), "field", 0.015)
	ground_patch(Vector3(-52, 0, 330), Vector2(34, 120), "field", 0.015)
	ground_patch(Vector3(-52, 0, -300), Vector2(34, 200), "field", 0.015)
	ground_patch(Vector3(-232, 0, -160), Vector2(82, 470), "field", 0.015)
	ground_patch(Vector3(-232, 0, 300), Vector2(82, 280), "field", 0.015)
	ground_patch(Vector3(60, 0, 560), Vector2(400, 300), "field", 0.015)

	# niewidzialne bariery: granice świata
	_wall_invisible(Vector3(-470, 0, -340), Vector3(340, 0, -340))
	_wall_invisible(Vector3(-470, 0, 460), Vector3(340, 0, 460))
	_wall_invisible(Vector3(340, 0, -340), Vector3(340, 0, 460))
	_wall_invisible(Vector3(-470, 0, -340), Vector3(-470, 0, 460))
	# brzeg zachodni i basen Birket Habu
	_wall_invisible(Vector3(NILE_W, 0, -340), Vector3(NILE_W, 0, 85))
	_wall_invisible(Vector3(NILE_W, 0, 155), Vector3(NILE_W, 0, 460))
	_wall_invisible(Vector3(-262, 0, 85), Vector3(NILE_W, 0, 85))
	_wall_invisible(Vector3(-262, 0, 155), Vector3(NILE_W, 0, 155))
	_wall_invisible(Vector3(-262, 0, 85), Vector3(-262, 0, 109))
	_wall_invisible(Vector3(-262, 0, 131), Vector3(-262, 0, 155))

	# nabrzeża wschodnie (Luksor, Karnak) i bariera brzegu między nimi
	_quay_east(251.0, 30.0)
	_quay_east(KAR_Z, 26.0)
	var z := -340.0
	_bank_gaps_e.sort_custom(func(a, b): return a[0] < b[0])
	for g in _bank_gaps_e:
		_wall_invisible(Vector3(NILE_E, 0, z), Vector3(NILE_E, 0, g[0]))
		z = g[1]
	_wall_invisible(Vector3(NILE_E, 0, z), Vector3(NILE_E, 0, 460))

	# wzgórza: Góry Tebańskie na zachodzie, pustynia na wschodzie
	_hills(-1150, -455, -900, 900, 34, 60, true)
	_hills(520, 1250, -900, 900, 20, 44, false)


func _quay_east(zc: float, length: float) -> void:
	## Kamienne nabrzeże wysunięte w rzekę; gracz może wejść na jego płytę.
	var x0 := NILE_E - 13.0
	block(Vector3((x0 + NILE_E) * 0.5, -2.2, zc), Vector3(13.0, 2.2, length), "sandstone_dark")
	ground_patch(Vector3((x0 + NILE_E) * 0.5, 0, zc), Vector2(13.0, length), "paving", 0.02)
	for sz: float in [-1.0, 1.0]:                      # pachoły cumownicze
		block(Vector3(x0 + 0.8, 0, zc + sz * (length * 0.5 - 1.2)), Vector3(0.7, 0.9, 0.7), "sandstone", true)
	_wall_invisible(Vector3(x0, 0, zc - length * 0.5), Vector3(x0, 0, zc + length * 0.5))
	_wall_invisible(Vector3(x0, 0, zc - length * 0.5), Vector3(NILE_E, 0, zc - length * 0.5))
	_wall_invisible(Vector3(x0, 0, zc + length * 0.5), Vector3(NILE_E, 0, zc + length * 0.5))
	_bank_gaps_e.append([zc - length * 0.5, zc + length * 0.5])


func _hills(x0: float, x1: float, z0: float, z1: float, nx: int, nz: int, west: bool) -> void:
	## Pasmo wzgórz z siatki wysokości (szum). west=true: stroma ściana od wschodu + szczyt el-Qurn.
	var noise := FastNoiseLite.new()
	noise.seed = 7 if west else 11
	noise.frequency = 0.006
	noise.fractal_octaves = 4
	var st := SurfaceTool.new()
	st.begin(Mesh.PRIMITIVE_TRIANGLES)
	var h := func(x: float, z: float) -> float:
		var t: float = (x1 - x) / (x1 - x0) if west else (x - x0) / (x1 - x0)   # 0 przy dolinie
		var rise: float = smoothstep(0.0, 0.32, t)
		var base: float = (95.0 if west else 40.0) * rise
		var n: float = noise.get_noise_2d(x, z)
		var v: float = base * (0.72 + 0.5 * n) + rise * 22.0 * absf(noise.get_noise_2d(x * 3.1, z * 3.1))
		if west:
			var d: float = Vector2(x + 650.0, z + 60.0).length()
			v += maxf(0.0, 1.0 - d / 210.0) * 75.0                      # piramidalny szczyt nad nekropolą
		return maxf(v - 1.5, -1.5)
	for iz in nz:
		for ix in nx:
			var xa := lerpf(x0, x1, float(ix) / nx)
			var xb := lerpf(x0, x1, float(ix + 1) / nx)
			var za := lerpf(z0, z1, float(iz) / nz)
			var zb := lerpf(z0, z1, float(iz + 1) / nz)
			var p00 := Vector3(xa, h.call(xa, za), za)
			var p10 := Vector3(xb, h.call(xb, za), za)
			var p01 := Vector3(xa, h.call(xa, zb), zb)
			var p11 := Vector3(xb, h.call(xb, zb), zb)
			for tri in [[p00, p10, p11], [p00, p11, p01]]:
				for p in tri:
					st.add_vertex(p)
	st.generate_normals()
	var mi := MeshInstance3D.new()
	mi.mesh = st.commit()
	mi.material_override = Materials.get_mat("rock")
	mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(mi)


# ======================================================= elementy wielokrotne
func _batch_x(model: String, xform: Transform3D) -> void:
	if not _mm_batches.has(model):
		_mm_batches[model] = []
	_mm_batches[model].append(xform)


func wall_run(a: Vector3, b: Vector3, model := "wall_cavetto", s := 1.0, seg_len := 6.0, height := 9.0, thickness := 1.7) -> void:
	## Ciąg segmentów muru od a do b (dopasowuje długość segmentów), z jednym koliderem.
	var d := b - a
	var length := d.length()
	var n: int = maxi(1, roundi(length / (seg_len * s)))
	var sx := length / (n * seg_len)
	var yaw := atan2(-d.z, d.x)
	var basis := Basis(Vector3.UP, yaw) * Basis.from_scale(Vector3(sx, s, s))
	for i in n:
		_batch_x(model, Transform3D(basis, a + d * ((i + 0.5) / n)))
	collider_box((a + b) * 0.5 + Vector3(0, height * s * 0.5, 0), Vector3(length, height * s, thickness * s), rad_to_deg(yaw))


func pylon(center: Vector3, yaw_deg: float, s := 1.0, flagpoles := 2, override_material := "") -> void:
	## Pylon: dwie wieże + brama pośrodku. yaw 0 → fasada ku +Z. flagpoles: liczba masztów na wieżę.
	var rot := Basis(Vector3.UP, deg_to_rad(yaw_deg))
	for sx: float in [-1.0, 1.0]:
		var tp := center + rot * Vector3(sx * 14.0 * s, 0, 0)
		var t := spawn("pylon_tower", tp, yaw_deg, s)
		if override_material != "":
			_override(t, override_material)
		collider_box(tp + Vector3(0, 10.0 * s, 0), Vector3(21.0 * s, 20.0 * s, 8.0 * s), yaw_deg)
		for f in flagpoles:
			var lx := sx * 14.0 * s + (5.5 if f == 0 else -5.5) * s
			spawn("flagpole", center + rot * Vector3(lx, 0, 4.25 * s), yaw_deg, s)
	var g := spawn("pylon_gate", center, yaw_deg, s)
	if override_material != "":
		_override(g, override_material)
	for sx: float in [-1.0, 1.0]:
		collider_box(center + rot * Vector3(sx * 3.15 * s, 0, 0) + Vector3(0, 6.5 * s, 0), Vector3(1.7 * s, 13.0 * s, 7.0 * s), yaw_deg)


func closed_gate(center: Vector3, yaw_deg: float, s := 0.8) -> void:
	## Portal z zamkniętym (ciemnym) przejściem — wejście do części dostępnej tylko kapłanom.
	var rot := Basis(Vector3.UP, deg_to_rad(yaw_deg))
	spawn("pylon_gate", center, yaw_deg, s)
	for sx: float in [-1.0, 1.0]:
		collider_box(center + rot * Vector3(sx * 3.15 * s, 0, 0) + Vector3(0, 6.5 * s, 0), Vector3(1.7 * s, 13.0 * s, 7.0 * s), yaw_deg)
	block(center + rot * Vector3(0, 0, -1.2 * s), Vector3(4.7 * s, 9.1 * s, 0.5), "dark_void", true, yaw_deg)
	# skrzydła drzwi z drewna okutego brązem
	for sx: float in [-1.0, 1.0]:
		block(center + rot * Vector3(sx * 1.16 * s, 0, -0.8 * s), Vector3(2.25 * s, 8.9 * s, 0.18), "wood_dark", false, yaw_deg)
		block(center + rot * Vector3(sx * 1.16 * s, 4.4 * s, -0.68 * s), Vector3(2.25 * s, 0.25, 0.08), "bronze", false, yaw_deg)
		block(center + rot * Vector3(sx * 1.16 * s, 1.6 * s, -0.68 * s), Vector3(2.25 * s, 0.25, 0.08), "bronze", false, yaw_deg)


func _override(n: Node, material: String) -> void:
	if n is MeshInstance3D:
		for i in (n as MeshInstance3D).mesh.get_surface_count():
			(n as MeshInstance3D).set_surface_override_material(i, Materials.get_mat(material))
	for c in n.get_children():
		_override(c, material)


func column(model: String, pos: Vector3, s := 1.0) -> void:
	var r := 1.35 if model == "column_papyrus_open" else (0.85 if model == "column_papyrus_bud" else 0.3)
	var h := 16.0 if model == "column_papyrus_open" else (10.0 if model == "column_papyrus_bud" else 6.0)
	batch(model, pos, _rng.randf_range(0, 360), s, r * s, h * s)


func prop(model: String, pos: Vector3, yaw := 0.0, s := 1.0, solid_radius := 0.0) -> void:
	batch(model, pos, yaw, s, solid_radius, 1.6)


func light(pos: Vector3, color := Color(1.0, 0.72, 0.42), energy := 2.2, light_range := 16.0) -> void:
	var l := OmniLight3D.new()
	l.position = pos
	l.light_color = color
	l.light_energy = energy
	l.omni_range = light_range
	l.omni_attenuation = 1.3
	l.shadow_enabled = false
	add_child(l)


# ==================================================================== LUKSOR
func _luxor() -> void:
	## Ipet-resyt („Południowe Sanktuarium") — świątynia Amenhotepa III. Oś x = 0, wejście od północy.
	# --- przystań i droga do świątyni
	ground_patch(Vector3(-46, 0, 251), Vector2(48, 9), "road", 0.03)
	ground_patch(Vector3(-22, 0, 232), Vector2(9, 46), "road", 0.03)
	ground_patch(Vector3(0, 0, 214), Vector2(64, 36), "paving", 0.035)
	add_anchor("luksor_przystan", Vector3(-73, 0, 251), 90)
	add_anchor("luksor_statek", Vector3(-89.5, 0, 251), 0)
	add_anchor("luksor_nabrzeze_dary", Vector3(-76, 0, 243), 0)
	add_anchor("luksor_mane", Vector3(-66, 0, 248), 250)
	add_anchor("luksor_keliya", Vector3(-70, 0, 256.5), 300)
	add_anchor("luksor_plac", Vector3(0, 0, 212), 180)

	# --- kolumnada procesyjna (w budowie): 2 × 7 kolumn papirusowych o otwartych kapitelach
	for i in 7:
		for sx: float in [-1.0, 1.0]:
			column("column_papyrus_open", Vector3(5.6 * sx, 0, 236.0 + i * 7.6))
	for sx: float in [-1.0, 1.0]:                                   # architrawy — ułożone tylko częściowo
		var az0 := 234.6
		var az1 := 283.0 if sx < 0 else 268.0
		block(Vector3(5.6 * sx, 16.0, (az0 + az1) * 0.5), Vector3(2.5, 1.7, az1 - az0), "sandstone", false)
	ground_patch(Vector3(0, 0, 259), Vector2(24, 56), "paving", 0.035)
	# niedokończone mury boczne (różne wysokości), rusztowania, rampa z cegły mułowej, sanie z blokiem
	var heights_w := [7.5, 7.0, 5.5, 4.0, 2.6, 5.0]
	var heights_e := [6.0, 3.2, 2.2, 4.4, 6.5, 7.5]
	for i in 6:
		var zc := 236.5 + i * 9.0
		block(Vector3(-11.5, 0, zc), Vector3(1.8, heights_w[i], 9.0), "sandstone")
		block(Vector3(11.5, 0, zc), Vector3(1.8, heights_e[i], 9.0), "sandstone")
	spawn("scaffold", Vector3(-9.6, 0, 263.5), 90, 1.0)
	spawn("scaffold", Vector3(9.6, 0, 245.5), -90, 1.0)
	spawn("scaffold", Vector3(9.6, 0, 254.5), -90, 0.8)
	spawn("ramp_mudbrick", Vector3(18.5, 0, 258.0), 90, 1.0, "trimesh")
	spawn("stone_sledge", Vector3(15, 0, 222), 150, 1.0, "box")
	spawn("stone_sledge", Vector3(21.5, 0, 240.5), 180, 1.0, "box")
	for p in [Vector3(-17, 0, 224), Vector3(-19.5, 0, 226.2), Vector3(-17.4, 1.15, 225)]:
		block(p, Vector3(2.4, 1.15, 1.2), "sandstone", true, 12)
	add_anchor("luksor_kolumnada", Vector3(0, 0, 240), 180)
	add_anchor("luksor_budowniczy", Vector3(-6.8, 0, 229.5), 60)

	# --- dziedziniec słoneczny: perystyl z podwójnymi rzędami kolumn o kapitelach-pąkach
	var S := 1.3                                             # mur 9 m × 1,3 = 11,7 m
	var cz0 := 288.5
	var cz1 := 344.0
	wall_run(Vector3(-27, 0, cz0), Vector3(-3.7, 0, cz0), "wall_cavetto", S)
	wall_run(Vector3(3.7, 0, cz0), Vector3(27, 0, cz0), "wall_cavetto", S)
	wall_run(Vector3(-27, 0, cz0), Vector3(-27, 0, cz1 + 24), "wall_cavetto", S)
	wall_run(Vector3(27, 0, cz0), Vector3(27, 0, cz1 + 24), "wall_cavetto", S)
	ground_patch(Vector3(0, 0, 328), Vector2(54, 82), "paving", 0.035)
	var zs: Array = []
	for i in 12:
		zs.append(294.5 + i * 4.2)
	for sx: float in [-1.0, 1.0]:
		for z: float in zs:
			column("column_papyrus_bud", Vector3(21.6 * sx, 0, z))
			column("column_papyrus_bud", Vector3(17.4 * sx, 0, z))
		for xx: float in [6.6, 10.8]:
			column("column_papyrus_bud", Vector3(xx * sx, 0, 294.5))
			column("column_papyrus_bud", Vector3(xx * sx, 0, 298.7))
		# architrawy i strop portyków bocznych
		block(Vector3(21.6 * sx, 10.0, 318.2), Vector3(1.3, 1.2, 50.0), "sandstone", false)
		block(Vector3(17.4 * sx, 10.0, 318.2), Vector3(1.3, 1.2, 50.0), "sandstone", false)
		block(Vector3(21.6 * sx, 11.2, 318.2), Vector3(10.6, 0.6, 51.5), "sandstone", false)
		block(Vector3(21.5 * sx, 11.14, 318.2), Vector3(10.0, 0.06, 51.0), "ceiling_stars", false)
		# portyk północny
		block(Vector3(10.2 * sx, 10.0, 294.5), Vector3(12.6, 1.2, 1.3), "sandstone", false)
		block(Vector3(10.2 * sx, 10.0, 298.7), Vector3(12.6, 1.2, 1.3), "sandstone", false)
		block(Vector3(10.4 * sx, 11.2, 295.3), Vector3(12.6, 0.6, 9.0), "sandstone", false)
		block(Vector3(10.4 * sx, 11.14, 295.3), Vector3(12.2, 0.06, 8.6), "ceiling_stars", false)
	# ołtarz ofiarny obok osi (oś zostaje wolna dla procesji i dla szlaku)
	prop("offering_table", Vector3(8.0, 0, 324), -90, 1.0, 0.8)
	prop("brazier", Vector3(8.0, 0, 321.4), 0, 1.0, 0.3)
	prop("brazier", Vector3(8.0, 0, 326.6), 0, 1.0, 0.3)
	add_anchor("luksor_dziedziniec", Vector3(0, 0, 310), 180)
	add_anchor("luksor_kaplan", Vector3(4.5, 0, 327), 330)

	# --- sala hypostylowa (4 × 8 kolumn) przed częścią sanktuaryjną
	for r in 4:
		for sx: float in [-1.0, 1.0]:
			for xx: float in [3.9, 8.1, 12.3, 16.5]:
				column("column_papyrus_bud", Vector3(xx * sx, 0, 349.5 + r * 4.2))
	for sx: float in [-1.0, 1.0]:
		for xx: float in [3.9, 8.1, 12.3, 16.5]:
			block(Vector3(xx * sx, 10.0, 355.8), Vector3(1.2, 1.2, 16.0), "sandstone", false)
	block(Vector3(0, 11.2, 356.5), Vector3(52.0, 0.7, 20.5), "sandstone", false)
	block(Vector3(0, 11.13, 356.5), Vector3(51.0, 0.07, 19.8), "ceiling_stars", false)
	light(Vector3(0, 6.5, 356), Color(1.0, 0.8, 0.55), 1.6, 22.0)
	# --- część sanktuaryjna: zamknięta bryła za portalem (dostępna tylko dla kapłanów)
	wall_run(Vector3(-27, 0, 368), Vector3(-2.6, 0, 368), "wall_cavetto", S)
	wall_run(Vector3(2.6, 0, 368), Vector3(27, 0, 368), "wall_cavetto", S)
	wall_run(Vector3(-27, 0, 368), Vector3(-27, 0, 408), "wall_cavetto", S)
	wall_run(Vector3(27, 0, 368), Vector3(27, 0, 408), "wall_cavetto", S)
	wall_run(Vector3(-27, 0, 408), Vector3(27, 0, 408), "wall_cavetto", S)
	block(Vector3(0, 10.9, 388), Vector3(53.0, 0.6, 39.0), "sandstone", false)
	closed_gate(Vector3(0, 0, 366.4), 180, 0.8)
	prop("brazier", Vector3(-4.4, 0, 362.5), 0, 1.0, 0.3)
	prop("brazier", Vector3(4.4, 0, 362.5), 0, 1.0, 0.3)
	light(Vector3(0, 3.0, 361), Color(1.0, 0.62, 0.3), 2.0, 12.0)
	add_anchor("luksor_sanktuarium", Vector3(0, 0, 359.5), 180)
	add_anchor("luksor_stroz", Vector3(-2.6, 0, 361.5), 20)


# ========================================================== DROGA PROCESYJNA
func _processional_way() -> void:
	## Droga procesyjna Luksor → Karnak (oś x = 0) przez miasto Waset.
	ground_patch(Vector3(0, 0, 66), Vector2(11, 262), "paving", 0.03)
	# sfinksy przy wylocie drogi z Luksoru (rozmieszczenie umowne — zob. docs/RZETELNOSC.md)
	for i in 6:
		var z := 190.0 - i * 9.0
		prop("sphinx_human", Vector3(-8.2, 0, z), 90, 1.0, 1.4)
		prop("sphinx_human", Vector3(8.2, 0, z), -90, 1.0, 1.4)
	add_anchor("droga_sfinksy", Vector3(0, 0, 172), 0)

	# stacja barki (kiosk-kaplica) na osi drogi
	spawn("barque_station", Vector3(0, 0, 70), 0, 1.0, "trimesh")
	spawn("sacred_barque", Vector3(0, 1.5, 70), 0, 1.0)
	collider_box(Vector3(0, 1.6, 70), Vector3(1.6, 1.8, 4.8))
	ground_patch(Vector3(-9.5, 0, 70), Vector2(5, 26), "road", 0.03)
	ground_patch(Vector3(9.5, 0, 70), Vector2(5, 26), "road", 0.03)
	add_anchor("droga_stacja_barki", Vector3(5.6, 0, 80.5), 330)
	add_anchor("droga_kaplan_barki", Vector3(-5.2, 0, 80.0), 30)

	# targ
	ground_patch(Vector3(-22, 0, 118), Vector2(32, 30), "road", 0.03)
	ground_patch(Vector3(22, 0, 118), Vector2(32, 30), "road", 0.03)
	var stalls := [[-12, 108, 90], [-12, 116, 90], [-12, 124, 90], [12, 110, -90], [12, 118, -90], [12, 126, -90], [-22, 104, 0], [22, 131, 180]]
	var goods := ["basket_fruit", "jar_amphora", "jar_storage", "basket_fruit"]
	for i in stalls.size():
		var st: Array = stalls[i]
		var sp := Vector3(st[0], 0, st[1])
		spawn("market_stall", sp, st[2], 1.0)
		var rot := Basis(Vector3.UP, deg_to_rad(st[2]))
		for k in 3:
			prop(goods[(i + k) % goods.size()], sp + rot * Vector3(-0.9 + k * 0.9, 0.35, 0.1), _rng.randf_range(0, 360), 1.0)
		prop("jar_storage", sp + rot * Vector3(2.1, 0, 0.4), 0, 1.0, 0.35)
	add_anchor("targ", Vector3(4.5, 0, 117), 270)
	add_anchor("targ_kupiec", Vector3(-9.6, 0, 116), 90)

	# zabudowa miasta: domy z cegły mułowej po obu stronach drogi
	var lots := [
		[-24, 176, 90], [-36, 160, 0], [-22, 148, 90], [-40, 140, 180], [24, 178, -90], [38, 164, 0], [23, 150, -90], [42, 146, 180],
		[-40, 118, 90], [-52, 100, 0], [40, 116, -90], [54, 132, 0], [-26, 90, 90], [-42, 80, 180], [26, 94, -90], [44, 84, 0],
		[-24, 44, 90], [-38, 30, 0], [-24, 16, 90], [-44, 8, 180], [24, 42, -90], [40, 28, 0], [24, 14, -90], [46, 4, 180],
		[-26, -12, 90], [-40, -28, 0], [26, -14, -90], [42, -30, 0], [58, 60, 90], [-58, 56, -90], [62, 20, 0], [-60, 150, 0],
	]
	for i in lots.size():
		var l: Array = lots[i]
		var two := i % 3 == 1
		var model := "house_b" if two else "house_a"
		var pos := Vector3(l[0], 0, l[1])
		spawn(model, pos, l[2], 1.0)
		var sz := Vector3(8.0, 6.6, 7.0) if two else Vector3(7.0, 3.6, 6.0)
		collider_box(pos + Vector3(0, sz.y * 0.5, 0), sz + Vector3(0.6, 0, 0.6) if two else sz, l[2])
		_houses.append(pos)
		if i % 2 == 0:
			var rot := Basis(Vector3.UP, deg_to_rad(l[2]))
			prop("jar_storage", pos + rot * Vector3(2.2, 0, 3.8), 0, 1.0, 0.35)
			prop("jar_amphora", pos + rot * Vector3(2.9, 0, 3.6), 40, 1.0, 0.3)

	# odcinek przed Karnakiem: sfinksy baranogłowe (zwierzę Amona)
	for i in 4:
		var z := -24.0 - i * 9.0
		prop("sphinx_ram", Vector3(-8.2, 0, z), 90, 1.0, 1.4)
		prop("sphinx_ram", Vector3(8.2, 0, z), -90, 1.0, 1.4)


# ==================================================================== KARNAK
func _karnak() -> void:
	## Ipet-isut — zespół świątynny Amona-Re. Oś główna W–E (z = KAR_Z), fasada ku Nilowi (zachód).
	var z0 := KAR_Z
	# --- aleja od przystani do III pylonu
	ground_patch(Vector3(-52, 0, z0), Vector2(40, 11), "paving", 0.035)
	ground_patch(Vector3(-52, 0, z0), Vector2(40, 26), "road", 0.03)
	add_anchor("karnak_przystan", Vector3(-74, 0, z0), 270)
	add_anchor("karnak_lodz", Vector3(-88.5, 0, z0), 0)
	add_anchor("karnak_przewoznik", Vector3(-79.5, 0, z0 + 3.5), 90)

	# --- III pylon (Amenhotep III): fasada świątyni w czasach scenariusza
	pylon(Vector3(-28, 0, z0), -90, 1.0, 2)
	for sz: float in [-1.0, 1.0]:                       # domknięcie narożnika pylon–mur dziedzińca
		block(Vector3(-25.5, 0, z0 + 26.2 * sz), Vector3(5.0, 11.7, 3.6), "sandstone", true)
	add_anchor("karnak_pylon", Vector3(-42, 0, z0), 90)
	add_anchor("karnak_straz", Vector3(-35.5, 0, z0 - 4.2), 270)

	# --- dziedziniec obelisków (między III a IV pylonem); tu dochodzi oś południowa
	var S := 1.3
	ground_patch(Vector3(-2, 0, z0), Vector2(54, 56), "paving", 0.035)
	wall_run(Vector3(-23, 0, z0 - 27), Vector3(24, 0, z0 - 27), "wall_cavetto", S)
	wall_run(Vector3(-23, 0, z0 + 27), Vector3(-4.5, 0, z0 + 27), "wall_cavetto", S)
	wall_run(Vector3(4.5, 0, z0 + 27), Vector3(24, 0, z0 + 27), "wall_cavetto", S)
	# obeliski Totmesa I przed IV pylonem
	for sz: float in [-1.0, 1.0]:
		spawn("obelisk", Vector3(11, 0, z0 + 7.5 * sz), 0, 1.0)
		collider_box(Vector3(11, 2.0, z0 + 7.5 * sz), Vector3(3.2, 4.0, 3.2))
	prop("offering_table", Vector3(-4, 0, z0 - 8), 90, 1.0, 0.8)
	add_anchor("karnak_obeliski", Vector3(4, 0, z0), 90)
	add_anchor("karnak_kaplan", Vector3(-3, 0, z0 + 6), 250)

	# --- IV pylon i sala z obeliskami Hatszepsut
	pylon(Vector3(24, 0, z0), -90, 0.8, 0)
	wall_run(Vector3(24, 0, z0 - 27), Vector3(24, 0, z0 - 19.9), "wall_cavetto", S)
	wall_run(Vector3(24, 0, z0 + 19.9), Vector3(24, 0, z0 + 27), "wall_cavetto", S)
	ground_patch(Vector3(41, 0, z0), Vector2(28, 34), "paving", 0.035)
	wall_run(Vector3(28, 0, z0 - 16), Vector3(56, 0, z0 - 16), "wall_cavetto", S)
	wall_run(Vector3(28, 0, z0 + 16), Vector3(56, 0, z0 + 16), "wall_cavetto", S)
	wall_run(Vector3(56, 0, z0 - 16), Vector3(56, 0, z0 - 2.6), "wall_cavetto", S)
	wall_run(Vector3(56, 0, z0 + 2.6), Vector3(56, 0, z0 + 16), "wall_cavetto", S)
	for sz: float in [-1.0, 1.0]:
		spawn("obelisk", Vector3(40, 0, z0 + 6.2 * sz), 0, 1.45)
		collider_box(Vector3(40, 2.5, z0 + 6.2 * sz), Vector3(4.7, 5.0, 4.7))
	closed_gate(Vector3(54.6, 0, z0), -90, 0.8)
	prop("brazier", Vector3(50, 0, z0 - 4.2), 0, 1.0, 0.3)
	prop("brazier", Vector3(50, 0, z0 + 4.2), 0, 1.0, 0.3)
	add_anchor("karnak_hatszepsut", Vector3(33, 0, z0), 90)
	# --- część sanktuaryjna (zamknięta)
	wall_run(Vector3(56, 0, z0 - 24), Vector3(118, 0, z0 - 24), "wall_cavetto", S)
	wall_run(Vector3(56, 0, z0 + 24), Vector3(118, 0, z0 + 24), "wall_cavetto", S)
	wall_run(Vector3(118, 0, z0 - 24), Vector3(118, 0, z0 + 24), "wall_cavetto", S)
	wall_run(Vector3(56, 0, z0 - 24), Vector3(56, 0, z0 - 16), "wall_cavetto", S)
	wall_run(Vector3(56, 0, z0 + 16), Vector3(56, 0, z0 + 24), "wall_cavetto", S)
	block(Vector3(87, 10.9, z0), Vector3(61.0, 0.6, 47.0), "sandstone", false)

	# --- oś południowa: dziedziniec i pylon Hatszepsut (VIII), do którego dochodzi droga z Luksoru
	ground_patch(Vector3(0, 0, -104), Vector2(46, 80), "paving", 0.035)
	wall_run(Vector3(-23, 0, z0 + 27), Vector3(-23, 0, -66), "wall_cavetto", S)
	wall_run(Vector3(23, 0, z0 + 27), Vector3(23, 0, -117), "wall_cavetto", S)
	wall_run(Vector3(23, 0, -107), Vector3(23, 0, -66), "wall_cavetto", S)       # przerwa = furta ku jezioru
	pylon(Vector3(0, 0, -66), 0, 0.7, 1)
	wall_run(Vector3(-23, 0, -66), Vector3(-17.4, 0, -66), "wall_cavetto", S)
	wall_run(Vector3(17.4, 0, -66), Vector3(23, 0, -66), "wall_cavetto", S)
	for sx: float in [-1.0, 1.0]:
		spawn("colossus_seated", Vector3(7.5 * sx, 0, -58.0), 0, 0.42, "box")
	add_anchor("karnak_pylon_pd", Vector3(0, 0, -50), 0)
	add_anchor("karnak_dziedziniec_pd", Vector3(0, 0, -108), 0)

	# --- święte jezioro
	var lx0 := 62.0
	var lx1 := 114.0
	var lz0 := -132.0
	var lz1 := -96.0
	ground_patch(Vector3(60, 0, -104), Vector2(140, 76), "road", 0.028)
	block(Vector3((lx0 + lx1) * 0.5, -1.6, (lz0 + lz1) * 0.5), Vector3(lx1 - lx0, 0.2, lz1 - lz0), "silt", false)
	_water(lx0, lx1, lz0, lz1, -0.75)
	for e in [[Vector3(lx0, 0, lz0), Vector3(lx1, 0, lz0)], [Vector3(lx0, 0, lz1), Vector3(lx1, 0, lz1)], [Vector3(lx0, 0, lz0), Vector3(lx0, 0, lz1)], [Vector3(lx1, 0, lz0), Vector3(lx1, 0, lz1)]]:
		var d: Vector3 = e[1] - e[0]
		var mid: Vector3 = (e[0] + e[1]) * 0.5
		block(mid + Vector3(0, -1.6, 0), Vector3(d.length() + 1.4, 2.0, 1.4) if absf(d.x) > 0.1 else Vector3(1.4, 2.0, d.length() + 1.4), "sandstone")
	# schody do wody (dekoracyjne)
	for k in 4:
		block(Vector3(lx0 + 2.0 + k * 0.5, -0.4 - k * 0.3, -114), Vector3(1.0, 0.3, 8.0), "sandstone", false)
	add_anchor("karnak_jezioro", Vector3(57, 0, -114), 90)

	# --- kancelaria i skarbiec domeny Amona (budynek z portykiem przy jeziorze)
	var bx := 42.0
	var bz := -84.0
	block(Vector3(bx, 0, bz), Vector3(26, 0.35, 18), "paving")
	ramp(Vector3(bx, 0, bz - 9.0 - 0.8), 1.6, 0.35, 25.0, 90, "paving")      # podejście od północy
	block(Vector3(bx, 0.35, bz + 5), Vector3(26, 5.2, 8), "plaster")
	block(Vector3(bx, 5.55, bz + 1.5), Vector3(27, 0.5, 16), "sandstone", false)
	for i in 6:
		batch("column_palace", Vector3(bx - 11 + i * 4.4, 0.35, bz - 5.4), 0, 0.87, 0.3, 5.2)
	for dx: float in [-7.0, 0.0, 7.0]:
		block(Vector3(bx + dx, 0.35, bz + 0.9), Vector3(1.6, 2.6, 0.3), "dark_void", false)
	for sx: float in [-1.0, 1.0]:
		block(Vector3(bx + 13.2 * sx, 0, bz - 2.5), Vector3(0.6, 5.5, 7.5), "plaster")
	prop("chest_gifts", Vector3(bx - 6.0, 0.35, bz - 2.2), 20, 1.0, 0.5)
	prop("gold_rings", Vector3(bx - 4.4, 0.35, bz - 2.6), 0, 1.0)
	prop("jar_storage", Vector3(bx + 9, 0.35, bz - 0.4), 0, 1.0, 0.35)
	prop("jar_storage", Vector3(bx + 10, 0.35, bz - 0.8), 0, 1.0, 0.35)
	prop("jar_amphora", Vector3(bx + 10.8, 0.35, bz - 0.2), 0, 1.0, 0.3)
	# rampa wejściowa na podest
	block(Vector3(bx, 0.0, bz - 9.4), Vector3(8, 0.18, 1.2), "paving")
	add_anchor("kancelaria", Vector3(bx, 0, bz - 12.5), 180)
	add_anchor("kancelaria_wezyr", Vector3(bx + 3.2, 0.35, bz - 3.0), 0)
	add_anchor("kancelaria_skarbnik", Vector3(bx - 5.4, 0.35, bz - 4.2), 20)
	add_anchor("kancelaria_pisarz", Vector3(bx - 9.5, 0.35, bz - 1.6), 0)


# ============================================================ BRZEG ZACHODNI
func _west_bank() -> void:
	## Kolosy przed świątynią grobową Amenhotepa III (Kom el-Hettan) i droga od przystani.
	ground_patch(Vector3(-273, 0, 28), Vector2(8, 200), "road", 0.03)
	ground_patch(Vector3(-285, 0, -71), Vector2(40, 12), "road", 0.03)
	for sz: float in [-1.0, 1.0]:
		spawn("colossus_seated", Vector3(-304, 0, -71 + 9.5 * sz), 90, 1.0)
		collider_box(Vector3(-304, 5, -71 + 9.5 * sz), Vector3(11.5, 10, 8.4))
	# pylon świątyni grobowej — cegła mułowa bielona (bryła umowna)
	pylon(Vector3(-336, 0, -71), 90, 0.9, 0, "plaster")
	wall_run(Vector3(-336, 0, -71 - 22.4), Vector3(-336, 0, -71 - 110), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	wall_run(Vector3(-336, 0, -71 + 22.4), Vector3(-336, 0, -71 + 78), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	for i in 5:
		for sz: float in [-1.0, 1.0]:
			prop("statue_sekhmet", Vector3(-314 - i * 3.4, 0, -71 + 4.4 * sz), 90, 1.0, 0.5)
	add_anchor("kolosy", Vector3(-289, 0, -71), 270)
	add_anchor("zachod_droga", Vector3(-273, 0, 40), 0)


# =================================================================== MALKATA
func _malkata() -> void:
	## Pałac Amenhotepa III („Dom Radości") nad basenem portowym Birket Habu. Oś z = MAL_Z, wejście od wschodu.
	var z0 := MAL_Z
	# --- przystań pałacowa na zachodnim krańcu basenu
	block(Vector3(-258, -2.2, z0), Vector3(8, 2.2, 22), "sandstone_dark")
	ground_patch(Vector3(-258, 0, z0), Vector2(8, 22), "paving", 0.02)
	ground_patch(Vector3(-274, 0, z0), Vector2(24, 12), "paving", 0.03)
	_wall_invisible(Vector3(-254, 0, z0 - 11), Vector3(-254, 0, z0 + 11))
	_wall_invisible(Vector3(-262, 0, z0 - 11), Vector3(-254, 0, z0 - 11))
	_wall_invisible(Vector3(-262, 0, z0 + 11), Vector3(-254, 0, z0 + 11))
	add_anchor("malkata_przystan", Vector3(-259, 0, z0), 270)
	add_anchor("malkata_lodz", Vector3(-248.5, 0, z0), 0)
	add_anchor("malkata_przewoznik", Vector3(-257, 0, z0 - 6.5), 250)

	# --- mur obwodowy i brama
	var wx := -286.0
	wall_run(Vector3(wx, 0, 52), Vector3(wx, 0, z0 - 5), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	wall_run(Vector3(wx, 0, z0 + 5), Vector3(wx, 0, 188), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	wall_run(Vector3(wx, 0, 52), Vector3(-404, 0, 52), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	wall_run(Vector3(wx, 0, 188), Vector3(-404, 0, 188), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	wall_run(Vector3(-404, 0, 52), Vector3(-404, 0, 188), "wall_mudbrick", 1.0, 10.0, 7.0, 2.4)
	spawn("gate_palace", Vector3(wx, 0, z0), 90, 1.0)
	for sz: float in [-1.0, 1.0]:
		collider_box(Vector3(wx, 3.5, z0 + 3.3 * sz), Vector3(3.0, 7.0, 3.4))
	spawn("flagpole", Vector3(wx + 2.4, 0, z0 - 6.2), 0, 0.5)
	spawn("flagpole", Vector3(wx + 2.4, 0, z0 + 6.2), 0, 0.5)
	add_anchor("malkata_brama", Vector3(-279, 0, z0), 270)
	add_anchor("malkata_straznik", Vector3(-282.2, 0, z0 - 3.4), 90)

	# --- dziedziniec z sadzawką i ogrodem
	ground_patch(Vector3(-307, 0, z0), Vector2(40, 12), "paving", 0.035)
	ground_patch(Vector3(-307, 0, z0), Vector2(40, 76), "road", 0.028)
	for sz: float in [-1.0, 1.0]:
		var pz := z0 + 21.0 * sz
		block(Vector3(-307, 0, pz), Vector3(22, 0.3, 13), "limestone")
		block(Vector3(-307, 0.24, pz), Vector3(19.6, 0.02, 10.6), "silt", false)
		_water(-316.8, -297.2, pz - 5.3, pz + 5.3, 0.29)
		for c in [Vector3(-313, 0.3, pz + 3), Vector3(-302, 0.3, pz - 2.5), Vector3(-307, 0.3, pz + 1)]:
			prop("papyrus_clump", c + Vector3(0, -0.4, 0), _rng.randf_range(0, 360), 0.7)
	add_anchor("malkata_dziedziniec", Vector3(-300, 0, z0), 270)

	# --- sala audiencyjna: nawa z dwoma rzędami malowanych kolumn, podwyższenie tronowe na zachodzie
	var hx0 := -384.0            # ściana zachodnia (za tronem)
	var hx1 := -328.0            # front (otwarty portyk od wschodu)
	var hw := 17.0               # połowa szerokości sali
	var hh := 9.0                # wysokość do stropu
	block(Vector3((hx0 + hx1) * 0.5, 0, z0), Vector3(hx1 - hx0 + 8, 0.3, hw * 2 + 4), "limestone")
	ramp(Vector3(hx1 + 4.0 + 0.8, 0, z0), 1.6, 0.3, 19.0, 0, "limestone")      # podejście z dziedzińca
	wall_palace(Vector3(hx0, 0.3, z0 - hw), Vector3(hx0, 0.3, z0 + hw), hh)
	wall_palace(Vector3(hx0, 0.3, z0 - hw), Vector3(hx1, 0.3, z0 - hw), hh)
	wall_palace(Vector3(hx0, 0.3, z0 + hw), Vector3(hx1, 0.3, z0 + hw), hh)
	wall_palace(Vector3(hx1, 0.3, z0 - hw), Vector3(hx1, 0.3, z0 - 9.5), hh)
	wall_palace(Vector3(hx1, 0.3, z0 + 9.5), Vector3(hx1, 0.3, z0 + hw), hh)
	block(Vector3((hx0 + hx1) * 0.5, hh + 0.3, z0), Vector3(hx1 - hx0 + 3, 0.5, hw * 2 + 3), "wood", false)
	block(Vector3((hx0 + hx1) * 0.5, hh + 0.24, z0), Vector3(hx1 - hx0 - 1, 0.06, hw * 2 - 1), "plaster_painted", false)
	# portyk wejściowy
	for sz: float in [-6.0, -2.2, 2.2, 6.0]:
		batch("column_palace", Vector3(hx1 + 0.2, 0.3, z0 + sz), 0, 1.5, 0.42, hh)
	for dz: float in [-13.0, 13.0]:
		block(Vector3(hx1 + 0.75, 0.3, z0 + dz), Vector3(0.12, 4.2, 4.6), "plaster_painted", false)
	# kolumny nawy
	for i in 6:
		for sz: float in [-1.0, 1.0]:
			batch("column_palace", Vector3(-336.0 - i * 6.4, 0.3, z0 + 6.6 * sz), 0, 1.5, 0.42, hh)
	# malowana posadzka nawy (sadzawka z lotosami)
	for k in 3:
		var fl := MeshInstance3D.new()
		var pm := PlaneMesh.new()
		pm.size = Vector2(10.4, 10.4)
		fl.mesh = pm
		fl.material_override = Materials.get_mat("palace_floor")
		fl.position = Vector3(-336.5 - k * 10.6, 0.32, z0)
		add_child(fl)
	# podwyższenie tronowe (przód ku wschodowi)
	spawn("throne_dais", Vector3(-374.0, 0.3, z0), 90, 1.0)
	collider_box(Vector3(-374.5, 0.75, z0), Vector3(5.0, 0.9, 6.0))
	collider_box(Vector3(-371.2, 0.5, z0), Vector3(1.6, 0.45, 2.4))
	for sz: float in [-1.0, 1.0]:
		prop("brazier", Vector3(-366.5, 0.3, z0 + 4.6 * sz), 0, 1.0, 0.3)
		prop("brazier", Vector3(-345.0, 0.3, z0 + 11.5 * sz), 0, 1.0, 0.3)
		light(Vector3(-366.5, 2.2, z0 + 4.6 * sz), Color(1.0, 0.66, 0.36), 2.4, 15.0)
		light(Vector3(-345.0, 2.2, z0 + 11.5 * sz), Color(1.0, 0.66, 0.36), 1.8, 14.0)
	light(Vector3(-356, 7.0, z0), Color(1.0, 0.88, 0.7), 1.4, 30.0)
	light(Vector3(-374, 5.0, z0), Color(1.0, 0.85, 0.6), 1.6, 12.0)
	for sz: float in [-1.0, 1.0]:                                    # skrzynie i dzbany pod ścianami
		prop("jar_storage", Vector3(-340, 0.3, z0 + 15.2 * sz), 0, 1.0, 0.35)
		prop("jar_storage", Vector3(-341.2, 0.3, z0 + 15.4 * sz), 0, 1.0, 0.35)
		prop("chest_gifts", Vector3(-360, 0.3, z0 + 15.0 * sz), 90, 1.0, 0.5)
	# rampa na próg sali
	add_anchor("malkata_sala", Vector3(-333, 0.3, z0), 270)
	add_anchor("malkata_tron_krol", Vector3(-374.9, 1.2, z0 + 0.7), 90)
	add_anchor("malkata_tron_krolowa", Vector3(-374.9, 1.2, z0 - 0.9), 90)
	add_anchor("malkata_audiencja", Vector3(-364.5, 0.3, z0), 270)
	add_anchor("malkata_wezyr", Vector3(-367.5, 0.3, z0 - 4.2), 90)
	add_anchor("malkata_mane", Vector3(-362.0, 0.3, z0 + 3.2), 270)
	add_anchor("malkata_keliya", Vector3(-361.0, 0.3, z0 - 2.6), 270)
	add_anchor("malkata_kapliczka", Vector3(-358.5, 0.3, z0 - 5.4), 0)
	add_anchor("malkata_malowidla", Vector3(-343, 0.3, z0 + 3.0), 180)

	# --- zabudowa towarzysząca (magazyny, domy dworzan) — bryły poglądowe
	for b in [[-300, 76, 0], [-316, 70, 0], [-300, 166, 180], [-318, 170, 180], [-350, 70, 0], [-366, 168, 180]]:
		spawn("house_a", Vector3(b[0], 0, b[1]), b[2], 1.15)
		collider_box(Vector3(b[0], 2, b[1]), Vector3(8.1, 4.2, 7.0), b[2])


func wall_palace(a: Vector3, b: Vector3, height: float) -> void:
	## Ściana pałacowa: bielona cegła mułowa z malowanym pasem (dado) u dołu.
	var d := b - a
	var mid := (a + b) * 0.5
	var along_x := absf(d.x) > absf(d.z)
	var size := Vector3(d.length() + 1.2, height, 1.2) if along_x else Vector3(1.2, height, d.length() + 1.2)
	block(mid, size, "plaster")
	var band := Vector3(d.length() + 1.3, 1.5, 1.3) if along_x else Vector3(1.3, 1.5, d.length() + 1.3)
	block(mid + Vector3(0, 0.02, 0), band, "plaster_painted", false)
	var top := Vector3(d.length() + 1.3, 0.5, 1.3) if along_x else Vector3(1.3, 0.5, d.length() + 1.3)
	block(mid + Vector3(0, height - 1.2, 0), top, "paint_blue", false)


# ================================================================ roślinność
func _free(p: Vector3, r := 5.0) -> bool:
	## Czy miejsce jest wolne od dróg, dziedzińców i domów (zgrubnie).
	if absf(p.x) < 12.0 and p.z > -70 and p.z < 232:
		return false                                          # droga procesyjna
	if absf(p.x) < 31 and p.z > 194 and p.z < 412:
		return false                                          # Luksor
	if p.x > -60 and p.x < 122 and p.z < -60 and p.z > -200:
		return false                                          # Karnak
	if p.x > -64 and p.x < -18 and absf(p.z - 251) < 8:
		return false
	if p.x > -72 and p.x < -30 and absf(p.z - KAR_Z) < 15:
		return false
	if absf(p.x) < 40 and absf(p.z - 118) < 17:
		return false                                          # targ
	if p.x < -284 and p.x > -406 and p.z > 50 and p.z < 190:
		return false                                          # pałac
	if p.x < -268 and p.x > -278:
		return false                                          # droga zachodnia
	if p.x < -280 and p.x > -345 and absf(p.z + 71) < 32:
		return false                                          # Kolosy
	if p.x < -255 and p.x > -286 and absf(p.z - MAL_Z) < 9:
		return false
	for h in _houses:
		if h.distance_to(p) < r + 4.5:
			return false
	return true


func _vegetation() -> void:
	var palms := ["palm_date_a", "palm_date_b"]
	# gaje palmowe: brzeg wschodni, miasto, okolice świątyń, brzeg zachodni
	var areas := [
		[Rect2(-66, -330, 30, 780), 150], [Rect2(-36, -60, 100, 300), 70], [Rect2(34, 190, 60, 230), 30],
		[Rect2(-60, 190, 26, 230), 22], [Rect2(-60, -230, 190, 30), 16], [Rect2(126, -200, 60, 150), 14],
		[Rect2(-268, -330, 74, 400), 80], [Rect2(-268, 160, 74, 290), 60], [Rect2(-284, 60, 14, 120), 6],
		[Rect2(-440, -330, 100, 380), 12],
	]
	for a in areas:
		var rect: Rect2 = a[0]
		for i in int(a[1]):
			var p := Vector3(_rng.randf_range(rect.position.x, rect.end.x), 0, _rng.randf_range(rect.position.y, rect.end.y))
			if not _free(p):
				continue
			if _rng.randf() < 0.82:
				batch(palms[_rng.randi() % 2], p, _rng.randf_range(0, 360), _rng.randf_range(0.8, 1.25), 0.28, 6.0)
			else:
				batch("tree_sycamore", p, _rng.randf_range(0, 360), _rng.randf_range(0.8, 1.2), 0.5, 4.0)
	# szpalery: aleja do III pylonu, dziedziniec pałacu
	for i in 5:
		for sz: float in [-1.0, 1.0]:
			batch("tree_sycamore", Vector3(-66 + i * 7.5, 0, KAR_Z + 9.5 * sz), i * 70.0, 0.85, 0.5, 4.0)
			batch("palm_date_a" if i % 2 == 0 else "palm_date_b", Vector3(-322 + i * 8.0, 0, MAL_Z + 8.5 * sz), i * 55.0, 0.9, 0.28, 6.0)
			batch("tree_sycamore", Vector3(-322 + i * 8.0, 0, MAL_Z + 33.0 * sz), i * 80.0, 0.9, 0.5, 4.0)
	# papirus na brzegach
	for i in 150:
		var east := i % 2 == 0
		var z := _rng.randf_range(-330, 450)
		if east and (absf(z - 251) < 17 or absf(z - KAR_Z) < 15):
			continue
		if not east and z > 82 and z < 158:
			continue
		var x := (NILE_E - _rng.randf_range(0.5, 4.5)) if east else (NILE_W + _rng.randf_range(0.5, 4.5))
		batch("papyrus_clump", Vector3(x, -0.75, z), _rng.randf_range(0, 360), _rng.randf_range(0.9, 1.5))
	for i in 26:                                              # brzegi basenu Birket Habu
		var s := 1.0 if i % 2 == 0 else -1.0
		batch("papyrus_clump", Vector3(_rng.randf_range(-258, -194), -0.75, MAL_Z + s * _rng.randf_range(31.5, 34.0)), _rng.randf_range(0, 360), _rng.randf_range(0.9, 1.4))


# ================================================================ ruch na rzece
func _river_traffic() -> void:
	spawn("boat_river", Vector3(-120, -0.55, 60), 172, 1.0)
	spawn("boat_river", Vector3(-150, -0.55, -260), 8, 0.9)
	spawn("boat_river", Vector3(-136, -0.55, 380), 185, 1.0)
	for b in [[-96, 180, 30], [-170, 20, 200], [-110, -60, 150], [-160, 230, 340], [-100, -230, 10], [-220, 100, 80], [-206, 138, 250]]:
		spawn("boat_skiff", Vector3(b[0], -0.55, b[1]), b[2], 1.0)
	# barka przewozowa przy nabrzeżu Karnaku i przy przystani pałacowej
	spawn("boat_river", Vector3(-88.5, -0.55, KAR_Z), 0, 0.8)
	spawn("boat_river", Vector3(-248.5, -0.55, MAL_Z), 180, 0.8)


# ================================================================ mieszkańcy
func ambient(look, pos: Vector3, heading := 0.0, patrol: Array = [], speed := 1.25) -> Npc:
	var npc := Npc.new()
	add_child(npc)
	npc.position = pos
	npc.setup({"ambient": true, "look": look, "heading": heading, "patrol": patrol, "speed": speed}, self)
	return npc


func _population() -> void:
	# Luksor: budowniczowie i kapłani
	ambient("robotnik", Vector3(13, 0, 224), 300)
	ambient("robotnik", Vector3(16.6, 0, 220.6), 330)
	ambient({"base": "robotnik", "skin": 1}, Vector3(-15, 0, 222), 120, [Vector3(-8, 0, 238), Vector3(-15, 0, 222)], 1.1)
	ambient({"base": "robotnik", "skin": 0}, Vector3(20, 0, 246), 0, [Vector3(20, 0, 268), Vector3(20, 0, 246)], 1.0)
	ambient({"base": "robotnik", "skin": 2}, Vector3(8, 0, 262), 270)
	ambient("kaplan", Vector3(-14, 0, 306), 90, [Vector3(-14, 0, 336), Vector3(14, 0, 336), Vector3(14, 0, 306), Vector3(-14, 0, 306)], 1.1)
	ambient("kaplan", Vector3(9, 0, 352), 200)
	ambient("zolnierz", Vector3(-58, 0, 244.5), 200)
	ambient("zolnierz", Vector3(-58, 0, 257.5), 320)
	ambient("mitanni_sluga", Vector3(-78.5, 0, 258.5), 60)
	ambient("mitanni_sluga", Vector3(-80.0, 0, 245.0), 110)
	# miasto i targ
	ambient("kupiec", Vector3(11.0, 0, 118), 270)
	ambient("kobieta", Vector3(-10.6, 0, 108), 90)
	ambient({"base": "kobieta", "skin": 1, "garment_color": Color(0.9, 0.85, 0.7)}, Vector3(6, 0, 124), 180, [Vector3(-6, 0, 110), Vector3(6, 0, 124)], 1.0)
	ambient("mieszczanin", Vector3(3, 0, 150), 0, [Vector3(-3, 0, 20), Vector3(3, 0, 150)], 1.3)
	ambient({"base": "mieszczanin", "skin": 3}, Vector3(-3.5, 0, 40), 180, [Vector3(3.5, 0, 185), Vector3(-3.5, 0, 40)], 1.25)
	ambient({"base": "mieszczanin", "skin": 1}, Vector3(-18, 0, 122), 90, [Vector3(18, 0, 114), Vector3(-18, 0, 122)], 1.1)
	ambient("kobieta", Vector3(26, 0, 70), 270, [Vector3(12, 0, 90), Vector3(26, 0, 70)], 1.0)
	ambient("robotnik", Vector3(-30, 0, 60), 90, [Vector3(-14, 0, 30), Vector3(-30, 0, 60)], 1.2)
	ambient("kaplan", Vector3(2.2, 0.8, 66.5), 180)
	# Karnak
	ambient("zolnierz", Vector3(-35.5, 0, KAR_Z + 4.2), 270)
	ambient("kaplan", Vector3(-12, 0, KAR_Z - 10), 90, [Vector3(14, 0, KAR_Z - 14), Vector3(14, 0, KAR_Z + 14), Vector3(-12, 0, KAR_Z + 12), Vector3(-12, 0, KAR_Z - 10)], 1.1)
	ambient("kaplan", Vector3(48, 0, KAR_Z + 2.5), 270)
	ambient("kaplan", Vector3(-6, 0, -96), 0, [Vector3(6, 0, -134), Vector3(-6, 0, -96)], 1.15)
	ambient({"base": "pisarz", "skin": 1}, Vector3(48, 0.35, -86), 200)
	ambient("urzednik", Vector3(30, 0, -104), 90, [Vector3(54, 0, -106), Vector3(30, 0, -104)], 1.1)
	ambient("zolnierz", Vector3(-6.6, 0, -60.5), 180)
	ambient("zolnierz", Vector3(6.6, 0, -60.5), 180)
	ambient("przewoznik", Vector3(-80, 0, 259), 250)
	# brzeg zachodni i pałac
	ambient("zolnierz", Vector3(-282.2, 0, MAL_Z + 3.4), 90)
	ambient("robotnik", Vector3(-273, 0, 30), 0, [Vector3(-273, 0, -40), Vector3(-273, 0, 30)], 1.3)
	ambient("kobieta", Vector3(-296, 0, MAL_Z + 12), 200, [Vector3(-318, 0, MAL_Z + 12), Vector3(-296, 0, MAL_Z + 12)], 1.0)
	ambient({"base": "urzednik", "skin": 1}, Vector3(-312, 0, MAL_Z - 11), 30)
	ambient({"base": "kobieta", "skin": 0}, Vector3(-313.2, 0, MAL_Z - 10), 250)
	ambient("wachlarzowy", Vector3(-376.4, 1.2, MAL_Z + 2.2), 90)
	ambient("wachlarzowy", Vector3(-376.4, 1.2, MAL_Z - 2.4), 90)
	ambient("zolnierz", Vector3(-330, 0.3, MAL_Z - 8.2), 90)
	ambient("zolnierz", Vector3(-330, 0.3, MAL_Z + 8.2), 90)
	ambient({"base": "urzednik", "skin": 2}, Vector3(-352, 0.3, MAL_Z + 9.5), 200)
	ambient({"base": "urzednik", "skin": 0}, Vector3(-353.4, 0.3, MAL_Z + 10.4), 150)
	ambient("kobieta", Vector3(-350, 0.3, MAL_Z - 10), 340)
	ambient("kaplan", Vector3(-362, 0.3, MAL_Z - 10.5), 20)


# ============================================================= graf ścieżek
func _paths() -> void:
	add_path([["l_przystan", Vector3(-66, 0, 251)], ["l_droga", Vector3(-24, 0, 251)], ["l_droga2", Vector3(-22, 0, 216)], ["l_plac", Vector3(0, 0, 214)],
		["l_kol_n", Vector3(0, 0, 232)], ["l_kol_s", Vector3(0, 0, 286)], ["l_dziedziniec", Vector3(0, 0, 316)], ["l_hypostyl", Vector3(0, 0, 348)], ["l_sanktuarium", Vector3(0, 0, 361)]])
	add_path(["l_plac", ["d_1", Vector3(0, 0, 190)], ["d_targ", Vector3(0, 0, 117)], ["d_barka_s", Vector3(0, 0, 88)], ["d_barka_e1", Vector3(9.5, 0, 82)],
		["d_barka_e2", Vector3(9.5, 0, 58)], ["d_barka_n", Vector3(0, 0, 52)], ["d_2", Vector3(0, 0, 0)], ["k_pylon_pd", Vector3(0, 0, -56)],
		["k_dz_pd", Vector3(0, 0, -108)], ["k_furta", Vector3(0, 0, KAR_Z + 27)], ["k_dz", Vector3(0, 0, KAR_Z)], ["k_pylon4", Vector3(24, 0, KAR_Z)], ["k_hatszepsut", Vector3(44, 0, KAR_Z)]])
	add_path(["k_dz", ["k_pylon3", Vector3(-28, 0, KAR_Z)], ["k_aleja", Vector3(-50, 0, KAR_Z)], ["k_przystan", Vector3(-74, 0, KAR_Z)]])
	add_path(["k_dz_pd", ["k_furta_e", Vector3(23, 0, -112)], ["k_jezioro", Vector3(42, 0, -108)], ["k_kancelaria", Vector3(42, 0, -96)]])
	add_path(["d_targ", ["d_targ_w", Vector3(-9, 0, 117)]])
	add_path([["m_przystan", Vector3(-259, 0, MAL_Z)], ["m_brama_z", Vector3(-279, 0, MAL_Z)], ["m_brama_w", Vector3(-292, 0, MAL_Z)], ["m_dziedziniec", Vector3(-312, 0, MAL_Z)],
		["m_prog", Vector3(-327, 0.3, MAL_Z)], ["m_nawa", Vector3(-346, 0.3, MAL_Z)], ["m_tron", Vector3(-364, 0.3, MAL_Z)]])
	add_path(["m_brama_z", ["z_droga1", Vector3(-273, 0, 106)], ["z_droga2", Vector3(-273, 0, -66)], ["z_kolosy", Vector3(-289, 0, -71)]])


func _zones() -> void:
	add_zone("Waset — przystań południowa", "Teby, wschodni brzeg Nilu", Vector3(-60, 0, 251), 30)
	add_zone("Ipet-resyt", "„Południowe Sanktuarium” — dzisiejsza Świątynia Luksorska", Vector3(0, 0, 300), 75)
	add_zone("Droga procesyjna", "szlak barki Amona między Ipet-isut a Ipet-resyt", Vector3(0, 0, 60), 105)
	add_zone("Targ w Waset", "wymiana towarów na wagę i miarę", Vector3(0, 0, 118), 24)
	add_zone("Ipet-isut", "„Najbardziej Wybrane z Miejsc” — dzisiejszy Karnak", Vector3(20, 0, -140), 105)
	add_zone("Święte jezioro i kancelaria Amona", "zaplecze wielkiej świątyni", Vector3(60, 0, -100), 36)
	add_zone("Zachodni brzeg", "kraina nekropolii i świątyń grobowych", Vector3(-290, 0, 0), 190)
	add_zone("Kolosy Nebmaatre", "strażnicy świątyni grobowej króla", Vector3(-300, 0, -71), 46)
	add_zone("Per-Hai — „Dom Radości”", "pałac królewski, dzisiejsza Malkata", Vector3(-330, 0, MAL_Z), 78)
