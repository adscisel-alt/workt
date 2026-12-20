"""Rekwizyty zestawu: posągi, roślinność, łodzie, sprzęty kultowe i codzienne (Egipt, Amenhotep III).

Każdy element to funkcja z dekoratorem @piece — patrz konwencje w kit_common.py.
Wszystkie pomocnicze funkcje (_loft, _tube, _sphere ...) są lokalne dla tego modułu.
"""
import math
import random

import bpy  # musi być przed bmesh/mathutils
import bmesh
from mathutils import Matrix, Vector

from kit_common import piece, mat, box, lathe, cylinder, beam

# --------------------------------------------------------------------------------------
#  Narzędzia lokalne
# --------------------------------------------------------------------------------------


def _obj(name, bm, materials="sandstone", smooth=False, recalc=True, two_sided=False, angle=40.0,
         thick=0.006):
    """bmesh -> obiekt. materials: nazwa lub lista nazw (indeksy = face.material_index).
    two_sided: dubluje siatkę z odwróconymi normalnymi (liście, tkaniny)."""
    if recalc:
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if two_sided:
        geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
        ret = bmesh.ops.duplicate(bm, geom=geom)
        dup_faces = [g for g in ret["geom"] if isinstance(g, bmesh.types.BMFace)]
        bm.normal_update()
        for v in [g for g in ret["geom"] if isinstance(g, bmesh.types.BMVert)]:
            v.co -= v.normal * thick      # spód odsunięty o grubość blaszki (bez migotania)
        bmesh.ops.reverse_faces(bm, faces=dup_faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if isinstance(materials, str):
        materials = [materials]
    for m in materials:
        me.materials.append(mat(m))
    if smooth:
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def _xf(objs, M):
    """Wypala transformację M (po transformacji własnej obiektu) w dane siatki."""
    if not isinstance(objs, (list, tuple)):
        objs = [objs]
    for o in objs:
        full = M @ o.matrix_basis
        o.data.transform(full)
        if full.determinant() < 0:
            o.data.flip_normals()
        o.matrix_basis = Matrix.Identity(4)
        o.data.update()
    return objs


def _bake(objs):
    return _xf(objs, Matrix.Identity(4))


def _dup(objs):
    out = []
    for o in objs:
        c = o.copy()
        c.data = o.data.copy()
        bpy.context.scene.collection.objects.link(c)
        out.append(c)
    return out


def _mirror_x(objs):
    """Zwraca lustrzane kopie (x -> -x) obiektów."""
    return _xf(_dup(_bake(objs)), Matrix.Scale(-1, 4, (1, 0, 0)))


def _T(x, y, z):
    return Matrix.Translation((x, y, z))


def _R(angle_deg, axis):
    return Matrix.Rotation(math.radians(angle_deg), 4, axis)


def _S(sx, sy=None, sz=None):
    if sy is None:
        sy = sz = sx
    return Matrix.Diagonal((sx, sy, sz, 1.0))


def _ering(c, ru, rv, n=12, p=2.0, u=(1, 0, 0), v=(0, 0, 1), start=0.0):
    """Pierścień (super)elipsy o środku c w płaszczyźnie (u, v)."""
    c, u, v = Vector(c), Vector(u), Vector(v)
    pts = []
    for i in range(n):
        a = start + 2 * math.pi * i / n
        ca, sa = math.cos(a), math.sin(a)
        x = math.copysign(abs(ca) ** (2.0 / p), ca)
        y = math.copysign(abs(sa) ** (2.0 / p), sa)
        pts.append(c + u * (ru * x) + v * (rv * y))
    return pts


def _loft(name, rings, material="sandstone", smooth=True, cap_start=True, cap_end=True, closed=True,
          mat_fn=None, materials=None, angle=40.0, two_sided=False):
    """Powłoka rozpięta na kolejnych pierścieniach punktów (każdy tej samej długości).
    mat_fn(k, i) -> indeks materiału (z listy materials) dla ściany między pierścieniami k, k+1."""
    bm = bmesh.new()
    vr = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(rings[0])
    for k in range(len(vr) - 1):
        for i in range(n if closed else n - 1):
            j = (i + 1) % n
            f = bm.faces.new((vr[k][i], vr[k][j], vr[k + 1][j], vr[k + 1][i]))
            if mat_fn:
                f.material_index = mat_fn(k, i)
    if cap_start and closed:
        f = bm.faces.new(vr[0][::-1])
        if mat_fn:
            f.material_index = mat_fn(-1, 0)
    if cap_end and closed:
        f = bm.faces.new(vr[-1])
        if mat_fn:
            f.material_index = mat_fn(len(vr) - 1, 0)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    return _obj(name, bm, materials or material, smooth=smooth, angle=angle, two_sided=two_sided)


def _spline(ctrl, n):
    """Catmull-Rom przez punkty kontrolne -> n+1 punktów."""
    P = [Vector(p) for p in ctrl]
    P = [P[0] + (P[0] - P[1])] + P + [P[-1] + (P[-1] - P[-2])]
    segs = len(P) - 3
    out = []
    for s in range(n + 1):
        t = s / n * segs
        i = min(int(t), segs - 1)
        u = t - i
        p0, p1, p2, p3 = P[i], P[i + 1], P[i + 2], P[i + 3]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * u + (2 * p0 - 5 * p1 + 4 * p2 - p3) * u * u
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * u * u * u))
    return out


def _lerp_list(vals, n):
    """Liniowa interpolacja listy wartości (liczb lub krotek) do n+1 próbek."""
    out = []
    m = len(vals) - 1
    for s in range(n + 1):
        t = s / n * m
        i = min(int(t), m - 1)
        u = t - i
        a, b = vals[i], vals[i + 1]
        if isinstance(a, (tuple, list)):
            out.append(tuple(x + (y - x) * u for x, y in zip(a, b)))
        else:
            out.append(a + (b - a) * u)
    return out


def _tube(name, pts, radii, segs=8, material="wood", smooth=True, side=(1, 0, 0), p=2.0, cap=True,
          mat_fn=None, materials=None, angle=40.0):
    """Rura wzdłuż łamanej. radii: liczba, lista liczb lub lista (ru, rv); ru wzdłuż wektora `side`
    (transportowanego równolegle), rv prostopadle. Pozwala na przekroje płaskie (taśmy, chusty)."""
    pts = [Vector(q) for q in pts]
    n = len(pts)
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * n
    if len(radii) != n:
        radii = _lerp_list(list(radii), n - 1)
    tang = []
    for i in range(n):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, n - 1)]
        tang.append((b - a).normalized())
    u = Vector(side)
    u = (u - tang[0] * u.dot(tang[0]))
    if u.length < 1e-6:
        u = tang[0].orthogonal()
    u.normalize()
    rings = []
    for i in range(n):
        t = tang[i]
        u = (u - t * u.dot(t))
        if u.length < 1e-6:
            u = t.orthogonal()
        u.normalize()
        v = t.cross(u)
        r = radii[i]
        ru, rv = (r if isinstance(r, (tuple, list)) else (r, r))
        rings.append(_ering(pts[i], ru, rv, segs, p, u, v))
    return _loft(name, rings, material, smooth=smooth, cap_start=cap, cap_end=cap, mat_fn=mat_fn,
                 materials=materials, angle=angle)


def _sphere(name, radii=(1, 1, 1), loc=(0, 0, 0), material="sandstone", segs=10, rings=6, rot=None,
            smooth=True):
    """Elipsoida (UV-sfera) o półosiach radii; bieguny wzdłuż lokalnej osi Z."""
    if not isinstance(radii, (tuple, list)):
        radii = (radii, radii, radii)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        v.co.x *= radii[0]
        v.co.y *= radii[1]
        v.co.z *= radii[2]
    ob = _obj(name, bm, material, smooth=smooth, angle=60.0)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def _ico(name, radii=(1, 1, 1), loc=(0, 0, 0), material="leaf_dark", sub=2, noise=0.0, seed=0, smooth=True,
         rot=None):
    """Ikosfera z opcjonalnym losowym „pognieceniem" (korony drzew, grudki)."""
    if not isinstance(radii, (tuple, list)):
        radii = (radii, radii, radii)
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1.0)
    for v in bm.verts:
        k = 1.0 + (rnd.uniform(-noise, noise) if noise else 0.0)
        v.co.x *= radii[0] * k
        v.co.y *= radii[1] * k
        v.co.z *= radii[2] * k
    ob = _obj(name, bm, material, smooth=smooth, angle=80.0)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def _bbox(name, size, loc=(0, 0, 0), material="sandstone", bevel=0.05, segs=2, top_scale=None,
          base_at_loc=True, rot=None, smooth=True):
    """Prostopadłościan z zaokrąglonymi krawędziami (fazowanie). loc jak w kit_common.box."""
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
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, offset_type="OFFSET", segments=segs,
                        profile=0.5, affect="EDGES", clamp_overlap=True)
    ob = _obj(name, bm, material, smooth=smooth, angle=50.0)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def _torus(name, R, r, loc=(0, 0, 0), material="gold", seg_major=12, seg_minor=6, rot=None, squash=1.0):
    """Torus w płaszczyźnie XY (oś Z). squash spłaszcza przekrój w osi Z."""
    rings = []
    for i in range(seg_major):
        a = 2 * math.pi * i / seg_major
        c = Vector((R * math.cos(a), R * math.sin(a), 0))
        u = Vector((math.cos(a), math.sin(a), 0))
        rings.append(_ering(c, r, r * squash, seg_minor, 2.0, u, (0, 0, 1)))
    rings.append(rings[0])
    ob = _loft(name, rings, material, smooth=True, cap_start=False, cap_end=False, angle=80.0)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def _prism(name, outline, y0, y1, material="sandstone", materials=None, front=0, back=0, side=0,
           smooth=False):
    """Graniastosłup z obrysu [(x, z), ...] (przeciwnie do ruchu wskazówek patrząc od -Y)
    wyciągnięty od y0 (przód, -Y) do y1. Indeksy materiałów: front/back/side."""
    bm = bmesh.new()
    a = [bm.verts.new((x, y0, z)) for x, z in outline]
    b = [bm.verts.new((x, y1, z)) for x, z in outline]
    n = len(outline)
    f = bm.faces.new(a)
    f.material_index = front
    f = bm.faces.new(b[::-1])
    f.material_index = back
    for i in range(n):
        j = (i + 1) % n
        f = bm.faces.new((a[i], b[i], b[j], a[j]))
        f.material_index = side
    return _obj(name, bm, materials or material, smooth=smooth)


def _rect_loft(name, profile, material="sandstone", materials=None, mat_fn=None, cap=True, loc=(0, 0, 0)):
    """Bryła o prostokątnych przekrojach poziomych: profile = [(half_x, half_y, z), ...] od dołu
    (gzymsy, cokoły, kapliczki). Cieniowanie płaskie."""
    rings = []
    for hx, hy, z in profile:
        rings.append([Vector((-hx, -hy, z)), Vector((hx, -hy, z)), Vector((hx, hy, z)), Vector((-hx, hy, z))])
    ob = _loft(name, rings, material, smooth=False, cap_start=cap, cap_end=cap, mat_fn=mat_fn,
               materials=materials)
    ob.location = loc
    return ob


def _cavetto(z0, hx, hy, height, out, torus=0.0):
    """Profil gzymsu egipskiego (wałek + wklęska) do _rect_loft: lista (hx, hy, z) od z0 w górę."""
    prof = []
    if torus > 0:
        prof += [(hx, hy, z0), (hx + torus, hy + torus, z0 + torus * 0.3), (hx + torus, hy + torus, z0 + torus * 1.3),
                 (hx, hy, z0 + torus * 1.6)]
        z0 = z0 + torus * 1.6
    else:
        prof.append((hx, hy, z0))
    h = height * 0.8
    for t in (0.35, 0.65, 0.85, 1.0):
        o = out * (t ** 2.2)
        prof.append((hx + o, hy + o, z0 + h * t))
    prof.append((hx + out, hy + out, z0 + height))
    return prof


def _recess(ob, pred, thickness, depth, material):
    """Wgłębia panel w ścianach spełniających pred(center, normal) i nadaje mu materiał."""
    me = ob.data
    names = [m.name for m in me.materials]
    if material not in names:
        me.materials.append(mat(material))
        names.append(material)
    idx = names.index(material)
    bm = bmesh.new()
    bm.from_mesh(me)
    faces = [f for f in bm.faces if pred(f.calc_center_median(), f.normal)]
    bmesh.ops.inset_individual(bm, faces=faces, thickness=thickness, depth=-depth)
    for f in faces:
        f.material_index = idx
    bm.to_mesh(me)
    bm.free()
    return ob


def _set_mat_where(ob, material, pred):
    me = ob.data
    names = [m.name for m in me.materials]
    if material not in names:
        me.materials.append(mat(material))
        names.append(material)
    idx = names.index(material)
    for p in me.polygons:
        if pred(p.center, p.normal):
            p.material_index = idx
    return ob


def _tab(t, table):
    """Interpolacja liniowa tabeli [(t0, v0), ...] (v: liczba lub krotka); poza zakresem — wartość skrajna."""
    if t <= table[0][0]:
        return table[0][1]
    for (t0, v0), (t1, v1) in zip(table[:-1], table[1:]):
        if t <= t1:
            u = (t - t0) / (t1 - t0)
            if isinstance(v0, (tuple, list)):
                return tuple(a + (b - a) * u for a, b in zip(v0, v1))
            return v0 + (v1 - v0) * u
    return table[-1][1]


def _spow(c, e):
    return math.copysign(abs(c) ** e, c)


def _egg_ring(c, w, df, db, n=16, p=2.4, k=0.0):
    """Poziomy pierścień „jajowaty": półszerokość w (oś X) na linii y = c.y, zasięg df ku przodowi (-Y)
    i db ku tyłowi; k zwęża przód (0 = superelipsa)."""
    c = Vector(c)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x = w * _spow(math.cos(a), 2.0 / p)
        s = _spow(math.sin(a), 2.0 / p)
        if s >= 0:
            y = db * s
        else:
            y = df * s
            x *= 1.0 + k * s
        pts.append(c + Vector((x, y, 0)))
    return pts


def _flat_ring(c, w, h, n=14, p=2.4, flat=0.38, u=(1, 0, 0), v=(0, 0, 1)):
    """Przekrój o spłaszczonym spodzie: c = środek spodu, szerokość w (wzdłuż u), wysokość h (wzdłuż v)."""
    c, u, v = Vector(c), Vector(u), Vector(v)
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        x = w / 2 * _spow(math.cos(a), 2.0 / p)
        s = _spow(math.sin(a), 2.0 / p)
        z = h * flat + (h * (1 - flat) if s > 0 else h * flat) * s
        pts.append(c + u * x + v * z)
    return pts


def _lobed_ring(c, w, h, lobes=4, g=0.0, sub=1, u=(1, 0, 0), v=(0, 0, 1), notch=(0, 0, 0), p=2.4, gp=1.0,
                span=0.86):
    """Przekrój o płaskim spodzie i falistym grzbiecie: `lobes` wypukłości rozdzielonych bruzdami głębokości
    g·h (palce dłoni i stóp, łapy, nogi pod obcisłą suknią). c = środek spodu, w = szerokość (wzdłuż u),
    h = wysokość (wzdłuż v); notch = przesunięcie punktów leżących w bruzdach (wcięcia między palcami).
    Liczba punktów: 2·lobes·sub + 6."""
    c, u, v, notch = Vector(c), Vector(u), Vector(v), Vector(notch)
    hw = w / 2
    pts = [c - u * (hw * 0.8), c.copy(), c + u * (hw * 0.8), c + u * hw + v * (h * 0.42)]
    nt = 2 * lobes * sub
    for j in range(nt + 1):
        xf = span * (1 - 2 * j / nt)
        env = (1 - abs(xf) ** p) ** (1.0 / p)
        G = (0.5 + 0.5 * math.cos(2 * math.pi * j / (2 * sub))) ** gp       # 1 w bruździe, 0 na grzbiecie
        if j in (0, nt):
            G *= 0.3
        pts.append(c + u * (hw * xf) + v * (h * env * (1 - g * G)) + notch * G)
    pts.append(c - u * hw + v * (h * 0.42))
    return pts


def _ear(material, segs=8):
    """Małżowina uszna (prawa, +X) jako płytka miseczka; jednostki: wysokość głowy = 1."""
    ob = lathe("ear", [(0.75, 0.0), (1.0, 0.55), (0.88, 0.95), (0.6, 0.72), (0.28, 0.5)], segments=segs,
               material=material)
    _xf([ob], _R(-38, "Z") @ _R(8, "Y") @ _R(90, "Y") @ _S(0.135, 0.075, 0.05))
    return ob


# --------------------------------------------------------------------------------------
#  Posągi — części wspólne
# --------------------------------------------------------------------------------------

_FACE_W = [(-0.5, 0.11), (-0.47, 0.18), (-0.42, 0.235), (-0.35, 0.278), (-0.27, 0.305), (-0.18, 0.325),
           (-0.08, 0.336), (0.02, 0.34), (0.12, 0.338), (0.22, 0.33), (0.32, 0.30), (0.42, 0.2)]
