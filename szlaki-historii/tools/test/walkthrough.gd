extends Node
## Automatyczne przejście scenariusza: bot FIZYCZNIE idzie (CharacterBody + kolizje) po trasie
## wyznaczanej przez grę do kolejnych celów, rozmawia (wybierając punktowane odpowiedzi),
## korzysta z przepraw, a po drodze i na końcu odwiedza wszystkie stacje wiedzy.
## Sprawdza więc jednocześnie: logikę scenariusza, graf ścieżek świata i drożność przejść.
##
##   godot --headless --path . -- --scenario=<id> --skip_intro --run=res://tools/test/walkthrough.gd [--bad]
##
## --bad : bot wybiera zawsze OSTATNIĄ odpowiedź (test ścieżki „z błędami").
## Kod wyjścia 0 = scenariusz ukończony bez zacięć; 1 = błąd.
var main: Node
var args: Dictionary

const SPEED := 8.6
var _dest := Vector3.ZERO
var _moving := false
var _problems: Array = []
var _log_prefix := "BOT "


func _ready() -> void:
	await get_tree().create_timer(1.5).timeout
	if main.player == null:
		_fail("gracz nie został utworzony")
		_finish()
		return
	main.player.set_physics_process(false)
	Engine.time_scale = 6.0
	Engine.physics_ticks_per_second = 60
	await _run()
	_finish()


func _physics_process(delta: float) -> void:
	if not _moving or main.player == null:
		return
	var p: CharacterBody3D = main.player
	var d := _dest - p.global_position
	d.y = 0
	var v := d.normalized() * SPEED if d.length() > 0.05 else Vector3.ZERO
	p.velocity.x = v.x
	p.velocity.z = v.z
	p.velocity.y = -1.0 if p.is_on_floor() else p.velocity.y - 22.0 * delta
	p.move_and_slide()


func _fail(msg: String) -> void:
	_problems.append(msg)
	print(_log_prefix, "PROBLEM: ", msg)


func _pos() -> Vector3:
	return main.player.global_position


func _flat(a: Vector3, b: Vector3) -> float:
	return Vector2(a.x - b.x, a.z - b.z).length()


func _walk_to(point: Vector3, stop: float) -> bool:
	## Idzie prosto do punktu; false, gdy postać utknęła.
	_dest = point
	_moving = true
	var last := _pos()
	var still := 0.0
	while _flat(_pos(), point) > stop:
		await get_tree().physics_frame
		still += get_physics_process_delta_time()
		if still >= 2.0:
			if _flat(_pos(), last) < 1.0:
				_moving = false
				return false
			last = _pos()
			still = 0.0
	_moving = false
	return true


func _goto(target: Vector3, stop: float, label: String) -> void:
	var route: PackedVector3Array = main.world.find_route(_pos(), target)
	for i in range(1, route.size()):
		var is_last := i == route.size() - 1
		var ok: bool = await _walk_to(route[i], stop if is_last else 0.6)
		if not ok:
			_fail("zacięcie w drodze do „%s” przy %s (odcinek do %s)" % [label, _fmt(_pos()), _fmt(route[i])])
			main.player.global_position = route[i] + Vector3(0, 0.3, 0)     # przeskocz i idź dalej
			await get_tree().physics_frame


func _fmt(v: Vector3) -> String:
	return "(%.1f, %.1f, %.1f)" % [v.x, v.y, v.z]


func _wait(t: float) -> void:
	await get_tree().create_timer(t).timeout


func _drive_dialogue() -> void:
	var guard := 0
	while main.hud.dialogue_open() and guard < 400:
		guard += 1
		var choices: Array = main.hud._dlg_visible_choices
		if not choices.is_empty():
			var pick := 0
			if args.has("bad"):
				pick = choices.size() - 1
			else:
				for i in choices.size():
					if choices[i].has("score"):
						pick = i
						break
			main.hud._dlg_choose(pick)
		else:
			main.hud._dlg_advance()
		await get_tree().process_frame
	if main.hud.dialogue_open():
		_fail("dialog się nie kończy (pętla?)")


func _close_cards(action := "") -> void:
	var guard := 0
	while guard < 60:
		guard += 1
		await _wait(0.4)
		if main.hud._card.visible:
			main.hud._card_next(action)
			guard = mini(guard, 40)
		elif guard > 6:
			return


func _visit_station(st: Node) -> void:
	var id := String(st.data["id"])
	await _goto(st.global_position, maxf(st.radius - 1.0, 1.2), "stacja " + id)
	if _flat(_pos(), st.global_position) > st.radius + 0.5:
		_fail("stacja „%s” poza zasięgiem interakcji" % id)
	st.interact(main.player)
	await get_tree().process_frame
	if not main.hud.station_open():
		_fail("panel stacji „%s” się nie otworzył" % id)
		return
	if st.data.has("quiz"):
		main.hud._show_quiz()
		await get_tree().process_frame
		await get_tree().process_frame
		var buttons: Array = []
		for c in main.hud._st_body.get_children():
			if c is Button and not c.is_queued_for_deletion():
				buttons.append(c)
		var want := int(st.data["quiz"]["correct"])
		if args.has("bad"):
			want = (want + 1) % buttons.size()
		if want < buttons.size():
			buttons[want].pressed.emit()
		else:
			_fail("quiz stacji „%s”: brak przycisku odpowiedzi" % id)
		await get_tree().process_frame
	main.hud.close_station()
	await get_tree().process_frame


