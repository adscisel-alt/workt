"""Wspólne narzędzia do generowania zestawu modeli (kit) w Blenderze (bpy).

Konwencje:
  * jednostki: metry, Blender Z-up; eksport glTF zamienia na Y-up (Godot),
  * początek układu (origin) modelu = środek podstawy na poziomie gruntu (z = 0),
  * „przód" modelu patrzy w stronę -Y w Blenderze (po eksporcie: +Z w Godot),
  * jeden plik GLB na element: assets/kit/<nazwa>.glb,
  * materiały mają nazwy z PALETTE — Godot podmienia je po nazwie na własne
    (tekstury triplanarne), więc tutaj liczy się tylko nazwa i kolor poglądowy.

Uruchamianie:  /opt/tools/bpyenv/bin/python build_kit.py [nazwa ...] [--preview]
"""
import math
import os
import sys

import bpy  # musi być przed bmesh/mathutils (moduł bpy z pip)
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT_DIR = os.path.join(PROJECT, "assets", "kit")
PREVIEW_DIR = os.environ.get("KIT_PREVIEW_DIR", os.path.join(PROJECT, "tools", "blender", "_previews"))

# nazwa: (kolor RGB 0..1, szorstkość, metaliczność, emisja)
PALETTE = {
    "sandstone":        ((0.80, 0.66, 0.46), 0.90, 0.0, 0.0),   # piaskowiec gładki
    "sandstone_relief": ((0.78, 0.63, 0.43), 0.90, 0.0, 0.0),   # piaskowiec z reliefem/hieroglifami
    "sandstone_dark":   ((0.62, 0.50, 0.35), 0.95, 0.0, 0.0),   # piaskowiec ocieniony / cokoły
    "limestone":        ((0.90, 0.87, 0.78), 0.85, 0.0, 0.0),   # wapień / biały tynk kamienny
    "quartzite":        ((0.66, 0.47, 0.36), 0.85, 0.0, 0.0),   # kwarcyt (kolosy)
    "granite":          ((0.60, 0.33, 0.29), 0.55, 0.0, 0.0),   # czerwony granit asuański
    "granite_relief":   ((0.58, 0.32, 0.28), 0.55, 0.0, 0.0),   # granit z inskrypcją (obeliski)
    "granite_black":    ((0.16, 0.16, 0.17), 0.45, 0.0, 0.0),   # granodioryt (Sechmet)
    "mudbrick":         ((0.55, 0.42, 0.30), 1.00, 0.0, 0.0),   # cegła mułowa
    "plaster":          ((0.93, 0.90, 0.82), 0.90, 0.0, 0.0),   # bielony tynk
    "plaster_painted":  ((0.90, 0.80, 0.55), 0.90, 0.0, 0.0),   # tynk malowany (fryzy)
    "paving":           ((0.72, 0.62, 0.47), 0.90, 0.0, 0.0),   # płyty posadzki
    "wood":             ((0.42, 0.27, 0.15), 0.80, 0.0, 0.0),   # drewno
    "wood_dark":        ((0.25, 0.16, 0.09), 0.80, 0.0, 0.0),   # drewno ciemne / heban
    "reed":             ((0.72, 0.62, 0.32), 0.90, 0.0, 0.0),   # trzcina, maty, kosze
    "rope":             ((0.66, 0.56, 0.38), 1.00, 0.0, 0.0),
    "gold":             ((0.95, 0.72, 0.22), 0.30, 1.0, 0.0),   # złoto / elektrum
    "bronze":           ((0.60, 0.40, 0.20), 0.45, 1.0, 0.0),
    "paint_blue":       ((0.10, 0.30, 0.62), 0.80, 0.0, 0.0),   # błękit egipski
    "paint_red":        ((0.66, 0.16, 0.10), 0.80, 0.0, 0.0),   # czerwona ochra
    "paint_green":      ((0.16, 0.48, 0.28), 0.80, 0.0, 0.0),   # zieleń malachitowa
    "paint_yellow":     ((0.92, 0.72, 0.20), 0.80, 0.0, 0.0),   # żółta ochra
    "paint_white":      ((0.95, 0.93, 0.88), 0.80, 0.0, 0.0),
    "paint_black":      ((0.06, 0.06, 0.06), 0.80, 0.0, 0.0),
    "linen":            ((0.93, 0.90, 0.82), 0.95, 0.0, 0.0),   # len (żagle, zasłony)
    "cloth_red":        ((0.62, 0.14, 0.10), 0.95, 0.0, 0.0),
    "cloth_blue":       ((0.14, 0.26, 0.52), 0.95, 0.0, 0.0),
    "cloth_stripe":     ((0.80, 0.55, 0.30), 0.95, 0.0, 0.0),   # tkanina pasiasta (markizy)
    "pottery":          ((0.66, 0.36, 0.22), 0.85, 0.0, 0.0),   # ceramika
    "food":             ((0.78, 0.58, 0.30), 0.90, 0.0, 0.0),   # chleb, owoce
    "palm_trunk":       ((0.40, 0.31, 0.22), 1.00, 0.0, 0.0),
    "palm_leaf":        ((0.24, 0.42, 0.16), 0.80, 0.0, 0.0),
    "leaf_dark":        ((0.16, 0.32, 0.14), 0.85, 0.0, 0.0),   # korony drzew
    "papyrus_green":    ((0.32, 0.52, 0.22), 0.80, 0.0, 0.0),
    "dark_void":        ((0.03, 0.025, 0.02), 1.00, 0.0, 0.0),  # wnęki drzwi/okien
    "fire":             ((1.00, 0.55, 0.12), 0.50, 0.0, 4.0),   # żar (emisja)
    "clay_tablet":      ((0.62, 0.50, 0.38), 0.90, 0.0, 0.0),
    "hide":             ((0.78, 0.70, 0.60), 0.90, 0.0, 0.0),   # skóra bydlęca (tarcze)
    "feather":          ((0.92, 0.90, 0.86), 0.90, 0.0, 0.0),   # pióra strusie
}