_FACE_D = [(-0.5, 0.27), (-0.47, 0.325), (-0.42, 0.36), (-0.35, 0.375), (-0.27, 0.392), (-0.18, 0.40),
           (-0.08, 0.40), (0.02, 0.395), (0.12, 0.405), (0.22, 0.41), (0.32, 0.39), (0.42, 0.3)]
_FACE_B = [(-0.5, -0.02), (-0.46, 0.07), (-0.4, 0.14), (-0.3, 0.2), (-0.2, 0.25), (0.42, 0.25)]


def _face_feat(x, z):
    """Rzeźba twarzy króla: wypukłość (ku przodowi) ponad gładką bryłę głowy; jednostki: wys. głowy = 1."""
    ax = abs(x)
    f = 0.0
    # nos
    if -0.215 < z < 0.13:
        if z >= -0.165:
            t = (0.13 - z) / 0.295
            prot = 0.012 + 0.10 * t ** 1.3
            wn = 0.036 + 0.042 * t ** 1.6
        else:
            prot = 0.112 * max(0.0, 1 - (-0.165 - z) / 0.05) ** 1.5
            wn = 0.078
        a = ax / wn
        if a < 1:
            f += prot * (1 - a ** 2.2) ** 0.9
    # łuk brwiowy i oczodół
    if 0.03 < ax < 0.31:
        zb = 0.118 + 0.022 * math.sin(math.pi * (ax - 0.03) / 0.33) - 0.03 * max(0.0, (ax - 0.22) / 0.09) ** 2
        edge = min(1.0, (ax - 0.03) / 0.04, (0.31 - ax) / 0.05)
        f += 0.022 * edge * math.exp(-((z - zb) / 0.026) ** 2)
    f -= 0.03 * math.exp(-((ax - 0.165) / 0.09) ** 2 - ((z - 0.04) / 0.045) ** 2)
    # policzki, usta, podbródek
    f += 0.012 * math.exp(-((ax - 0.2) / 0.09) ** 2 - ((z + 0.12) / 0.09) ** 2)
    f += 0.02 * math.exp(-(x / 0.15) ** 2 - ((z + 0.285) / 0.07) ** 2)
    if ax < 0.13:
        f += 0.02 * (1 - (ax / 0.13) ** 2) ** 0.5 * math.exp(-((z + 0.262) / 0.018) ** 2)
        f -= 0.012 * (1 - (ax / 0.13) ** 2) ** 0.5 * math.exp(-((z + 0.285) / 0.008) ** 2)
    if ax < 0.11:
        f += 0.022 * (1 - (ax / 0.11) ** 2) ** 0.5 * math.exp(-((z + 0.308) / 0.02) ** 2)
    f += 0.03 * math.exp(-(x / 0.1) ** 2 - ((z + 0.43) / 0.06) ** 2)
    return f


def _face_y(x, z, p=2.2):
    """Współrzędna y (ujemna = przód) powierzchni twarzy w punkcie (x, z)."""
    w, d = _tab(z, _FACE_W), _tab(z, _FACE_D)
    u = min(1.0, abs(x) / w)
    return -d * (1 - u ** p) ** (1.0 / p) - _face_feat(x, z) * (1 - u ** 4)


_NEMES = [(-0.68, (0.72, 0.09, 0.11, 0.21, 0.0, 2.0)), (-0.645, (0.83, 0.14, 0.17, 0.2, 0.0, 2.0)),
          (-0.57, (0.86, 0.17, 0.21, 0.2, 0.0, 1.8)), (-0.4, (0.80, 0.18, 0.25, 0.19, 0.0, 1.6)),
          (-0.2, (0.71, 0.19, 0.31, 0.17, 0.0, 1.6)), (0.0, (0.61, 0.20, 0.36, 0.15, 0.0, 1.6)),
          (0.19, (0.50, 0.22, 0.40, 0.12, 0.0, 1.8)), (0.195, (0.48, 0.517, 0.49, 0.08, 0.3, 2.4)),
          (0.25, (0.463, 0.51, 0.487, 0.075, 0.3, 2.4)), (0.255, (0.452, 0.497, 0.478, 0.075, 0.3, 2.4)),
          (0.34, (0.435, 0.47, 0.468, 0.07, 0.27, 2.4)), (0.42, (0.4, 0.425, 0.44, 0.065, 0.22, 2.3)),
          (0.49, (0.345, 0.355, 0.385, 0.06, 0.15, 2.2)), (0.545, (0.27, 0.275, 0.305, 0.055, 0.08, 2.2)),
          (0.58, (0.185, 0.185, 0.21, 0.05, 0.0, 2.1)), (0.595, (0.085, 0.085, 0.1, 0.05, 0.0, 2.0))]
_NEMES_TOP = 0.595


def _king_head(H, center, material, stripe=None, lappet_y=-0.2, lappet_len=0.7, queue=True, detail=1,
               segs=16, lappet_w=0.2, beard_len=0.5, lappet_z=-0.84, lappet_path=None):
    """Głowa króla w chuście nemes, twarzą do -Y. H = wysokość głowy (broda–szczyt chusty, z = ±0,5),
    center = środek głowy. Twarz to jedna powłoka z wyrzeźbionym nosem, łukami brwiowymi, ustami
    i podbródkiem (_face_feat); osobno migdałowe oczy, uszy, opaska z ureuszem i prosta broda.
    lappet_y, lappet_z: miejsce, w którym lappet dochodzi do płaszczyzny piersi (jednostki H, względem
    środka), albo lappet_path = [(y, z), ...] — dokładny przebieg po barku i piersi; stripe: materiał pasów
    chusty (None = jednolita); detail: 1 = sfinks, 2 = kolos."""
    parts = []
    mats = [material, stripe or material]
    p = 2.2
    if detail >= 2:
        rows = [-0.5, -0.48, -0.455, -0.42, -0.39, -0.365, -0.34, -0.308, -0.285, -0.262, -0.235, -0.21, -0.19,
                -0.165, -0.135, -0.1, -0.065, -0.03, 0.0, 0.035, 0.07, 0.1, 0.12, 0.145, 0.19, 0.27]
        us = [0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.72, 0.84, 0.94]
        nback = 3
    else:
        rows = [-0.5, -0.455, -0.39, -0.34, -0.308, -0.285, -0.262, -0.235, -0.195, -0.165, -0.10, -0.03, 0.035,
                0.08, 0.12, 0.17, 0.27]
        us = [0, 0.13, 0.27, 0.42, 0.57, 0.74, 0.9]
        nback = 1
    ulist = [1.0] + us[::-1] + [-u for u in us[1:]] + [-1.0]
    rings = []
    for z in rows:
        w, d, db = _tab(z, _FACE_W), _tab(z, _FACE_D), _tab(z, _FACE_B)
        ring = []
        for u in ulist:
            x = u * w
            y = -d * (1 - abs(u) ** p) ** (1.0 / p) - _face_feat(x, z) * (1 - abs(u) ** 4)
            ring.append(Vector((x, y, z)))
        for k in range(1, nback + 1):
            a = math.pi * k / (nback + 1)
            ring.append(Vector((-w * math.cos(a), max(db, 0.02) * math.sin(a) + min(db, 0.0), z)))
        rings.append(ring)
    parts.append(_loft("face", rings, material, angle=150.0))
    parts.append(cylinder("neck", 0.21, 0.62, (0, 0.09, -1.0), material, segments=10 if detail < 2 else 14))
    # oczy: migdałowe soczewki w oczodołach
    for sx in (-1, 1):
        eye = _sphere("eye", (0.044, 0.03, 0.09), (0, 0, 0), material, segs=6 if detail < 2 else 8, rings=4)
        ex, ez = sx * 0.166, 0.038
        _xf([eye], _T(ex, _face_y(ex, ez) + 0.004, ez) @ _R(sx * 17, "Z") @ _R(sx * -6, "Y") @ _R(90, "Y"))
        parts.append(eye)
    ear = [_ear(material, 6 if detail < 2 else 10)]
    _xf(ear, _T(0.318, 0.0, 0.0))
    parts += ear + _mirror_x(ear)
    # nemes: przekroje poziome od dołu skrzydeł po szczyt; opaska nad czołem tworzy uskok
    if stripe:
        zs = [-0.68, -0.645, -0.555, -0.46, -0.365, -0.27, -0.175, -0.08, 0.015, 0.105, 0.19, 0.195, 0.25, 0.255,
              0.335, 0.415, 0.5, 0.57, 0.595]
        smat = [0, 0, 1, 0, 1, 0, 1, 0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0]
    else:
        zs = [-0.68, -0.645, -0.57, -0.4, -0.2, 0.0, 0.19, 0.195, 0.25, 0.255, 0.34, 0.42, 0.49, 0.545, 0.58, 0.595]
        smat = [0] * (len(zs) - 1)
    rings = []
    for z in zs:
        w, df, db, c, k, pp = _tab(z, _NEMES)
        rings.append(_egg_ring((0, c, z), w, df, db, segs, pp, k))
    parts.append(_loft("nemes", rings, smooth=True, materials=mats,
                       mat_fn=(lambda k, i: smat[k] if 0 <= k < len(smat) else 0), angle=62.0))
    # lappety (pasy chusty spadające na pierś)
    lw = lappet_w
    for sx in (-1, 1):
        lz = lappet_z
        path = [(sx * 0.54, 0.14, -0.52), (sx * 0.48, 0.14 + (lappet_y - 0.14) * 0.35, -0.52 + (lz + 0.52) * 0.4),
                (sx * 0.43, lappet_y + 0.06, lz + 0.12), (sx * 0.41, lappet_y - 0.03, lz),
                (sx * 0.40, lappet_y - 0.045, lz - 0.02 - lappet_len * 0.5), (sx * 0.39, lappet_y - 0.04, lz - 0.02 - lappet_len)]
        rad = [(lw * 1.15, 0.06), (lw * 1.1, 0.05), (lw, 0.042), (lw * 0.97, 0.04), (lw * 0.9, 0.036), (lw * 0.82, 0.03)]
        if lappet_path:
            m_ = len(lappet_path) - 1
            path = [(sx * (0.54 - 0.14 * min(1.0, 1.6 * i / m_)), y, z) for i, (y, z) in enumerate(lappet_path)]
            rad = [(lw * 1.12, 0.045), (lw * 1.0, 0.032), (lw * 0.94, 0.028), (lw * 0.84, 0.024)]
        nl = 8 if stripe or lappet_path else 6
        path = _spline(path, nl)
        rad = _lerp_list(rad, nl)
        parts.append(_tube("lappet", path, rad, segs=6, material=material, p=3.5, materials=mats,
                           mat_fn=(lambda k, i: k % 2 if k >= 0 else 0), angle=50.0))
    if queue:
        parts.append(_tube("queue", [(0, 0.44, -0.5), (0, 0.5, -0.9), (0, 0.5, -1.3)],
                           [0.17, 0.14, 0.1], segs=5, material=material, angle=75.0))
    # ureusz na opasce, prosta broda
    f = -0.437
    parts.append(_tube("uraeus", [(0, f + 0.012, 0.2), (0, f - 0.02, 0.27), (0, f - 0.036, 0.335), (0, f - 0.05, 0.385),
                                  (0, f - 0.09, 0.4)],
                       [(0.03, 0.025), (0.058, 0.024), (0.062, 0.022), (0.036, 0.028), (0.018, 0.016)], segs=6,
                       material=material, angle=70.0))
    zc = -0.455
    yc = _face_y(0, -0.44) + 0.075
    spec = [(zc + 0.04, 0.05, 0.045, yc + 0.02), (zc - 0.04, 0.052, 0.048, yc), (zc - beard_len * 0.5, 0.06, 0.055, yc - 0.01),
            (zc - beard_len, 0.068, 0.06, yc - 0.02)]
    rings = [_ering((0, y, z), w, d, 8, 2.8, (1, 0, 0), (0, 1, 0)) for z, w, d, y in spec]
    parts.append(_loft("beard", rings, material, angle=50.0))
    _xf(parts, _T(*center) @ _S(H))
    return parts


def _horn_pair(material, segs=8, n=12):
    """Rogi barana Amona (para): od ciemienia w tył, w dół wokół ucha i do przodu wzdłuż policzka.
    Jednostki: długość głowy = 1, głowa przodem do -Y."""
    out = []
    for sx in (-1, 1):
        pts, rad = [], []
        for s in range(n + 1):
            f = s / n
            th = math.radians(-25 + 300 * f)
            R = 0.31 - 0.06 * f
            x = 0.15 + 0.27 * math.sin(math.pi * min(1.0, f * 1.35)) ** 0.8 + 0.06 * f
            pts.append((sx * x, 0.1 + R * math.sin(th), -0.06 + R * math.cos(th)))
            rad.append(0.125 * (1 - f) ** 0.8 + 0.022)
        out.append(_tube("horn", pts, rad, segs=segs, material=material, side=(sx, 0, 0)))
    return out


def _ztop(parts):
    return max(v.co.z for o in parts for v in o.data.vertices)


def _ram_head(L, center, material, yaw=0.0, pitch=8.0):
    """Głowa barana Amona przodem do -Y; L = długość głowy, center = środek czaszki."""
    spec = [(0.4, 0.16, 0.16, 0.0), (0.3, 0.46, 0.46, 0.0), (0.05, 0.58, 0.6, 0.0), (-0.2, 0.5, 0.55, -0.03),
            (-0.4, 0.39, 0.46, -0.09), (-0.55, 0.32, 0.38, -0.15), (-0.65, 0.27, 0.3, -0.19), (-0.69, 0.14, 0.15, -0.21)]
    rings = [_ering((0, y, cz), w / 2, h / 2, 10, 2.3) for y, w, h, cz in spec]
    parts = [_loft("head", rings, material)]
    parts += _horn_pair(material)
    for sx in (-1, 1):
        parts.append(_sphere("ear", (0.15, 0.06, 0.045), (sx * 0.36, 0.1, -0.06), material, segs=6, rings=4,
                             rot=(0, sx * 10, sx * -20)))
    _xf(parts, _T(*center) @ _R(yaw, "Z") @ _R(pitch, "X") @ _S(L))
    return parts


def _paw_leg(name, x, zb, spec, material):
    """Kończyna leżąca na cokole, zakończona łapą z zaznaczonymi palcami.
    spec = [(y, szerokość, wysokość, bruzda, wcięcie), ...] od łokcia/pięty do czubków palców."""
    rings = [_lobed_ring((x, y, zb), w, h, lobes=4, g=g, notch=(0, nt, 0)) for y, w, h, g, nt in spec]
    return _loft(name, rings, material, angle=38.0)


def _lion_body(zp, material):
    """Leżące ciało lwa (sfinks) na cokole o wysokości zp; głowa ku -Y, długość ok. 4,6 m.
    Tułów z zaznaczoną klatką i lędźwiami, uda z długą stopą wzdłuż cokołu, łapy z palcami,
    ogon zawinięty na prawym udzie."""
    parts = []
    spec = [(2.24, 0.56, 0.5, 0.16), (2.15, 0.9, 0.9, 0.03), (1.86, 1.04, 1.14, 0.0), (1.35, 1.1, 1.24, 0.0),
            (0.75, 1.0, 1.15, 0.0), (0.15, 0.96, 1.1, 0.0), (-0.45, 1.04, 1.2, 0.0), (-0.92, 1.08, 1.27, 0.0),
            (-1.2, 0.96, 1.08, 0.0), (-1.34, 0.82, 0.92, 0.04), (-1.41, 0.56, 0.64, 0.13), (-1.43, 0.24, 0.28, 0.3)]
    rings = [_flat_ring((0, y, zp + zb), w, h, 12, 2.4) for y, w, h, zb in spec]
    parts.append(_loft("trunk", rings, material, angle=70.0))
    half = []
    # udo i długa stopa tylna (od pięty z tyłu do palców pod kolanem)
    half.append(_sphere("haunch", (0.34, 0.8, 0.62), (0.5, 1.3, zp + 0.6), material, segs=10, rings=6, rot=(10, 0, 0)))
    half.append(_paw_leg("hindfoot", 0.69, zp, [(2.1, 0.14, 0.13, 0, 0), (2.03, 0.25, 0.25, 0, 0),
                                               (1.15, 0.29, 0.21, 0.04, 0), (0.98, 0.35, 0.23, 0.14, 0),
                                               (0.84, 0.37, 0.2, 0.26, 0.02), (0.75, 0.35, 0.13, 0.32, 0.05),
                                               (0.71, 0.27, 0.06, 0.2, 0.07)], material))
    # bark i przednia łapa wyciągnięta na cokole
    half.append(_sphere("shoulder", (0.2, 0.42, 0.56), (0.44, -0.84, zp + 0.58), material, segs=10, rings=6, rot=(-14, 0, 0)))
    half.append(_paw_leg("foreleg", 0.44, zp, [(-0.36, 0.2, 0.2, 0, 0), (-0.46, 0.34, 0.4, 0, 0), (-0.95, 0.36, 0.43, 0, 0),
                                              (-1.5, 0.33, 0.37, 0, 0), (-1.86, 0.33, 0.32, 0.04, 0),
                                              (-2.04, 0.41, 0.33, 0.14, 0), (-2.2, 0.43, 0.29, 0.26, -0.02),
                                              (-2.31, 0.41, 0.2, 0.32, -0.06), (-2.36, 0.31, 0.09, 0.2, -0.09)], material))
    parts += half + _mirror_x(half)
    # ogon: od zadu po cokole i w górę na prawe udo, zakończony kitą
    tail = _spline([(0.1, 2.2, zp + 0.24), (0.5, 2.26, zp + 0.1), (0.8, 2.12, zp + 0.16), (0.87, 1.7, zp + 0.42),
                    (0.86, 1.3, zp + 0.72), (0.78, 1.02, zp + 0.95), (0.64, 0.86, zp + 1.07)], 12)
    parts.append(_tube("tail", tail, [0.07] * 9 + [0.075, 0.1, 0.11, 0.05], segs=6, material=material, angle=70.0))
    return parts


