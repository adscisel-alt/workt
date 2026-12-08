extends Node
## Stan gry (autoload „Game"): wczytany scenariusz, flagi, punkty, cele, odkryte stacje.
##
## Scenariusz to plik JSON (scenarios/<id>/scenario.json) — opis formatu: docs/SCENARIUSZE.md.
## Cała logika fabuły opiera się na FLAGACH (napisy). Flagi ustawiają dialogi, stacje
## („station:<id>"), dotarcie do miejsca („reach:<kotwica>"), przeprawy i ukończone cele („obj:<id>").

signal scenario_started
signal flags_changed
signal objective_changed
signal objective_completed(objective: Dictionary)
signal score_changed
signal station_discovered(station: Dictionary)
signal toast(text: String, kind: String)
signal scenario_finished

const SCENARIO_DIR := "res://scenarios"

var scenario: Dictionary = {}
var scenario_path := ""
var flags: Dictionary = {}
var scores: Dictionary = {}
var discovered: Array[String] = []
var quiz_done: Dictionary = {}          # id stacji -> bool (czy odpowiedź była poprawna)
var free_roam := false
var finished := false
var play_time := 0.0
var ui_lock := 0                        # >0: otwarty panel/dialog — sterowanie postacią wstrzymane

var _cmp_regex := RegEx.new()
var _evaluating := false


func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_cmp_regex.compile("^([A-Za-z_][A-Za-z0-9_]*)(>=|<=|==|>|<)(-?\\d+)$")


func _process(delta: float) -> void:
	if not scenario.is_empty() and not finished and ui_lock == 0:
		play_time += delta


# ----------------------------------------------------------------- scenariusze
func list_scenarios() -> Array:
	## Zwraca listę {id, path, title, subtitle, era, summary} dla wszystkich scenariuszy w katalogu.
	var out: Array = []
	var dir := DirAccess.open(SCENARIO_DIR)
	if dir == null:
		return out
	for sub in dir.get_directories():
		var path := "%s/%s/scenario.json" % [SCENARIO_DIR, sub]
		if not FileAccess.file_exists(path):
			continue
		var data = ScenarioIO.read_json(path)
		if typeof(data) != TYPE_DICTIONARY:
			continue
		out.append({
			"id": data.get("id", sub), "path": path,
			"title": data.get("title", sub), "subtitle": data.get("subtitle", ""),
			"era": data.get("era", ""), "summary": data.get("summary", ""),
			"order": data.get("order", 100),
		})
	out.sort_custom(func(a, b): return a["order"] < b["order"])
	return out


func load_scenario(path: String, as_free_roam := false) -> Array:
	## Wczytuje scenariusz; zwraca listę błędów (pusta = OK).
	var data = ScenarioIO.read_json(path)
	if typeof(data) != TYPE_DICTIONARY:
		return ["Nie można wczytać pliku scenariusza: %s" % path]
	var errors: Array = ScenarioIO.validate(data)
	if not errors.is_empty():
		return errors
	scenario = data
	scenario_path = path
	free_roam = as_free_roam
	flags.clear()
	scores.clear()
	discovered.clear()
	quiz_done.clear()
	finished = false
	play_time = 0.0
	ui_lock = 0
	for s in scenario.get("scores", []):
		scores[s["id"]] = 0
	return []


func begin() -> void:
	scenario_started.emit()
	objective_changed.emit()


func clear() -> void:
	scenario = {}
	flags.clear()
	ui_lock = 0
	finished = false


# ----------------------------------------------------------------------- flagi
func has_flag(flag: String) -> bool:
	return flags.has(flag)


func set_flag(flag: String) -> void:
	set_flags([flag])


func set_flags(list: Array) -> void:
	var changed := false
	for f in list:
		var s := String(f)
		if s.begins_with("!"):
			if flags.erase(s.substr(1)):
				changed = true
		elif not flags.has(s):
			flags[s] = true
			changed = true
	if changed:
		flags_changed.emit()
		_evaluate_objectives()


