class_name ScenarioIO
extends RefCounted
## Wczytywanie i kontrola poprawności plików scenariuszy (JSON).


static func read_json(path: String):
	var f := FileAccess.open(path, FileAccess.READ)
	if f == null:
		push_error("Brak pliku: %s" % path)
		return null
	var json := JSON.new()
	var err := json.parse(f.get_as_text())
	if err != OK:
		push_error("Błąd JSON w %s (wiersz %d): %s" % [path, json.get_error_line(), json.get_error_message()])
		return null
	return json.data


static func validate(d: Dictionary) -> Array:
	## Sprawdza strukturę scenariusza i odwołania wewnętrzne. Zwraca listę komunikatów o błędach.
	var e: Array = []
	for key in ["id", "title", "world", "player"]:
		if not d.has(key):
			e.append("Brak wymaganego pola „%s”." % key)
	if not e.is_empty():
		return e
	if not d["player"].has("spawn"):
		e.append("player: brak pola „spawn” (nazwa kotwicy startowej).")

	var station_ids := {}
	for s in d.get("stations", []):
		for key in ["id", "anchor", "title", "text"]:
			if not s.has(key):
				e.append("Stacja %s: brak pola „%s”." % [s.get("id", "?"), key])
		if station_ids.has(s.get("id")):
			e.append("Powtórzony identyfikator stacji: %s" % s.get("id"))
		station_ids[s.get("id")] = true
		if s.has("quiz"):
			var q: Dictionary = s["quiz"]
			if not (q.has("question") and q.has("answers") and q.has("correct")):
				e.append("Stacja %s: quiz wymaga pól question, answers, correct." % s["id"])
			elif int(q["correct"]) < 0 or int(q["correct"]) >= q["answers"].size():
				e.append("Stacja %s: quiz.correct poza zakresem odpowiedzi." % s["id"])

	var dialogues: Dictionary = d.get("dialogues", {})
	for did in dialogues:
		var dlg: Dictionary = dialogues[did]
		var nodes: Dictionary = dlg.get("nodes", {})
		if not nodes.has(dlg.get("start", "")):
			e.append("Dialog %s: węzeł startowy „%s” nie istnieje." % [did, dlg.get("start", "")])
		for nid in nodes:
			var n: Dictionary = nodes[nid]
			if not n.has("text"):
				e.append("Dialog %s/%s: brak pola „text”." % [did, nid])
			if n.has("next") and not nodes.has(n["next"]):
				e.append("Dialog %s/%s: next → nieistniejący węzeł „%s”." % [did, nid, n["next"]])
			for c in n.get("choices", []):
				if not c.has("text"):
					e.append("Dialog %s/%s: wybór bez tekstu." % [did, nid])
				if c.has("next") and not nodes.has(c["next"]):
					e.append("Dialog %s/%s: wybór → nieistniejący węzeł „%s”." % [did, nid, c["next"]])
			if not n.has("next") and not n.has("choices") and not n.get("end", false):
				e.append("Dialog %s/%s: węzeł bez next/choices powinien mieć \"end\": true." % [did, nid])

	var npc_ids := {}
	for n in d.get("npcs", []):
		for key in ["id", "name", "anchor"]:
			if not n.has(key):
				e.append("Postać %s: brak pola „%s”." % [n.get("id", "?"), key])
		npc_ids[n.get("id")] = true
		for ref in n.get("dialogues", []):
			if not dialogues.has(ref.get("id", "")):
				e.append("Postać %s: nieznany dialog „%s”." % [n.get("id", "?"), ref.get("id", "")])

	var travel_ids := {}
	for t in d.get("travel", []):
		for key in ["id", "anchor", "to", "prompt"]:
			if not t.has(key):
				e.append("Przeprawa %s: brak pola „%s”." % [t.get("id", "?"), key])
		travel_ids[t.get("id")] = true

	var obj_ids := {}
	for o in d.get("objectives", []):
		for key in ["id", "title"]:
			if not o.has(key):
				e.append("Cel %s: brak pola „%s”." % [o.get("id", "?"), key])
		if obj_ids.has(o.get("id")):
			e.append("Powtórzony identyfikator celu: %s" % o.get("id"))
		obj_ids[o.get("id")] = true
		if not o.has("done_when"):
			e.append("Cel %s: brak pola „done_when” (lista flag kończących cel)." % o.get("id", "?"))
		var target := String(o.get("target", ""))
		if target != "":
			var parts := target.split(":", true, 1)
			if parts.size() != 2 or not (parts[0] in ["npc", "station", "anchor", "travel"]):
				e.append("Cel %s: target musi mieć postać npc:<id> | station:<id> | anchor:<nazwa> | travel:<id>." % o["id"])
			elif parts[0] == "npc" and not npc_ids.has(parts[1]):
				e.append("Cel %s: target → nieznana postać „%s”." % [o["id"], parts[1]])
			elif parts[0] == "station" and not station_ids.has(parts[1]):
				e.append("Cel %s: target → nieznana stacja „%s”." % [o["id"], parts[1]])
			elif parts[0] == "travel" and not travel_ids.has(parts[1]):
				e.append("Cel %s: target → nieznana przeprawa „%s”." % [o["id"], parts[1]])
	return e


static func anchors_used(d: Dictionary) -> Array:
	## Wszystkie nazwy kotwic, do których odwołuje się scenariusz (do sprawdzenia względem świata).
	var out: Array = [d["player"].get("spawn", "")]
	for s in d.get("stations", []):
		out.append(s.get("anchor", ""))
	for n in d.get("npcs", []):
		out.append(n.get("anchor", ""))
	for t in d.get("travel", []):
		out.append(t.get("anchor", ""))
		out.append(t.get("to", ""))
	for o in d.get("objectives", []):
		var target := String(o.get("target", ""))
		if target.begins_with("anchor:"):
			out.append(target.substr(7))
	for p in d.get("props", []):
		out.append(p.get("anchor", ""))
	return out