def _ram_head_stone(L, center, material, pitch=8.0):
    """Kamienna głowa barana Amona (kriosfinks), przodem do -Y; L = długość głowy, center = środek czaszki.
    Garbaty profil nosa, oczy, uszy i karbowane rogi zawinięte wokół uszu ku przodowi."""
    spec = [(0.43, 0.2, 0.2, 0.02), (0.35, 0.44, 0.45, 0.02), (0.16, 0.58, 0.6, 0.02), (-0.05, 0.55, 0.6, -0.01),
            (-0.22, 0.46, 0.55, -0.04), (-0.36, 0.38, 0.49, -0.09), (-0.48, 0.32, 0.42, -0.15),
            (-0.56, 0.29, 0.34, -0.2), (-0.61, 0.24, 0.26, -0.23), (-0.635, 0.13, 0.13, -0.25)]
    rings = [_ering((0, y, cz), w / 2, h / 2, 10, 2.3) for y, w, h, cz in spec]
    parts = [_loft("head", rings, material, angle=70.0)]
    n = 20
    half = []
    pts, rad = [], []
    for s in range(n + 1):
        f = s / n
        th = math.radians(-42 + 322 * f)
        R = 0.31 - 0.08 * f
        x = 0.13 + 0.27 * math.sin(math.pi * min(1.0, f * 1.3)) ** 0.8 + 0.1 * f
        pts.append((x, 0.17 + R * math.sin(th), -0.07 + R * math.cos(th)))
        r = 0.112 * (1 - f) ** 0.75 + 0.02
        rad.append(r * (0.55 if s == 0 else 1.0 if s % 2 == 0 or s == n else 0.76))        # karby rogu
    half.append(_tube("horn", pts, rad, segs=6, material=material, side=(1, 0, 0), angle=75.0))
    half.append(_sphere("ear", (0.16, 0.075, 0.04), (0.36, 0.17, -0.08), material, segs=6, rings=4, rot=(0, 18, -15)))
    half.append(_sphere("eye", (0.03, 0.08, 0.05), (0.218, -0.21, 0.07), material, segs=6, rings=4, rot=(0, 0, -12)))
    parts += half + _mirror_x(half)
    parts.append(_sphere("jaw", (0.1, 0.16, 0.06), (0, -0.44, -0.375), material, segs=6, rings=4, rot=(-6, 0, 0)))
    _xf(parts, _T(*center) @ _R(pitch, "X") @ _S(L))
    return parts


def _king_statuette(h, loc, material):
    """Stojąca figurka króla w nemesie i fartuchu (wysokość h), przodem do -Y — pod brodą kriosfinksa."""
    spec = [(0.0, 0.26, 0.24, -0.01), (0.035, 0.25, 0.22, -0.01), (0.085, 0.2, 0.15, 0.0), (0.24, 0.235, 0.17, 0.0),
            (0.345, 0.24, 0.17, 0.0), (0.36, 0.3, 0.21, -0.005), (0.47, 0.3, 0.2, 0.0), (0.56, 0.25, 0.16, 0.005),
            (0.66, 0.33, 0.19, 0.0), (0.75, 0.38, 0.17, 0.005), (0.79, 0.15, 0.12, 0.01)]
    rings = [_ering((0, y, z), w / 2, d / 2, 10, 2.4, (1, 0, 0), (0, 1, 0)) for z, w, d, y in spec]
    parts = [_loft("body", rings, material, angle=50.0)]
    for sx in (-1, 1):
        parts.append(_tube("arm", [(sx * 0.185, 0.01, 0.745), (sx * 0.2, 0.0, 0.6), (sx * 0.185, -0.02, 0.4)],
                           [0.04, 0.036, 0.032], segs=5, material=material, angle=75.0))
    parts.append(_sphere("head", (0.07, 0.08, 0.095), (0, -0.015, 0.875), material, segs=8, rings=5))
    nem = [(0.745, 0.2, 0.04, 0.06, 0.05, 0.0), (0.775, 0.205, 0.05, 0.07, 0.05, 0.0), (0.86, 0.15, 0.055, 0.09, 0.045, 0.0),
           (0.905, 0.118, 0.06, 0.1, 0.04, 0.0), (0.91, 0.112, 0.118, 0.1, 0.005, 0.3), (0.96, 0.1, 0.105, 0.095, 0.005, 0.25),
           (0.99, 0.07, 0.07, 0.07, 0.005, 0.1), (1.0, 0.03, 0.03, 0.03, 0.005, 0.0)]
    rings = [_egg_ring((0, c, z), w, df, db, 8, 2.2, k) for z, w, df, db, c, k in nem]
    parts.append(_loft("nemes", rings, material, angle=60.0))
    _xf(parts, _T(*loc) @ _S(h))
    return parts


def _statuette(h, loc, material):
    """Uproszczona stojąca figurka króla (wysokość h), przodem do -Y."""
    parts = [
        _bbox("legs", (0.26, 0.2, 0.46), (0, 0, 0), material, bevel=0.04, segs=1, top_scale=(0.9, 0.9)),
        _bbox("kilt", (0.3, 0.24, 0.16), (0, -0.02, 0.38), material, bevel=0.04, segs=1, top_scale=(0.85, 0.85)),
        _bbox("torso", (0.32, 0.18, 0.3), (0, 0, 0.5), material, bevel=0.05, segs=1, top_scale=(1.15, 1.0)),
        _bbox("armL", (0.08, 0.1, 0.36), (-0.2, 0, 0.42), material, bevel=0.025, segs=1),
        _bbox("armR", (0.08, 0.1, 0.36), (0.2, 0, 0.42), material, bevel=0.025, segs=1),
        _sphere("head", (0.075, 0.085, 0.1), (0, -0.01, 0.88), material, segs=6, rings=4),
        box("nemes", (0.3, 0.12, 0.26), (0, 0.04, 0.74), material, top_scale=(0.5, 0.9)),
    ]
    _xf(parts, _T(*loc) @ _S(h))
    return parts


# --------------------------------------------------------------------------------------
#  Posągi
# --------------------------------------------------------------------------------------

@piece("sphinx_human")
def sphinx_human():
    """Sfinks z głową króla (nemes w pasy, ureusz, broda) na cokole 5,0 × 1,8 × 0,6 m; wysokość 2,9 m."""
    zp = 0.6
    parts = [box("plinth", (1.8, 5.0, zp), (0, 0, 0), "sandstone_dark")]
    parts += _lion_body(zp, "sandstone")
    H = 0.9
    parts += _king_head(H, (0, -0.95, 2.9 - _NEMES_TOP * H), "sandstone", stripe="sandstone_dark",
                        lappet_y=-0.4, lappet_len=0.4, beard_len=0.42)
    return parts


@piece("sphinx_ram")
def sphinx_ram():
    """Kriosfinks Amona: ciało lwa z głową barana (karbowane zawinięte rogi), pod brodą figurka króla;
    cokół 5,0 × 1,8 × 0,6 m, wysokość 2,9 m."""
    zp = 0.6
    m = "sandstone"
    parts = [box("plinth", (1.8, 5.0, zp), (0, 0, 0), "sandstone_dark")]
    parts += _lion_body(zp, m)
    L = 1.16
    head = _ram_head_stone(L, (0, -1.06, 2.0), m, pitch=5.0)
    dz = 2.9 - _ztop(head)
    _xf(head, _T(0, 0, dz))
    cz = 2.0 + dz
    # szyja: od barków w górę i ku przodowi do potylicy
    neck = [(-0.62, zp + 0.7, 0.52, 0.52), (-0.7, zp + 1.05, 0.47, 0.5), (-0.82, zp + 1.35, 0.4, 0.46),
            (-0.94, cz - 0.1, 0.34, 0.4)]
    rings = [_ering((0, y, z), w, d, 10, 2.3, (1, 0, 0), (0, 1, 0)) for y, z, w, d in neck]
    parts.append(_loft("neck", rings, m, angle=70.0))
    parts += head
    parts += _king_statuette(0.98, (0, -1.53, zp), m)
    return parts


def _toed_foot(name, P, lx, k, S, material, lobes=5, fine=True):
    """Stopa z zaznaczonymi palcami (od pięty y=-0,212 do czubków palców y≈-0,395; jednostki S)."""
    spec = [(-0.21, 0.036, 0.028, 0.0, 0.0), (-0.224, 0.054, 0.054, 0.0, 0.0), (-0.275, 0.06, 0.05, 0.0, 0.0),
            (-0.335, 0.07, 0.035, 0.0, 0.0), (-0.358, 0.074, 0.028, 0.12, 0.0), (-0.374, 0.073, 0.024, 0.42, 0.0),
            (-0.39, 0.068, 0.018, 0.46, 0.005), (-0.397, 0.056, 0.01, 0.3, 0.01)]
    if not fine:
        spec = [spec[i] for i in (1, 2, 4, 5, 6, 7)]
    rings = [_lobed_ring(P(lx, y, 0), w * k * S, h * S, lobes=lobes, g=g, notch=(0, nt * S, 0)) for y, w, h, g, nt in spec]
    return _loft(name, rings, material, angle=42.0)


def _flat_hand(name, P, xh, zt, k, S, material, y0=-0.212, side=1):
    """Dłoń płasko na udzie (grzbietem do góry): cztery palce zaznaczone bruzdami i kciuk od strony ciała."""
    spec = [(0.0, 0.046, 0.03, 0.0, 0.0), (-0.024, 0.062, 0.03, 0.03, 0.0), (-0.05, 0.066, 0.028, 0.12, 0.0),
            (-0.076, 0.064, 0.022, 0.42, 0.0), (-0.098, 0.06, 0.018, 0.46, 0.002), (-0.108, 0.05, 0.008, 0.3, 0.006)]
    rings = [_lobed_ring(P(xh, y0 + y, zt), w * k * S, h * S, lobes=4, g=g, notch=(0, nt * S, 0))
             for y, w, h, g, nt in spec]
    out = [_loft(name, rings, material, angle=42.0)]
    xt = xh - side * 0.034 * k
    out.append(_tube("thumb", [P(xt + side * 0.008, y0 - 0.012, zt + 0.014), P(xt, y0 - 0.04, zt + 0.012),
                               P(xt - side * 0.002, y0 - 0.066, zt + 0.008)],
                     [0.012 * S * k, 0.011 * S * k, 0.007 * S * k], segs=6, material=material, angle=75.0))
    return out


def _seated_figure(S, z0, yb, material, sw=0.27, hw=0.2, female=False, segs=12, hand_back=(0.0, 0.0)):
    """Siedząca postać (wzrost S, stopy na z0, plecy w płaszczyźnie y=yb, twarzą do -Y), bez głowy.
    Mężczyzna: nagie golenie z kolanami, uda pod fartuchem szendżit z zakładką, pas, zarys piersi.
    Kobieta: nogi pod obcisłą suknią do kostek (jedna powłoka z dwiema wypukłościami).
    Obie dłonie leżą płasko na udach; hand_back = cofnięcie dłoni (-X, +X) w jednostkach S.
    Zwraca (części, kotwice)."""
    parts, half = [], []

    def P(x, y, z):
        return Vector((x * S, yb + y * S, z0 + z * S))

    lx = 0.043 if female else 0.064
    k = 0.88 if female else 1.14
    zt = 0.357 if female else 0.364      # wierzch ud
    if not female:
        # goleń z łydką i kolanem
        spec = [(0.0, 0.05, 0.062, -0.256), (0.04, 0.05, 0.062, -0.256), (0.10, 0.057, 0.066, -0.257),
                (0.2, 0.082, 0.096, -0.258), (0.265, 0.084, 0.093, -0.262), (0.315, 0.087, 0.09, -0.268),
                (0.345, 0.082, 0.084, -0.266), (0.362, 0.058, 0.058, -0.258)]
        rings = [_ering(P(lx, y, z), w * k / 2 * S, d * k / 2 * S, segs, 2.5, (1, 0, 0), (0, 1, 0)) for z, w, d, y in spec]
        half.append(_loft("shin", rings, material, angle=60.0))
        half.append(_sphere("kneecap", (0.026 * S, 0.013 * S, 0.03 * S), P(lx, -0.312, 0.312), material, segs=8, rings=4))
        # udo
        spec = [(0.0, 0.10, 0.10, 0.31), (-0.12, 0.098, 0.096, 0.312), (-0.22, 0.09, 0.09, 0.315),
                (-0.29, 0.085, 0.086, 0.317), (-0.322, 0.072, 0.07, 0.316), (-0.336, 0.04, 0.042, 0.312)]
        rings = [_ering(P(lx, y, cz), w * k / 2 * S, h / 2 * S, segs, 2.6) for y, w, h, cz in spec]
        half.append(_loft("thigh", rings, material, angle=60.0))
    half.append(_toed_foot("foot", P, lx, k, S, material, fine=not female))
    parts += half + _mirror_x(half)
    # ramię i przedramię — jedna rura przez bark i łokieć; nadgarstek spłaszczony na udzie
    ra = 0.027 if female else 0.035
    xs = sw / 2 - (0.024 if female else 0.03)
    xh = lx + (0.004 if female else 0.006)
    na = 8 if female else 10
    for sx, hb in ((-1, hand_back[0]), (1, hand_back[1])):
        y0 = -0.212 + hb
        ctrl = [P(sx * (xs - 0.02), -0.058, 0.603), P(sx * xs, -0.058, 0.578), P(sx * (xs + 0.005), -0.064, 0.5),
                P(sx * (xs + 0.006), -0.08 + hb * 0.6, 0.416), P(sx * ((xs + xh) / 2 + 0.014), -0.15 + hb * 0.9, zt + ra * 0.8),
                P(sx * (xh + 0.004), y0 - 0.002, zt + ra * 0.5)]
        rad = [(ra * 0.8, ra * 0.8), (ra * 1.24, ra * 1.24), (ra * 1.04, ra * 1.07), (ra * 0.9, ra * 0.92),
               (ra * 0.86, ra * 0.8), (ra * 0.68, ra * 0.46)]
        parts.append(_tube("arm", _spline(ctrl, na), [(a * S, b * S) for a, b in _lerp_list(rad, na)],
                           segs=max(8, segs - 2), material=material, side=(1, 0, 0), angle=70.0))
        parts += _flat_hand("hand", P, sx * xh, zt, k, S, material, y0=y0, side=sx)
    # tułów
    ts = segs + 4
    if female:
        spec = [(0.27, hw, 0.13, -0.07), (0.36, hw * 0.97, 0.12, -0.066), (0.44, 0.128, 0.094, -0.058),
                (0.51, 0.155, 0.105, -0.06), (0.555, 0.185, 0.115, -0.064), (0.595, sw - 0.04, 0.10, -0.058),
                (0.622, sw * 0.7, 0.085, -0.055), (0.64, 0.075, 0.068, -0.052), (0.67, 0.062, 0.062, -0.052)]
    else:
        spec = [(0.27, hw, 0.13, -0.07), (0.372, hw * 0.94, 0.126, -0.068), (0.375, hw * 0.94 + 0.01, 0.136, -0.069),
                (0.4, 0.2, 0.128, -0.066), (0.403, 0.188, 0.116, -0.064), (0.44, 0.182, 0.112, -0.062),
                (0.5, 0.215, 0.124, -0.064), (0.525, 0.232, 0.126, -0.064), (0.54, 0.244, 0.14, -0.07),
                (0.57, 0.258, 0.14, -0.07), (0.59, sw - 0.04, 0.128, -0.065),
                (0.61, sw * 0.8, 0.106, -0.057), (0.63, sw * 0.5, 0.088, -0.052), (0.645, 0.1, 0.082, -0.053),
                (0.67, 0.085, 0.08, -0.055)]
    rings = [_ering(P(0, y, z), w / 2 * S, d / 2 * S, ts, 2.6, (1, 0, 0), (0, 1, 0)) for z, w, d, y in spec]
    parts.append(_loft("torso", rings, material, angle=60.0))
    if female:
        for sx in (-1, 1):
            parts.append(_sphere("breast", (0.03 * S, 0.017 * S, 0.03 * S), P(sx * 0.04, -0.106, 0.548), material,
                                 segs=8, rings=4))
        # suknia: golenie i uda jako powłoki o dwóch wypukłościach
        spec = [(0.04, 0.15, 0.08, 0.2), (0.047, 0.16, 0.092, 0.24), (0.12, 0.162, 0.098, 0.3), (0.215, 0.178, 0.114, 0.32),
                (0.3, 0.186, 0.124, 0.3), (0.34, 0.188, 0.125, 0.27), (0.357, 0.184, 0.118, 0.24), (0.366, 0.168, 0.098, 0.2)]
        rings = [_lobed_ring(P(0, -0.2, z), w * S, h * S, lobes=2, g=g, sub=2, u=(1, 0, 0), v=(0, -1, 0))
                 for z, w, h, g in spec]
        parts.append(_loft("skirt", rings, material, angle=55.0))
        spec = [(0.0, 0.2, 0.1, 0.08), (-0.1, 0.198, 0.1, 0.16), (-0.2, 0.188, 0.1, 0.24), (-0.25, 0.172, 0.098, 0.26)]
        rings = [_lobed_ring(P(0, y, 0.236), w * S, (h + 0.026) * S, lobes=2, g=g * h / (h + 0.026), sub=2)
                 for y, w, h, g in spec]
        parts.append(_loft("lap", rings, material, angle=55.0))
    else:
        # fartuch szendżit: powłoka na obu udach, przód (rąbek) ucięty nad kolanami; zakładka pośrodku
        wk = 2 * (lx + 0.051 * k + 0.007)
        spec = [(0.0, 0.11, 0.06), (-0.1, 0.116, 0.1), (-0.2, 0.116, 0.14), (-0.262, 0.114, 0.16)]
        rings = [_lobed_ring(P(0, y, 0.236), wk * S, (h + 0.022) * S, lobes=2, g=g * 0.8, sub=2, span=0.9)
                 for y, h, g in spec]
        parts.append(_loft("kilt", rings, material, angle=50.0))
        tab = [P(0, -0.03, 0.36), P(0, -0.15, 0.357), P(0, -0.25, 0.355), P(0, -0.272, 0.34), P(0, -0.276, 0.29),
               P(0, -0.276, 0.262)]
        parts.append(_tube("kilt_tab", tab, [(w * S, 0.007 * S) for w in (0.024, 0.03, 0.036, 0.038, 0.042, 0.045)],
                           segs=6, material=material, p=5.0, angle=50.0))
    anchors = {"neck": P(0, -0.055, 0.655), "chest_y": yb - 0.127 * S, "seat": z0 + 0.26 * S,
               "knee": P(lx, -0.26, 0.36), "hand": P(xh, -0.27, zt), "lx": lx * S, "hand_x": xh * S,
               "lap_top": z0 + zt * S}
    return parts, anchors


