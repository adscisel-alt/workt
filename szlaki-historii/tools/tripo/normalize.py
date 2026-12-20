"""Normalizacja modeli z Tripo 3D do konwencji gry (Blender / bpy).

Dla każdego pliku tools/tripo/wejscie/<name>.glb (pobrane ręcznie ze strony Tripo)
albo tools/tripo/_raw/<name>.glb (pobrane skryptem tripo_generate.py):
  1. import GLB, scalenie siatek w jeden obiekt (materiały i tekstury z Tripo zostają),
  2. opcjonalny obrót wokół osi pionowej (manifest: yaw_fix),
  3. skala: dopasowanie do wymiaru modelu proceduralnego assets/kit/<name>.glb
     (manifest: fit = height | length | width) albo do height_m (postacie),
  4. początek układu = środek podstawy (model stoi na ziemi),
  5. opcjonalna redukcja siatki do face_limit,
  6. eksport do assets/tripo/<name>.glb — gra sama użyje go zamiast modelu z zestawu.

Uruchomienie (z katalogu szlaki-historii):
    blender --background --python tools/tripo/normalize.py -- [nazwy...]
albo z modułem bpy:
    python tools/tripo/normalize.py [nazwy...]
Bez nazw przetwarza wszystko, co znajdzie w obu katalogach wejściowych.
Opcja --src=<katalog> wskazuje inny katalog plików wejściowych.

Modele z animacją/szkieletem (postacie z riggingiem) NIE są scalane ani redukowane —
skalowany jest obiekt nadrzędny. Ten wariant nie był testowany na plikach z Tripo.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
KIT = ROOT / "assets" / "kit"
OUT = ROOT / "assets" / "tripo"


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def import_glb(path):
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.context.scene.objects]


def bounds(objs):
    lo = Vector((1e9, 1e9, 1e9))
    hi = Vector((-1e9, -1e9, -1e9))
    bpy.context.view_layer.update()
    for o in objs:
        if o.type != "MESH":
            continue
        for c in o.bound_box:
            w = o.matrix_world @ Vector(c)
            lo = Vector((min(lo.x, w.x), min(lo.y, w.y), min(lo.z, w.z)))
            hi = Vector((max(hi.x, w.x), max(hi.y, w.y), max(hi.z, w.z)))
    return lo, hi


def kit_size(name):
    p = KIT / (name + ".glb")
    if not p.exists():
        return None
    clear()
    lo, hi = bounds(import_glb(p))
    return hi - lo


def process(name, model, defaults, src):
    raw = src / (name + ".glb")
    if not raw.exists():
        print(f"[pomijam] {name}: brak {raw}")
        return False
    fit = model.get("fit", defaults.get("fit", "height"))
    target = None
    ksize = None
    if "height_m" in model:
        target, fit = float(model["height_m"]), "height"
    else:
        ksize = kit_size(name)
        if ksize is None:
            print(f"[pomijam] {name}: brak modelu wzorcowego w assets/kit i brak height_m")
            return False
        target = {"height": ksize.z, "length": ksize.y, "width": ksize.x}[fit]

    clear()
    objs = import_glb(raw)
    meshes = [o for o in objs if o.type == "MESH"]
    rigged = any(o.type == "ARMATURE" for o in objs)
    if not meshes:
        print(f"[błąd] {name}: plik nie zawiera siatek")
        return False

    if rigged:
        root = bpy.data.objects.new("root", None)
        bpy.context.scene.collection.objects.link(root)
        for o in objs:
            if o.parent is None:
                o.parent = root
    else:
        # zastosuj przekształcenia i scal w jeden obiekt
        bpy.ops.object.select_all(action="DESELECT")
        for o in meshes:
            o.select_set(True)
        bpy.context.view_layer.objects.active = meshes[0]
        bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM")
        if len(meshes) > 1:
            bpy.ops.object.join()
        root = bpy.context.view_layer.objects.active
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        for o in list(bpy.context.scene.objects):
            if o != root:
                bpy.data.objects.remove(o, do_unlink=True)

    lo, hi = bounds([o for o in bpy.context.scene.objects])
    size = hi - lo
    if "yaw_fix" in model:
        yaw = math.radians(float(model["yaw_fix"]))
    else:
        # Bez yaw_fix: jeśli wzorzec jest wyraźnie wydłużony w jednej osi poziomej, a model w drugiej,
        # obróć o 90° (inaczej skala wg długości/szerokości wyszłaby błędna). Zwrotu przód–tył
        # nie da się rozpoznać automatycznie — trzeba go obejrzeć (tools/test/model_check.gd).
        yaw = 0.0
        if ksize is not None and min(ksize.x, ksize.y, size.x, size.y) > 1e-6:
            kr, mr = ksize.y / ksize.x, size.y / size.x
            if (kr > 1.25 and mr < 0.8) or (kr < 0.8 and mr > 1.25):
                yaw = math.radians(90)
                print(f"[obrót] {name}: model leżał w poprzek wzorca — obrócono o 90°. Jeśli w gablocie "
                      f"patrzy do tyłu, wpisz w manifeście \"yaw_fix\": -90 i uruchom ponownie.")
    if abs(yaw) > 1e-6:
        root.matrix_world = Matrix.Rotation(yaw, 4, "Z") @ root.matrix_world
    lo, hi = bounds([o for o in bpy.context.scene.objects])
    size = hi - lo
    current = {"height": size.z, "length": size.y, "width": size.x}[fit]
    k = target / current if current > 1e-6 else 1.0
    root.matrix_world = Matrix.Scale(k, 4) @ root.matrix_world
    lo, hi = bounds([o for o in bpy.context.scene.objects])
    root.matrix_world = Matrix.Translation(Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))) @ root.matrix_world

    if not rigged:
        bpy.ops.object.select_all(action="DESELECT")
        root.select_set(True)
        bpy.context.view_layer.objects.active = root
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        limit = int(model.get("face_limit", defaults.get("face_limit", 0)))
        tris = sum(len(p.vertices) - 2 for p in root.data.polygons)
        if limit and tris > limit:
            mod = root.modifiers.new("decimate", "DECIMATE")
            mod.ratio = limit / tris
            bpy.ops.object.modifier_apply(modifier=mod.name)
        root.name = name.split("/")[-1]

    out = OUT / (name + ".glb")
    out.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(out), export_format="GLB", export_yup=True, export_apply=not rigged)
    lo, hi = bounds([o for o in bpy.context.scene.objects])
    s = hi - lo
    print(f"[ok] {name}: {s.x:.2f} x {s.y:.2f} x {s.z:.2f} m (skala x{k:.3f}) -> {out}")
    return True


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sources = [HERE / "wejscie", HERE / "_raw"]
    names = []
    for a in argv:
        if a.startswith("--src="):
            sources = [Path(a[6:]).resolve()]
        elif not a.startswith("-"):
            names.append(a)
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    defaults = manifest.get("defaults", {})
    by_name = {m["name"]: m for m in manifest["models"]}

    def source_of(n):
        for src in sources:
            if (src / (n + ".glb")).exists():
                return src
        return sources[0]

    found = []
    for src in sources:
        if src.exists():
            for f in sorted(src.rglob("*.glb")):
                n = f.relative_to(src).with_suffix("").as_posix()
                if n in by_name:
                    if n not in found:
                        found.append(n)
                else:
                    print(f"[uwaga] {f}: nazwa „{n}” nie występuje w manifest.json — plik pominięty "
                          f"(zmień nazwę pliku na nazwę gniazda, np. sphinx_human.glb)")
    if not names:
        names = found
    if not names:
        print("Brak plików do przetworzenia w: " + ", ".join(str(s) for s in sources))
        return
    ok = 0
    for n in names:
        ok += bool(process(n, by_name.get(n, {}), defaults, source_of(n)))
    print(f"Gotowe: {ok}/{len(names)}")


if __name__ == "__main__":
    main()
