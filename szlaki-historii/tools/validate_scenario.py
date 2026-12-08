#!/usr/bin/env python3
"""Kontrola scenariusza bez uruchamiania gry.

    python3 tools/validate_scenario.py scenarios/egipt_poselstwo/scenario.json

Sprawdza: składnię JSON, odwołania do dialogów i węzłów, pytania kontrolne, kotwice
(wobec skryptu świata), flagi używane w warunkach, a nigdzie nieustawiane, oraz zgodność
pola scores[].max z liczbą stacji i pytań. Kod wyjścia 1 = znaleziono błędy.
Pełny test (z chodzeniem po świecie): tools/test/walkthrough.gd.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AUTO = ("station:", "quiz:", "reach:", "travel:", "obj:")
CMP = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(>=|<=|==|>|<)(-?\d+)$")


def main(path):
    errors, warnings = [], []
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"BŁĄD składni JSON: {e}")
        return 1

    # --- kotwice świata
    anchors = None
    world = d.get("world", "")
    gd = list((ROOT / world.replace("res://", "")).parent.glob("*.gd")) if world else []
    if gd:
        anchors = set()
        for f in gd:
            anchors |= set(re.findall(r'add_anchor\(\s*"([^"]+)"', f.read_text(encoding="utf-8")))
    else:
        warnings.append(f"nie znaleziono skryptu świata dla „{world}” — kotwice niesprawdzone")

    def anchor(a, where):
        if anchors is not None and a not in anchors:
            errors.append(f"{where}: nieznana kotwica „{a}”")

    anchor(d.get("player", {}).get("spawn", ""), "player.spawn")
    ids = {k: set() for k in ("stations", "npcs", "travel", "objectives")}
    for kind in ids:
        for item in d.get(kind, []):
            if item.get("id") in ids[kind]:
                errors.append(f"{kind}: powtórzony id „{item.get('id')}”")
            ids[kind].add(item.get("id"))
            if kind != "objectives":
                anchor(item.get("anchor", ""), f"{kind}.{item.get('id')}")
    for t in d.get("travel", []):
        anchor(t.get("to", ""), f"travel.{t.get('id')}.to")
    for p in d.get("props", []):
        anchor(p.get("anchor", ""), f"props[{p.get('model')}]")
        if not (ROOT / "assets" / "kit" / (p.get("model", "") + ".glb")).exists() and \
           not (ROOT / "assets" / "tripo" / (p.get("model", "") + ".glb")).exists():
            errors.append(f"props: brak modelu „{p.get('model')}”")

    # --- flagi: ustawiane i używane
    set_flags, used = {"started"}, []          # used: (warunek, miejsce)

    def use(conds, where):
        if isinstance(conds, str):
            conds = [conds]
        for c in conds or []:
            used.append((str(c).lstrip("!"), where))

    def sets(lst):
        for f in lst or []:
            if not str(f).startswith("!"):
                set_flags.add(str(f))

    scores = {s["id"]: s for s in d.get("scores", [])}
    dialogues = d.get("dialogues", {})
    for did, dlg in dialogues.items():
        nodes = dlg.get("nodes", {})
        if dlg.get("start") not in nodes:
            errors.append(f"dialog „{did}”: węzeł startowy „{dlg.get('start')}” nie istnieje")
            continue
        reach, todo = set(), [dlg["start"]]
        while todo:
            n = todo.pop()
            if n in reach:
                continue
            reach.add(n)
            node = nodes[n]
            nxt = [node["next"]] if "next" in node else []
            nxt += [c["next"] for c in node.get("choices", []) if "next" in c]
            nxt += [b.get("next") for b in node.get("branch", [])]
            for x in nxt:
                if x not in nodes:
                    errors.append(f"dialog „{did}”, węzeł „{n}”: przejście do nieistniejącego węzła „{x}”")
                else:
                    todo.append(x)
            if not nxt and not node.get("end") and not node.get("choices"):
                warnings.append(f"dialog „{did}”, węzeł „{n}”: brak „next”/„end” (rozmowa i tak się zakończy)")
        for n, node in nodes.items():
            if n not in reach:
                warnings.append(f"dialog „{did}”: węzeł „{n}” jest nieosiągalny")
            sets(node.get("set"))
            for k in node.get("score", {}):
                if k not in scores:
                    errors.append(f"dialog „{did}”: punkty „{k}” nie są zdefiniowane w scores")
            for b in node.get("branch", []):
                use(b.get("if"), f"dialog {did}/{n} branch")
            for c in node.get("choices", []):
                sets(c.get("set"))
                use(c.get("if"), f"dialog {did}/{n} wybór")
                for k in c.get("score", {}):
                    if k not in scores:
                        errors.append(f"dialog „{did}”: punkty „{k}” nie są zdefiniowane w scores")

    used_dialogues = set()
    for n in d.get("npcs", []):
        use(n.get("show_when"), f"npc {n['id']}")
        use(n.get("hide_when"), f"npc {n['id']}")
        for ref in n.get("dialogues", []):
            used_dialogues.add(ref.get("id"))
            if ref.get("id") not in dialogues:
                errors.append(f"npc „{n['id']}”: nieznany dialog „{ref.get('id')}”")
            use(ref.get("if"), f"npc {n['id']} dialog {ref.get('id')}")
        if n.get("dialogues") and n["dialogues"][-1].get("if"):
            warnings.append(f"npc „{n['id']}”: ostatni dialog ma warunek — postać może nie mieć nic do powiedzenia")
    for did in dialogues:
        if did not in used_dialogues:
            warnings.append(f"dialog „{did}” nie jest przypisany do żadnej postaci")
    for t in d.get("travel", []):
        use(t.get("if"), f"travel {t['id']}")
        sets(t.get("set"))
    for p in d.get("props", []):
        use(p.get("show_when"), "props")
        use(p.get("hide_when"), "props")
    for o in d.get("objectives", []):
        use(o.get("done_when"), f"cel {o['id']}")
        use(o.get("show_when"), f"cel {o['id']}")
        sets(o.get("on_complete", {}).get("set"))
        kind, _, tid = str(o.get("target", "")).partition(":")
        table = {"npc": ids["npcs"], "station": ids["stations"], "travel": ids["travel"]}
        if kind in table and tid not in table[kind]:
            errors.append(f"cel „{o['id']}”: target wskazuje nieistniejący element „{o['target']}”")
        if kind == "anchor":
            anchor(tid, f"cel {o['id']}.target")
        if not o.get("optional") and not o.get("done_when"):
            errors.append(f"cel „{o['id']}”: brak done_when")
    for c in d.get("ending", {}).get("cards", []):
        use(c.get("if"), "ending")

    reach_anchors = {str(o.get("target", ""))[7:] for o in d.get("objectives", []) if str(o.get("target", "")).startswith("anchor:")}
    reach_anchors |= {r.get("anchor") for r in d.get("reach", [])}
    for cond, where in used:
        m = CMP.match(cond)
        if m:
            if m.group(1) not in scores:
                errors.append(f"{where}: porównanie punktów „{cond}” — nieznane punkty „{m.group(1)}”")
            continue
        if cond.startswith(AUTO):
            kind, _, ref = cond.partition(":")
            pool = {"station": ids["stations"], "quiz": ids["stations"], "travel": ids["travel"], "obj": ids["objectives"], "reach": reach_anchors}[kind]
            if ref not in pool:
                errors.append(f"{where}: flaga „{cond}” nigdy nie zostanie ustawiona (nie ma takiego elementu"
                              + ("; dla reach: dodaj cel z target anchor:… albo wpis w „reach”)" if kind == "reach" else ")"))
        elif cond not in set_flags:
            errors.append(f"{where}: flaga „{cond}” jest używana, ale nic jej nie ustawia")

    # --- stacje i punkty
    quizzes = 0
    for s in d.get("stations", []):
        q = s.get("quiz")
        if q:
            quizzes += 1
            if not 0 <= int(q.get("correct", -1)) < len(q.get("answers", [])):
                errors.append(f"stacja „{s['id']}”: quiz.correct poza zakresem odpowiedzi")
    if "wiedza" in scores and scores["wiedza"].get("max") not in (None, len(d.get("stations", [])) + quizzes):
        errors.append(f"scores.wiedza.max = {scores['wiedza'].get('max')}, a stacji + pytań jest {len(d.get('stations', [])) + quizzes}")

    for w in warnings:
        print("uwaga:", w)
    for e in errors:
        print("BŁĄD:", e)
    print(f"{path}: {len(d.get('stations', []))} stacji ({quizzes} pytań), {len(d.get('npcs', []))} postaci, "
          f"{len(dialogues)} dialogów, {len(d.get('objectives', []))} celów — "
          + ("OK" if not errors else f"{len(errors)} błędów"))
    return 1 if errors else 0


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(max(main(p) for p in sys.argv[1:]))