def _standing_female(h, loc, material, segs=12):
    """Stojąca figura królowej w obcisłej sukni, trójdzielnej peruce i modiusie (wysokość h), przodem do -Y."""
    spec = [(0.0, 0.21, 0.27, -0.03), (0.03, 0.2, 0.26, -0.03), (0.045, 0.16, 0.13, 0.0), (0.2, 0.158, 0.118, 0.0),
            (0.3, 0.166, 0.124, 0.0), (0.42, 0.195, 0.138, 0.004), (0.5, 0.215, 0.146, 0.008), (0.58, 0.16, 0.112, 0.002),
            (0.64, 0.162, 0.115, -0.002), (0.705, 0.2, 0.134, -0.006), (0.765, 0.25, 0.11, 0.0), (0.795, 0.16, 0.09, 0.0),
            (0.815, 0.075, 0.07, 0.0), (0.84, 0.062, 0.062, 0.0)]
    rings = [_ering((0, y, z), w / 2, d / 2, segs, 2.5, (1, 0, 0), (0, 1, 0)) for z, w, d, y in spec]
    parts = [_loft("body", rings, material, angle=60.0)]
    for sx in (-1, 1):
        parts.append(_tube("arm", [(sx * 0.112, 0, 0.775), (sx * 0.124, 0, 0.74), (sx * 0.128, 0, 0.6),
                                   (sx * 0.122, -0.01, 0.47), (sx * 0.118, -0.014, 0.4)],
                           [0.02, 0.031, 0.027, 0.023, 0.02], segs=8, material=material, angle=75.0))
        parts.append(_sphere("breast", (0.036, 0.026, 0.034), (sx * 0.048, -0.06, 0.7), material, segs=8, rings=4))
        parts.append(_tube("wig_lappet", [(sx * 0.07, -0.02, 0.9), (sx * 0.076, -0.04, 0.83), (sx * 0.07, -0.058, 0.77),
                                          (sx * 0.064, -0.07, 0.715)],
                           [(0.034, 0.03), (0.036, 0.022), (0.034, 0.016), (0.03, 0.012)], segs=6, material=material, p=3.0,
                           angle=60.0))
    # twarz z nosem, peruka (tył), modius
    parts.append(_sphere("head", (0.05, 0.058, 0.066), (0, -0.014, 0.888), material, segs=10, rings=6))
    parts.append(_sphere("nose", (0.01, 0.014, 0.022), (0, -0.07, 0.882), material, segs=6, rings=4, rot=(-12, 0, 0)))
    wig = [(0.755, 0.092, 0.03, 0.055, 0.035, 0.0), (0.8, 0.098, 0.035, 0.07, 0.035, 0.0), (0.885, 0.092, 0.04, 0.085, 0.03, 0.0),
           (0.918, 0.086, 0.045, 0.082, 0.025, 0.0), (0.922, 0.08, 0.082, 0.08, 0.0, 0.2), (0.948, 0.07, 0.072, 0.072, 0.0, 0.1),
           (0.962, 0.045, 0.045, 0.045, 0.0, 0.0)]
    rings = [_egg_ring((0, c, z), w, df, db, segs, 2.4, kk) for z, w, df, db, c, kk in wig]
    parts.append(_loft("wig", rings, material, angle=60.0))
    parts.append(cylinder("modius", 0.052, 0.045, (0, 0.006, 0.955), material, segments=10))
    _xf(parts, _T(*loc) @ _S(h))
    return parts
@piece("colossus_seated")
def colossus_seated():
    """Kolos siedzącego króla (wzór: kolosy Memnona w stanie pierwotnym): wysokość 18,0 m,
    cokół 8,0 × 11,0 × 2,4 m. Król w nemesie z ureuszem i brodą, dłonie płasko na udach, fartuch szendżit;
    tron z niskim oparciem i panelami bocznymi (relief), podnóżek; przy goleniach figury matki i żony
    (ok. 5,3 m), między stopami mała figura księżniczki."""
    m = "quartzite"
    z0 = 2.4
    HK = 0.128                     # moduł głowy w jednostkach wzrostu
    S = (18.0 - z0) / (0.655 + (0.5 + _NEMES_TOP) * HK)
    yb = 2.6
    parts = [box("pedestal", (8.0, 11.0, z0), (0, 0, 0), m)]
    fig, an = _seated_figure(S, z0, yb, m, sw=0.3, hw=0.22, segs=16)
    parts += fig
    seat = an["seat"]
    # tron: blok siedziska z panelami, niskie oparcie, płyta grzbietowa, podnóżek
    y_front = yb - 0.205 * S
    y_back = 4.6
    tw = 7.0
    throne = box("throne", (tw, y_back - y_front, seat - z0), (0, (y_front + y_back) / 2, z0), m)
    _bake([throne])
    _recess(throne, lambda c, n: abs(n.x) > 0.9, 0.5, 0.14, "sandstone_relief")
    parts.append(throne)
    parts.append(_bbox("backrest", (tw - 0.3, y_back - yb - 0.15, 0.16 * S + 0.3), (0, (yb + y_back - 0.15) / 2, seat - 0.5), m,
                       bevel=0.14, segs=2))
    yp = yb - 0.03 * S
    parts.append(_bbox("pillar", (0.16 * S, y_back - 0.35 - yp, 0.365 * S), (0, (yp + y_back - 0.35) / 2, seat), m,
                       bevel=0.12, segs=2, top_scale=(0.92, 1.0)))
    parts.append(_bbox("footrest", (4.4, 3.95, 0.3), (0, y_front - 1.95, z0 - 0.05), m, bevel=0.06, segs=1))
    lx = an["lx"]
    parts.append(box("leg_web", (2 * lx, 0.07 * S, 0.3 * S), (0, y_front - 0.03 * S, z0), m))
    # głowa
    H = HK * S
    neck = an["neck"]
    parts += _king_head(H, (0, neck.y - 0.1 * H, neck.z + 0.5 * H), m, segs=24, lappet_w=0.17, detail=2, beard_len=0.5,
                        lappet_path=[(0.14, -0.5), (0.12, -0.57), (-0.17, -0.68), (-0.33, -0.84), (-0.48, -1.0),
                                     (-0.565, -1.16), (-0.58, -1.38)])
    # królowe (matka Mutemuja i żona Teje) przy goleniach, mała figura między stopami
    for sx in (-1, 1):
        parts += _standing_female(5.3, (sx * 2.8, y_front - 0.42, z0), m)
    parts += _standing_female(2.7, (0, yb - 0.262 * S, z0 + 0.2), m, segs=10)
    return parts


def _lioness_head(Hh, center, material):
    """Głowa lwicy (Sechmet) przodem do -Y: szeroka czaszka, płaski grzbiet nosa, kanciasty krótki pysk,
    łuki brwiowe nad skośnymi oczami, zaokrąglone uszy i kryza wokół twarzy.
    Jednostka Hh ≈ szerokość kryzy / 1,2; center = środek czaszki."""
    spec = [(0.36, 0.3, 0.3, 0.02, 2.4), (0.2, 0.74, 0.74, 0.0, 2.4), (0.0, 0.82, 0.82, 0.0, 2.4),
            (-0.2, 0.78, 0.74, -0.03, 2.5), (-0.33, 0.66, 0.6, -0.085, 2.7), (-0.44, 0.5, 0.46, -0.145, 3.0),
            (-0.56, 0.47, 0.4, -0.17, 3.2), (-0.64, 0.44, 0.35, -0.18, 3.2), (-0.67, 0.3, 0.22, -0.185, 2.6)]
    rings = [_ering((0, y, cz), w / 2, h / 2, 12, p) for y, w, h, cz, p in spec]
    parts = [_loft("skull", rings, material, angle=62.0)]
    parts.append(_bbox("nose", (0.2, 0.1, 0.12), (0, -0.635, -0.135), material, bevel=0.03, segs=1, top_scale=(1.0, 0.5)))
    parts.append(_sphere("chin", (0.14, 0.1, 0.07), (0, -0.55, -0.355), material, segs=6, rings=4))
    parts.append(_sphere("ruff", (0.62, 0.16, 0.6), (0, 0.04, -0.07), material, segs=12, rings=5))
    for sx in (-1, 1):
        eye = _sphere("eye", (0.04, 0.03, 0.085), (0, 0, 0), material, segs=6, rings=4)
        _xf([eye], _T(sx * 0.215, -0.335, 0.085) @ _R(sx * 30, "Z") @ _R(sx * -18, "Y") @ _R(90, "Y"))
        parts.append(eye)
        brow = _sphere("brow", (0.055, 0.07, 0.17), (0, 0, 0), material, segs=6, rings=4)
        _xf([brow], _T(sx * 0.2, -0.265, 0.19) @ _R(sx * 28, "Z") @ _R(sx * -22, "Y") @ _R(90, "Y"))
        parts.append(brow)
        parts.append(_sphere("ear", (0.17, 0.06, 0.18), (sx * 0.32, -0.02, 0.33), material, segs=8, rings=4,
                             rot=(0, sx * 16, sx * -16)))
    _xf(parts, _T(*center) @ _S(Hh))
    return parts


@piece("statue_sekhmet")
def statue_sekhmet():
    """Siedzący posąg lwiogłowej Sechmet z dyskiem słonecznym i ureuszem, granodioryt; wysokość 2,1 m,
    podstawa 0,6 × 1,0 m. Obcisła suknia do kostek, dłonie na udach (w lewej anch), trójdzielna peruka,
    tron z niskim oparciem i filarem grzbietowym."""
    m = "granite_black"
    z0 = 0.12
    S = (2.1 - z0 - 0.36) / (0.655 + 0.89 * 0.16)
    yb = 0.32
    parts = [box("base", (0.6, 1.0, z0), (0, 0, 0), m)]
    fig, an = _seated_figure(S, z0, yb, m, sw=0.235, hw=0.185, female=True, segs=10, hand_back=(0.0, 0.05))
    parts += fig
    seat = an["seat"]
    y_front = yb - 0.205 * S
    parts.append(box("throne", (0.52, 0.49 - y_front, seat - z0), (0, (y_front + 0.49) / 2, z0), m))
    parts.append(_bbox("backrest", (0.49, 0.475 - yb, 0.1 * S + 0.05), (0, (yb + 0.475) / 2, seat - 0.05), m, bevel=0.015,
                       segs=1))
    parts.append(box("pillar", (0.22, 0.47 - yb, 0.4 * S), (0, (yb + 0.47) / 2, seat), m, top_scale=(0.9, 0.9)))
    # głowa lwicy, peruka trójdzielna
    Hh = 0.36
    neck = an["neck"]
    c = Vector((0, neck.y - 0.02, neck.z + 0.4 * Hh))
    parts += _lioness_head(Hh, c, m)
    wig = [_bbox("wigback", (0.84, 0.3, 1.0), (0, 0.2, -1.08), m, bevel=0.08, segs=1)]
    for sx in (-1, 1):
        path = _spline([(sx * 0.38, 0.12, -0.3), (sx * 0.36, -0.14, -0.6), (sx * 0.31, -0.31, -0.95), (sx * 0.29, -0.345, -1.2),
                        (sx * 0.285, -0.35, -1.42)], 6)
        wig.append(_tube("lappet", path, _lerp_list([(0.15, 0.08), (0.14, 0.065), (0.125, 0.05), (0.12, 0.045), (0.1, 0.035)], 6),
                         segs=6, material=m, p=3.0, angle=60.0))
    _xf(wig, _T(*c) @ _S(Hh))
    parts += wig
    # dysk słoneczny z ureuszem
    R, t = 0.2, 0.034
    disc = lathe("disc", [(R * 0.84, -t), (R * 0.96, -t * 0.62), (R, 0.0), (R * 0.96, t * 0.62), (R * 0.84, t)], segments=18,
                 material=m)
    yd = c.y + 0.02
    _xf([disc], _T(0, yd, 2.1 - R) @ _R(90, "X"))
    parts.append(disc)
    zu = 2.1 - 2 * R
    parts.append(_tube("uraeus", [(0, yd - t - 0.02, zu - 0.02), (0, yd - t - 0.03, zu + 0.05), (0, yd - t - 0.035, zu + 0.11),
                                  (0, yd - t - 0.04, zu + 0.15), (0, yd - t - 0.065, zu + 0.165)],
                       [(0.02, 0.016), (0.038, 0.013), (0.04, 0.012), (0.022, 0.015), (0.01, 0.009)], segs=6, material=m,
                       angle=70.0))
    # anch w lewej dłoni (lewa strona posągu = +X): pętla pod dłonią, poprzeczka i trzon ku kolanu
    hx, zt = an["hand_x"], an["lap_top"]
    ya = yb - 0.275 * S
    parts.append(_torus("ankh_loop", 0.03, 0.009, (hx, ya + 0.045, zt + 0.006), m, seg_major=8, seg_minor=4))
    parts.append(box("ankh_bar", (0.085, 0.02, 0.016), (hx, ya, zt - 0.004), m))
    parts.append(box("ankh_stem", (0.02, 0.1, 0.016), (hx, ya - 0.05, zt - 0.004), m))
    return parts


@piece("stela")
def stela():
    """Stela z zaokrąglonym szczytem 1,1 × 0,3 × 2,2 m na niskiej podstawie (razem 2,4 m);
    lico z reliefem od strony -Y."""
    zb = 0.2
    w, h, t = 1.1, 2.2, 0.3
    r = w / 2
    outline = [(-r, zb), (r, zb)]
    for i in range(0, 13):
        a = math.pi * i / 12
        outline.append((r * math.cos(a), zb + h - r + r * math.sin(a)))
    slab = _prism("slab", outline, -t / 2, t / 2, materials=["sandstone", "sandstone_relief"])
    _recess(slab, lambda c, n: n.y < -0.9, 0.06, 0.02, "sandstone_relief")
    parts = [slab, box("base", (1.5, 0.7, zb), (0, 0, 0), "sandstone")]
    # luneta: uskrzydlony dysk; poniżej linie rejestrów tekstu
    y = -t / 2 + 0.02
    zl = zb + h - r
    parts.append(_sphere("sun", (0.09, 0.03, 0.09), (0, y, zl + 0.28), "sandstone_relief", segs=10, rings=4))
    for sx in (-1, 1):
        parts.append(box("wing", (0.3, 0.03, 0.06), (sx * 0.24, y, zl + 0.25), "sandstone_relief",
                         top_scale=(1.0, 1.0)))
    parts.append(box("reg0", (0.9, 0.03, 0.025), (0, y, zl), "sandstone_relief"))
    for i in range(1, 9):
        parts.append(box("reg", (0.9, 0.025, 0.012), (0, y, zl - i * 0.17), "sandstone_relief"))
    return parts


