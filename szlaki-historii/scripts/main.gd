extends Node
## Węzeł główny: menu → wczytanie scenariusza → zbudowanie świata i obiektów scenariusza
## (stacje wiedzy, postacie, przeprawy, rekwizyty) → rozgrywka → zakończenie.
##
## Argumenty wiersza poleceń (po „--"):
##   --scenario=<id>     od razu uruchamia scenariusz (pomija menu)
##   --free              tryb swobodnego zwiedzania
##   --run=<res://...gd> dołącza skrypt testowy (Node z polem „main")

var hud: Hud
var world: WorldBase
var player: Player
var guide: GuideTrail
var stations: Array = []
var npcs: Dictionary = {}
var travels: Dictionary = {}
var props: Array = []            # [{node, data}] — rekwizyty scenariusza

var _world_path := ""
var _entities: Node3D
var _menu_cam: Camera3D
var _menu_t := 0.0
var _zone_name := ""
var _reach: Array = []
var _reach_timer := 0.0
var _ending_shown := false
var _ambience: AudioStreamPlayer


func _ready() -> void:
	InputSetup.ensure()
	hud = Hud.new()
	hud.main = self
	add_child(hud)
	hud.start_requested.connect(start_scenario)
	hud.menu_requested.connect(return_to_menu)
	hud.quit_requested.connect(func(): get_tree().quit())
	Game.scenario_finished.connect(_on_scenario_finished)
	Game.flags_changed.connect(_on_flags_changed)

	var args := {}
	for a in OS.get_cmdline_user_args():
		var kv := a.trim_prefix("--").split("=", true, 1)
		args[kv[0]] = kv[1] if kv.size() > 1 else "1"
	if args.has("run"):
		var runner: Node = (load(args["run"]) as GDScript).new()
		runner.set("main", self)
		runner.set("args", args)
		add_child(runner)
	if args.has("scenario"):
		start_scenario("%s/%s/scenario.json" % [Game.SCENARIO_DIR, args["scenario"]], args.has("free"), args.has("skip_intro"))
	elif not args.has("no_menu"):
		show_menu()


# ------------------------------------------------------------------------ menu
func show_menu() -> void:
	var list := Game.list_scenarios()
	if world == null and not list.is_empty():
		var data = ScenarioIO.read_json(list[0]["path"])
		if typeof(data) == TYPE_DICTIONARY:
			_load_world(String(data.get("world", "")))
	if world:
		if _menu_cam == null:
			_menu_cam = Camera3D.new()
			_menu_cam.fov = 55.0
			_menu_cam.far = 1800.0
			add_child(_menu_cam)
		_menu_cam.current = true
	hud.show_menu(list)


func return_to_menu() -> void:
	hud.end_game()
	_clear_entities()
	Game.clear()
	show_menu()


# --------------------------------------------------------------------- start
func _load_world(path: String) -> bool:
	if path == _world_path and world:
		return true
	if world:
		world.queue_free()
		world = null
	if not ResourceLoader.exists(path):
		push_error("Brak sceny świata: %s" % path)
		return false
	world = (load(path) as PackedScene).instantiate()
	add_child(world)
	_world_path = path
	return true


func _clear_entities() -> void:
	if _entities:
		_entities.queue_free()
		_entities = null
	stations.clear()
	npcs.clear()
	travels.clear()
	props.clear()
	_reach.clear()
	player = null
	guide = null
	_zone_name = ""
	_ending_shown = false


