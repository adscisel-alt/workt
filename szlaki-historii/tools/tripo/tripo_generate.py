#!/usr/bin/env python3
"""Tripo 3D przez API v3 — generowanie i teksturowanie modeli wg tools/tripo/manifest.json.

Trzy tryby:
  (domyślny)       tekst -> model (POST /v3/generation/text-to-model);
                   postacie z "rig": true dodatkowo: szkielet + animacje idle/walk/run
                   (POST /v3/animations/rig, /v3/animations/retarget) — wyłącz przez --no-rig
  --texture-kit    model z Blendera (assets/kit/<name>.glb) -> Tripo nakłada tekstury
                   (POST /v3/files, POST /v3/models/texture); kształt zostaje bez zmian
  --balance        stan konta API (GET /v3/account/balance)

STAN WERYFIKACJI: adresy, pola żądań i odpowiedzi porównano z dokumentacją
https://developers.tripo3d.ai/en/docs (odczyt: 2026-12-20). Z prawdziwym kluczem zadziałał
odczyt salda (--balance); żądanie generowania zostało odrzucone kodem 2010 (brak środków
na koncie API), więc ŻADNE ZADANIE NIE ZOSTAŁO WYKONANE. Nie potwierdzono w praktyce:
pobierania wyniku, nazw pól wyniku zadań rig/retarget ani nazw klipów animacji w pliku GLB.

Klucz API tworzy się w konsoli deweloperskiej Tripo (developers.tripo3d.ai -> API Keys).
API jest rozliczane za użycie (1 kredyt = 0,01 USD); nieudane zadania nie są obciążane.
Klucza NIE wpisuj do plików repozytorium ani do rozmowy:
    export TRIPO_API_KEY=...
W środowisku chmurowym z kluczem zapisanym jako „network secret" dla hosta
openapi.tripo3d.ai wystarczy dowolna wartość zastępcza: export TRIPO_API_KEY=proxy

    python3 tools/tripo/tripo_generate.py --list
    python3 tools/tripo/tripo_generate.py --balance
    python3 tools/tripo/tripo_generate.py --dry-run obelisk
    python3 tools/tripo/tripo_generate.py sphinx_human statue_sekhmet
    python3 tools/tripo/tripo_generate.py --etap 1
    python3 tools/tripo/tripo_generate.py --texture-kit colossus_seated

Wynik: tools/tripo/_raw/<name>.glb (surowe pliki, poza repozytorium).
Następny krok: tools/tripo/normalize.py (Blender) -> assets/tripo/<name>.glb.
Identyfikatory zadań są zapisywane w tools/tripo/_tasks.json, więc przerwany skrypt nie
zleca (i nie opłaca) tego samego zadania drugi raz. Pliki wynikowe Tripo usuwa po 7 dniach.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
RAW = HERE / "_raw"
TASKS = HERE / "_tasks.json"
DEFAULT_BASE = "https://openapi.tripo3d.ai/v3"
DEFAULT_MODEL = "v3.1-20260211"          # seria H; alternatywa o czystej siatce: P2-20260801
DEFAULT_RIG_MODEL = "v3.0-20260909"      # zalecany dla postaci dwunożnych
DEFAULT_ANIMATIONS = ["preset:idle", "preset:walk", "preset:run"]
PROMPT_MAX = 1024
NEGATIVE_MAX = 255
TERMINAL_BAD = ("failed", "cancelled", "banned", "expired")


def load_manifest():
    return json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))


def _send(req, what):
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:600]
        raise SystemExit(f"Błąd HTTP {e.code} dla {what}: {detail}")
    except urllib.error.URLError as e:
        raise SystemExit(f"Brak połączenia dla {what}: {e.reason}")
    if data.get("code") != 0:
        raise SystemExit(f"API odrzuciło {what}: kod {data.get('code')} — {data.get('message', '')} "
                         f"{data.get('suggestion', '')} (request_id: {data.get('request_id', '-')})")
    return data.get("data", {})


def api(method, url, key, body=None):
    payload = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=payload, method=method)
    req.add_header("Authorization", "Bearer " + key)
    if payload is not None:
        req.add_header("Content-Type", "application/json")
    return _send(req, f"{method} {url}")


def upload(base, key, path):
    """POST /files (multipart/form-data) -> file_token."""
    boundary = "----szlaki" + uuid.uuid4().hex
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
            "Content-Type: model/gltf-binary\r\n\r\n").encode("utf-8")
    payload = head + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode("utf-8")
    req = urllib.request.Request(base + "/files", data=payload, method="POST")
    req.add_header("Authorization", "Bearer " + key)
    req.add_header("Content-Type", "multipart/form-data; boundary=" + boundary)
    return _send(req, f"POST {base}/files ({path.name})")["file_token"]


def full_prompt(manifest, model):
    prompt = f"{model['prompt']}, {manifest.get('style', '')}".strip(", ")
    if len(prompt) > PROMPT_MAX:
        raise SystemExit(f"{model['name']}: prompt ma {len(prompt)} znaków (limit API: {PROMPT_MAX})")
    return prompt


def body_generate(manifest, model, a):
    defaults = manifest.get("defaults", {})
    body = {
        "prompt": full_prompt(manifest, model),
        "model": a.model,
        "face_limit": int(model.get("face_limit", defaults.get("face_limit", 20000))),
        "texture": True,
        "pbr": True,
        "texture_quality": a.texture_quality,
    }
    negative = manifest.get("negative", "")[:NEGATIVE_MAX]
    if negative:
        body["negative_prompt"] = negative
    return body


def body_texture(manifest, model, source, a):
    return {
        "input": source,
        "texture_prompt": {"text": full_prompt(manifest, model)},
        "pbr": True,
        "texture_quality": a.texture_quality,
    }


def body_rig(task_id, a):
    return {"input": task_id, "model": a.rig_model, "rig_type": "biped", "out_format": "glb"}


def body_retarget(rig_task_id):
    return {"input": rig_task_id, "animations": DEFAULT_ANIMATIONS, "out_format": "glb",
            "animate_in_place": True}


def output_urls(output):
    """Adresy plików w wyniku zadania: najpierw model_url, potem pozostałe adresy modeli."""
    urls = []
    if isinstance(output.get("model_url"), str):
        urls.append(output["model_url"])

    def walk(v):
        if isinstance(v, str) and v.startswith("http") and v not in urls and "image" not in v.split("?")[0].rsplit("/", 1)[-1]:
            if v.split("?")[0].lower().endswith((".glb", ".fbx", ".gltf")):
                urls.append(v)
        elif isinstance(v, dict):
            for x in v.values():
                walk(x)
        elif isinstance(v, list):
            for x in v:
                walk(x)

    walk(output)
    return urls


class Runner:
    def __init__(self, a, key):
        self.a = a
        self.key = key
        self.tasks = json.loads(TASKS.read_text()) if TASKS.exists() else {}

    def remember(self, slot, task_id):
        if task_id is None:
            self.tasks.pop(slot, None)
        else:
            self.tasks[slot] = task_id
        TASKS.write_text(json.dumps(self.tasks, indent=2))

    def submit(self, slot, path, body):
        """Zleca zadanie (albo wraca do zapisanego) i czeka na wynik. Zwraca (task_id, output) albo None."""
        task_id = self.tasks.get(slot) if not self.a.force else None
        if not task_id:
            task_id = api("POST", self.a.api_base + path, self.key, body)["task_id"]
            self.remember(slot, task_id)
            print(f"{slot}: zlecono zadanie {task_id}")
        start = time.time()
        while True:
            data = api("GET", f"{self.a.api_base}/tasks/{task_id}", self.key)
            status = data.get("status", "?")
            if status == "success":
                cost = data.get("cost_amount")
                print(f"{slot}: gotowe" + (f" (koszt: {cost} {data.get('currency', '')})" if cost else ""))
                if data.get("files_expired"):
                    print(f"{slot}: pliki zadania wygasły (7 dni) — zlecam ponownie przy następnym uruchomieniu")
                    self.remember(slot, None)
                    return None
                return task_id, data.get("output", {})
            if status in TERMINAL_BAD:
                print(f"{slot}: zadanie zakończone statusem „{status}” "
                      f"{data.get('error_code', '')} {data.get('error_message', '')}")
                self.remember(slot, None)
                return None
            if time.time() - start > self.a.timeout:
                print(f"{slot}: przekroczono limit czasu (zadanie {task_id} zostaje w _tasks.json — "
                      "uruchom ponownie, by dokończyć bez ponownej opłaty)")
                return None
            print(f"{slot}: {status} {data.get('progress', '')}%   ", end="\r", flush=True)
            time.sleep(self.a.poll)

    def download(self, name, output, out):
        urls = output_urls(output)
        if not urls:
            print(f"{name}: w wyniku zadania nie znaleziono adresu modelu: {json.dumps(output)[:400]}")
            return False
        if len(urls) > 1:
            print(f"{name}: wynik zawiera {len(urls)} pliki — zapisuję pierwszy, pozostałe: {urls[1:]}")
        urllib.request.urlretrieve(urls[0], out)
        print(f"{name}: zapisano {out} ({out.stat().st_size // 1024} kB)")
        return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="nazwy modeli z manifestu")
    ap.add_argument("--all", action="store_true", help="wszystkie modele z manifestu")
    ap.add_argument("--etap", type=int, help="wszystkie modele danego etapu (1–5)")
    ap.add_argument("--list", action="store_true", help="wypisz modele i zakończ")
    ap.add_argument("--balance", action="store_true", help="pokaż stan konta API i zakończ")
    ap.add_argument("--dry-run", action="store_true", help="pokaż żądania, niczego nie wysyłaj")
    ap.add_argument("--force", action="store_true", help="zleć ponownie, nawet jeśli plik już istnieje")
    ap.add_argument("--texture-kit", action="store_true",
                    help="zamiast generować kształt: wyślij model z assets/kit i zleć samo teksturowanie")
    ap.add_argument("--no-rig", action="store_true", help="postacie bez szkieletu i animacji")
    ap.add_argument("--api-base", default=os.environ.get("TRIPO_API_BASE", DEFAULT_BASE))
    ap.add_argument("--model", default=os.environ.get("TRIPO_MODEL", DEFAULT_MODEL),
                    help=f"wersja modelu generującego (domyślnie {DEFAULT_MODEL})")
    ap.add_argument("--rig-model", default=DEFAULT_RIG_MODEL)
    ap.add_argument("--texture-quality", default="standard", choices=["fast", "standard", "detailed", "extreme"])
    ap.add_argument("--poll", type=float, default=5.0, help="odstęp odpytywania [s]")
    ap.add_argument("--timeout", type=float, default=900.0, help="limit czasu jednego zadania [s]")
    a = ap.parse_args()

    manifest = load_manifest()
    by_name = {m["name"]: m for m in manifest["models"]}
    if a.list:
        for m in manifest["models"]:
            done = (RAW / (m["name"] + ".glb")).exists()
            print(("[jest] " if done else "[    ] ") + f"etap {m.get('etap', '-')}  " + m["name"])
        return

    key = os.environ.get("TRIPO_API_KEY", "")
    if not key and not a.dry_run:
        raise SystemExit("Brak zmiennej środowiskowej TRIPO_API_KEY (klucz z konsoli developers.tripo3d.ai -> API Keys).")
    if a.balance:
        if a.dry_run:
            print(f"GET {a.api_base}/account/balance")
            return
        b = api("GET", a.api_base + "/account/balance", key)
        print(f"Saldo: {b.get('balance')} kredytów ({b.get('balance_amount')} {b.get('currency', '')}), "
              f"zamrożone: {b.get('frozen')}")
        return

    if a.all:
        names = list(by_name)
    elif a.etap is not None:
        names = [m["name"] for m in manifest["models"] if m.get("etap") == a.etap]
    else:
        names = a.names
    if not names:
        ap.error("podaj nazwy modeli, --etap N albo --all (lista: --list)")
    unknown = [n for n in names if n not in by_name]
    if unknown:
        ap.error("nieznane modele: " + ", ".join(unknown))

    RAW.mkdir(exist_ok=True)
    run = Runner(a, key)
    failed = []
    for name in names:
        model = by_name[name]
        out = RAW / (name + ".glb")
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists() and not a.force:
            print(f"{name}: plik już istnieje — pomijam (--force, aby zlecić ponownie)")
            continue
        rig = bool(model.get("rig")) and not a.no_rig and not a.texture_kit
        kit_file = ROOT / "assets" / "kit" / (name + ".glb")
        if a.texture_kit and not kit_file.exists():
            print(f"{name}: brak {kit_file} — tryb --texture-kit dotyczy tylko modeli z zestawu Blendera")
            failed.append(name)
            continue

        if a.dry_run:
            if a.texture_kit:
                print(f"POST {a.api_base}/files   (plik: {kit_file})")
                print(f"POST {a.api_base}/models/texture\n"
                      + json.dumps(body_texture(manifest, model, "<file_token>", a), ensure_ascii=False, indent=2) + "\n")
            else:
                print(f"POST {a.api_base}/generation/text-to-model\n"
                      + json.dumps(body_generate(manifest, model, a), ensure_ascii=False, indent=2) + "\n")
                if rig:
                    print(f"POST {a.api_base}/animations/rig\n" + json.dumps(body_rig("<task_id>", a), indent=2))
                    print(f"POST {a.api_base}/animations/retarget\n" + json.dumps(body_retarget("<rig_task_id>"), indent=2) + "\n")
            continue

        if a.texture_kit:
            slot = name + "#texture"
            body = None
            if slot not in run.tasks or a.force:
                body = body_texture(manifest, model, upload(a.api_base, key, kit_file), a)
            res = run.submit(slot, "/models/texture", body)
        else:
            res = run.submit(name, "/generation/text-to-model", body_generate(manifest, model, a))
            if res and rig:
                res = run.submit(name + "#rig", "/animations/rig", body_rig(res[0], a))
                if res:
                    res = run.submit(name + "#anim", "/animations/retarget", body_retarget(res[0]))
        if not res or not run.download(name, res[1], out):
            failed.append(name)
    if failed:
        print("Nieudane: " + ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