# --------------------------------------------------------------------------------------
#  Roślinność
# --------------------------------------------------------------------------------------

def _fit_bbox(objs, lo, hi, axes=(0, 1, 2), keep_min=()):
    """Dopasowuje (skala + przesunięcie na wskazanych osiach) łączny prostopadłościan otaczający obiektów
    do zadanego [lo, hi]; dla osi z keep_min skalowanie względem dolnej granicy obiektów (zmienia się
    tylko góra). Zwraca współczynniki skali (do kontroli, powinny być bliskie 1)."""
    _bake(objs)
    vs = [v.co for o in objs for v in o.data.vertices]
    M = Matrix.Identity(4)
    ks = []
    for a in axes:
        mn, mx = min(v[a] for v in vs), max(v[a] for v in vs)
        if a in keep_min:
            k = (hi[a] - mn) / (mx - mn)
            M[a][a], M[a][3] = k, mn - k * mn
        else:
            k = (hi[a] - lo[a]) / (mx - mn)
            M[a][a], M[a][3] = k, lo[a] - k * mn
        ks.append(round(k, 3))
    _xf(objs, M)
    return ks


def _frond_geo(bm, rb, base, azim, elev0, droop, length, rnd, n_leaf=15, leaf_len=0.7, nseg=7, dead=False,
               r0=0.034):
    """Pierzasty liść palmy daktylowej: do bm trafiają listki (wąskie trójkąty parami po obu stronach
    osi, ustawione w literę V i skierowane ku wierzchołkowi), do rb — oś liścia (trójkątna rura).
    dead=True: suchy, obwisły liść z rzadszymi, opadającymi listkami."""
    az = Vector((math.cos(azim), math.sin(azim), 0))
    side = Vector((-math.sin(azim), math.cos(azim), 0))
    up = Vector((0, 0, 1))

    def frame(f):
        e = elev0 - droop * (f ** 1.35)
        return az * math.cos(e) + up * math.sin(e), -az * math.sin(e) + up * math.cos(e)

    pts = [Vector(base)]
    for i in range(nseg):
        t, _ = frame((i + 0.5) / nseg)
        pts.append(pts[-1] + t * (length / nseg))

    def at(f):
        x = min(max(f, 0.0), 1.0) * nseg
        i = min(int(x), nseg - 1)
        return pts[i].lerp(pts[i + 1], x - i)

    # oś liścia
    prev = None
    for i in range(nseg + 1):
        f = i / nseg
        t, n = frame(f)
        r = r0 * (1 - 0.8 * f) + 0.004
        ring = [rb.verts.new(pts[i] + side * (r * 1.3)), rb.verts.new(pts[i] + n * (r * 0.9)),
                rb.verts.new(pts[i] - side * (r * 1.3))]
        if prev:
            for a in range(3):
                b = (a + 1) % 3
                rb.faces.new((prev[a], prev[b], ring[b], ring[a]))
        else:
            rb.faces.new(ring[::-1])
        prev = ring
    rb.faces.new(prev)
    # listki
    f0 = 0.2 if dead else 0.13
    step = (0.985 - f0) / n_leaf
    for j in range(n_leaf):
        f = f0 + (j + 0.5) * step
        t, n = frame(f)
        a, b = at(f - step * 0.43), at(f + step * 0.43)
        L = leaf_len * (0.5 + 0.5 * math.sin(math.pi * min(1.0, 0.16 + f * 0.9)) ** 0.8) * rnd.uniform(0.9, 1.08)
        phi = math.radians(62 - 38 * f + rnd.uniform(-5, 5))            # kąt listka do osi
        psi = math.radians((-35 if dead else 24) + rnd.uniform(-8, 8))  # uniesienie (V) lub obwiśnięcie
        for sgn in (-1, 1):
            d = t * math.cos(phi) + (side * (sgn * math.cos(psi)) + n * math.sin(psi)) * math.sin(phi)
            tip = (a + b) / 2 + d * L - up * (L * (0.3 if dead else 0.1))
            va, vb, vt = bm.verts.new(a), bm.verts.new(b), bm.verts.new(tip)
            bm.faces.new((va, vb, vt) if sgn > 0 else (vb, va, vt))
    return pts


def _palm_trunk(cl, r_base, r_top, segs=8):
    """Pień palmy: stożkowe „łuski" nasad liści (każdy odcinek rozszerza się ku górze), co drugi
    pierścień obrócony o pół podziałki — ukośne krawędzie dają zarys rombów; u szczytu zgrubienie."""
    n = len(cl) - 1
    rings = []
    u = Vector((1, 0, 0))
    k = 0
    for i, q in enumerate(cl):
        f = i / n
        t = (cl[min(i + 1, n)] - cl[max(i - 1, 0)]).normalized()
        u = (u - t * u.dot(t)).normalized()
        v = t.cross(u)
        r = r_top + (r_base - r_top) * (1 - f) ** 5 + 0.03 * (1 - f) + 0.09 * max(0.0, (f - 0.86) / 0.14) ** 1.5
        if i > 0:
            k += 1
            rings.append(_ering(q - t * 0.03, r * 1.13, r * 1.13, segs, 2.0, u, v, start=math.pi / segs * (k % 2)))
        if i < n:
            rings.append(_ering(q + t * 0.03, r * 0.9, r * 0.9, segs, 2.0, u, v, start=math.pi / segs * (k % 2)))
    return _loft("trunk", rings, "palm_trunk", angle=28.0)


def _palm(total_h, lean, lean_dir, crown_rot, seed, n_fronds, bb_lo, bb_hi, dates=0):
    """Palma daktylowa: pień z zarysem nasad liści, korona pierzastych liści (oś + pary listków, dwustronne),
    pod koroną kilka suchych, obwisłych liści; opcjonalnie kiście daktyli. Korona dopasowana do [bb_lo, bb_hi]."""
    rnd = random.Random(seed)
    th = total_h - 2.78
    d = Vector((math.cos(lean_dir), math.sin(lean_dir), 0))
    top = d * lean + Vector((0, 0, th))
    ctrl = [(0, 0, -0.1), d * (lean * 0.1) + Vector((0, 0, th * 0.3)), d * (lean * 0.48) + Vector((0, 0, th * 0.68)), top]
    n = 15
    cl = _spline(ctrl, n)
    parts = [_palm_trunk(cl, 0.33, 0.2)]
    tdir = (cl[-1] - cl[-2]).normalized()
    crown = top + tdir * 0.15
    bm, rb = bmesh.new(), bmesh.new()
    tiers = 4
    for i in range(n_fronds):
        tier = i % tiers            # 0 = młode, strome liście w środku; 3 = najniższe, opadające
        az = crown_rot + 2 * math.pi * (i / n_fronds) * 1.0 + tier * 0.62 + rnd.uniform(-0.12, 0.12)
        elev = math.radians((74, 50, 27, 4)[tier] + rnd.uniform(-6, 6))
        droop = math.radians((52, 68, 76, 66)[tier] + rnd.uniform(-8, 8))
        length = (3.0, 3.8, 3.9, 3.6)[tier] * rnd.uniform(0.94, 1.05)
        base = crown + Vector((math.cos(az), math.sin(az), 0)) * 0.14 + Vector((0, 0, 0.12 - 0.09 * tier))
        _frond_geo(bm, rb, base, az, elev, droop, length, rnd, n_leaf=16)
    green = [_obj("fronds", bm, "palm_leaf", smooth=False, recalc=False, two_sided=True, thick=0.002),
             _obj("rachis", rb, "palm_leaf", smooth=True, angle=50.0)]
    # suche liście zwisające wzdłuż pnia
    bm, rb = bmesh.new(), bmesh.new()
    for i in range(4):
        az = crown_rot + 0.9 + i * 1.57 + rnd.uniform(-0.3, 0.3)
        base = crown + Vector((math.cos(az), math.sin(az), 0)) * 0.2 + Vector((0, 0, -0.32))
        _frond_geo(bm, rb, base, az, math.radians(rnd.uniform(-38, -22)), math.radians(rnd.uniform(38, 50)),
                   rnd.uniform(2.3, 2.9), rnd, n_leaf=8, leaf_len=0.5, nseg=5, dead=True, r0=0.028)
    dry = [_obj("dead_fronds", bm, "reed", smooth=False, recalc=False, two_sided=True, thick=0.002),
           _obj("dead_rachis", rb, "reed", smooth=True, angle=50.0)]
    crown_parts = green + dry
    # kiście daktyli: łukowata szypuła i wydłużone grono
    for i in range(dates):
        az = crown_rot + i * 2 * math.pi / dates + 0.4
        o = Vector((math.cos(az), math.sin(az), 0))
        p0 = crown + Vector((0, 0, -0.1))
        p1 = p0 + o * 0.5 + Vector((0, 0, 0.05))
        p2 = p0 + o * 0.8 + Vector((0, 0, -0.42))
        crown_parts.append(_tube("stalk", [p0, p1, p2], [0.03, 0.025, 0.02], segs=4, material="food", angle=60.0))
        prof = [(0.03, 0.02), (0.12, -0.14), (0.16, -0.38), (0.12, -0.62), (0.035, -0.78)]
        grape = lathe("dates", prof, segments=6, material="food")
        _xf([grape], _T(*p2) @ _R(math.degrees(az) + 90, "Z") @ _R(12, "X"))
        crown_parts.append(grape)
    ks = _fit_bbox(crown_parts, bb_lo, bb_hi, keep_min=(2,))
    assert all(0.85 < k < 1.15 for k in ks), ks
    return parts + crown_parts


@piece("palm_date_a")
def palm_date_a():
    """Palma daktylowa ok. 9,6 m: lekko wygięty pień Ø0,45 m z zarysem nasad liści, korona 22 pierzastych
    liści, pod nią suche liście."""
    return _palm(9.5, 0.9, math.radians(200), 0.0, 11, 22, (-4.39, -4.22, 0.0), (2.56, 3.22, 9.53))


@piece("palm_date_b")
def palm_date_b():
    """Palma daktylowa (wariant) ok. 7,6 m, inne pochylenie i obrót korony, z kiściami daktyli."""
    return _palm(7.5, 1.3, math.radians(40), 1.1, 23, 20, (-2.58, -2.67, 0.0), (4.67, 4.40, 7.47), dates=5)


@piece("tree_sycamore")
def tree_sycamore():
    """Sykomora (figowiec sykomora) ok. 7,2 m wysokości, korona ok. 8 m: krótki gruby pień z nabiegami
    korzeniowymi, cztery konary rozwidlone w gałęzie, szeroka korona z nieregularnych kęp liści
    o spłaszczonym spodzie — spod drzewa widać konary."""
    rnd = random.Random(7)
    b = "palm_trunk"
    parts = [_tube("trunk", _spline([(0, 0, -0.06), (0, 0, 0.35), (0.07, 0.0, 1.0), (0.1, 0.02, 1.75)], 5),
                   [0.78, 0.58, 0.5, 0.47, 0.46, 0.44], segs=10, material=b, angle=60.0)]
    limbs = [((2.35, 0.55, 3.9), 0.34), ((-1.7, 1.75, 4.0), 0.31), ((-1.15, -2.2, 3.85), 0.31), ((1.3, -1.6, 4.1), 0.27),
             ((0.25, 0.35, 5.0), 0.26)]
    for (x, y, z), r in limbs:
        ctrl = [(0.1, 0.02, 1.45), (0.1 + x * 0.28, y * 0.28, 2.35), (x * 0.72, y * 0.72, 3.3), (x, y, z)]
        parts.append(_tube("limb", _spline(ctrl, 4), [r, r * 0.86, r * 0.72, r * 0.6, r * 0.46], segs=6, material=b,
                           angle=60.0))
        a0 = math.atan2(y, x)
        for da, rr, dz in ((0.55, 1.15, 0.55), (-0.5, 1.05, 0.7)):
            a = a0 + da + rnd.uniform(-0.15, 0.15)
            e = Vector((x + rr * math.cos(a), y + rr * math.sin(a), z + dz))
            m_ = Vector((x, y, z)).lerp(e, 0.5) + Vector((0, 0, 0.18))
            parts.append(_tube("branch", [(x * 0.97, y * 0.97, z - 0.05), m_, e], [r * 0.42, r * 0.3, r * 0.16], segs=5,
                               material=b, angle=60.0))
    # korona: kępy liści w trzech piętrach (obwód, środek, szczyt) i kilka nisko zwisających na brzegu
    clumps = []
    for i in range(9):
        a = 2 * math.pi * i / 9 + rnd.uniform(-0.12, 0.12)
        R = rnd.uniform(2.6, 2.95)
        clumps.append(((R * math.cos(a), R * math.sin(a), rnd.uniform(4.15, 4.6)), (rnd.uniform(1.25, 1.5), rnd.uniform(1.25, 1.5), rnd.uniform(0.95, 1.2))))
    for i in range(7):
        a = 2 * math.pi * i / 7 + 0.3 + rnd.uniform(-0.15, 0.15)
        R = rnd.uniform(1.45, 1.8)
        clumps.append(((R * math.cos(a), R * math.sin(a), rnd.uniform(5.0, 5.45)), (rnd.uniform(1.4, 1.65), rnd.uniform(1.4, 1.65), rnd.uniform(1.0, 1.25))))
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.8
        clumps.append(((0.65 * math.cos(a), 0.65 * math.sin(a), rnd.uniform(5.9, 6.1)), (1.5, 1.5, 1.1)))
    for i in range(4):
        a = 2 * math.pi * i / 4 + 0.55 + rnd.uniform(-0.3, 0.3)
        R = rnd.uniform(3.15, 3.35)
        clumps.append(((R * math.cos(a), R * math.sin(a), rnd.uniform(3.75, 3.95)), (0.85, 0.85, 0.7)))
    bm = bmesh.new()
    for c, r in clumps:
        ret = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
        rot = Matrix.Rotation(rnd.uniform(0, 6.28), 3, "Z") @ Matrix.Rotation(rnd.uniform(-0.3, 0.3), 3, "X")
        for v in ret["verts"]:
            p = v.co * (1.0 + rnd.uniform(-0.2, 0.2))
            if p.z < 0:
                p.z *= 0.42            # spłaszczony spód kępy
            p = rot @ Vector((p.x * r[0], p.y * r[1], p.z * r[2]))
            v.co = p + Vector(c)
    crown = _obj("crown", bm, "leaf_dark", smooth=True, angle=32.0)
    _fit_bbox([crown], (-4.04, -4.38, 0.0), (3.98, 4.0, 7.16), keep_min=(2,))
    parts.append(crown)
    return parts


@piece("papyrus_clump")
def papyrus_clump():
    """Kępa papirusu ok. 2,6 m wysokości i 1,6 m szerokości: 14 trójkątnych łodyg z baldachami."""
    rnd = random.Random(5)
    parts = []
    umb = bmesh.new()
    n = 14
    for i in range(n):
        a = 2 * math.pi * i / n + rnd.uniform(-0.2, 0.2)
        r0 = rnd.uniform(0.05, 0.28)
        h = rnd.uniform(1.6, 2.2) if i % 4 else 2.25
        lean = rnd.uniform(0.15, 0.5) * (h / 2.3)
        o = Vector((math.cos(a), math.sin(a), 0))
        p0 = o * r0
        p2 = o * (r0 + lean) + Vector((0, 0, h))
        p1 = (p0 + p2) / 2 - o * (lean * 0.18)
        parts.append(_tube("stem", [p0, p1, p2], [0.03, 0.024, 0.014], segs=3, material="papyrus_green",
                           smooth=False))
        # baldach: wiązka wąskich promieni (latawce) rozchodzących się półkuliście
        tdir = (p2 - p1).normalized()
        ux = tdir.orthogonal().normalized()
        uy = tdir.cross(ux)
        nr = 20
        for j in range(nr):
            az = 2 * math.pi * j / nr * 3.0 + rnd.uniform(-0.25, 0.25)
            el = math.radians(-12 + 97 * ((j * 7) % nr) / (nr - 1) + rnd.uniform(-6, 6))
            dvec = (ux * math.cos(az) + uy * math.sin(az)) * math.cos(el) + tdir * math.sin(el)
            wv = dvec.cross(tdir)
            if wv.length < 1e-3:
                wv = ux.copy()
            wv.normalize()
            if j % 2:
                wv = dvec.cross(wv).normalized()
            ln = rnd.uniform(0.3, 0.42)
            tip = p2 + dvec * ln - tdir * (0.09 * math.cos(el) * ln / 0.4)
            c0 = p2 + dvec * 0.03
            umb.faces.new([umb.verts.new(c0 + wv * 0.028), umb.verts.new(c0 - wv * 0.028), umb.verts.new(tip)])
    parts.append(_obj("umbels", umb, "palm_leaf", smooth=False, recalc=False, two_sided=True))
    return parts


# --------------------------------------------------------------------------------------
#  Łodzie
# --------------------------------------------------------------------------------------