REGISTRY = {}


def piece(name):
    """Dekorator rejestrujący funkcję budującą element zestawu."""
    def deco(fn):
        REGISTRY[name] = fn
        return fn
    return deco


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def mat(name):
    if name not in PALETTE:
        raise KeyError("Materiał spoza palety: %s" % name)
    m = bpy.data.materials.get(name)
    if m:
        return m
    color, rough, metal, emit = PALETTE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emit > 0:
        bsdf.inputs["Emission Color"].default_value = (*color, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*color, 1.0)
    return m


def obj_from_bm(name, bm, material=None, smooth=False):
    """Tworzy obiekt z bmesh; material = nazwa z palety (dla całej siatki)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if material:
        me.materials.append(mat(material))
    if smooth:
        shade_smooth(ob)
    return ob


def shade_smooth(ob, angle_deg=40.0):
    me = ob.data
    for p in me.polygons:
        p.use_smooth = True
    me.set_sharp_from_angle(angle=math.radians(angle_deg))
    return ob


def box(name, size, loc=(0, 0, 0), material="sandstone", top_scale=None, base_at_loc=True):
    """Prostopadłościan size=(sx,sy,sz). loc = środek podstawy (base_at_loc) lub środek bryły.
    top_scale=(kx,ky) zwęża górną ścianę (mury pochylone, pylony)."""
    sx, sy, sz = size
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
        if top_scale and v.co.z > 0:
            v.co.x *= top_scale[0]
            v.co.y *= top_scale[1]
        if base_at_loc:
            v.co.z += sz / 2.0
    ob = obj_from_bm(name, bm, material)
    ob.location = loc
    return ob


def lathe(name, profile, segments=24, material="sandstone", smooth=True, cap_bottom=True, cap_top=True,
          lobes=0, lobe_depth=0.0):
    """Bryła obrotowa wokół osi Z z profilu [(promień, z), ...] od dołu do góry.
    lobes>0 nadaje przekrojowi falisty kształt (wiązka łodyg papirusu)."""
    bm = bmesh.new()
    rings = []
    for (r, z) in profile:
        ring = []
        for i in range(segments):
            a = 2 * math.pi * i / segments
            rr = r
            if lobes:
                rr = r * (1.0 - lobe_depth * (0.5 - 0.5 * math.cos(lobes * a)))
            ring.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bottom:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top:
        bm.faces.new(rings[-1])
    return obj_from_bm(name, bm, material, smooth=smooth)


def cylinder(name, radius, height, loc=(0, 0, 0), material="wood", segments=12, radius_top=None, smooth=True):
    rt = radius if radius_top is None else radius_top
    ob = lathe(name, [(radius, 0.0), (rt, height)], segments=segments, material=material, smooth=smooth)
    ob.location = loc
    return ob


def beam(name, p0, p1, radius, material="wood", segments=8, radius_end=None):
    """Walec między dwoma punktami (żerdzie, liny, wiosła)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = p1 - p0
    ob = cylinder(name, radius, d.length, material=material, segments=segments, radius_top=radius_end)
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    ob.location = p0
    return ob


