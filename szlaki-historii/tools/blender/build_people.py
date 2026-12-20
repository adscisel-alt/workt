"""Buduje bibliotekę części postaci i eksportuje JEDEN plik assets/people/parts.glb
(osobny obiekt-siatka na każdą część; nazwa obiektu = nazwa części; siatka w układzie stawu).

  /opt/tools/bpyenv/bin/python tools/blender/build_people.py                 # budowa + eksport + raport
  /opt/tools/bpyenv/bin/python tools/blender/build_people.py --preview       # + podglądy people_*.png
  /opt/tools/bpyenv/bin/python tools/blender/build_people.py --preview pisarz faraon   # tylko wybrane
  dodatkowe: --backface (tylne ściany na czerwono), --lineup (wszyscy w jednym kadrze), --views (bok/tył),
             --sheet (arkusze zbiorcze), --pose=walk|walk_long|sit|bow (poza kontrolna),
             --no-export (nie zapisuje GLB)

W zwykłym Blenderze:  blender -b -P tools/blender/build_people.py -- [--preview]
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if "--" in sys.argv:
    sys.argv = [sys.argv[0]] + sys.argv[sys.argv.index("--") + 1:]

import bpy  # noqa: E402  (musi być przed bmesh)
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import kit_people as kp  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_PATH = os.path.join(PROJECT, "assets", "people", "parts.glb")
PREVIEW_DIR = os.environ.get("KIT_PREVIEW_DIR", os.path.join(HERE, "_previews"))

# ------------------------------------------------------------------ układ stawów (jak w puppet.gd)
# Godot (x, y, z) -> Blender (x, -z, y); wartości w metrach, w układzie Blendera.
HIPS = Vector((0.0, 0.0, 0.93))
SPINE = HIPS.copy()
NECK = SPINE + Vector((0.0, 0.0, 0.62))
SHOULDER_X, SHOULDER_Z = 0.215, 0.47
ARM_LEN = 0.29
HIP_X, HIP_Z = 0.09, -0.02
LEG_LEN = 0.44
ARM_SPREAD = 0.11          # rad — ręce lekko odsunięte od ciała w podglądzie

SKIN = [(0.60, 0.40, 0.27), (0.54, 0.35, 0.23), (0.66, 0.46, 0.31), (0.48, 0.31, 0.21)]
LINEN = (0.94, 0.92, 0.85)

# zestawy do podglądów: części + barwy materiałów (tak jak podmieni je Godot)
FIGURES = {
    "pisarz": dict(head="head_m", hair="hair_bob", torso="torso_m", extra=["sash"], garment="kilt_mid", skin=0),
    "urzednik": dict(head="head_m", hair="hair_long", torso="torso_m", extra=["collar"], garment="kilt_long", skin=0,
                     tint={"collar_a": (0.95, 0.72, 0.22), "collar_b": (0.80, 0.50, 0.14)}),
    "kaplan": dict(head="head_m", hair=None, torso="torso_m", extra=["sash"], garment="kilt_long", skin=2),
    "wezyr": dict(head="head_m", hair="hair_long", torso="torso_m", extra=["vizier_straps"], garment="robe_vizier", skin=2),
    "mitanni": dict(head="head_m", hair="hair_headband", torso="torso_m", extra=["robe_band", "beard"], garment="robe",
                    skin=(0.74, 0.56, 0.42), torso_as_garment=True, sleeves=True,
                    tint={"garment": (0.90, 0.86, 0.76), "garment_shade": (0.78, 0.73, 0.62), "hair": (0.10, 0.07, 0.05)}),
    "kobieta": dict(head="head_f", hair="hair_tripartite", torso="torso_f", extra=["collar"], garment="dress", skin=2),
    "zolnierz": dict(head="head_m", hair="hair_cap", torso="torso_m", extra=[], garment="kilt_short", skin=1),
    "faraon": dict(head="head_m", hair="crown_khepresh", torso="torso_m", extra=["collar", "armlet"], garment="kilt_royal",
                   skin=0, tint={"collar_b": (0.95, 0.72, 0.22)}),
    "krolowa": dict(head="head_f", hair="hair_tripartite", torso="torso_f", extra=["collar", "armlet", "crown_plumes"],
                    garment="dress", skin=2, tint={"collar_b": (0.95, 0.72, 0.22)}),
    # dodatkowe (poza listą obowiązkową)
    "faraon_nemes": dict(head="head_m", hair="crown_nemes", torso="torso_m", extra=["collar", "armlet"],
                         garment="kilt_royal", skin=0),
    "robotnik": dict(head="head_m", hair="hair_short", torso="torso_m", extra=[], garment="kilt_short", skin=3),
}
FIGURES["nagi"] = dict(head="head_m", hair=None, torso="torso_m", extra=[], garment=None, skin=0)
FIGURES["naga"] = dict(head="head_f", hair=None, torso="torso_f", extra=[], garment=None, skin=2)
# pozy kontrolne (kąty jak w puppet.gd: obrót wokół osi X stawu, + = do przodu)
POSES = {
    "stand": {},
    "walk": dict(hip_l=0.445, hip_r=-0.445, knee_l=-0.41, spine=-0.06, sh_l=-0.40, sh_r=0.40, el_l=0.47, el_r=0.47,
                 hips_z=0.948),
    "walk_long": dict(hip_l=0.26, hip_r=-0.26, knee_l=-0.41, spine=-0.06, sh_l=-0.40, sh_r=0.40, el_l=0.47, el_r=0.47,
                      hips_z=0.948),
    "sit": dict(hip_l=1.5708, hip_r=1.5708, knee_l=-1.5708, knee_r=-1.5708, sh_l=0.42, sh_r=0.72, el_l=0.95, el_r=1.35,
                hips_z=0.60),
    "bow": dict(spine=-0.75, neck=0.30, sh_l=0.9, sh_r=0.9, el_l=0.4, el_r=0.4, hips_z=0.89),
}
REQUIRED = ["pisarz", "urzednik", "kaplan", "wezyr", "mitanni", "kobieta", "zolnierz", "faraon", "krolowa"]


# ------------------------------------------------------------------ budowa i kontrola
def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def check_mesh(ob):
    """Kontrola orientacji: zamknięte powłoki — znak objętości; otwarte — spójność nawinięcia
    i heurystyka „od środka". Zwraca (liczba powłok, zamknięte, lista problemów)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.normal_update()
    problems = []
    comps = kp.components(bm)
    nclosed = 0
    for ci, comp in enumerate(comps):
        edges = {e for f in comp for e in f.edges}
        if any(len(e.link_faces) > 2 for e in edges):
            problems.append("powłoka %d: krawędź z >2 ścianami" % ci)
        if any(len(e.link_faces) == 2 and not e.is_contiguous for e in edges):
            problems.append("powłoka %d: niespójne nawinięcie" % ci)
        if all(len(e.link_faces) == 2 for e in edges):
            nclosed += 1
            if kp.signed_volume(comp) <= 0:
                problems.append("powłoka %d: ujemna objętość (normalne do środka)" % ci)
        if any(f.calc_area() < 1e-10 for f in comp):
            problems.append("powłoka %d: ściana zdegenerowana" % ci)
    bm.free()
    return len(comps), nclosed, problems