def _oar(name, p0, p1, blade=0.9, r=0.035, bw=0.13, material="wood", side=(1, 0, 0)):
    """Wiosło od rękojeści p0 do końca pióra p1; pióro (ostatnie `blade` m) spłaszczone."""
    p0, p1 = Vector(p0), Vector(p1)
    L = (p1 - p0).length
    d = (p1 - p0) / L
    fs = [0.0, (L - blade) / L, (L - blade * 0.8) / L, (L - blade * 0.35) / L, 1.0]
    rad = [(r, r), (r, r), (bw * 0.75, r * 0.5), (bw, r * 0.4), (bw * 0.3, r * 0.3)]
    return _tube(name, [p0 + d * (L * f) for f in fs], rad, segs=6, material=material, side=side, angle=50.0)


@piece("boat_river")
def boat_river():
    """Drewniana łódź nilowa 16,0 × 3,4 m: sierpowaty kadłub (dno z=-0,5, pokład z=+0,9), malowany pas
    burtowy, kabina 3,2 × 2,0 × 1,9 m przy prawej burcie (wolny pas 1,2 m po lewej), maszt 8 m
    z opuszczoną reją i zwiniętym żaglem, dwa wiosła sterowe, po 5 wioseł przy burtach. Dziób ku -Y."""
    HL = 7.5

    def hb(t):
        return 1.6 * max(0.0, 1 - abs(t) ** 2.6) ** 0.7 + 0.1

    def keel(t):
        return -0.5 + 2.6 * abs(t) ** 3.2

    def sheer(t):
        return 1.08 + 1.5 * abs(t) ** 3.6

    def deck(t):
        return max(0.9, sheer(t) - 0.35)

    mats = ["wood", "paint_yellow", "paint_blue", "paint_red"]
    ns = 28
    rings = []
    for k in range(ns + 1):
        t = -1 + 2 * k / ns
        b, zk, zs, zd = hb(t), keel(t), sheer(t), deck(t)
        D = zs - zk
        sc = min(1.0, D / 1.5)
        bi = max(b - 0.12, 0.03)
        port = [(-bi, zd), (-bi, zs), (-b, zs)]
        for dz in (0.09 * sc, 0.36 * sc, 0.45 * sc):
            ph = math.asin(min(1.0, dz / D) ** 1.25)
            port.append((-b * math.cos(ph) ** 0.55, zs - dz))
        for deg in (38, 54, 68, 80):
            ph = math.radians(deg)
            z = zs - D * math.sin(ph) ** 0.8
            if z < zs - 0.45 * sc - 0.02:
                port.append((-b * math.cos(ph) ** 0.55, z))
            else:
                port.append((-b * math.cos(ph) ** 0.55, zs - 0.45 * sc - 0.02 * (deg / 38.0)))
        ring = port + [(0.0, zk)] + [(-x, z) for x, z in reversed(port)]
        rings.append([Vector((x, t * HL, z)) for x, z in ring])
    npt = len(rings[0])
    band = {2: 1, 3: 2, 4: 3, npt - 4: 1, npt - 5: 2, npt - 6: 3}
    hull = _loft("hull", rings, materials=mats, mat_fn=lambda k, i: band.get(i, 0) if k >= 0 and k < ns else 0,
                 angle=35.0)
    parts = [hull]
    w = "wood"
    # stewy: dziobowa prosta, rufowa zagięta do środka z baldachem papirusu
    parts.append(_tube("stem", [(0, -7.42, 2.3), (0, -7.72, 2.75), (0, -7.92, 3.15), (0, -7.97, 3.3)],
                       [0.13, 0.12, 0.11, 0.13], segs=8, material=w))
    parts.append(_tube("sternpost", _spline([(0, 7.42, 2.3), (0, 7.75, 2.8), (0, 7.86, 3.3), (0, 7.6, 3.7), (0, 7.25, 3.72)], 8),
                       [0.14, 0.12, 0.11, 0.1, 0.1, 0.1, 0.11, 0.14, 0.2], segs=8, material=w))
    # kabina (pokładówka) przy prawej burcie
    x0, x1, y0, y1, z0, z1 = -0.4, 1.55, -1.6, 1.6, 0.9, 2.5
    cm = ["plaster_painted", "paint_red", "paint_blue"]
    bm = bmesh.new()

    def wall(pa, pb, nu, nv):
        pa, pb = Vector(pa), Vector(pb)
        for iu in range(nu):
            for iv in range(nv):
                q = []
                for (du, dv) in ((0, 0), (1, 0), (1, 1), (0, 1)):
                    fu, fv = (iu + du) / nu, (iv + dv) / nv
                    q.append(bm.verts.new((pa.x + (pb.x - pa.x) * fu, pa.y + (pb.y - pa.y) * fu, z0 + (z1 - z0) * fv)))
                f = bm.faces.new(q)
                f.material_index = 0 if (iu + iv) % 2 == 0 else (1 if iv % 2 else 2)

    wall((x0, y0, 0), (x1, y0, 0), 5, 4)
    wall((x1, y0, 0), (x1, y1, 0), 8, 4)
    wall((x1, y1, 0), (x0, y1, 0), 5, 4)
    wall((x0, y1, 0), (x0, y0, 0), 8, 4)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    parts.append(_obj("cabin", bm, cm, recalc=False))
    for cx in (x0, x1):
        for cy in (y0, y1):
            parts.append(box("post", (0.1, 0.1, z1 - z0 + 0.04), (cx, cy, z0), w))
    parts.append(box("sill", (x1 - x0 + 0.1, y1 - y0 + 0.1, 0.06), ((x0 + x1) / 2, 0, z0), w))
    parts.append(box("door", (0.03, 0.75, 1.3), (x0 - 0.012, 0.3, z0 + 0.06), "dark_void"))
    # dach lekko wypukły
    rr = []
    for yy in (y0 - 0.12, y1 + 0.12):
        top, bot = [], []
        for i in range(7):
            u = -1 + 2 * i / 6
            xx = (x0 + x1) / 2 + u * ((x1 - x0) / 2 + 0.1)
            zz = z1 + 0.3 * (1 - u * u)
            top.append(Vector((xx, yy, zz + 0.07)))
            bot.append(Vector((xx, yy, z1 - 0.01)))      # pełny szczyt: zamyka lunety nad ścianami
        rr.append(top + bot[::-1])
    parts.append(_loft("roof", rr, w, angle=30.0))
    # maszt, reje, zwinięty żagiel
    my = -2.7
    parts.append(cylinder("mast", 0.12, 8.0, (0, my, 0.9), w, segments=8, radius_top=0.07))
    parts.append(box("mast_step", (0.5, 0.5, 0.25), (0, my, 0.9), w, top_scale=(0.7, 0.7)))
    parts.append(cylinder("mast_cap", 0.1, 0.12, (0, my, 8.84), "bronze", segments=8))
    yl = 2.7
    zb, zsl, zy = 3.45, 3.68, 3.92
    boom = [(x, my - 0.14, zb + 0.22 * (x / yl) ** 2) for x in (-yl, -yl * 0.6, -yl * 0.25, 0, yl * 0.25, yl * 0.6, yl)]
    parts.append(_tube("boom", boom, [0.045, 0.06, 0.07, 0.075, 0.07, 0.06, 0.045], segs=6, material=w, side=(0, 1, 0)))
    yard = [(x, my - 0.14, zy + 0.12 * (x / yl) ** 2) for x in (-yl, -yl * 0.6, -yl * 0.25, 0, yl * 0.25, yl * 0.6, yl)]
    parts.append(_tube("yard", yard, [0.045, 0.06, 0.07, 0.075, 0.07, 0.06, 0.045], segs=6, material=w, side=(0, 1, 0)))
    rnd = random.Random(3)
    nsl = 12
    sail = [(-yl * 0.93 + 2 * yl * 0.93 * i / nsl, my - 0.15, zsl + 0.17 * ((-1 + 2 * i / nsl) ** 2)) for i in range(nsl + 1)]
    srad = [0.06] + [rnd.uniform(0.13, 0.17) for _ in range(nsl - 1)] + [0.06]
    parts.append(_tube("sail", sail, srad, segs=8, material="linen", side=(0, 1, 0)))
    for i in range(1, nsl, 2):
        q = Vector(sail[i])
        parts.append(beam("gasket", q - Vector((0.03, 0, 0)), q + Vector((0.03, 0, 0)), 0.2, "rope", segments=6))
    parts.append(beam("parrel", (0, my - 0.2, zb - 0.1), (0, my - 0.2, zy + 0.1), 0.03, "rope", segments=4))
    top = Vector((0, my, 8.75))
    for xx in (-2.5, -1.3, 1.3, 2.5):
        parts.append(beam("lift", top, (xx, my - 0.14, zy + 0.12 * (xx / yl) ** 2 + 0.05), 0.014, "rope", segments=4))
    parts.append(beam("forestay", top, (0, -7.9, 3.1), 0.016, "rope", segments=4))
    parts.append(beam("backstay", top, (0, 7.8, 3.2), 0.016, "rope", segments=4))
    # wiosła sterowe na słupkach przy rufie
    ty = 5.3 / HL
    for sx in (-1, 1):
        px = sx * (hb(ty) - 0.24)
        parts.append(cylinder("steer_post", 0.07, 2.0, (px, 5.3, deck(ty) - 0.02), w, segments=6, radius_top=0.055))
        parts.append(box("crutch", (0.22, 0.12, 0.1), (px + sx * 0.05, 5.3, deck(ty) + 1.95), w))
        a = Vector((px + sx * 0.12, 4.75, 3.72))
        bnd = Vector((sx * 1.3, 7.6, -0.75))
        parts.append(_oar("steer_oar", a, bnd, blade=1.7, r=0.05, bw=0.24, side=(1, 0, 0)))
        parts.append(beam("tiller", a + (bnd - a).normalized() * 0.25, a + Vector((-sx * 0.25, -0.1, -0.75)), 0.03, w,
                          segments=5))
        parts.append(_torus("lash", 0.075, 0.02, (px + sx * 0.08, 5.3, deck(ty) + 1.88), "rope", seg_major=6,
                            seg_minor=3, rot=(60, 0, 0)))
    # wiosła złożone wzdłuż burt
    for sx in (-1, 1):
        for i in range(5):
            ya = -4.3 + i * 1.5
            ta, tb = ya / HL, (ya + 2.3) / HL
            a = Vector((sx * (hb(ta) - 0.2), ya, sheer(ta) + 0.5))
            bnd = Vector((sx * (hb(tb) + 0.3), ya + 2.3, 0.4))
            parts.append(_oar("oar", a, bnd, blade=0.8, r=0.03, bw=0.11, side=(0, 0, 1)))
    return parts


@piece("boat_skiff")
def boat_skiff():
    """Czółno z wiązek papirusu 5,0 × 1,0 m: trzy wiązki trzciny z powrosłami co ok. 0,6 m,
    zadarte spiczaste końce, w środku żerdź do odpychania. Linia wody z=0."""
    parts = []
    n = 16

    def zc(t):          # oś środkowej wiązki: płasko w środku, końce zadarte
        return -0.02 + 0.85 * max(0.0, abs(t) - 0.45) ** 1.8 / (0.55 ** 1.8) * (1.0 if t < 0 else 0.75)

    def taper(t):
        return max(0.0, 1 - abs(t) ** 2.4) ** 0.6

    ty = [-1 + 2 * i / n for i in range(n + 1)]
    for bx, r0, lift in ((0.0, 0.2, 0.0), (-0.3, 0.165, 0.13), (0.3, 0.165, 0.13)):
        pts, rad = [], []
        for t in ty:
            tp = taper(t)
            pts.append((bx * (tp ** 0.8), t * 2.49, zc(t) + lift * tp + (0.2 - r0) * 0.5 + r0 * tp * 0.35))
            rad.append(r0 * (0.14 + 0.86 * tp))
        parts.append(_tube("bundle", pts, rad, segs=7, material="reed", side=(1, 0, 0)))
        # powrosła
        for j in range(-3, 4):
            t = j * 0.6 / 2.49
            i0 = min(range(n + 1), key=lambda i: abs(ty[i] - t))
            tp = taper(t)
            c = Vector((bx * (tp ** 0.8), t * 2.49, zc(t) + lift * tp + (0.2 - r0) * 0.5 + r0 * tp * 0.35))
            tang = (Vector(pts[min(i0 + 1, n)]) - Vector(pts[max(i0 - 1, 0)])).normalized()
            rr = r0 * (0.14 + 0.86 * tp) + 0.012
            parts.append(beam("lashing", c - tang * 0.025, c + tang * 0.025, rr, "rope", segments=7))
    for t, zz in ((-0.93, zc(-0.93)), (0.93, zc(0.93))):
        c = Vector((0, t * 2.49, zz + 0.05))
        parts.append(beam("endtie", c - Vector((0, 0.03, 0)), c + Vector((0, 0.03, 0)), 0.1, "rope", segments=7))
    parts.append(beam("pole", (0.12, -1.9, 0.42), (-0.1, 2.05, 0.4), 0.025, "wood", segments=6))
    return parts


# --------------------------------------------------------------------------------------
#  Sprzęty kultowe i dary
# --------------------------------------------------------------------------------------

def _drape(name, x0, x1, y0, y1, ztop, zhem, material="linen", seed=0, wav=0.03, hem_mat=None, n=6,
           levels=4, hem_var=0.05):
    """Tkanina narzucona na prostopadłościan: zamknięta bryła o pofalowanych bokach i nierównym rąbku."""
    rnd = random.Random(seed)
    per = []
    for i in range(n):
        per.append((x0 + (x1 - x0) * i / n, y0))
    for i in range(n):
        per.append((x1, y0 + (y1 - y0) * i / n))
    for i in range(n):
        per.append((x1 - (x1 - x0) * i / n, y1))
    for i in range(n):
        per.append((x0, y1 - (y1 - y0) * i / n))
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    ph = [rnd.uniform(0, 6.28) for _ in per]
    hv = [rnd.uniform(-hem_var, hem_var) for _ in per]
    rings = []
    for lv in range(levels + 1):
        f = lv / levels
        ring = []
        for i, (x, y) in enumerate(per):
            dx, dy = x - cx, y - cy
            ln = math.hypot(dx, dy) or 1.0
            o = wav * f * (0.6 + 0.9 * math.sin(i * 2.1 + ph[i] * 0.3)) + 0.004
            z = ztop + (zhem + hv[i] * f - ztop) * f
            ring.append(Vector((x + dx / ln * o, y + dy / ln * o, z)))
        rings.append(ring)
    mats = [material, hem_mat or material]
    return _loft(name, rings[::-1], materials=mats, mat_fn=lambda k, i: 1 if k == 0 else 0, angle=60.0)