func start_scenario(path: String, free_roam := false, skip_intro := false) -> void:
	var errors := Game.load_scenario(path, free_roam)
	if not errors.is_empty():
		for e in errors:
			push_error(String(e))
		hud.show_errors("Nie można uruchomić scenariusza", errors)
		return
	var sc := Game.scenario
	hud.hide_menu()
	await hud.fade(true, 0.4)
	_clear_entities()
	if not _load_world(String(sc["world"])):
		hud.show_errors("Nie można wczytać świata", ["Brak sceny: %s" % sc["world"]])
		await hud.fade(false, 0.2)
		return
	var missing: Array = []
	for a in ScenarioIO.anchors_used(sc):
		if String(a) != "" and not world.has_anchor(String(a)) and not missing.has(a):
			missing.append(a)
	if not missing.is_empty():
		push_warning("Scenariusz odwołuje się do nieistniejących kotwic: %s" % ", ".join(PackedStringArray(missing)))

	_entities = Node3D.new()
	_entities.name = "Scenariusz"
	add_child(_entities)

	# gracz
	player = Player.new()
	player.puppet = Puppet.create(sc["player"].get("look", "pisarz"))
	player.add_child(player.puppet)
	_entities.add_child(player)
	var spawn := String(sc["player"]["spawn"])
	player.teleport(world.anchor_pos(spawn), world.anchor_yaw(spawn))
	player.camera.current = true

	guide = GuideTrail.new()
	_entities.add_child(guide)

	# stacje wiedzy
	for s in sc.get("stations", []):
		var st := Station.new()
		_entities.add_child(st)
		st.setup(s)
		st.position = world.anchor_pos(String(s["anchor"])) + _offset(s)
		st.opened.connect(hud.open_station)
		stations.append(st)

	# postacie
	for n in sc.get("npcs", []):
		var npc := Npc.new()
		_entities.add_child(npc)
		npc.position = world.anchor_pos(String(n["anchor"])) + _offset(n)
		npc.setup(n, world)
		npc.talk_requested.connect(_on_talk)
		npcs[String(n["id"])] = npc
		if n.get("solid", true):
			world.collider_cylinder(npc.position, 0.3, 1.7)

	# przeprawy
	for t in sc.get("travel", []):
		var tp := TravelPoint.new()
		_entities.add_child(tp)
		tp.setup(t)
		tp.position = world.anchor_pos(String(t["anchor"])) + _offset(t)
		tp.travel_requested.connect(_on_travel)
		travels[String(t["id"])] = tp

	# rekwizyty scenariusza (modele z zestawu ustawione przy kotwicach)
	for p in sc.get("props", []):
		var node := Kit.instance(String(p["model"]))
		_entities.add_child(node)
		node.position = world.anchor_pos(String(p["anchor"])) + _offset(p)
		node.rotation_degrees.y = float(p.get("yaw", 0.0))
		node.scale = Vector3.ONE * float(p.get("scale", 1.0))
		props.append({"node": node, "data": p})
	_on_flags_changed()

	# punkty „dotarcia" (flaga reach:<kotwica>)
	for o in sc.get("objectives", []):
		var target := String(o.get("target", ""))
		if target.begins_with("anchor:"):
			_reach.append({"anchor": target.substr(7), "radius": float(o.get("reach_radius", 6.0))})
	for r in sc.get("reach", []):
		_reach.append({"anchor": String(r["anchor"]), "radius": float(r.get("radius", 6.0))})

	_start_ambience()
	hud.begin_game()
	Game.begin()
	await hud.fade(false, 0.8)
	if not skip_intro:
		var intro: Array = sc.get("intro_free", sc.get("intro", [])) if free_roam else sc.get("intro", [])
		if not intro.is_empty():
			await hud.show_cards(intro)
	Game.set_flag("started")


func _offset(d: Dictionary) -> Vector3:
	var o = d.get("offset", null)
	if typeof(o) == TYPE_ARRAY and o.size() == 3:
		return Vector3(float(o[0]), float(o[1]), float(o[2]))
	return Vector3.ZERO


func _start_ambience() -> void:
	if _ambience == null and ResourceLoader.exists("res://assets/audio/ambience.wav"):
		_ambience = AudioStreamPlayer.new()
		var stream: AudioStreamWAV = load("res://assets/audio/ambience.wav")
		stream.loop_mode = AudioStreamWAV.LOOP_FORWARD
		stream.loop_end = stream.data.size() / (2 if stream.format == AudioStreamWAV.FORMAT_16_BITS else 1) / (2 if stream.stereo else 1)
		_ambience.stream = stream
		_ambience.volume_db = -16.0
		add_child(_ambience)
	if _ambience and not _ambience.playing:
		_ambience.play()


# ------------------------------------------------------------------- zdarzenia
func _on_talk(npc: Npc, dialogue_id: String) -> void:
	var d := npc.global_position - player.global_position
	player.puppet.rotation.y = atan2(-d.x, -d.z)
	hud.start_dialogue(dialogue_id, npc)


func _on_travel(tp: TravelPoint) -> void:
	if not tp.unlocked():
		hud.toast(String(tp.data.get("locked_text", "Jeszcze nie teraz.")), "warn")
		return
	Game.ui_lock += 1
	await hud.fade(true, 0.6)
	var dest := String(tp.data["to"])
	player.teleport(world.anchor_pos(dest), world.anchor_yaw(dest))
	Game.set_flags(tp.data.get("set", []))
	Game.set_flag("travel:" + String(tp.data["id"]))
	Game.ui_lock = maxi(0, Game.ui_lock - 1)
	if tp.data.has("card"):
		await hud.show_cards([tp.data["card"]])
	await hud.fade(false, 0.8)