def build_parts(names=None):
    report = []
    objs = {}
    for name, (fn, joint, budget) in kp.PARTS.items():
        if names and name not in names:
            continue
        ob = fn()
        ob.name = name
        ob.data.name = name
        tris = tri_count(ob)
        bb = [Vector(c) for c in ob.bound_box]
        mn = [min(v[i] for v in bb) for i in range(3)]
        mx = [max(v[i] for v in bb) for i in range(3)]
        ncomp, nclosed, problems = check_mesh(ob)
        report.append(dict(name=name, joint=joint, tris=tris, budget=budget, mn=mn, mx=mx,
                           comps=ncomp, closed=nclosed, problems=problems,
                           mats=[m.name for m in ob.data.materials]))
        objs[name] = ob
    return objs, report


def print_report(report):
    ok = True
    print("\n%-16s %-9s %5s/%-5s  %-15s %-15s %-15s  %s" % ("część", "węzeł", "tris", "limit", "x min..max", "y min..max",
                                                              "z min..max", "powłoki(zamkn.)"))
    for r in report:
        flag = "" if r["tris"] <= r["budget"] else "  <-- PRZEKROCZONY LIMIT"
        if flag or r["problems"]:
            ok = False
        print("%-16s %-9s %5d/%-5d  %+.3f..%+.3f  %+.3f..%+.3f  %+.3f..%+.3f  %d(%d)%s" % (
            r["name"], r["joint"], r["tris"], r["budget"], r["mn"][0], r["mx"][0], r["mn"][1], r["mx"][1],
            r["mn"][2], r["mx"][2], r["comps"], r["closed"], flag))
        for p in r["problems"]:
            print("      !! " + p)
    print("suma trójkątów: %d   %s\n" % (sum(r["tris"] for r in report), "OK" if ok else "SĄ PROBLEMY"))
    return ok


def export_parts(objs):
    import addon_utils
    try:
        addon_utils.enable("io_scene_gltf2")
    except Exception:
        pass
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    for ob in objs.values():
        ob.select_set(True)
    bpy.context.view_layer.objects.active = next(iter(objs.values()))
    bpy.ops.export_scene.gltf(filepath=OUT_PATH, export_format="GLB", use_selection=True, export_apply=True,
                              export_yup=True, export_materials="EXPORT", export_normals=True,
                              export_texcoords=False, export_cameras=False, export_lights=False,
                              export_animations=False, export_skins=False)
    return OUT_PATH