@piece("sacred_barque")
def sacred_barque():
    """Przenośna barka procesyjna Amona na podstawie: złocona łódź 4,6 m z głowami baranów w kołnierzach
    na dziobie i rufie, pośrodku naos 1,0 × 0,7 × 1,0 m na wpół okryty lnem; sanie z czterema drążkami
    4,6 m na wys. ok. 0,9 m, granitowy postument; wysokość ok. 2,6 m."""
    g = "gold"
    parts = []
    # postument i sanie z drążkami
    parts.append(_rect_loft("stand", [(0.4, 1.0, 0.0), (0.37, 0.97, 0.66)] + _cavetto(0.66, 0.37, 0.97, 0.18, 0.07)[1:],
                            "granite"))
    zt = 0.84
    for sx in (-1, 1):
        run = [(sx * 0.3, 1.3, zt + 0.05), (sx * 0.3, -1.05, zt + 0.05), (sx * 0.3, -1.3, zt + 0.09), (sx * 0.3, -1.45, zt + 0.2)]
        parts.append(_tube("runner", run, [(0.04, 0.05), (0.04, 0.05), (0.04, 0.045), (0.035, 0.035)], segs=4,
                           material="wood", p=6.0, smooth=False))
        for px in (0.52, 0.66):
            parts.append(beam("pole", (sx * px, -2.3, zt + 0.06), (sx * px, 2.3, zt + 0.06), 0.04, "wood", segments=8))
            for sy in (-1, 1):
                parts.append(beam("pole_cap", (sx * px, sy * 2.12, zt + 0.06), (sx * px, sy * 2.3, zt + 0.06), 0.047, g,
                                  segments=8))
    parts.append(box("platform", (1.42, 2.5, 0.06), (0, 0, zt + 0.1), "wood"))
    parts.append(box("cradle", (0.5, 1.5, 0.07), (0, 0, zt + 0.16), "wood", top_scale=(0.8, 0.95)))
    # kadłub
    HL = 1.9
    zk0 = zt + 0.2

    def hb(t):
        return 0.34 * max(0.0, 1 - abs(t) ** 2.4) ** 0.7 + 0.04

    def keel(t):
        return zk0 + 0.78 * abs(t) ** 2.6

    def sheer(t):
        return zk0 + 0.36 + 0.7 * abs(t) ** 3.0

    ns = 20
    rings = []
    for k in range(ns + 1):
        t = -1 + 2 * k / ns
        b, zk, zs = hb(t), keel(t), sheer(t)
        D = zs - zk
        port = [(-b, zs), (-b * 0.99, zs - min(0.07, D * 0.3))]
        for deg in (35, 58, 76):
            ph = math.radians(deg)
            port.append((-b * math.cos(ph) ** 0.6, zs - D * math.sin(ph) ** 0.85))
        ring = port + [(0.0, zk)] + [(-x, z) for x, z in reversed(port)]
        rings.append([Vector((x, t * HL, z)) for x, z in ring])
    npt = len(rings[0])
    parts.append(_loft("hull", rings, materials=[g, "paint_blue"],
                       mat_fn=lambda k, i: 1 if (0 <= k < ns and i in (0, npt - 2)) else 0, angle=40.0))
    # głowy baranów z kołnierzami (egidami) na obu końcach
    for sy, yaw in ((-1, 0.0), (1, 180.0)):
        ye, ze = sy * HL, sheer(1.0)
        parts.append(_tube("neck", [(0, ye - sy * 0.12, ze - 0.2), (0, ye + sy * 0.02, ze + 0.02), (0, ye + sy * 0.08, ze + 0.2)],
                           [0.06, 0.07, 0.075], segs=8, material=g))
        col = lathe("collar", [(0.0, -0.02), (0.25, -0.02), (0.27, 0.0), (0.25, 0.018), (0.0, 0.03)], segments=14,
                    material=g, cap_bottom=False, cap_top=False)
        ring = _torus("collar_band", 0.18, 0.03, (0, 0, 0.02), "paint_blue", seg_major=14, seg_minor=4, squash=0.4)
        ring2 = _torus("collar_band2", 0.085, 0.025, (0, 0, 0.026), "paint_red", seg_major=10, seg_minor=4, squash=0.4)
        M = _T(0, ye + sy * 0.07, ze + 0.02) @ _R(yaw, "Z") @ _R(62, "X")
        _xf([col, ring, ring2], M)
        parts += [col, ring, ring2]
        parts += _ram_head(0.36, (0, ye + sy * 0.2, ze + 0.3), g, yaw=yaw)
    # naos z gzymsem, drzwiczki, zasłona lniana na tylnej połowie
    zd = sheer(0.0)
    nb = [(0.35, 0.5, zd - 0.02), (0.335, 0.485, zd + 0.9)]
    prof = nb + _cavetto(zd + 0.9, 0.335, 0.485, 0.16, 0.07, torus=0.025)[1:] + [(0.3, 0.45, zd + 1.14)]
    naos = _rect_loft("naos", prof, g)
    _set_mat_where(naos, "paint_blue", lambda c, n: zd + 0.94 < c.z < zd + 1.04 and abs(n.z) < 0.9)
    parts.append(naos)
    parts.append(box("door", (0.4, 0.02, 0.62), (0, -0.5, zd + 0.1), "paint_blue"))
    parts.append(box("door_frame", (0.5, 0.012, 0.74), (0, -0.495, zd + 0.04), "wood_dark"))
    parts.append(_drape("veil", -0.36, 0.36, -0.08, 0.52, zd + 1.155, zd + 0.3, "linen", seed=4, wav=0.05, hem_var=0.09))
    # figurki na pokładzie i wiosła sterowe
    parts += _statuette(0.42, (0, -0.95, sheer(0.5) - 0.02), g)
    parts += _statuette(0.36, (0, 0.92, sheer(0.5) - 0.02), g)
    for sx in (-1, 1):
        parts.append(_oar("steer", (sx * 0.2, 1.2, sheer(0.63) + 0.42), (sx * 0.3, 1.62, sheer(0.85) - 0.45), blade=0.3,
                          r=0.014, bw=0.05, material=g))
        parts.append(beam("standard", (sx * 0.2, -1.25, sheer(0.66) - 0.03), (sx * 0.2, -1.25, sheer(0.66) + 0.5), 0.012, g,
                          segments=5))
        parts.append(_sphere("std_top", (0.05, 0.015, 0.06), (sx * 0.2, -1.25, sheer(0.66) + 0.53), g, segs=6, rings=4))
    return parts


@piece("shrine_portable")
def shrine_portable():
    """Zamknięta kapliczka przenośna (naos na saniach): złocona skrzynia 0,9 × 0,9 × 1,5 m o lekko
    pochylonych ścianach, wałek i gzyms, zamknięte dwuskrzydłowe drzwi od -Y, dwa drążki 3,2 m
    na wys. 0,5 m, czerwona tkanina z frędzlami; wysokość ok. 2,1 m."""
    g, w = "gold", "wood"
    parts = []
    for sx in (-1, 1):
        run = [(sx * 0.36, 0.72, 0.07), (sx * 0.36, -0.55, 0.07), (sx * 0.36, -0.75, 0.11), (sx * 0.36, -0.9, 0.24)]
        parts.append(_tube("runner", run, [(0.05, 0.07), (0.05, 0.07), (0.05, 0.06), (0.045, 0.045)], segs=4,
                           material=w, p=6.0, smooth=False))
        parts.append(beam("pole", (sx * 0.53, -1.6, 0.5), (sx * 0.53, 1.6, 0.5), 0.035, w, segments=8))
        for sy in (-1, 1):
            parts.append(beam("pole_cap", (sx * 0.53, sy * 1.45, 0.5), (sx * 0.53, sy * 1.6, 0.5), 0.042, g, segments=8))
            parts.append(box("bracket", (0.14, 0.07, 0.12), (sx * 0.5, sy * 0.3, 0.44), g))
    parts.append(box("platform", (1.0, 1.24, 0.1), (0, 0, 0.14), w))
    parts.append(box("plinth", (0.96, 0.96, 0.11), (0, 0, 0.24), g))
    z0 = 0.35
    prof = [(0.45, 0.45, z0), (0.42, 0.42, z0 + 1.42)] + _cavetto(z0 + 1.42, 0.42, 0.42, 0.2, 0.09, torus=0.035)[1:] \
        + [(0.47, 0.47, z0 + 1.72)]
    body = _rect_loft("body", prof, g)
    _set_mat_where(body, "paint_blue", lambda c, n: z0 + 1.5 < c.z < z0 + 1.63 and abs(n.z) < 0.9)
    parts.append(body)
    # drzwi dwuskrzydłowe (zamknięte), rygle
    yf = -0.44
    parts.append(box("door_frame", (0.72, 0.03, 1.22), (0, yf - 0.012, z0 + 0.1), w))
    for sx in (-1, 1):
        parts.append(box("door_leaf", (0.3, 0.03, 1.1), (sx * 0.16, yf - 0.03, z0 + 0.16), g))
        for zz in (0.62, 0.9):
            parts.append(box("bolt_staple", (0.05, 0.03, 0.04), (sx * 0.1, yf - 0.055, z0 + zz), "bronze"))
        parts.append(_sphere("knob", 0.03, (sx * 0.06, yf - 0.075, z0 + 0.76), g, segs=8, rings=4))
    for zz in (0.62, 0.9):
        parts.append(beam("bolt", (-0.17, yf - 0.065, z0 + zz + 0.02), (0.17, yf - 0.065, z0 + zz + 0.02), 0.012, "bronze",
                          segments=6))
    parts.append(box("door_gap", (0.012, 0.031, 1.1), (0, yf - 0.031, z0 + 0.16), "dark_void"))
    parts.append(_drape("cloth", -0.49, 0.49, -0.3, 0.49, z0 + 1.735, z0 + 1.2, "cloth_red", seed=9, wav=0.03,
                        hem_mat="paint_yellow", levels=5))
    return parts


@piece("chest_gifts")
def chest_gifts():
    """Otwarta skrzynia z darami 1,0 × 0,6 × 0,6 m (heban ze złotymi okuciami), wieko odchylone do tyłu,
    w środku złote naczynia, sztabki i bryłki lapis-lazuli."""
    wd, g = "wood_dark", "gold"
    parts = []
    zb, zt, t = 0.08, 0.52, 0.04
    parts.append(box("bottom", (1.0, 0.6, t), (0, 0, zb), wd))
    parts.append(box("front", (1.0, t, zt - zb), (0, -0.3 + t / 2, zb), wd))
    parts.append(box("back", (1.0, t, zt - zb), (0, 0.3 - t / 2, zb), wd))
    for sx in (-1, 1):
        parts.append(box("side", (t, 0.6, zt - zb), (sx * (0.5 - t / 2), 0, zb), wd))
        for sy in (-1, 1):
            parts.append(box("leg", (0.07, 0.07, zt + 0.005), (sx * 0.475, sy * 0.275, 0), wd))
            parts.append(box("leg_cap", (0.076, 0.076, 0.06), (sx * 0.475, sy * 0.275, 0), g))
            parts.append(box("corner", (0.078, 0.078, 0.05), (sx * 0.475, sy * 0.275, zt - 0.05), g))
    parts.append(box("band", (0.9, 0.012, 0.05), (0, -0.305, 0.3), g))
    parts.append(_sphere("knob", 0.028, (0, -0.325, 0.44), g, segs=8, rings=4))
    # wieko odchylone na zawiasach
    lid = [box("lid", (1.0, 0.6, 0.045), (0, -0.3, 0), wd), box("lid_band", (0.9, 0.5, 0.012), (0, -0.3, 0.045), g),
           _sphere("lid_knob", 0.028, (0, -0.57, 0.07), g, segs=8, rings=4)]
    _xf(lid, _T(0, 0.3, zt + 0.005) @ _R(-112, "X"))
    parts += lid
    # zawartość
    parts.append(box("fill", (0.92, 0.52, 0.02), (0, 0, 0.4), "linen"))
    rnd = random.Random(8)
    zf = 0.42
    for i, (x, y, r) in enumerate([(-0.3, -0.1, 0), (-0.3, 0.06, 0), (-0.27, -0.02, 1), (-0.1, 0.14, 0), (-0.12, 0.02, 0)]):
        z = zf + (0.05 if r else 0)
        parts.append(box("ingot", (0.17, 0.075, 0.05), (x, y, z), g, top_scale=(0.85, 0.7)))
        parts[-1].rotation_euler = (0, 0, rnd.uniform(-0.3, 0.3))
    parts.append(lathe("vase", [(0.03, 0), (0.06, 0.05), (0.075, 0.11), (0.045, 0.17), (0.03, 0.2), (0.05, 0.23), (0.0, 0.23)],
                       segments=10, material=g, cap_top=False))
    parts[-1].location = (0.3, 0.1, zf)
    parts.append(lathe("bowl", [(0.03, 0), (0.09, 0.04), (0.12, 0.1), (0.105, 0.1), (0.0, 0.05)], segments=10, material=g,
                       cap_top=False))
    parts[-1].location = (0.12, -0.1, zf)
    parts.append(lathe("cup", [(0.035, 0), (0.02, 0.03), (0.02, 0.07), (0.06, 0.15), (0.05, 0.15), (0.0, 0.09)], segments=8,
                       material=g, cap_top=False))
    parts[-1].location = (0.34, -0.12, zf)
    parts.append(_torus("ring", 0.06, 0.018, (0.08, 0.13, zf + 0.018), g, seg_major=10, seg_minor=4))
    for i, (x, y) in enumerate([(-0.02, -0.14), (0.05, -0.02), (-0.1, -0.16), (0.2, 0.02), (0.12, -0.08), (-0.38, 0.15)]):
        zz = zf + 0.03 + (0.1 if i == 4 else 0.0)
        parts.append(_ico("lapis", (0.05, 0.04, 0.035), (x, y, zz), "paint_blue", sub=1, noise=0.25, seed=i, smooth=False,
                          rot=(0, 0, i * 50)))
    return parts


@piece("gold_rings")
def gold_rings():
    """Trzcinowa taca Ø0,7 m ze stosem pierścieniowych sztab złota (9 pierścieni Ø ok. 0,18 m)."""
    parts = [lathe("tray", [(0.0, 0.0), (0.29, 0.0), (0.35, 0.065), (0.335, 0.075), (0.28, 0.03), (0.0, 0.03)],
                   segments=16, material="reed", cap_bottom=False, cap_top=False)]
    parts.append(_torus("rim", 0.342, 0.014, (0, 0, 0.07), "reed", seg_major=16, seg_minor=4))
    R, r = 0.068, 0.022
    lay = [(0, 0, 0.03 + r, 0, 0)]
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        lay.append((0.165 * math.cos(a), 0.165 * math.sin(a), 0.03 + r, 0, 0))
    lay += [(0.08, 0.05, 0.03 + 3 * r + 0.012, 14, 40), (-0.085, 0.03, 0.03 + 3 * r + 0.012, -16, 200),
            (0.0, -0.09, 0.03 + 3 * r + 0.014, 18, 300)]
    for x, y, z, tilt, az in lay:
        ring = _torus("ring", R, r, (0, 0, 0), "gold", seg_major=10, seg_minor=4)
        _xf([ring], _T(x, y, z) @ _R(az, "Z") @ _R(tilt, "X"))
        parts.append(ring)
    return parts


@piece("clay_tablet")
def clay_tablet():
    """Gliniana tabliczka klinowa w kształcie poduszeczki 0,11 × 0,03 × 0,15 m (wysokość w osi Z),
    początek układu w środku; na licu (-Y) rzędy drobnych klinów."""
    m = "clay_tablet"
    parts = [_bbox("tablet", (0.11, 0.03, 0.15), (0, 0, 0), m, bevel=0.0125, segs=2, base_at_loc=False)]
    bm = bmesh.new()
    y = -0.015
    for row in range(6):
        z = 0.052 - row * 0.02
        for col in range(5):
            x = -0.036 + col * 0.018 + (0.004 if row % 2 else 0)
            a = bm.verts.new((x - 0.005, y + 0.0005, z + 0.004))
            b = bm.verts.new((x - 0.005, y + 0.0005, z - 0.004))
            c = bm.verts.new((x + 0.007, y + 0.0005, z))
            d = bm.verts.new((x - 0.003, y - 0.0022, z))
            bm.faces.new((a, d, c))
            bm.faces.new((b, c, d))
            bm.faces.new((a, b, d))
    parts.append(_obj("wedges", bm, m, recalc=False))
    return parts


# --------------------------------------------------------------------------------------
#  Sprzęty codzienne
# --------------------------------------------------------------------------------------

def _lathe_m(name, profile, segments=12, materials=("pottery",), cap_bottom=True, cap_top=True, angle=40.0):
    """Bryła obrotowa z materiałami pasów: profile = [(r, z, indeks_materiału_pasa_powyżej), ...]."""
    rings = [[Vector((r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments), z))
              for i in range(segments)] for r, z, _ in profile]
    idx = [m for _, _, m in profile]
    return _loft(name, rings, materials=list(materials), cap_start=cap_bottom, cap_end=cap_top,
                 mat_fn=lambda k, i: idx[max(0, min(k, len(idx) - 1))], angle=angle)


@piece("jar_amphora")
def jar_amphora():
    """Amfora na wino 0,75 m z dwoma uchami, spiczaste dno w trzcinowym pierścieniu, zatyczka z mułu."""
    body = lathe("body", [(0.0, 0.0), (0.04, 0.025), (0.095, 0.13), (0.14, 0.28), (0.152, 0.4), (0.138, 0.5),
                          (0.09, 0.57), (0.052, 0.6), (0.048, 0.66), (0.06, 0.685)], segments=10, material="pottery",
                 cap_bottom=False, cap_top=True)
    parts = [body]
    parts.append(lathe("stopper", [(0.062, 0.675), (0.064, 0.695), (0.035, 0.745), (0.0, 0.75)], segments=10,
                       material="mudbrick", cap_top=False))
    for sx in (-1, 1):
        h = [(sx * 0.13, 0, 0.5), (sx * 0.165, 0, 0.56), (sx * 0.15, 0, 0.63), (sx * 0.1, 0, 0.655), (sx * 0.045, 0, 0.64)]
        parts.append(_tube("handle", h, 0.016, segs=4, material="pottery", side=(0, 1, 0)))
    parts.append(_torus("stand", 0.105, 0.04, (0, 0, 0.04), "reed", seg_major=10, seg_minor=4))
    return parts


@piece("jar_storage")
def jar_storage():
    """Duży jajowaty dzban zasobowy 0,9 m, Ø0,6 m, z błękitnym malowanym pasem (ceramika z Malkaty)."""
    prof = [(0.11, 0.0, 0), (0.2, 0.09, 0), (0.275, 0.26, 0), (0.3, 0.43, 0), (0.295, 0.5, 1), (0.262, 0.64, 0),
            (0.235, 0.7, 1), (0.2, 0.75, 0), (0.135, 0.8, 0), (0.125, 0.85, 1), (0.132, 0.875, 0), (0.155, 0.9, 0),
            (0.125, 0.9, 0), (0.1, 0.83, 0)]
    return [_lathe_m("jar", prof, 12, ("pottery", "paint_blue"))]