func _on_flags_changed() -> void:
	for id in npcs:
		npcs[id].refresh()
	for p in props:
		var d: Dictionary = p["data"]
		p["node"].visible = Game.check(d.get("show_when", [])) and not (d.has("hide_when") and Game.check(d["hide_when"]))


func _on_scenario_finished() -> void:
	if _ending_shown:
		return
	_ending_shown = true
	while Game.ui_lock > 0:
		await get_tree().process_frame
	await get_tree().create_timer(0.8).timeout
	var sc := Game.scenario
	var cards: Array = []
	for c in sc.get("ending", {}).get("cards", []):
		if Game.check(c.get("if", [])):
			cards.append(c)
	# podsumowanie
	var lines: Array = []
	for s in sc.get("scores", []):
		var mx := int(s.get("max", 0))
		lines.append("[b]%s:[/b] %d%s" % [s.get("name", s["id"]), Game.score(s["id"]), (" / %d" % mx) if mx > 0 else ""])
	lines.append("[b]Odkryte stacje wiedzy:[/b] %d / %d" % [Game.discovered.size(), sc.get("stations", []).size()])
	@warning_ignore("integer_division")
	lines.append("[b]Czas:[/b] %d min %02d s" % [int(Game.play_time) / 60, int(Game.play_time) % 60])
	var rank := Game.rank()
	var summary := "\n".join(PackedStringArray(lines))
	if not rank.is_empty():
		summary = "[b]%s[/b]\n%s\n\n%s" % [rank.get("title", ""), rank.get("text", ""), summary]
	cards.append({"kicker": "Podsumowanie", "title": String(sc.get("title", "")), "text": summary})
	var facts: Array = []
	for f in sc.get("facts_vs_fiction", []):
		facts.append("[b]%s[/b]  %s" % [String(f.get("label", "")).to_upper(), f.get("text", "")])
	if not facts.is_empty():
		cards.append({"kicker": "Rzetelność", "title": "Fakty a fikcja", "text": "\n\n".join(PackedStringArray(facts))})
	cards[cards.size() - 1]["buttons"] = [{"text": "Zwiedzaj dalej", "action": "continue"}, {"text": "Menu główne", "action": "menu"}]
	var action: String = await hud.show_cards(cards)
	if action == "menu":
		return_to_menu()
	else:
		Game.free_roam = true
		Game.objective_changed.emit()


# ---------------------------------------------------------------------- cel
func target_position(target: String):
	## Pozycja celu wg zapisu „npc:<id>" | „station:<id>" | „anchor:<nazwa>" | „travel:<id>"; null gdy brak.
	var parts := target.split(":", true, 1)
	if parts.size() != 2 or world == null:
		return null
	match parts[0]:
		"npc":
			if npcs.has(parts[1]):
				return npcs[parts[1]].global_position
		"station":
			for st in stations:
				if String(st.data["id"]) == parts[1]:
					return st.global_position
		"travel":
			if travels.has(parts[1]):
				return travels[parts[1]].global_position
		"anchor":
			if world.has_anchor(parts[1]):
				return world.anchor_pos(parts[1])
	return null


func objective_position():
	var o := Game.current_objective()
	if o.is_empty():
		return null
	return target_position(String(o.get("target", "")))


# ------------------------------------------------------------------- pętla
func _process(delta: float) -> void:
	if world and _menu_cam and _menu_cam.current:
		_menu_t += delta
		var sc: Array = world.showcase_camera()
		var eye: Vector3 = sc[0]
		var look: Vector3 = sc[1]
		var r := Vector2(eye.x - look.x, eye.z - look.z)
		var ang := r.angle() + sin(_menu_t * 0.05) * 0.35
		_menu_cam.global_position = Vector3(look.x + cos(ang) * r.length(), eye.y + sin(_menu_t * 0.08) * 1.5, look.z + sin(ang) * r.length())
		_menu_cam.look_at(look)
	if player == null or world == null or not hud.in_game:
		return
	guide.update_trail(delta, world, player.global_position, objective_position())
	_reach_timer -= delta
	if _reach_timer <= 0.0:
		_reach_timer = 0.2
		var pp := player.global_position
		for r in _reach:
			if not Game.has_flag("reach:" + r["anchor"]) and world.has_anchor(r["anchor"]):
				if pp.distance_to(world.anchor_pos(r["anchor"])) <= r["radius"]:
					Game.set_flag("reach:" + r["anchor"])
		var z := world.zone_at(pp)
		var zn := String(z.get("name", ""))
		if zn != _zone_name:
			_zone_name = zn
			if zn != "":
				hud.show_zone(zn, String(z.get("subtitle", "")))