# ------------------------------------------------------------------ podglądy
def _figure_material(base_name, color, backface):
    src = kp.pmat(base_name)
    m = src.copy()
    if color is not None:
        bsdf = m.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    if backface:
        nt = m.node_tree
        out = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"][0]
        bsdf = nt.nodes.get("Principled BSDF")
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (1.0, 0.0, 0.0, 1.0)
        em.inputs["Strength"].default_value = 3.0
        mix = nt.nodes.new("ShaderNodeMixShader")
        lp = nt.nodes.new("ShaderNodeLightPath")          # tylko promienie kamery (bez czerwonej poświaty)
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        nt.links.new(geo.outputs["Backfacing"], mul.inputs[0])
        nt.links.new(lp.outputs["Is Camera Ray"], mul.inputs[1])
        nt.links.new(mul.outputs[0], mix.inputs[0])
        nt.links.new(bsdf.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def assemble(objs, fig, origin=Vector((0, 0, 0)), backface=False, pose=None):
    """Składa postać z części w pozie stojącej; zwraca listę utworzonych obiektów."""
    skin = fig.get("skin", 0)
    skin = skin if isinstance(skin, tuple) else SKIN[skin]
    tint = {"skin": skin}
    tint.update(fig.get("tint", {}))
    mats = {}

    def material(name, override=None):
        key = (name, override)
        if key not in mats:
            col = tint.get(override or name)
            if override and col is None:
                col = kp.PEOPLE_PALETTE[override][0]
            mats[key] = _figure_material(override or name, col, backface)
        return mats[key]

    created = []

    def place(part, M, remap=None):
        if part not in objs:
            return None
        src = objs[part]
        ob = bpy.data.objects.new("fig_" + part, src.data)
        bpy.context.scene.collection.objects.link(ob)
        ob.matrix_world = Matrix.Translation(origin) @ M
        for i, slot in enumerate(ob.material_slots):
            name = src.data.materials[i].name
            slot.link = "OBJECT"
            slot.material = material(name, (remap or {}).get(name))
        created.append(ob)
        return ob

    T = Matrix.Translation
    pose = pose or {}

    def RX(key):
        return Matrix.Rotation(pose.get(key, 0.0), 4, "X")
    hips = T(Vector((0, 0, pose.get("hips_z", HIPS.z))))
    spine = hips @ RX("spine")
    neck = spine @ T(NECK - SPINE) @ RX("neck")
    as_garment = {"skin": "garment"} if fig.get("torso_as_garment") else None
    place(fig["torso"], spine, as_garment)
    place("neck", spine)
    place(fig["head"], neck)
    if fig.get("hair"):
        place(fig["hair"], neck)
    if fig.get("garment"):
        place(fig["garment"], hips)
    for e in fig.get("extra", []):
        joint = kp.PARTS[e][1]
        if joint == "neck":
            place(e, neck)
        elif joint == "spine":
            place(e, spine)
        elif joint == "hips":
            place(e, hips)
    for sx in (1, -1):
        R = Matrix.Rotation(-ARM_SPREAD * sx, 4, "Y")       # dół (0,0,-1) -> na zewnątrz (+x dla prawej)
        side = "_r" if sx > 0 else "_l"
        if pose:
            R = Matrix.Rotation(-0.07 * sx, 4, "Y")          # jak w puppet.gd (_sh.rotation.z = ±0.07)
        sh = spine @ T(Vector((SHOULDER_X * sx, 0, SHOULDER_Z))) @ RX("sh" + side) @ R
        el = sh @ T(Vector((0, 0, -ARM_LEN))) @ RX("el" + side)
        wr = el @ T(Vector((0, 0, -ARM_LEN)))
        place("arm_upper", sh, {"skin": "garment"} if fig.get("sleeves") else None)
        if "armlet" in fig.get("extra", []):
            place("armlet", sh)
        place("arm_lower", el)
        place("hand_r" if sx > 0 else "hand_l", wr)
        hp = hips @ T(Vector((HIP_X * sx, 0, HIP_Z))) @ RX("hip" + side)
        kn = hp @ T(Vector((0, 0, -LEG_LEN))) @ RX("knee" + side)
        place("leg_upper", hp)
        place("leg_lower", kn)
    return created


def setup_render(samples=24):
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.use_denoising = False
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = -0.55
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.80, 0.84, 0.90, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.5
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.012))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("_ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.70, 0.62, 0.48, 1)
    ground.data.materials.append(gm)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 1.9
    sun.angle = math.radians(4)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(55), 0, math.radians(150))     # światło z przodu-z prawej strony kadru
    scene.collection.objects.link(so)
    cam = bpy.data.cameras.new("cam")
    co = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(co)
    scene.camera = co
    return [ground, so, co]