@piece("basket_fruit")
def basket_fruit():
    """Kosz zwijany Ø0,55 × 0,3 m (trzcina) z kopcem fig, daktyli i bochenków."""
    prof = [(0.17, 0.0)]
    for i in range(1, 6):
        z = i * 0.04
        r = 0.17 + 0.105 * (i / 5) ** 0.7
        prof += [(r + 0.004, z - 0.02), (r - 0.003, z)]
    prof += [(0.275, 0.215), (0.262, 0.215)]
    parts = [lathe("basket", prof, segments=10, material="reed", cap_top=False)]
    parts.append(lathe("heap", [(0.264, 0.205), (0.2, 0.245), (0.1, 0.265), (0.0, 0.27)], segments=10, material="food",
                       cap_bottom=False, cap_top=False))
    rnd = random.Random(2)
    for i in range(7):
        a = 2 * math.pi * i / 7 + rnd.uniform(-0.2, 0.2)
        rr = 0.17 if i % 2 == 0 else 0.1
        parts.append(_ico("fig", (0.045, 0.045, 0.04), (rr * math.cos(a), rr * math.sin(a), 0.255 + (0.17 - rr) * 0.3),
                          "food", sub=1, noise=0.08, seed=i))
    parts.append(_sphere("loaf", (0.085, 0.085, 0.04), (0.02, -0.01, 0.285), "food", segs=8, rings=4))
    return parts


def _lotus(p0, p1, scale=1.0):
    """Kwiat lotosu na łodydze od p0 do p1 (kielich na końcu p1)."""
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0).normalized()
    q = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    parts = [beam("stem", p0, p1, 0.006 * scale, "papyrus_green", segments=4)]
    cup = lathe("petals", [(0.008, 0.0), (0.03, 0.035), (0.042, 0.085), (0.02, 0.07), (0.0, 0.05)], segments=6,
                material="paint_blue", cap_bottom=False, cap_top=False, lobes=3, lobe_depth=0.3)
    heart = _sphere("heart", (0.02, 0.02, 0.03), (0, 0, 0.065), "paint_white", segs=6, rings=4)
    _xf([cup, heart], Matrix.Translation(p1) @ q @ _S(scale))
    return parts + [cup, heart]


@piece("offering_table")
def offering_table():
    """Kamienny stół ofiarny 1,4 × 0,8 × 0,9 m (wapień, gzyms) z chlebami okrągłymi i stożkowymi,
    dzbanami, pękiem lotosów i kaczką."""
    prof = [(0.6, 0.31, 0.0), (0.585, 0.295, 0.7)] + _cavetto(0.7, 0.585, 0.295, 0.17, 0.115, torus=0.02)[1:]
    parts = [_rect_loft("table", prof, "limestone")]
    zt = prof[-1][2]
    f = "food"
    for x, y, z, r in [(-0.5, 0.12, 0, 0.12), (-0.42, -0.1, 0, 0.11), (-0.47, 0.03, 0.045, 0.1), (-0.2, 0.2, 0, 0.1)]:
        parts.append(_sphere("loaf", (r, r, 0.04), (x, y, zt + 0.03 + z), f, segs=8, rings=4))
    for x, y, h in [(-0.22, -0.02, 0.24), (-0.08, 0.12, 0.2), (-0.1, -0.16, 0.2)]:
        parts.append(lathe("cone_loaf", [(0.07, 0.0), (0.055, h * 0.5), (0.02, h * 0.92), (0.0, h)], segments=8, material=f,
                           cap_top=False))
        parts[-1].location = (x, y, zt)
    jar = [(0.035, 0.0), (0.075, 0.07), (0.085, 0.15), (0.05, 0.22), (0.04, 0.26), (0.055, 0.28), (0.0, 0.27)]
    for x, y, sc in [(0.52, 0.18, 1.0), (0.36, 0.2, 0.8)]:
        j = lathe("jar", jar, segments=8, material="pottery", cap_top=False)
        _xf([j], _T(x, y, zt) @ _S(sc))
        parts.append(j)
    tall = lathe("hes", [(0.035, 0.0), (0.025, 0.04), (0.05, 0.2), (0.06, 0.3), (0.03, 0.36), (0.025, 0.4), (0.05, 0.43),
                         (0.0, 0.42)], segments=8, material="pottery", cap_top=False)
    tall.location = (0.56, -0.12, zt)
    parts.append(tall)
    # pęk lotosów leżący na blacie, kwiaty zwieszone ku przodowi
    for i, (dx, dz) in enumerate([(-0.06, 0.0), (0.0, 0.012), (0.06, 0.0)]):
        parts += _lotus((0.3 + dx * 0.3, 0.28, zt + 0.012 + dz), (0.3 + dx * 2.2, -0.36, zt + 0.02 + dz))
    parts.append(_torus("tie", 0.022, 0.006, (0.3, 0.1, zt + 0.014), "rope", seg_major=6, seg_minor=3, rot=(90, 0, 0)))
    # kaczka oprawiona
    parts.append(_sphere("duck", (0.085, 0.14, 0.07), (0.08, -0.18, zt + 0.065), f, segs=8, rings=5))
    parts.append(_tube("duck_neck", [(0.08, -0.3, zt + 0.07), (0.09, -0.37, zt + 0.06), (0.14, -0.39, zt + 0.035),
                                     (0.19, -0.36, zt + 0.03)], [0.028, 0.02, 0.018, 0.026], segs=5, material=f))
    for sx in (-1, 1):
        parts.append(_sphere("duck_leg", (0.03, 0.06, 0.03), (0.08 + sx * 0.07, -0.08, zt + 0.07), f, segs=6, rings=4))
    return parts


@piece("brazier")
def brazier():
    """Brązowa misa Ø0,6 m na wysokim trójnogu, razem 1,2 m, z kopcem żaru i płomieniami."""
    b = "bronze"
    parts = [lathe("bowl", [(0.0, 0.9), (0.08, 0.905), (0.2, 0.95), (0.285, 1.03), (0.3, 1.085), (0.28, 1.085),
                            (0.26, 1.04), (0.0, 1.03)], segments=14, material=b, cap_bottom=False, cap_top=False)]
    parts.append(_torus("collar", 0.1, 0.02, (0, 0, 0.9), b, seg_major=10, seg_minor=4))
    parts.append(_torus("brace", 0.215, 0.014, (0, 0, 0.4), b, seg_major=12, seg_minor=4))
    for i in range(3):
        a = 2 * math.pi * i / 3 + math.pi / 2
        c, sn = math.cos(a), math.sin(a)
        parts.append(_tube("leg", [(0.09 * c, 0.09 * sn, 0.91), (0.14 * c, 0.14 * sn, 0.7), (0.22 * c, 0.22 * sn, 0.38),
                                   (0.29 * c, 0.29 * sn, 0.05), (0.33 * c, 0.33 * sn, 0.0)],
                           [0.02, 0.018, 0.018, 0.02, 0.028], segs=5, material=b))
    parts.append(lathe("embers", [(0.262, 1.035), (0.21, 1.085), (0.12, 1.12), (0.0, 1.13)], segments=10, material="fire",
                       cap_bottom=False, cap_top=False))
    rnd = random.Random(4)
    for i, (x, y, h) in enumerate([(0.0, 0.0, 0.1), (0.1, 0.05, 0.07), (-0.09, 0.06, 0.08), (0.02, -0.11, 0.07),
                                   (-0.06, -0.08, 0.06)]):
        z0 = 1.1 - 0.12 * math.hypot(x, y)
        fl = lathe("flame", [(0.045, 0.0), (0.035, h * 0.45), (0.0, h)], segments=5, material="fire", cap_top=False)
        fl.location = (x, y, z0 if i else 1.2 - h)
        parts.append(fl)
    return parts


@piece("stone_sledge")
def stone_sledge():
    """Sanie transportowe 3,6 m (dwie płozy z zadartymi dziobami, poprzeczki) z blokiem piaskowca
    2,4 × 1,2 × 1,1 m obwiązanym linami; liny holownicze leżą na ziemi ku -Y."""
    w = "wood"
    parts = []
    for sx in (-1, 1):
        run = [(sx * 0.5, 1.8, 0.1), (sx * 0.5, -1.2, 0.1), (sx * 0.5, -1.5, 0.13), (sx * 0.5, -1.7, 0.22), (sx * 0.5, -1.8, 0.36)]
        parts.append(_tube("runner", run, [(0.09, 0.1), (0.09, 0.1), (0.09, 0.095), (0.085, 0.08), (0.07, 0.06)], segs=4,
                           material=w, p=6.0, smooth=False))
        tow = _spline([(sx * 0.5, -1.72, 0.3), (sx * 0.47, -2.05, 0.06), (sx * 0.3, -2.7, 0.03), (sx * 0.42, -3.5, 0.03),
                       (sx * 0.25, -4.3, 0.03)], 10)
        parts.append(_tube("tow_rope", tow, 0.028, segs=5, material="rope"))
        parts.append(_torus("tow_knot", 0.09, 0.03, (sx * 0.5, -1.72, 0.3), "rope", seg_major=8, seg_minor=4, rot=(0, 90, 0)))
    for y in (-1.15, -0.5, 0.15, 0.8, 1.45):
        parts.append(box("cross", (1.3, 0.16, 0.1), (0, y, 0.2), w))
    # blok o lekko nierównych ścianach
    rnd = random.Random(12)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=2, use_grid_fill=True)
    for v in bm.verts:
        v.co.x = v.co.x * 1.2 + rnd.uniform(-0.02, 0.02)
        v.co.y = v.co.y * 2.4 + 0.15 + rnd.uniform(-0.025, 0.025)
        v.co.z = (v.co.z + 0.5) * 1.1 + 0.3 + (rnd.uniform(-0.02, 0.02) if v.co.z > -0.4 else 0.0)
    parts.append(_obj("block", bm, "sandstone", smooth=False))
    for y in (-0.55, 0.85):
        x, z0, z1, r = 0.635, 0.27, 1.43, 0.026
        loop = [(-x, y, z0), (x, y, z0), (x, y, z1), (-x, y, z1)]
        for i in range(4):
            parts.append(beam("lash", loop[i], loop[(i + 1) % 4], r, "rope", segments=5))
            parts.append(_sphere("lash_c", r * 1.15, loop[i], "rope", segs=5, rings=3))
        parts.append(_sphere("knot", (0.06, 0.06, 0.045), (0.2, y, z1 + 0.01), "rope", segs=6, rings=4))
    return parts


# --------------------------------------------------------------------------------------
#  Przedmioty trzymane w ręku (origin = punkt chwytu, oś przedmiotu = +Z)
# --------------------------------------------------------------------------------------

@piece("fan_ostrich")
def fan_ostrich():
    """Wachlarz ceremonialny na drzewcu 2,2 m: złota palmeta z 9 strusimi piórami (Ø ok. 0,8 m).
    Chwyt 0,8 m od dolnego końca."""
    zb, ztop = -0.8, 1.4
    parts = [cylinder("pole", 0.017, ztop - zb, (0, 0, zb), "wood_dark", segments=8, radius_top=0.015)]
    for z0, h in ((zb, 0.1), (-0.12, 0.05), (0.6, 0.05), (1.18, 0.14)):
        parts.append(cylinder("band", 0.021, h, (0, 0, z0), "gold", segments=8))
    parts.append(lathe("umbel", [(0.02, 1.3), (0.03, 1.36), (0.07, 1.41), (0.0, 1.41)], segments=8, material="gold",
                       cap_bottom=False, cap_top=False))
    zc = 1.4
    outline = [(0.14 * math.cos(math.pi * i / 10), zc + 0.14 * math.sin(math.pi * i / 10)) for i in range(11)]
    parts.append(_prism("palmette", outline, -0.014, 0.014, "gold"))
    bm = bmesh.new()
    n = 9
    for k in range(n):
        ang = math.radians(-84 + 168 * k / (n - 1))
        d = Vector((math.sin(ang), 0, math.cos(ang)))
        sdv = Vector((math.cos(ang), 0, -math.sin(ang)))
        curl = 0.035 * (1 if k % 2 else -1)
        fs = [0.0, 0.25, 0.5, 0.75, 0.92, 1.0]
        ws = [0.012, 0.045, 0.062, 0.066, 0.045, 0.0]
        base = Vector((0, 0, zc)) + d * 0.11
        L = 0.31
        rows = []
        for f_, w_ in zip(fs, ws):
            c = base + d * (L * f_) + Vector((0, curl * f_ ** 2.5, 0))
            rows.append((bm.verts.new(c - sdv * w_ + Vector((0, 0.012 * (w_ / 0.066), 0))), bm.verts.new(c),
                         bm.verts.new(c + sdv * w_ + Vector((0, 0.012 * (w_ / 0.066), 0)))))
        for a, b in zip(rows[:-1], rows[1:]):
            bm.faces.new((a[0], a[1], b[1], b[0]))
            bm.faces.new((a[1], a[2], b[2], b[1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-6)
    parts.append(_obj("feathers", bm, "feather", smooth=True, two_sided=True, thick=0.004, angle=80.0))
    return parts


@piece("spear")
def spear():
    """Włócznia 2,1 m: drewniane drzewce, brązowy liściasty grot. Chwyt 0,9 m od tylca."""
    parts = [cylinder("shaft", 0.014, 1.84, (0, 0, -0.9), "wood", segments=6, radius_top=0.012)]
    parts.append(cylinder("socket", 0.016, 0.1, (0, 0, 0.88), "bronze", segments=6, radius_top=0.011))
    pts = [(0, 0, 0.95), (0, 0, 1.0), (0, 0, 1.06), (0, 0, 1.14), (0, 0, 1.2)]
    rad = [(0.01, 0.01), (0.03, 0.007), (0.034, 0.006), (0.02, 0.004), (0.001, 0.001)]
    parts.append(_tube("blade", pts, rad, segs=4, material="bronze", smooth=False))
    return parts


@piece("shield")
def shield():
    """Tarcza piechoty 0,9 × 0,55 × 0,04 m: płaski dół, łukowy szczyt, lico ze skóry bydlęcej w łaty
    (ku -Y), spód drewniany z uchwytem. Origin w uchwycie."""
    outline = [(-0.25, -0.45), (0.25, -0.45), (0.275, 0.15)]
    for i in range(1, 12):
        a = math.pi * i / 12
        outline.append((0.275 * math.cos(a), 0.15 + 0.3 * math.sin(a)))
    outline.append((-0.275, 0.15))
    yf, yb = -0.07, -0.03
    parts = [_prism("shield", outline, yf, yb, materials=["hide", "wood", "wood_dark"], front=0, back=1, side=2)]
    rnd = random.Random(6)
    for i, (cx, cz, r, m) in enumerate([(-0.1, 0.22, 0.09, "paint_black"), (0.12, 0.0, 0.11, "paint_black"),
                                        (-0.11, -0.2, 0.08, "wood_dark"), (0.1, -0.32, 0.06, "paint_black"),
                                        (0.08, 0.33, 0.05, "wood_dark")]):
        blot = [(cx + r * rnd.uniform(0.6, 1.25) * math.cos(2 * math.pi * k / 7), cz + r * rnd.uniform(0.6, 1.25) * math.sin(2 * math.pi * k / 7))
                for k in range(7)]
        parts.append(_prism("blotch", blot, yf - 0.003, yf + 0.001, m))
    parts.append(beam("grip", (-0.1, 0, 0), (0.1, 0, 0), 0.014, "wood", segments=6))
    for sx in (-1, 1):
        parts.append(box("grip_mount", (0.03, 0.04, 0.05), (sx * 0.1, -0.012, -0.025), "wood"))
    parts.append(box("spine", (0.05, 0.012, 0.8), (0, yb + 0.004, -0.42), "wood"))
    return parts


@piece("staff")
def staff():
    """Laska urzędnika 1,6 m z ciemnego drewna ze złotym okuciem u góry. Chwyt 1,0 m od dołu."""
    parts = [cylinder("staff", 0.013, 1.5, (0, 0, -1.0), "wood_dark", segments=8, radius_top=0.016)]
    parts.append(lathe("ferrule", [(0.0175, 0.46), (0.0185, 0.52), (0.024, 0.56), (0.026, 0.585), (0.016, 0.6),
                                   (0.0, 0.6)], segments=8, material="gold", cap_top=False))
    parts.append(cylinder("ring", 0.019, 0.015, (0, 0, 0.4), "gold", segments=8))
    return parts


@piece("scribe_palette")
def scribe_palette():
    """Paleta pisarska 0,30 × 0,06 × 0,012 m (oś długa = Z): dwa kałamarze (czarny i czerwony),
    żłobek z dwoma trzcinowymi pisakami; lico ku -Y. Origin w środku."""
    parts = [box("board", (0.06, 0.012, 0.30), (0, 0, 0), "wood", base_at_loc=False)]
    yf = -0.006
    for z, m in ((0.115, "paint_black"), (0.075, "paint_red")):
        ring = lathe("well_rim", [(0.0185, 0.0), (0.0185, 0.0018), (0.0, 0.0018)], segments=10, material="wood_dark",
                     cap_bottom=False, cap_top=False)
        ink = lathe("ink", [(0.015, 0.0), (0.015, 0.0026), (0.0, 0.0026)], segments=10, material=m, cap_bottom=False,
                    cap_top=False)
        _xf([ring, ink], _T(0, yf, z) @ _R(90, "X"))
        parts += [ring, ink]
    parts.append(box("slot", (0.018, 0.0015, 0.17), (0, yf - 0.0005, -0.045), "wood_dark", base_at_loc=False))
    for dx, zt in ((-0.004, 0.035), (0.004, 0.02)):
        parts.append(beam("pen", (dx, yf - 0.003, -0.128), (dx, yf - 0.003, zt), 0.0028, "reed", segments=5))
    return parts
