#!/usr/bin/env python3
"""Generowanie modeli w Tripo 3D (tekst -> model) wg tools/tripo/manifest.json.

UWAGA: skrypt NIE BYŁ URUCHAMIANY wobec prawdziwego API (w środowisku, w którym
powstał, host api.tripo3d.ai był niedostępny i nie było klucza). Adresy i pola żądań
odtworzono z pamięci dokumentacji Tripo OpenAPI v2 (POST/GET /v2/openapi/task) —
przed pierwszym użyciem porównaj je z aktualną dokumentacją:
https://platform.tripo3d.ai/docs  Tryb --dry-run pokazuje żądania bez wysyłania.

Użycie (klucz z panelu Tripo -> API Keys; NIE wpisuj go do plików repozytorium):
    export TRIPO_API_KEY=tsk_...
    python3 tools/tripo/tripo_generate.py --list
    python3 tools/tripo/tripo_generate.py sphinx_human statue_sekhmet
    python3 tools/tripo/tripo_generate.py --all
    python3 tools/tripo/tripo_generate.py --dry-run obelisk

Wynik: tools/tripo/_raw/<name>.glb (surowe pliki, poza repozytorium).
Następny krok: tools/tripo/normalize.py (Blender) -> assets/tripo/<name>.glb.
Każde zadanie zużywa kredyty konta Tripo. Identyfikatory zadań są zapisywane
w tools/tripo/_tasks.json, więc przerwany skrypt nie zleca tego samego modelu drugi raz.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE / "_raw"
TASKS = HERE / "_tasks.json"
DEFAULT_BASE = "https://api.tripo3d.ai/v2/openapi"


def load_manifest():
    return json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))


def request(method, url, key, body=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Authorization", "Bearer " + key)
    if data is not None:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:500]
        raise SystemExit(f"Błąd HTTP {e.code} dla {method} {url}: {detail}")


def build_task(manifest, model, model_version):
    defaults = manifest.get("defaults", {})
    prompt = f"{model['prompt']}, {manifest.get('style', '')}".strip(", ")
    body = {
        "type": "text_to_model",
        "prompt": prompt,
        "negative_prompt": manifest.get("negative", ""),
        "face_limit": int(model.get("face_limit", defaults.get("face_limit", 20000))),
        "texture": True,
        "pbr": True,
    }
    if model_version:
        body["model_version"] = model_version
    return body


def find_model_url(output):
    """Adres pliku GLB w odpowiedzi zadania (nazwa pola zależy od wersji API/opcji)."""
    for key in ("pbr_model", "model", "base_model"):
        v = output.get(key)
        if isinstance(v, str) and v.startswith("http"):
            return v
        if isinstance(v, dict) and str(v.get("url", "")).startswith("http"):
            return v["url"]
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("names", nargs="*", help="nazwy modeli z manifestu")
    ap.add_argument("--all", action="store_true", help="wszystkie modele z manifestu")
    ap.add_argument("--list", action="store_true", help="wypisz modele i zakończ")
    ap.add_argument("--dry-run", action="store_true", help="pokaż żądania, niczego nie wysyłaj")
    ap.add_argument("--force", action="store_true", help="zleć ponownie, nawet jeśli plik już istnieje")
    ap.add_argument("--api-base", default=os.environ.get("TRIPO_API_BASE", DEFAULT_BASE))
    ap.add_argument("--model-version", default=os.environ.get("TRIPO_MODEL_VERSION", ""),
                    help="wersja modelu Tripo (puste = domyślna po stronie API)")
    ap.add_argument("--poll", type=float, default=5.0, help="odstęp odpytywania [s]")
    ap.add_argument("--timeout", type=float, default=900.0, help="limit czasu jednego zadania [s]")
    a = ap.parse_args()

    manifest = load_manifest()
    by_name = {m["name"]: m for m in manifest["models"]}
    if a.list:
        for m in manifest["models"]:
            done = (RAW / (m["name"] + ".glb")).exists()
            print(("[jest] " if done else "[    ] ") + m["name"])
        return
    names = list(by_name) if a.all else a.names
    if not names:
        ap.error("podaj nazwy modeli albo --all (lista: --list)")
    unknown = [n for n in names if n not in by_name]
    if unknown:
        ap.error("nieznane modele: " + ", ".join(unknown))

    key = os.environ.get("TRIPO_API_KEY", "")
    if not key and not a.dry_run:
        raise SystemExit("Brak zmiennej środowiskowej TRIPO_API_KEY (klucz z panelu Tripo -> API Keys).")

    tasks = json.loads(TASKS.read_text()) if TASKS.exists() else {}
    RAW.mkdir(exist_ok=True)
    failed = []
    for name in names:
        out = RAW / (name + ".glb")
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists() and not a.force:
            print(f"{name}: plik już istnieje — pomijam (--force, aby zlecić ponownie)")
            continue
        body = build_task(manifest, by_name[name], a.model_version)
        if a.dry_run:
            print(f"POST {a.api_base}/task\n{json.dumps(body, ensure_ascii=False, indent=2)}\n")
            continue
        task_id = tasks.get(name) if not a.force else None
        if not task_id:
            resp = request("POST", a.api_base + "/task", key, body)
            if resp.get("code") != 0:
                print(f"{name}: API odrzuciło zadanie: {resp}")
                failed.append(name)
                continue
            task_id = resp["data"]["task_id"]
            tasks[name] = task_id
            TASKS.write_text(json.dumps(tasks, indent=2))
            print(f"{name}: zlecono zadanie {task_id}")
        start = time.time()
        while True:
            data = request("GET", f"{a.api_base}/task/{task_id}", key).get("data", {})
            status = data.get("status", "?")
            if status == "success":
                url = find_model_url(data.get("output", {}))
                if not url:
                    print(f"{name}: zadanie gotowe, ale w odpowiedzi nie znaleziono adresu modelu: {data.get('output')}")
                    failed.append(name)
                else:
                    urllib.request.urlretrieve(url, out)
                    print(f"{name}: zapisano {out} ({out.stat().st_size // 1024} kB)")
                break
            if status in ("failed", "cancelled", "banned", "expired", "unknown"):
                print(f"{name}: zadanie zakończone statusem „{status}”")
                tasks.pop(name, None)
                TASKS.write_text(json.dumps(tasks, indent=2))
                failed.append(name)
                break
            if time.time() - start > a.timeout:
                print(f"{name}: przekroczono limit czasu (zadanie {task_id} zostaje w _tasks.json — uruchom ponownie, by dokończyć)")
                failed.append(name)
                break
            print(f"{name}: {status} {data.get('progress', '')}%", end="\r", flush=True)
            time.sleep(a.poll)
    if failed:
        print("Nieudane: " + ", ".join(failed))
        sys.exit(1)


if __name__ == "__main__":
    main()