func _same_bank(a: Vector3, b: Vector3) -> bool:
	# w świecie Teb brzegi rozdziela rzeka (x ≈ -190…-70); dla innych światów wszystko jest „tym samym brzegiem"
	if not main.world.has_method("bank_of"):
		return true
	return main.world.bank_of(a) == main.world.bank_of(b)


func _stations_near_route(target: Vector3, reach: float) -> Array:
	var route: PackedVector3Array = main.world.find_route(_pos(), target)
	var out: Array = []
	for st in main.stations:
		if Game.discovered.has(String(st.data["id"])) or not _same_bank(_pos(), st.global_position):
			continue
		var best := 1e9
		var best_i := 0
		for i in route.size() - 1:
			var a := route[i]
			var b := route[i + 1]
			var t := clampf((st.global_position - a).dot(b - a) / maxf((b - a).length_squared(), 0.001), 0.0, 1.0)
			var dd := _flat(a.lerp(b, t), st.global_position)
			if dd < best:
				best = dd
				best_i = i
		if best <= reach:
			out.append([best_i, _flat(route[best_i], st.global_position), st])
	out.sort_custom(func(x, y): return x[0] < y[0] or (x[0] == y[0] and x[1] < y[1]))
	return out.map(func(x): return x[2])


func _run() -> void:
	var steps := 0
	while steps < 60:
		steps += 1
		var o: Dictionary = Game.current_objective()
		if o.is_empty():
			break
		var target := String(o.get("target", ""))
		var tpos = main.target_position(target)
		if tpos == null:
			_fail("cel „%s” nie ma pozycji (target=%s)" % [o["id"], target])
			break
		for st in _stations_near_route(tpos, 32.0):
			await _visit_station(st)
		print(_log_prefix, "cel: ", o["id"], " → ", target)
		var kind := target.get_slice(":", 0)
		var id := target.get_slice(":", 1)
		match kind:
			"npc":
				var npc = main.npcs[id]
				await _goto(tpos, clampf(npc.radius - 1.0, 1.6, 9.0), target)
				if _flat(_pos(), npc.global_position) > npc.radius:
					_fail("postać „%s” poza zasięgiem rozmowy" % id)
				if not npc.can_interact():
					_fail("z postacią „%s” nie da się rozmawiać (widoczna=%s)" % [id, npc.visible])
					break
				npc.interact(main.player)
				await get_tree().process_frame
				await _drive_dialogue()
			"travel":
				var tp = main.travels[id]
				await _goto(tpos, 1.6, target)
				if not tp.unlocked():
					_fail("przeprawa „%s” zablokowana mimo aktywnego celu" % id)
					break
				tp.interact(main.player)
				await _close_cards()
				await _wait(1.5)
			"anchor":
				await _goto(tpos, 2.0, target)
				await _wait(0.6)
			"station":
				for st in main.stations:
					if String(st.data["id"]) == id:
						await _visit_station(st)
		await _wait(0.3)
		if Game.current_objective().get("id", "") == o["id"]:
			_fail("cel „%s” nie został zaliczony po wykonaniu czynności" % o["id"])
			break
	if not Game.finished:
		_fail("scenariusz nie został ukończony (bieżący cel: %s)" % Game.current_objective().get("id", "-"))
		return
	print(_log_prefix, "scenariusz ukończony; wynik: ", Game.scores, " ranga: ", Game.rank().get("title", "-"))
	await _close_cards("continue")
	# pozostałe stacje: najpierw ten brzeg, potem przeprawa powrotna (o ile istnieje)
	for pass_i in 2:
		var rest: Array = []
		for st in main.stations:
			if not Game.discovered.has(String(st.data["id"])) and _same_bank(_pos(), st.global_position):
				rest.append(st)
		while not rest.is_empty():
			var here := _pos()
			rest.sort_custom(func(a, b): return _flat(here, a.global_position) < _flat(here, b.global_position))
			await _visit_station(rest.pop_front())
		if Game.discovered.size() >= main.stations.size():
			break
		var crossed := false
		for tid in main.travels:
			var tp = main.travels[tid]
			if _same_bank(_pos(), tp.global_position) and tp.unlocked() and not _same_bank(tp.global_position, main.world.anchor_pos(String(tp.data["to"]))):
				await _goto(tp.global_position, 1.6, "travel:" + tid)
				tp.interact(main.player)
				await _close_cards()
				await _wait(1.5)
				crossed = true
				break
		if not crossed:
			break
	if Game.discovered.size() < main.stations.size():
		var missing: Array = []
		for st in main.stations:
			if not Game.discovered.has(String(st.data["id"])):
				missing.append(st.data["id"])
		_fail("nieodwiedzone stacje: %s" % ", ".join(PackedStringArray(missing)))


func _finish() -> void:
	Engine.time_scale = 1.0
	print(_log_prefix, "stacje: %d/%d  punkty: %s  czas gry: %d s" % [Game.discovered.size(), main.stations.size(), Game.scores, int(Game.play_time)])
	for s in Game.scenario.get("scores", []):
		if not args.has("bad") and Game.finished and int(s.get("max", 0)) > 0 and Game.score(s["id"]) != int(s["max"]):
			_fail("punkty „%s”: %d, a w scenariuszu max = %d" % [s["id"], Game.score(s["id"]), int(s["max"])])
	print(_log_prefix, "WYNIK: ", "OK" if _problems.is_empty() else "BŁĘDY (%d)" % _problems.size())
	get_tree().quit(0 if _problems.is_empty() else 1)
