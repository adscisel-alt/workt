extends Node
## Objazd z aparatem: zrzuty ekranu z kluczowych miejsc (do kontroli wizualnej).
## Uruchomienie (wymaga okna, np. xvfb):
##   godot --rendering-driver opengl3 --path . -- --scenario=egipt_poselstwo --skip_intro \
##         --run=res://tools/test/tour.gd --out=/sciezka/na/zrzuty [--only=nazwa1,nazwa2] [--free]
var main: Node
var args: Dictionary

# nazwa, kotwica (gracz), kurs (stopnie; null = z kotwicy), opcjonalnie kamera z powietrza [oko, cel]
const SHOTS := [
	["01_przystan", "luksor_przystan", null],
	["02_kolumnada", "luksor_plac", 180],
	["03_kolumnada_srodek", "luksor_kolumnada", 180],
	["04_dziedziniec", "luksor_dziedziniec", 180],
	["05_sanktuarium", "luksor_sanktuarium", 180],
	["06_sfinksy", "droga_sfinksy", 0],
	["07_stacja_barki", "droga_stacja_barki", null],
	["08_targ", "targ", null],
	["09_karnak_pylon_pd", "karnak_pylon_pd", 0],
	["10_dziedziniec_pd", "karnak_dziedziniec_pd", 0],
	["11_kancelaria", "kancelaria", null],
	["12_jezioro", "karnak_jezioro", null],
	["13_obeliski", "karnak_obeliski", null],
	["14_hatszepsut", "karnak_hatszepsut", 270],
	["15_pylon3", "karnak_przystan", 90],
	["16_karnak_nabrzeze", "karnak_pylon", 270],
	["17_kolosy", "kolosy", null],
	["18_malkata_przystan", "malkata_przystan", null],
	["19_malkata_brama", "malkata_brama", null],
	["20_malkata_dziedziniec", "malkata_dziedziniec", null],
	["21_malkata_sala", "malkata_sala", null],
	["22_audiencja", "malkata_audiencja", null],
	["23_malowidla", "malkata_malowidla", 270],
]
const AERIALS := [
	["a1_luksor", Vector3(-60, 55, 190), Vector3(0, 5, 300)],
	["a2_droga", Vector3(40, 60, 190), Vector3(0, 0, 60)],
	["a3_karnak", Vector3(-110, 70, -80), Vector3(10, 5, -160)],
	["a4_malkata", Vector3(-230, 50, 60), Vector3(-340, 2, 120)],
	["a5_calosc", Vector3(-140, 330, 420), Vector3(-130, 0, 60)],
	["a6_zachod", Vector3(-250, 30, -20), Vector3(-304, 8, -71)],
]


func _ready() -> void:
	var out: String = args.get("out", "user://zrzuty")
	DirAccess.make_dir_recursive_absolute(out)
	var only: PackedStringArray = String(args.get("only", "")).split(",", false)
	await get_tree().create_timer(2.5).timeout
	for s in SHOTS:
		if not only.is_empty() and not only.has(s[0]):
			continue
		if not main.world.has_anchor(s[1]):
			push_warning("brak kotwicy %s" % s[1])
			continue
		var yaw: float = main.world.anchor_yaw(s[1]) if s[2] == null else float(s[2])
		main.player.teleport(main.world.anchor_pos(s[1]), yaw)
		await get_tree().create_timer(0.9).timeout
		_save(out, s[0])
	var cam := Camera3D.new()
	cam.fov = 60.0
	cam.far = 2500.0
	add_child(cam)
	cam.current = true
	main.hud.visible = false
	for a in AERIALS:
		if not only.is_empty() and not only.has(a[0]):
			continue
		cam.global_position = a[1]
		cam.look_at(a[2])
		await get_tree().create_timer(0.5).timeout
		_save(out, a[0])
	get_tree().quit()


func _save(out: String, shot: String) -> void:
	var img := get_viewport().get_texture().get_image()
	img.save_png("%s/%s.png" % [out, shot])
	print("TOUR ", shot)