def shoot(path, cam_pos, target, lens, res):
    scene = bpy.context.scene
    co = scene.camera
    co.data.lens = lens
    co.location = Vector(cam_pos)
    co.rotation_euler = (Vector(target) - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.resolution_x, scene.render.resolution_y = res
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)


def render_previews(objs, names, backface=False, lineup=False, extra_views=False, pose_name="stand"):
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    helpers = setup_render()
    for ob in objs.values():
        ob.hide_render = True
    files = []
    suffix = ("" if pose_name == "stand" else "_" + pose_name) + ("_backface" if backface else "")
    pose = POSES[pose_name]
    if lineup:
        allobs = []
        n = len(names)
        for i, name in enumerate(names):
            allobs += assemble(objs, FIGURES[name], origin=Vector(((i - (n - 1) / 2) * -0.78, 0, 0)), backface=backface)
        w = 0.78 * n
        p = os.path.join(PREVIEW_DIR, "people_lineup%s.png" % suffix)
        shoot(p, (w * 0.12, 2.0 + w * 1.25, 1.45), (0, 0, 0.88), 50, (max(900, int(210 * n)), 620))
        files.append(p)
        p = os.path.join(PREVIEW_DIR, "people_lineup_back%s.png" % suffix)
        shoot(p, (-w * 0.12, -(2.0 + w * 1.25), 1.45), (0, 0, 0.88), 50, (max(900, int(210 * n)), 620))
        files.append(p)
        for ob in allobs:
            bpy.data.objects.remove(ob)
        return files
    for name in names:
        created = assemble(objs, FIGURES[name], backface=backface, pose=pose)
        p = os.path.join(PREVIEW_DIR, "people_%s%s.png" % (name, suffix))
        shoot(p, (1.55, 3.05, 1.50), (0, 0, 0.90), 50, (460, 800))
        files.append(p)
        p = os.path.join(PREVIEW_DIR, "people_%s_head%s.png" % (name, suffix))
        shoot(p, (0.36, 0.95, 1.66), (0, 0, 1.60), 50, (520, 560))
        files.append(p)
        if extra_views:
            p = os.path.join(PREVIEW_DIR, "people_%s_side%s.png" % (name, suffix))
            shoot(p, (2.6, 0.0, 1.45), (0, 0, 1.30), 50, (460, 800))
            files.append(p)
            p = os.path.join(PREVIEW_DIR, "people_%s_back%s.png" % (name, suffix))
            shoot(p, (-1.2, -2.3, 1.75), (0, 0, 1.30), 50, (460, 800))
            files.append(p)
        for ob in created:
            bpy.data.objects.remove(ob)
    return files


def contact_sheets(files):
    """Arkusze zbiorcze (people_sheet_*.png) z gotowych podglądów — do szybkiego przeglądu."""
    try:
        from PIL import Image
    except ImportError:
        return []
    out = []
    for tag in ("_head", "_side", "_back", ""):
        sel = [f for f in files if os.path.basename(f)[:-4].endswith(tag)] if tag else \
            [f for f in files if not any(os.path.basename(f)[:-4].endswith(t) for t in ("_head", "_side", "_back"))]
        if len(sel) < 2:
            continue
        ims = [Image.open(f) for f in sel]
        w, h = ims[0].size
        cols = min(len(ims), 5 if tag != "_head" else 3)
        rows = (len(ims) + cols - 1) // cols
        sheet = Image.new("RGB", (w * cols, h * rows), (40, 40, 40))
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * w, (i // cols) * h))
        p = os.path.join(PREVIEW_DIR, "people_sheet%s.png" % (tag or "_body"))
        sheet.save(p)
        out.append(p)
    return out


def main():
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    objs, report = build_parts()
    ok = print_report(report)
    if "--no-export" not in flags:
        path = export_parts(objs)
        print("[people] zapisano %s (%d kB, %d części)" % (path, os.path.getsize(path) // 1024, len(objs)))
    if "--preview" in flags:
        names = args or REQUIRED
        unknown = [n for n in names if n not in FIGURES]
        if unknown:
            raise SystemExit("Nieznane postacie: %s (dostępne: %s)" % (unknown, ", ".join(FIGURES)))
        pose_name = "stand"
        for f in flags:
            if f.startswith("--pose="):
                pose_name = f.split("=", 1)[1]
        files = render_previews(objs, names, backface="--backface" in flags, lineup="--lineup" in flags,
                                extra_views="--views" in flags, pose_name=pose_name)
        if "--sheet" in flags:
            files += contact_sheets(files)
        for f in files:
            print("[people] podgląd:", f)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