def assign_material_where(ob, material, predicate):
    """Przypisuje materiał ścianom, dla których predicate(center: Vector, normal: Vector) jest prawdą
    (współrzędne lokalne obiektu)."""
    me = ob.data
    names = [m.name for m in me.materials]
    if material not in names:
        me.materials.append(mat(material))
        names.append(material)
    idx = names.index(material)
    for p in me.polygons:
        if predicate(p.center, p.normal):
            p.material_index = idx


def apply_transforms(ob):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def join(objs, name):
    """Łączy obiekty w jeden (zachowuje sloty materiałów), zeruje transformacje."""
    objs = [o for o in objs if o is not None]
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def modifier_apply(ob, mod_type, **props):
    m = ob.modifiers.new(mod_type.lower(), mod_type)
    for k, v in props.items():
        setattr(m, k, v)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def tri_count(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def export_glb(ob, name):
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    path = os.path.join(OUT_DIR, name + ".glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True,
                              export_apply=True, export_yup=True, export_materials="EXPORT",
                              export_normals=True, export_texcoords=True)
    return path


def render_preview(ob, name):
    """Szybki podgląd PNG (Cycles CPU) do kontroli kształtu."""
    os.makedirs(PREVIEW_DIR, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 12
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 640
    scene.render.resolution_y = 520
    scene.render.film_transparent = False
    scene.view_settings.view_transform = "Standard"
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.68, 0.85, 1)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
    scene.world = world
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    mn = Vector((min(v.x for v in bb), min(v.y for v in bb), min(v.z for v in bb)))
    mx = Vector((max(v.x for v in bb), max(v.y for v in bb), max(v.z for v in bb)))
    center = (mn + mx) / 2
    radius = (mx - mn).length / 2
    # podłoże
    bpy.ops.mesh.primitive_plane_add(size=radius * 12, location=(center.x, center.y, mn.z - 0.001))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("_ground")
    gm.diffuse_color = (0.75, 0.66, 0.5, 1)
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.75, 0.66, 0.5, 1)
    ground.data.materials.append(gm)
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy = 3.0
    sun.angle = math.radians(3)
    so = bpy.data.objects.new("sun", sun)
    so.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(so)
    cam = bpy.data.cameras.new("cam")
    cam.lens = 40
    co = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(co)
    direction = Vector((0.75, -1.0, 0.45)).normalized()   # widok 3/4 od przodu (-Y)
    co.location = center + direction * radius * 2.9
    co.rotation_euler = (center - co.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = co
    scene.render.filepath = os.path.join(PREVIEW_DIR, name + ".png")
    bpy.ops.render.render(write_still=True)
    return scene.render.filepath


def build(names, preview=False):
    import addon_utils
    report = []
    for name in names:
        reset_scene()
        try:
            addon_utils.enable("io_scene_gltf2")
        except Exception:
            pass
        ob = REGISTRY[name]()
        if isinstance(ob, (list, tuple)):
            ob = join(list(ob), name)
        else:
            ob = join([ob], name)
        bb = [Vector(c) for c in ob.bound_box]
        size = (max(v.x for v in bb) - min(v.x for v in bb),
                max(v.y for v in bb) - min(v.y for v in bb),
                max(v.z for v in bb) - min(v.z for v in bb))
        path = export_glb(ob, name)
        line = "%-26s tris=%6d  size(x,y,z)=%.2f %.2f %.2f  %d kB" % (
            name, tri_count(ob), size[0], size[1], size[2], os.path.getsize(path) // 1024)
        print("[kit]", line)
        report.append(line)
        if preview:
            render_preview(ob, name)
    return report


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    preview = "--preview" in sys.argv
    names = args or sorted(REGISTRY)
    unknown = [n for n in names if n not in REGISTRY]
    if unknown:
        raise SystemExit("Nieznane elementy: %s\nDostępne: %s" % (unknown, ", ".join(sorted(REGISTRY))))
    build(names, preview)