func check(conditions) -> bool:
	## Warunki: tablica napisów. "flaga", "!flaga", "dyplomacja>=3" (porównanie punktów). Wszystkie muszą być spełnione.
	if conditions == null:
		return true
	if typeof(conditions) == TYPE_STRING:
		conditions = [conditions]
	for c in conditions:
		var s := String(c)
		var negate := s.begins_with("!")
		if negate:
			s = s.substr(1)
		var ok := false
		var m := _cmp_regex.search(s)
		if m:
			var v := int(scores.get(m.get_string(1), 0))
			var n := int(m.get_string(3))
			match m.get_string(2):
				">=": ok = v >= n
				"<=": ok = v <= n
				"==": ok = v == n
				">": ok = v > n
				"<": ok = v < n
		else:
			ok = flags.has(s)
		if ok == negate:
			return false
	return true


# ---------------------------------------------------------------------- punkty
func add_scores(delta: Dictionary) -> void:
	if delta.is_empty():
		return
	for k in delta:
		scores[k] = int(scores.get(k, 0)) + int(delta[k])
	score_changed.emit()
	_evaluate_objectives()


func score(id: String) -> int:
	return int(scores.get(id, 0))


func score_max(id: String) -> int:
	for s in scenario.get("scores", []):
		if s["id"] == id:
			return int(s.get("max", 0))
	return 0


# ---------------------------------------------------------------------- stacje
func station(id: String) -> Dictionary:
	for s in scenario.get("stations", []):
		if s["id"] == id:
			return s
	return {}


func discover_station(id: String) -> bool:
	## Zwraca true, jeśli stacja została odkryta po raz pierwszy.
	if discovered.has(id):
		return false
	discovered.append(id)
	add_scores({"wiedza": 1})
	station_discovered.emit(station(id))
	set_flag("station:" + id)
	return true


func answer_quiz(id: String, correct: bool) -> void:
	if quiz_done.has(id):
		return
	quiz_done[id] = correct
	if correct:
		add_scores({"wiedza": 1})
	set_flag("quiz:" + id)


# ------------------------------------------------------------------------ cele
func objectives() -> Array:
	return scenario.get("objectives", [])


func is_objective_done(o: Dictionary) -> bool:
	return flags.has("obj:" + String(o["id"]))


func current_objective() -> Dictionary:
	if free_roam:
		return {}
	for o in objectives():
		if o.get("optional", false):
			continue
		if not is_objective_done(o):
			return o
	return {}


func side_objectives() -> Array:
	## Cele poboczne widoczne w tej chwili (spełnione show_when, jeszcze nieukończone).
	var out: Array = []
	if free_roam:
		return out
	for o in objectives():
		if o.get("optional", false) and not is_objective_done(o) and check(o.get("show_when", [])):
			out.append(o)
	return out


func _evaluate_objectives() -> void:
	if free_roam or scenario.is_empty() or _evaluating:
		return
	_evaluating = true
	var progressed := true
	var any := false
	while progressed:
		progressed = false
		var cur := current_objective()
		if not cur.is_empty() and check(cur.get("done_when", [])):
			_complete(cur)
			progressed = true
			any = true
		for o in objectives():
			if o.get("optional", false) and not is_objective_done(o) and check(o.get("done_when", ["__never__"])):
				_complete(o)
				progressed = true
				any = true
	_evaluating = false
	if any:
		objective_changed.emit()
	if not finished and current_objective().is_empty() and not objectives().is_empty():
		finished = true
		scenario_finished.emit()


func _complete(o: Dictionary) -> void:
	flags["obj:" + String(o["id"])] = true
	var oc: Dictionary = o.get("on_complete", {})
	for f in oc.get("set", []):
		flags[String(f)] = true
	for k in oc.get("score", {}):
		scores[k] = int(scores.get(k, 0)) + int(oc["score"][k])
	objective_completed.emit(o)
	if oc.has("score"):
		score_changed.emit()


# ------------------------------------------------------------------- pomocnicze
func notify(text: String, kind := "info") -> void:
	toast.emit(text, kind)


func rank() -> Dictionary:
	## Ranga końcowa wg progów z scenariusza: ranks = [{min, title, text}], liczona z sumy punktów.
	var total := 0
	for k in scores:
		total += int(scores[k])
	var best := {}
	for r in scenario.get("ranks", []):
		if total >= int(r.get("min", 0)):
			if best.is_empty() or int(r.get("min", 0)) >= int(best.get("min", 0)):
				best = r
	return best
