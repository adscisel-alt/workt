#!/usr/bin/env python3
"""Tworzy docs/TRIPO_PROMPTY.md — listę promptów do wklejania na stronie Tripo 3D
(ścieżka bez API) na podstawie tools/tripo/manifest.json. Wymiary docelowe czyta
z modeli w assets/kit (nagłówek GLB), więc nie wymaga Blendera.

    python3 tools/tripo/make_prompt_sheet.py
"""
import json
import struct
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent


def glb_size(path):
    """Wymiary (szerokość, długość, wysokość) w metrach z min/max akcesorów POSITION."""
    data = path.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    gltf = json.loads(data[20:20 + length])
    lo, hi = [1e9] * 3, [-1e9] * 3
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            acc = gltf["accessors"][prim["attributes"]["POSITION"]]
            for i in range(3):
                lo[i] = min(lo[i], acc["min"][i])
                hi[i] = max(hi[i], acc["max"][i])
    x, y, z = (hi[i] - lo[i] for i in range(3))      # glTF: Y w górę
    return x, z, y


def main():
    m = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    stages = m.get("_etapy", {})
    fit_pl = {"height": "wysokość", "length": "długość", "width": "szerokość"}
    out = ["# Prompty do Tripo 3D (ścieżka bez API)", "",
           "Plik generowany z `tools/tripo/manifest.json` poleceniem `python3 tools/tripo/make_prompt_sheet.py` —",
           "poprawki promptów wprowadzaj w manifeście. Instrukcja krok po kroku: `docs/TRIPO.md`.", "",
           "Dla każdej pozycji: wklej prompt na stronie Tripo (tekst → model), wygeneruj, pobierz jako **GLB**",
           "i zapisz pod podaną nazwą w `tools/tripo/wejscie/`.", "",
           "Jeśli formularz ma pole promptu negatywnego, wklej tam:", "", "```", m.get("negative", ""), "```", ""]
    cur = None
    for x in m["models"]:
        st = str(x.get("etap", 9))
        if st != cur:
            cur = st
            out += [f"## Etap {st} — {stages.get(st, '')}", ""]
        name = x["name"]
        fit = x.get("fit", m["defaults"].get("fit", "height"))
        kit = ROOT / "assets" / "kit" / (name + ".glb")
        if "height_m" in x:
            size = f"wysokość postaci {x['height_m']:.2f} m"
        elif kit.exists():
            w, l, h = glb_size(kit)
            size = f"model w grze: {w:.1f} × {l:.1f} × {h:.1f} m (szer. × dł. × wys.); skala dopasowywana wg: {fit_pl[fit]}"
        else:
            size = "brak modelu wzorcowego"
        limit = x.get("face_limit", m["defaults"].get("face_limit"))
        out += [f"### `{name}`", "",
                f"- plik: `tools/tripo/wejscie/{name}.glb`",
                f"- {size}",
                f"- zalecany limit trójkątów: do ok. {limit}"]
        if x.get("rig"):
            out.append("- potrzebny szkielet i animacje o nazwach zawierających `idle`, `walk`, `run`")
        if x.get("_uwaga"):
            out.append(f"- uwaga: {x['_uwaga']}")
        out += ["", "```", f"{x['prompt']}, {m.get('style', '')}", "```", ""]
    (ROOT / "docs" / "TRIPO_PROMPTY.md").write_text("\n".join(out), encoding="utf-8")
    print(f"zapisano docs/TRIPO_PROMPTY.md ({len(m['models'])} pozycji)")


if __name__ == "__main__":
    main()
