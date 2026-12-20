"""Biblioteka części postaci ludzkich (Egipt, XVIII dynastia) — siatki proceduralne w bpy.

Każda część jest modelowana WZGLĘDEM WĘZŁA STAWU, na którym wisi w scripts/world/puppet.gd
(początek układu = węzeł stawu). Konwencja: Blender Z w górę, metry, postać patrzy w +Y,
+X to PRAWA ręka postaci (po eksporcie glTF: przód = -Z w Godot, jak oczekuje puppet.gd).

Rejestr PARTS: nazwa -> (funkcja budująca, węzeł, limit trójkątów). Funkcja zwraca obiekt
o tej samej nazwie, z siatką wyrażoną w układzie stawu (transformacja = jedność).

Materiały są podmieniane w Godot PO NAZWIE (skin, garment, hair, gold ...) — patrz PEOPLE_PALETTE.
Budowanie i eksport: tools/blender/build_people.py.
"""
import math

import bpy  # musi być przed bmesh/mathutils (moduł bpy z pip)
import bmesh
from mathutils import Vector

PI = math.pi

# nazwa: (kolor poglądowy RGB, szorstkość, metaliczność)
PEOPLE_PALETTE = {
    "skin":          ((0.60, 0.40, 0.27), 0.75, 0.0),
    "garment":       ((0.94, 0.92, 0.85), 0.90, 0.0),
    "garment_shade": ((0.80, 0.77, 0.69), 0.90, 0.0),
    "trim1":         ((0.14, 0.28, 0.58), 0.85, 0.0),
    "trim2":         ((0.66, 0.16, 0.12), 0.85, 0.0),
    "hair":          ((0.05, 0.045, 0.04), 0.60, 0.0),
    "gold":          ((0.95, 0.72, 0.22), 0.30, 1.0),
    "eye_white":     ((0.95, 0.94, 0.90), 0.40, 0.0),
    "eye_dark":      ((0.03, 0.03, 0.03), 0.40, 0.0),
    "lips":          ((0.47, 0.26, 0.19), 0.60, 0.0),
    "sandal":        ((0.50, 0.38, 0.20), 0.85, 0.0),
    "linen":         ((0.93, 0.90, 0.82), 0.95, 0.0),
    "collar_a":      ((0.12, 0.30, 0.64), 0.50, 0.0),
    "collar_b":      ((0.14, 0.58, 0.54), 0.50, 0.0),
    "crown_blue":    ((0.10, 0.25, 0.62), 0.45, 0.0),
    "crown_red":     ((0.80, 0.22, 0.10), 0.50, 0.0),
    "stripe_a":      ((0.92, 0.75, 0.28), 0.40, 0.6),
    "stripe_b":      ((0.14, 0.26, 0.58), 0.60, 0.0),
}

PARTS = {}          # nazwa -> (funkcja, węzeł, limit trójkątów)


def part(name, joint, budget):
    def deco(fn):
        PARTS[name] = (fn, joint, budget)
        return fn
    return deco


def pmat(name):
    if name not in PEOPLE_PALETTE:
        raise KeyError("Materiał spoza palety postaci: %s" % name)
    m = bpy.data.materials.get(name)
    if m:
        return m
    color, rough, metal = PEOPLE_PALETTE[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    m.diffuse_color = (*color, 1.0)
    return m


# --------------------------------------------------------------------------------------
#  Matematyka pomocnicza
# --------------------------------------------------------------------------------------
def G(u):
    return math.exp(-u * u)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def smooth(a, b, x):
    t = clamp((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def deg(a):
    return math.radians(a)


def wrap_pi(a):
    """Kąt do przedziału (-pi, pi]."""
    while a > PI:
        a -= 2 * PI
    while a <= -PI:
        a += 2 * PI
    return a


def full_phis(half_deg):
    """Z listy kątów 0..180 (stopnie, przód = 0) robi pełny obwód: przód -> prawa (+X) -> tył -> lewa."""
    h = [math.radians(a) for a in half_deg]
    return h + [2 * PI - a for a in reversed(h[1:-1])]


def uniform_phis(n):
    return [2 * PI * i / n for i in range(n)]


def interp_keys(keys, z):
    """Interpolacja Hermite'a (z ograniczeniem przestrzeleń) wierszy (z, p1, p2, ...) posortowanych po z."""
    if z <= keys[0][0]:
        return keys[0][1:]
    if z >= keys[-1][0]:
        return keys[-1][1:]
    i = 0
    while keys[i + 1][0] <= z:
        i += 1
    z0, z1 = keys[i][0], keys[i + 1][0]
    h = z1 - z0
    t = (z - z0) / h
    t2, t3 = t * t, t * t * t
    out = []
    for k in range(1, len(keys[0])):
        p0, p1 = keys[i][k], keys[i + 1][k]
        d = (p1 - p0) / h

        def slope(j):
            if j == 0:
                return (keys[1][k] - keys[0][k]) / (keys[1][0] - keys[0][0])
            if j == len(keys) - 1:
                return (keys[j][k] - keys[j - 1][k]) / (keys[j][0] - keys[j - 1][0])
            return (keys[j + 1][k] - keys[j - 1][k]) / (keys[j + 1][0] - keys[j - 1][0])
        m0, m1 = slope(i), slope(i + 1)
        if d == 0.0:
            m0 = m1 = 0.0
        else:
            m0 = 0.0 if m0 * d < 0 else math.copysign(min(abs(m0), 3 * abs(d)), d)
            m1 = 0.0 if m1 * d < 0 else math.copysign(min(abs(m1), 3 * abs(d)), d)
        out.append((2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * h * m0
                   + (-2 * t3 + 3 * t2) * p1 + (t3 - t2) * h * m1)
    return tuple(out)


class Surf:
    """Powierzchnia „pierścieniowa": na każdej wysokości z przekrój to superelipsa
    (półszerokość w, przód yf, tył yb, środek y0, wykładnik n), parametry interpolowane po z.
    P(phi, z) — punkt; phi = kąt biegunowy wokół (0, y0), 0 = przód (+Y), rośnie w stronę +X.
    feature(p, phi) -> Vector — dodatkowe przemieszczenie (rysy twarzy, mięśnie)."""

    def __init__(self, keys, feature=None):
        self.keys = sorted(keys)
        self.feature = feature
        self.zmin = self.keys[0][0]
        self.zmax = self.keys[-1][0]

    def ring(self, z):
        return interp_keys(self.keys, z)

    def base(self, phi, z):
        w, yf, yb, y0, n = self.ring(z)
        s, c = math.sin(phi), math.cos(phi)
        b = (yf - y0) if c >= 0 else (y0 - yb)
        w = max(w, 1e-5)
        b = max(b, 1e-5)
        r = ((abs(s) / w) ** n + (abs(c) / b) ** n) ** (-1.0 / n)
        return Vector((r * s, y0 + r * c, z))

    def P(self, phi, z, off=0.0):
        p = self.base(phi, z)
        if self.feature:
            p = p + self.feature(p, phi)
        if off:
            p = p + self.N(phi, z) * off
        return p

    def P0(self, phi, z):
        p = self.base(phi, z)
        if self.feature:
            p = p + self.feature(p, phi)
        return p

    def N(self, phi, z):
        a = self.P0(phi + 0.03, z) - self.P0(phi - 0.03, z)
        b = self.P0(phi, z + 0.002) - self.P0(phi, z - 0.002)
        n = b.cross(a)
        if n.length < 1e-12:
            return Vector((math.sin(phi), math.cos(phi), 0.0))
        return n.normalized()

    def phi_at_x(self, x, z, back=False):
        """Kąt phi, przy którym punkt powierzchni na wysokości z ma współrzędną x (przód albo tył)."""
        ax = abs(x)
        lo, hi = (0.0, PI / 2) if not back else (PI, PI / 2)
        for _ in range(32):
            mid = 0.5 * (lo + hi)
            if self.P0(mid, z).x < ax:
                lo = mid
            else:
                hi = mid
        phi = 0.5 * (lo + hi)
        return phi if x >= 0 else -phi

    def at_x(self, x, z, off=0.0, back=False):
        return self.P(self.phi_at_x(x, z, back), z, off)


# --------------------------------------------------------------------------------------
#  Budowniczy siatek
# --------------------------------------------------------------------------------------
class MB:
    """Budowniczy siatki na bmesh. Konwencja siatek (grid): wiersze od dołu do góry, kolumny
    zgodnie z ruchem wskazówek zegara patrząc z góry (phi rosnące) => normalne na zewnątrz."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mats = []

    def mi(self, name):
        if name not in self.mats:
            if name not in PEOPLE_PALETTE:
                raise KeyError(name)
            self.mats.append(name)
        return self.mats.index(name)

    def v(self, p):
        return self.bm.verts.new(p)

    def f(self, vs, mat):
        clean = []
        for v in vs:
            if not clean or v is not clean[-1]:
                clean.append(v)
        if len(clean) > 1 and clean[0] is clean[-1]:
            clean.pop()
        if len(set(clean)) < 3:
            return None
        try:
            face = self.bm.faces.new(clean)
        except ValueError:
            return None
        face.material_index = self.mi(mat)
        face.smooth = True
        return face

    def fo(self, vs, mat, ref_dir=None, ref_point=None):
        """Ściana zorientowana: normalna zgodna z ref_dir albo skierowana od ref_point."""
        n = Vector((0, 0, 0))
        cen = Vector((0, 0, 0))
        k = len(vs)
        for i in range(k):
            a, b = vs[i].co, vs[(i + 1) % k].co
            n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
            cen += a
        cen /= k
        d = ref_dir if ref_dir is not None else (cen - ref_point)
        if n.dot(d) < 0:
            vs = list(reversed(vs))
        return self.f(vs, mat)

    def rows(self, pts_rows):
        return [[self.v(p) for p in row] for row in pts_rows]

    def grid(self, vr, mat, closed=True, flip=False, mask=None, matfn=None):
        faces = []
        for r in range(len(vr) - 1):
            a, b = vr[r], vr[r + 1]
            n = len(a)
            for c in range(n if closed else n - 1):
                d = (c + 1) % n
                if mask and not mask(r, c):
                    continue
                vs = [a[c], b[c], b[d], a[d]]
                if flip:
                    vs.reverse()
                face = self.f(vs, matfn(r, c) if matfn else mat)
                if face:
                    faces.append(face)
        return faces

    def cap(self, ring, mat, up=True, centre=None):
        """Wachlarz zamykający pierścień (kolumny zgodnie z zegarem z góry). up=True: normalna w górę."""
        n = len(ring)
        if centre is None:
            c = Vector((0, 0, 0))
            for v in ring:
                c += v.co
            centre = c / n
        cv = self.v(centre)
        faces = []
        for i in range(n):
            j = (i + 1) % n
            vs = [ring[j], ring[i], cv] if up else [ring[i], ring[j], cv]
            face = self.f(vs, mat)
            if face:
                faces.append(face)
        return faces

    def skirt(self, faces, move, mat, select=None):
        """Dla brzegowych krawędzi podanych ścian dobudowuje „falbankę" do punktów move(vert)
        (np. w głąb głowy / do powierzchni ciała), z zachowaniem orientacji sąsiada."""
        edges = []
        seen = set()
        for face in faces:
            for e in face.edges:
                if e not in seen and e.is_boundary and (select is None or select(e)):
                    seen.add(e)
                    edges.append(e)
        new = {}
        for e in edges:
            for v in e.verts:
                if v not in new:
                    new[v] = self.v(move(v))
        out = []
        for e in edges:
            face = e.link_faces[0]
            v1 = v2 = None
            for l in face.loops:
                if l.edge == e:
                    v1, v2 = l.vert, l.link_loop_next.vert
                    break
            nf = self.f([v2, v1, new[v1], new[v2]], mat)
            if nf:
                out.append(nf)
        return out

    def loft(self, rings, mat, cap0=True, cap1=True, matfn=None, c0=None, c1=None):
        """Zamknięta bryła z listy pierścieni punktów (ta sama liczba punktów w każdym).
        Orientację poprawia fix_normals (bryła zamknięta)."""
        vr = self.rows(rings)
        faces = self.grid(vr, mat, matfn=matfn)
        if cap0:
            faces += self.cap(vr[0], mat if not matfn else matfn(0, 0), up=False, centre=c0)
        if cap1:
            faces += self.cap(vr[-1], mat if not matfn else matfn(len(vr) - 2, 0), up=True, centre=c1)
        return vr, faces

    def tube(self, path, radii, segs, mat, ref=Vector((1, 0, 0)), square=1.0, matfn=None, caps=True):
        """Rura wzdłuż ścieżki. radii[i] = (ra, rb): ra wzdłuż osi A (ref zrzutowany prostopadle
        do stycznej), rb wzdłuż B = T x A. square<1 => przekrój bardziej prostokątny."""
        path = [Vector(p) for p in path]
        rings = []
        for i, p in enumerate(path):
            t = (path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]).normalized()
            a = ref - t * ref.dot(t)
            if a.length < 1e-6:
                a = Vector((0, 1, 0)) - t * t.y
            a.normalize()
            b = t.cross(a)
            r = radii[i]
            ra, rb = (r, r) if isinstance(r, (int, float)) else r
            ring = []
            for k in range(segs):
                ang = 2 * PI * (k + 0.5) / segs
                ca, sa = math.cos(ang), math.sin(ang)
                ca = math.copysign(abs(ca) ** square, ca)
                sa = math.copysign(abs(sa) ** square, sa)
                ring.append(p + a * (ra * ca) + b * (rb * sa))
            rings.append(ring)
        return self.loft(rings, mat, cap0=caps, cap1=caps, matfn=matfn)

    def ellipsoid(self, centre, radii, mat, segs=8, rings=5):
        centre = Vector(centre)
        rr = []
        for i in range(1, rings):
            th = PI * i / rings
            z = -math.cos(th)
            s = math.sin(th)
            rr.append([centre + Vector((radii[0] * s * math.sin(2 * PI * k / segs),
                                        radii[1] * s * math.cos(2 * PI * k / segs),
                                        radii[2] * z)) for k in range(segs)])
        return self.loft(rr, mat, c0=centre - Vector((0, 0, radii[2])), c1=centre + Vector((0, 0, radii[2])))

    def finish(self, name, sharp=50.0):
        fix_normals(self.bm)
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        self.bm.free()
        for m in self.mats:
            me.materials.append(pmat(m))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        for p in me.polygons:
            p.use_smooth = True
        me.set_sharp_from_angle(angle=math.radians(sharp))
        return ob


def components(bm):
    seen = set()
    comps = []
    for f0 in bm.faces:
        if f0 in seen:
            continue
        comp = []
        stack = [f0]
        seen.add(f0)
        while stack:
            f = stack.pop()
            comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen:
                        seen.add(g)
                        stack.append(g)
        comps.append(comp)
    return comps


def signed_volume(faces):
    vol = 0.0
    for f in faces:
        vs = [v.co for v in f.verts]
        for i in range(1, len(vs) - 1):
            vol += vs[0].dot(vs[i].cross(vs[i + 1]))
    return vol / 6.0


def fix_normals(bm):
    """Zamknięte powłoki: orientacja na zewnątrz wg znaku objętości. Otwarte: jeśli konstrukcja
    dała niespójne nawinięcie — ujednolica i orientuje „od środka ciężkości"."""
    for comp in components(bm):
        edges = {e for f in comp for e in f.edges}
        closed = all(len(e.link_faces) == 2 for e in edges)
        contiguous = all(e.is_contiguous or len(e.link_faces) != 2 for e in edges)
        if not contiguous:
            bmesh.ops.recalc_face_normals(bm, faces=comp)
        if closed:
            if signed_volume(comp) < 0:
                bmesh.ops.reverse_faces(bm, faces=comp)
        elif not contiguous:
            bm.normal_update()
            cen = Vector((0, 0, 0))
            for f in comp:
                cen += f.calc_center_median()
            cen /= len(comp)
            if sum(f.calc_area() * f.normal.dot(f.calc_center_median() - cen) for f in comp) < 0:
                bmesh.ops.reverse_faces(bm, faces=comp)
    bm.normal_update()


def surf_rows(mb, S, phis, rowspec):
    """rowspec: lista (z, off); z i off mogą być funkcjami: z(phi), off(phi, j)."""
    rows = []
    for (z, off) in rowspec:
        row = []
        for j, phi in enumerate(phis):
            zz = z(phi) if callable(z) else z
            oo = off(phi, j) if callable(off) else off
            row.append(mb.v(S.P(phi, zz, oo)))
        rows.append(row)
    return rows


def ribbon(mb, S, path, n, hw, off, mat, edge_off=0.0015, flat=False):
    """Wstążka leżąca na powierzchni S wzdłuż ścieżki path(s) -> (phi, z), s w [0, 1].
    Przekrój daszkowy: środek odsunięty o off, brzegi prawie na powierzchni."""
    cen = []
    for i in range(n + 1):
        s = i / n
        phi, z = path(s)
        cen.append((S.P0(phi, z), S.N(phi, z)))
    left, mid, right = [], [], []
    for i in range(n + 1):
        p, nrm = cen[i]
        t = (cen[min(i + 1, n)][0] - cen[max(i - 1, 0)][0]).normalized()
        side = nrm.cross(t).normalized()
        w = hw(i / n) if callable(hw) else hw
        left.append(mb.v(p + side * w + nrm * edge_off))
        mid.append(mb.v(p + nrm * off))
        right.append(mb.v(p - side * w + nrm * edge_off))
    faces = []
    for i in range(n):
        ref = cen[i][1]
        if flat:
            faces.append(mb.fo([left[i], left[i + 1], right[i + 1], right[i]], mat, ref_dir=ref))
        else:
            faces.append(mb.fo([left[i], left[i + 1], mid[i + 1], mid[i]], mat, ref_dir=ref))
            faces.append(mb.fo([mid[i], mid[i + 1], right[i + 1], right[i]], mat, ref_dir=ref))
    return [f for f in faces if f]


def overlay(mb, S, pt, us, zs, off, mat, matfn=None):
    """Łata odsunięta od powierzchni S: pt(u, z) -> (phi, zz). Zwraca (ściany, mapa wierzchołek->punkt
    bazowy na powierzchni) — mapa służy falbance (MB.skirt) domykającej brzegi."""
    base = {}
    rows = []
    for z in zs:
        row = []
        for u in us:
            phi, zz = pt(u, z)
            o = off(u, z) if callable(off) else off
            v = mb.v(S.P(phi, zz, o))
            base[v] = S.P(phi, zz, -0.002)
            row.append(v)
        rows.append(row)
    faces = []
    for r in range(len(rows) - 1):
        for c in range(len(us) - 1):
            phi, zz = pt(0.5 * (us[c] + us[c + 1]), 0.5 * (zs[r] + zs[r + 1]))
            m = matfn(r, c) if matfn else mat
            face = mb.fo([rows[r][c], rows[r + 1][c], rows[r + 1][c + 1], rows[r][c + 1]], m, ref_dir=S.N(phi, zz))
            if face:
                faces.append(face)
    return faces, base


# --------------------------------------------------------------------------------------
#  GŁOWA  (węzeł: neck)
# --------------------------------------------------------------------------------------
HEAD_M = dict(jaw=1.0, nose=1.0, brow=1.0, lip=1.0, chin=1.0, eye=1.0, socket=1.0, cheek=1.0, lipw=0.0275)
HEAD_F = dict(jaw=0.93, nose=0.80, brow=0.35, lip=1.18, chin=0.55, eye=1.10, socket=0.80, cheek=1.25, lipw=0.0255)
HEAD_XS = 1.07          # poszerzenie głowy (czytelność z daleka)

MOUTH_Z = 0.022
EYE_X, EYE_Z = 0.0390, 0.0855


def head_keys(hp):
    j = hp["jaw"]
    j2 = 0.5 + 0.5 * j
    keys = [
        # z,      w,          yf,     yb,     y0,    n
        (-0.046, 0.013 * j, 0.068, 0.042, 0.055, 2.0),
        (-0.040, 0.033 * j, 0.083, 0.022, 0.050, 2.0),
        (-0.030, 0.046 * j, 0.0905, -0.004, 0.040, 2.0),
        (-0.015, 0.058 * j, 0.0930, -0.030, 0.030, 2.0),
        (0.000, 0.066 * j, 0.0915, -0.055, 0.012, 2.0),
        (0.020, 0.074 * j2, 0.0930, -0.080, 0.000, 2.0),
        (0.045, 0.079 * j2, 0.0940, -0.097, -0.005, 2.05),
        (0.070, 0.0815, 0.0925, -0.104, -0.010, 2.1),
        (0.095, 0.0825, 0.0930, -0.107, -0.012, 2.1),
        (0.120, 0.083, 0.0940, -0.106, -0.015, 2.1),
        (0.145, 0.080, 0.0880, -0.100, -0.015, 2.1),
        (0.165, 0.070, 0.0720, -0.086, -0.012, 2.0),
        (0.180, 0.050, 0.0480, -0.062, -0.010, 2.0),
        (0.188, 0.028, 0.0220, -0.036, -0.008, 2.0),
    ]
    return [(k[0], k[1] * HEAD_XS) + k[2:] for k in keys]


def lip_shape(hp, ax):
    return max(0.0, 1.0 - (ax / hp["lipw"]) ** 2)


def lip_heights(hp, ax):
    L = lip_shape(hp, ax)
    return 0.0066 * hp["lip"] * (0.22 + 0.78 * L), 0.0074 * hp["lip"] * (0.20 + 0.80 * L)


def head_feature(hp):
    def f(p, phi):
        c = math.cos(phi)
        if c <= 0.0:
            return Vector((0, 0, 0))
        x, z = p.x, p.z
        ax = abs(x)
        fr = smooth(0.0, 0.35, c)
        dy = 0.0
        # oczodoły i łuk brwiowy
        dy -= 0.0075 * hp["socket"] * G((ax - EYE_X) / 0.021) * G((z - 0.086) / 0.012)
        dy += 0.0045 * hp["brow"] * G((z - 0.1055) / 0.007) * (1.0 - smooth(0.050, 0.074, ax))
        # nos: grzbiet od nasady (z=0.100) do czubka (z=0.052), potem szybki spadek do podstawy
        nh = hp["nose"]
        if z >= 0.052:
            u = clamp((0.100 - z) / 0.048, 0.0, 1.0)
            h = 0.0215 * nh * u ** 1.15
        else:
            u = 1.0
            h = 0.0215 * nh * smooth(0.0405, 0.052, z)
        sig = 0.0066 + 0.0072 * u
        dy += h * G(x / sig)
        dy += 0.0045 * nh * G((ax - 0.0125) / 0.006) * G((z - 0.0495) / 0.006)      # skrzydełka nosa
        # okolica ust (lekkie wysunięcie), wargi, bruzda
        dy += 0.0030 * G(x / 0.034) * G((z - MOUTH_Z) / 0.020)
        L = lip_shape(hp, ax)
        if L > 0.0:
            up_h, lo_h = lip_heights(hp, ax)
            if z >= MOUTH_Z:
                u = (z - MOUTH_Z) / up_h
                if u < 1.0:
                    dy += 0.0034 * hp["lip"] * 4 * u * (1 - u) * L ** 0.5
            else:
                u = (MOUTH_Z - z) / lo_h
                if u < 1.0:
                    dy += 0.0040 * hp["lip"] * 4 * u * (1 - u) * L ** 0.5
            dy -= 0.0016 * G((z - MOUTH_Z) / 0.0016) * L ** 0.3
        # podbródek, kości policzkowe
        dy += 0.0045 * hp["chin"] * G(x / 0.022) * G((z + 0.022) / 0.014)
        dy += 0.0035 * hp["cheek"] * G((ax - 0.058) / 0.022) * G((z - 0.062) / 0.020)
        return Vector((0.0, dy * fr, 0.0))
    return f


def head_surf(hp):
    return Surf(head_keys(hp), head_feature(hp))


HEAD_SURF_M = head_surf(HEAD_M)
HEAD_SURF_F = head_surf(HEAD_F)

HEAD_PHI = [0, 5, 10, 15.5, 22, 29, 37, 47, 59, 73, 90, 112, 140, 180]


def _lip_row(S, hp, k):
    """Wiersz siatki wokół ust: k = -2..2 (dolny brzeg wargi .. górny brzeg). Z przodu wiersze
    układają się w kształt warg (zbiegają się w kącikach), z tyłu są równoodległe."""
    nominal = MOUTH_Z + 0.0035 * k

    def z(phi):
        c = math.cos(phi)
        if c <= 0:
            return nominal
        ax = abs(S.base(phi, MOUTH_Z).x)
        up_h, lo_h = lip_heights(hp, ax)
        shaped = MOUTH_Z + (0.5 * k * up_h if k > 0 else 0.5 * k * lo_h)
        wgt = (1.0 - smooth(hp["lipw"], hp["lipw"] * 2.4, ax)) * smooth(0.0, 0.3, c)
        return lerp(nominal, shaped, wgt)
    return z


def _eye(mb, S, hp, sx):
    a = 0.0172 * hp["eye"]
    b_up, b_lo = 0.0080 * hp["eye"], 0.0058 * hp["eye"]
    ri = 0.0072 * hp["eye"]
    n = 10

    def sp(dx, dz, off):
        return mb.v(S.at_x(sx * (EYE_X + dx), EYE_Z + dz, off))

    outer, almond, iris = [], [], []
    for k in range(n):
        t = 2 * PI * k / n
        ct, st = math.cos(t), math.sin(t)
        b = b_up if st >= 0 else b_lo
        dz = b * math.copysign(abs(st) ** 1.25, st) + 0.0016 * ct
        almond.append(sp(a * ct, dz, 0.0024))
        ko = (a + 0.0034) * ct
        kz = (b + (0.0042 if st >= 0 else 0.0026)) * math.copysign(abs(st) ** 1.1, st) + 0.0016 * ct
        if k == 0:                       # kreska kohlu wyciągnięta ku skroni
            ko, kz = a + 0.0185, 0.0040
        outer.append(sp(ko, kz, 0.0012))
        iris.append(sp(ri * ct, clamp(ri * st + 0.0010, -0.88 * b_lo, 0.90 * b_up), 0.0031))
    cen = sp(0.0, 0.0010, 0.0035)
    ref = Vector((0.25 * sx, 1.0, 0.0))
    for k in range(n):
        j = (k + 1) % n
        mb.fo([outer[k], outer[j], almond[j], almond[k]], "eye_dark", ref_dir=ref)
        mb.fo([almond[k], almond[j], iris[j], iris[k]], "eye_white", ref_dir=ref)
        mb.fo([iris[k], iris[j], cen], "eye_dark", ref_dir=ref)
    # brew
    m = 6
    up, lo = [], []
    for i in range(m + 1):
        u = i / m
        dx = lerp(-0.0245, 0.0345, u)
        zc = 0.1065 + 0.0030 * math.sin(PI * u ** 0.8) - 0.0030 * u * u
        th = lerp(0.0030, 0.0011, u ** 1.5) * (0.8 + 0.2 * hp["brow"])
        up.append(mb.v(S.at_x(sx * (EYE_X + dx), zc + th, 0.0018)))
        lo.append(mb.v(S.at_x(sx * (EYE_X + dx), zc - th, 0.0018)))
    for i in range(m):
        mb.fo([lo[i], lo[i + 1], up[i + 1], up[i]], "hair", ref_dir=ref)


def _ear(mb, S, sx):
    zc = 0.0745
    base = S.P(sx * deg(96), zc)
    cen = Vector((base.x, base.y - 0.002, zc))
    ru, rv = 0.0150, 0.0290
    n = 8
    rim, root = [], []
    for k in range(n):
        t = 2 * PI * k / n
        u, v = ru * math.cos(t), rv * math.sin(t)       # u: do tyłu, v: w górę
        u += 0.18 * v                                    # małżowina pochylona do tyłu
        back = (u + ru) / (2 * ru)
        rim.append(mb.v(cen + Vector((sx * (0.004 + 0.013 * back), -u, v * (1.0 - 0.12 * back)))))
        root.append(mb.v(cen + Vector((-sx * 0.012, -u * 0.55 + 0.004, v * 0.75))))
    mid = mb.v(cen + Vector((sx * 0.006, -0.003, 0.0)))
    for k in range(n):
        j = (k + 1) % n
        mb.fo([rim[k], rim[j], mid], "skin", ref_dir=Vector((sx, 0, 0)))
        mb.fo([rim[k], rim[j], root[j], root[k]], "skin", ref_point=cen - Vector((sx * 0.004, 0, 0)))


def _head(name, hp):
    S = head_surf(hp)
    mb = MB()
    phis = full_phis(HEAD_PHI)
    zs = [-0.042, -0.032, -0.020, -0.007, 0.006,
          _lip_row(S, hp, -2), _lip_row(S, hp, -1), _lip_row(S, hp, 0), _lip_row(S, hp, 1), _lip_row(S, hp, 2),
          0.037, 0.044, 0.051, 0.060, 0.072, 0.085, 0.096, 0.1055, 0.120, 0.140, 0.160, 0.176, 0.186]
    vr = surf_rows(mb, S, phis, [(z, 0.0) for z in zs])
    lip_rows = (5, 6, 7, 8)
    ncol = len(phis)

    def matfn(r, c):
        if r in lip_rows:
            pm = wrap_pi(0.5 * (phis[c] + phis[(c + 1) % ncol])) if c != ncol - 1 else wrap_pi(0.5 * (phis[c] + 2 * PI))
            if abs(pm) < deg(15.5):
                return "lips"
        return "skin"
    mb.grid(vr, "skin", matfn=matfn)
    mb.cap(vr[0], "skin", up=False, centre=Vector((0, 0.055, -0.0475)))
    mb.cap(vr[-1], "skin", up=True, centre=Vector((0, -0.008, 0.191)))
    for sx in (1, -1):
        _eye(mb, S, hp, sx)
        _ear(mb, S, sx)
    return mb.finish(name, sharp=62.0)


@part("head_m", "neck", 1500)
def head_m():
    return _head("head_m", HEAD_M)


@part("head_f", "neck", 1500)
def head_f():
    return _head("head_f", HEAD_F)


# --------------------------------------------------------------------------------------
#  TUŁÓW, SZYJA  (węzeł: spine)
# --------------------------------------------------------------------------------------
def _torso_m_feature(p, phi):
    c = math.cos(phi)
    x, z = p.x, p.z
    ax = abs(x)
    if c > 0:
        fr = smooth(0.0, 0.5, c)
        sz = 0.036 if z < 0.385 else 0.060
        dy = 0.014 * G((ax - 0.080) / 0.050) * G((z - 0.385) / sz)            # mięśnie piersiowe
        dy -= 0.0030 * G(x / 0.014) * smooth(0.10, 0.16, z) * (1.0 - smooth(0.30, 0.36, z))  # linia biała
        dy += 0.0040 * G(x / 0.060) * G((z - 0.20) / 0.07)                    # brzuch
        return Vector((0, dy * fr, 0))
    fr = smooth(0.0, 0.5, -c)
    dy = 0.0045 * G(x / 0.018) * smooth(0.10, 0.20, z) * (1.0 - smooth(0.42, 0.50, z))   # bruzda kręgosłupa
    dy -= 0.0050 * G((ax - 0.085) / 0.05) * G((z - 0.40) / 0.06)             # łopatki
    return Vector((0, dy * fr, 0))


TORSO_M = Surf([
    # z,     w,      yf,     yb,     y0,     n
    (-0.030, 0.150, 0.090, -0.098, -0.005, 2.3),
    (0.000, 0.160, 0.096, -0.102, -0.005, 2.3),
    (0.060, 0.152, 0.094, -0.094, -0.005, 2.3),
    (0.130, 0.140, 0.090, -0.084, -0.005, 2.3),
    (0.220, 0.148, 0.097, -0.088, -0.005, 2.4),
    (0.300, 0.160, 0.106, -0.096, -0.005, 2.5),
    (0.370, 0.170, 0.110, -0.102, -0.005, 2.5),
    (0.430, 0.180, 0.103, -0.104, -0.006, 2.4),
    (0.470, 0.188, 0.090, -0.098, -0.008, 2.3),
    (0.500, 0.184, 0.076, -0.091, -0.010, 2.2),
    (0.520, 0.158, 0.064, -0.084, -0.011, 2.1),
    (0.538, 0.112, 0.052, -0.076, -0.012, 2.0),
    (0.552, 0.076, 0.044, -0.070, -0.012, 2.0),
    (0.560, 0.062, 0.042, -0.068, -0.012, 2.0),
], _torso_m_feature)


def _torso_f_feature(p, phi):
    c = math.cos(phi)
    x, z = p.x, p.z
    ax = abs(x)
    if c > 0:
        fr = smooth(0.0, 0.5, c)
        sz = 0.036 if z < 0.355 else 0.050
        dy = 0.030 * G((ax - 0.064) / 0.040) * G((z - 0.355) / sz)
        dy += 0.0030 * G(x / 0.060) * G((z - 0.14) / 0.07)
        return Vector((0, dy * fr, 0))
    fr = smooth(0.0, 0.5, -c)
    dy = 0.0035 * G(x / 0.018) * smooth(0.12, 0.22, z) * (1.0 - smooth(0.42, 0.50, z))
    return Vector((0, dy * fr, 0))


TORSO_F = Surf([
    (-0.030, 0.150, 0.088, -0.100, -0.005, 2.3),
    (0.000, 0.158, 0.092, -0.104, -0.005, 2.3),
    (0.070, 0.140, 0.086, -0.092, -0.005, 2.3),
    (0.160, 0.118, 0.078, -0.076, -0.005, 2.3),
    (0.240, 0.126, 0.083, -0.080, -0.005, 2.4),
    (0.320, 0.144, 0.088, -0.088, -0.005, 2.4),
    (0.380, 0.157, 0.094, -0.094, -0.005, 2.4),
    (0.430, 0.171, 0.098, -0.098, -0.006, 2.3),
    (0.470, 0.183, 0.087, -0.094, -0.008, 2.3),
    (0.500, 0.177, 0.072, -0.088, -0.010, 2.2),
    (0.520, 0.147, 0.060, -0.081, -0.011, 2.1),
    (0.538, 0.099, 0.049, -0.073, -0.012, 2.0),
    (0.552, 0.070, 0.042, -0.068, -0.012, 2.0),
    (0.560, 0.058, 0.040, -0.066, -0.012, 2.0),
], _torso_f_feature)

TORSO_ROWS_M = [-0.030, 0.0, 0.065, 0.130, 0.200, 0.265, 0.320, 0.360, 0.400, 0.440, 0.470, 0.500, 0.520, 0.538, 0.552, 0.560]
TORSO_ROWS_F = [-0.030, 0.0, 0.070, 0.160, 0.240, 0.300, 0.335, 0.365, 0.405, 0.440, 0.470, 0.500, 0.520, 0.538, 0.552, 0.560]
NECKLINE_F = 0.405


@part("torso_m", "spine", 800)
def torso_m():
    mb = MB()
    phis = uniform_phis(22)
    vr = surf_rows(mb, TORSO_M, phis, [(z, 0.0) for z in TORSO_ROWS_M])
    mb.grid(vr, "skin")
    mb.cap(vr[0], "skin", up=False)
    mb.cap(vr[-1], "skin", up=True)
    return mb.finish("torso_m", sharp=70.0)


@part("torso_f", "spine", 800)
def torso_f():
    mb = MB()
    S = TORSO_F
    phis = uniform_phis(22)
    vr = surf_rows(mb, S, phis, [(z, 0.0) for z in TORSO_ROWS_F])
    nl = TORSO_ROWS_F.index(NECKLINE_F)
    mb.grid(vr, "skin", matfn=lambda r, c: "garment" if r < nl else "skin")
    mb.cap(vr[0], "garment", up=False)
    mb.cap(vr[-1], "skin", up=True)
    # ramiączka: od dekoltu z przodu przez bark na plecy
    for sx in (1, -1):
        phi0 = S.phi_at_x(0.078, NECKLINE_F)

        def path(s, sx=sx, phi0=phi0):
            phi = lerp(phi0, PI - phi0, s)
            z = NECKLINE_F - 0.004 + (0.533 - NECKLINE_F) * math.sin(PI * s) ** 0.75
            return sx * phi, z
        ribbon(mb, S, path, 9, 0.013, 0.0038, "garment", edge_off=0.0018)
    return mb.finish("torso_f", sharp=70.0)


@part("neck", "spine", 80)
def neck():
    mb = MB()
    rings = []
    for (z, rx, ry, yc) in [(0.505, 0.060, 0.062, -0.022), (0.565, 0.055, 0.058, -0.016), (0.665, 0.052, 0.055, -0.008)]:
        rings.append([Vector((rx * math.sin(a), yc + ry * math.cos(a), z)) for a in uniform_phis(10)])
    mb.loft(rings, "skin")
    return mb.finish("neck", sharp=70.0)


# --------------------------------------------------------------------------------------
#  KOŃCZYNY
# --------------------------------------------------------------------------------------
def _limb(name, keys, zs, segs, top, bottom, mat="skin"):
    """keys: (z, w, yf, yb); bieguny top/bottom = (y, z)."""
    S = Surf([(k[0], k[1], k[2], k[3], 0.5 * (k[2] + k[3]), 2.0) for k in keys])
    mb = MB()
    vr = surf_rows(mb, S, uniform_phis(segs), [(z, 0.0) for z in sorted(zs)])
    mb.grid(vr, mat)
    mb.cap(vr[0], mat, up=False, centre=Vector((0, bottom[0], bottom[1])))
    mb.cap(vr[-1], mat, up=True, centre=Vector((0, top[0], top[1])))
    return mb, S


ARM_UPPER_KEYS = [
    (-0.329, 0.014, 0.014, -0.015), (-0.316, 0.030, 0.030, -0.031), (-0.290, 0.0395, 0.0395, -0.040),
    (-0.245, 0.040, 0.041, -0.041), (-0.190, 0.043, 0.046, -0.042), (-0.130, 0.046, 0.050, -0.043),
    (-0.050, 0.052, 0.051, -0.050), (0.000, 0.052, 0.052, -0.052), (0.026, 0.044, 0.044, -0.044),
    (0.042, 0.026, 0.026, -0.026),
]
ARM_UPPER = Surf([(k[0], k[1], k[2], k[3], 0.5 * (k[2] + k[3]), 2.0) for k in ARM_UPPER_KEYS])


@part("arm_upper", "shoulder", 220)
def arm_upper():
    zs = [-0.329, -0.316, -0.290, -0.215, -0.130, -0.050, 0.000, 0.026, 0.042]
    mb, _ = _limb("arm_upper", ARM_UPPER_KEYS, zs, 10, top=(0.0, 0.049), bottom=(0.0, -0.333))
    return mb.finish("arm_upper", sharp=70.0)


@part("armlet", "shoulder", 80)
def armlet():
    mb = MB()
    phis = uniform_phis(10)
    vr = surf_rows(mb, ARM_UPPER, phis, [(-0.142, -0.002), (-0.140, 0.0055), (-0.100, 0.0055), (-0.098, -0.002)])
    mb.grid(vr, "gold")
    return mb.finish("armlet", sharp=40.0)


@part("arm_lower", "elbow", 220)
def arm_lower():
    keys = [
        (-0.292, 0.012, 0.014, -0.014), (-0.284, 0.019, 0.025, -0.025), (-0.262, 0.021, 0.028, -0.028),
        (-0.200, 0.027, 0.030, -0.030), (-0.130, 0.036, 0.037, -0.035), (-0.065, 0.042, 0.044, -0.039),
        (-0.010, 0.040, 0.040, -0.041), (0.016, 0.034, 0.034, -0.035), (0.033, 0.020, 0.020, -0.020),
    ]
    zs = [k[0] for k in keys]
    mb, _ = _limb("arm_lower", keys, zs, 10, top=(0.0, 0.039), bottom=(0.0, -0.295))
    return mb.finish("arm_lower", sharp=70.0)


def _hand(name, sx):
    """Dłoń-„rękawiczka": palce w dół, wnętrze dłoni do ciała (-X dla prawej), kciuk do przodu."""
    mb = MB()
    # (z, półgrubość x, półszerokość y, przesunięcie x, głębokość bruzd między palcami)
    spec = [
        (0.046, 0.0165, 0.0240, 0.000, 0.0),
        (0.022, 0.0165, 0.0310, 0.000, 0.0),
        (0.000, 0.0160, 0.0385, 0.002, 0.0),
        (-0.022, 0.0150, 0.0400, 0.001, 0.0012),
        (-0.045, 0.0125, 0.0375, -0.006, 0.0026),
        (-0.062, 0.0100, 0.0340, -0.015, 0.0030),
        (-0.074, 0.0065, 0.0285, -0.023, 0.0026),
    ]
    rings = []
    for (z, tx, wy, xo, gr) in spec:
        ring = []
        for side in (1, -1):                 # +1: grzbiet dłoni (+X prawej), -1: wnętrze
            for k in range(7):
                u = k / 6.0
                y = lerp(-wy, wy, u) * 0.86 * side
                groove = gr if k in (1, 3, 5) else 0.0
                bulge = 1.0 - 0.22 * (2 * u - 1) ** 2
                ring.append(Vector((xo + side * (tx * bulge - groove * (1.0 if side > 0 else 0.6)), y, z)))
            ring.append(Vector((xo, wy * side, z)))
        rings.append(ring)
    mb.loft(rings, "skin")
    # kciuk
    mb.tube([(-0.004, 0.026, 0.020), (-0.008, 0.043, 0.004), (-0.013, 0.052, -0.018), (-0.016, 0.054, -0.034)],
            [(0.011, 0.012), (0.0105, 0.011), (0.009, 0.0095), (0.006, 0.006)], 6, "skin")
    if sx < 0:
        for v in mb.bm.verts:
            v.co.x = -v.co.x
        bmesh.ops.reverse_faces(mb.bm, faces=mb.bm.faces[:])
    return mb.finish(name, sharp=70.0)


@part("hand_r", "wrist", 280)
def hand_r():
    return _hand("hand_r", 1)


@part("hand_l", "wrist", 280)
def hand_l():
    return _hand("hand_l", -1)


@part("leg_upper", "hip", 220)
def leg_upper():
    keys = [
        (-0.494, 0.018, 0.019, -0.019), (-0.476, 0.038, 0.040, -0.040), (-0.440, 0.050, 0.053, -0.052),
        (-0.400, 0.053, 0.056, -0.053), (-0.310, 0.059, 0.063, -0.059), (-0.200, 0.069, 0.074, -0.070),
        (-0.080, 0.074, 0.080, -0.084), (0.000, 0.070, 0.078, -0.082), (0.035, 0.058, 0.066, -0.068),
        (0.058, 0.034, 0.038, -0.040),
    ]
    zs = [k[0] for k in keys]
    mb, _ = _limb("leg_upper", keys, zs, 10, top=(0.0, 0.068), bottom=(0.0, -0.499))
    return mb.finish("leg_upper", sharp=70.0)


SOLE_Z = -0.480
SOLE_TOP = -0.468


def _foot_profile(y):
    """(półszerokość, wysokość grzbietu stopy) w funkcji y (pięta -> palce)."""
    keys = [(-0.070, 0.016, -0.446), (-0.058, 0.031, -0.418), (-0.025, 0.038, -0.396), (0.030, 0.042, -0.404),
            (0.080, 0.047, -0.430), (0.125, 0.050, -0.447), (0.150, 0.048, -0.452)]
    return interp_keys(keys, y)


@part("leg_lower", "knee", 450)
def leg_lower():
    keys = [
        (-0.445, 0.033, 0.040, -0.042), (-0.400, 0.031, 0.032, -0.039), (-0.320, 0.035, 0.034, -0.044),
        (-0.220, 0.045, 0.040, -0.058), (-0.130, 0.052, 0.044, -0.066),
        (-0.010, 0.052, 0.055, -0.051), (0.020, 0.046, 0.047, -0.046), (0.042, 0.027, 0.027, -0.027),
    ]
    zs = [k[0] for k in keys]
    mb, _ = _limb("leg_lower", keys, zs, 10, top=(0.0, 0.051), bottom=(0.0, -0.455))
    # stopa: przekroje w płaszczyźnie XZ wzdłuż Y
    rings = []
    for y in (-0.070, -0.058, -0.025, 0.030, 0.080, 0.125, 0.150):
        hw, top = _foot_profile(y)
        ring = [Vector((-hw, y, SOLE_TOP - 0.001))]
        for k in range(5):
            a = PI * k / 4.0
            ring.append(Vector((-hw * math.cos(a), y, SOLE_TOP + 0.004 + (top - SOLE_TOP - 0.004) * math.sin(a) ** 0.8)))
        ring.append(Vector((hw, y, SOLE_TOP - 0.001)))
        rings.append(ring)
    mb.loft(rings, "skin")
    # palce (zarysowane, symetrycznie — ta sama część służy obu nogom)
    for i, (x, ln) in enumerate([(-0.038, 0.020), (-0.019, 0.026), (0.0, 0.030), (0.019, 0.026), (0.038, 0.020)]):
        r = 0.0092
        mb.tube([(x, 0.140, SOLE_TOP + 0.009), (x, 0.150 + ln, SOLE_TOP + 0.0075)],
                [(r, 0.0085), (r * 0.72, 0.0060)], 4, "skin", ref=Vector((1, 0, 0)))
    # sandał: podeszwa + paski
    outline = []
    for k in range(10):
        a = 2 * PI * k / 10
        s, c = math.sin(a), math.cos(a)
        y = 0.055 + 0.130 * c
        hwx = 0.054 if c > 0 else 0.040
        outline.append((hwx * math.copysign(abs(s) ** 0.8, s) * (1.0 if c > -0.7 else 0.9), y))
    lo = [Vector((x, y, SOLE_Z)) for (x, y) in outline]
    hi = [Vector((x, y, SOLE_TOP)) for (x, y) in outline]
    mb.loft([lo, hi], "sandal")
    for sx in (1, -1):
        pts = []
        for u in (0.0, 0.35, 0.75, 1.0):
            y = lerp(0.128, -0.005, u)
            hw, top = _foot_profile(y)
            x = sx * 0.97 * hw * u ** 0.75
            z = SOLE_TOP + 0.004 + (top - SOLE_TOP - 0.004) * math.sqrt(max(0.0, 1 - (x / hw) ** 2)) ** 0.8 + 0.003
            if u == 1.0:
                z = SOLE_TOP - 0.002
            pts.append((x, y, z))
        mb.tube(pts, [0.0042] * len(pts), 3, "sandal", ref=Vector((0, 0, 1)))
    mb.tube([(0, 0.128, SOLE_TOP - 0.002), (0, 0.128, SOLE_TOP + 0.022)], [0.0035, 0.0035], 3, "sandal",
            ref=Vector((1, 0, 0)))
    return mb.finish("leg_lower", sharp=60.0)


# --------------------------------------------------------------------------------------
#  WŁOSY / PERUKI / NAKRYCIA GŁOWY  (węzeł: neck)
# --------------------------------------------------------------------------------------
def angle_keys(keys):
    """Funkcja kąta |phi| (stopnie) -> wartość, liniowo-gładka interpolacja po kluczach (deg, v)."""
    def f(phi):
        a = abs(math.degrees(wrap_pi(phi)))
        if a <= keys[0][0]:
            return keys[0][1]
        for i in range(len(keys) - 1):
            a0, v0 = keys[i]
            a1, v1 = keys[i + 1]
            if a <= a1:
                return lerp(v0, v1, smooth(a0, a1, a))
        return keys[-1][1]
    return f


def _wig(mb, S, half_phis, rowspec, mat, keep=None, matfn=None, pole=None, inward=None, axis_y=-0.012, core=0.042):
    """Powłoka peruki: siatka na powierzchni S (wiersze od dołu), z wycięciami keep(p, phi_mid) -> bool
    i falbanką brzegów skierowaną do osi głowy (grubość peruki)."""
    phis = full_phis(half_phis)
    n = len(phis)
    vr = surf_rows(mb, S, phis, rowspec)
    phim = [wrap_pi(0.5 * (phis[c] + (phis[c + 1] if c + 1 < n else 2 * PI))) for c in range(n)]

    def mid(r, c):
        d = (c + 1) % n
        return (vr[r][c].co + vr[r + 1][c].co + vr[r][d].co + vr[r + 1][d].co) / 4.0

    mask = (lambda r, c: keep(mid(r, c), phim[c])) if keep else None
    mf = (lambda r, c: matfn(r, mid(r, c), phim[c])) if matfn else None
    faces = mb.grid(vr, mat, mask=mask, matfn=mf)
    if pole is not None:
        faces += mb.cap(vr[-1], mat, up=True, centre=pole)

    def move(v):
        # brzeg dochodzi do „rdzenia" wokół osi szyi (peruka wygląda na pełną bryłę, a przy
        # odrzucaniu tylnych ścian w Godot nie widać przez nią na wylot); inward = stała grubość
        d = Vector((-v.co.x, axis_y - v.co.y, 0.0))
        ln = d.length
        if ln < 1e-6:
            return v.co.copy()
        step = min(inward, 0.85 * ln) if inward is not None else max(0.0, ln - core)
        return v.co + d * (step / ln)
    mb.skirt(faces, move, mat)
    return vr, faces


def _tiers(z_top, z_bot, n, step=0.006, gap=0.003):
    """Wiersze (od dołu) dla n schodkowych warstw peruki między z_bot a z_top."""
    h = (z_top - z_bot) / n
    rows = []
    for i in range(n):
        zb = z_bot + i * h
        rows.append((zb, step))
        rows.append((zb + h - gap, 0.0))
    rows[-1] = (z_top, 0.0)
    return rows


WIG_TOP = [(0.125, 0.108, 0.106, -0.124, -0.012, 2.2), (0.165, 0.097, 0.092, -0.112, -0.012, 2.1),
           (0.190, 0.075, 0.066, -0.090, -0.012, 2.0), (0.205, 0.042, 0.034, -0.052, -0.012, 2.0)]
WIG_POLE = Vector((0, -0.012, 0.212))
WIG_PHI = [0, 20, 40, 58, 76, 94, 114, 136, 158, 180]
FRINGE_Z = 0.125


@part("hair_short", "neck", 800)
def hair_short():
    mb = MB()
    S = HEAD_SURF_M
    edge = angle_keys([(0, 0.150), (35, 0.147), (58, 0.132), (72, 0.094), (82, 0.094), (88, 0.109), (108, 0.109),
                       (118, 0.050), (150, 0.028), (180, 0.025)])
    half = [0, 18, 36, 58, 72, 82, 88, 108, 118, 150, 180]
    rows = [((lambda phi, f=f: lerp(edge(phi), 0.1885, f)), 0.0065) for f in (0.0, 0.30, 0.55, 0.75, 0.88, 0.96)]
    _wig(mb, S, half, rows, "hair", pole=Vector((0, -0.008, 0.1975)), inward=0.009)
    return mb.finish("hair_short", sharp=60.0)


@part("hair_bob", "neck", 800)
def hair_bob():
    mb = MB()
    S = Surf([(-0.045, 0.112, 0.086, -0.118, -0.012, 2.3), (0.000, 0.116, 0.092, -0.126, -0.012, 2.3),
              (0.060, 0.114, 0.100, -0.128, -0.012, 2.3)] + WIG_TOP)
    rows = _tiers(FRINGE_Z, -0.045, 5) + [(0.165, 0.0), (0.190, 0.0), (0.205, 0.0)]
    keep = lambda p, phi: not (p.z < FRINGE_Z and abs(phi) < deg(40))
    _wig(mb, S, WIG_PHI, rows, "hair", keep=keep, pole=WIG_POLE)
    return mb.finish("hair_bob", sharp=38.0)


@part("hair_long", "neck", 800)
def hair_long():
    mb = MB()
    S = Surf([(-0.105, 0.128, 0.086, -0.124, -0.014, 2.4), (-0.050, 0.124, 0.090, -0.130, -0.012, 2.3),
              (0.000, 0.118, 0.094, -0.128, -0.012, 2.3), (0.060, 0.114, 0.100, -0.128, -0.012, 2.3)] + WIG_TOP)
    rows = _tiers(FRINGE_Z, -0.105, 7) + [(0.165, 0.0), (0.190, 0.0), (0.205, 0.0)]
    keep = lambda p, phi: not (p.z < FRINGE_Z and abs(phi) < deg(40))
    _wig(mb, S, WIG_PHI, rows, "hair", keep=keep, pole=WIG_POLE)
    return mb.finish("hair_long", sharp=38.0)


def _lappet(mb, sx, path, ra, rb, mats, segs=8, top=1.0):
    pts = [Vector((sx * p[0], p[1], p[2])) for p in path]
    radii = [(ra * top, rb)] + [(ra, rb)] * (len(pts) - 2) + [(ra * 0.86, rb * 0.7)]
    matfn = (lambda r, c: mats[r % len(mats)]) if isinstance(mats, (list, tuple)) else None
    mb.tube(pts, radii, segs, mats if matfn is None else mats[0], ref=Vector((1, 0, 0)), square=0.55, matfn=matfn)


TRI_FRINGE = 0.122


@part("hair_tripartite", "neck", 800)
def hair_tripartite():
    mb = MB()
    S = Surf([(-0.215, 0.116, 0.080, -0.150, -0.020, 2.6), (-0.120, 0.121, 0.085, -0.146, -0.020, 2.5),
              (-0.040, 0.120, 0.090, -0.136, -0.015, 2.4), (0.030, 0.116, 0.096, -0.128, -0.012, 2.3)] + WIG_TOP)
    half = [0, 20, 40, 58, 78, 100, 120, 140, 160, 180]
    rows = [(-0.215, 0.004), (-0.160, 0.0), (-0.157, 0.005), (-0.103, 0.0), (-0.100, 0.005), (-0.045, 0.0),
            (-0.042, 0.005), (0.012, 0.0), (0.015, 0.005), (0.066, 0.0), (0.069, 0.005),
            (TRI_FRINGE, 0.0), (0.1235, 0.0045), (0.1375, 0.0045), (0.1395, 0.0),
            (0.165, 0.0), (0.190, 0.0), (0.205, 0.0)]
    band = (11, 12, 13)

    def keep(p, phi):
        if p.z < TRI_FRINGE and abs(phi) < deg(40):
            return False
        if p.z < -0.100 and abs(phi) < deg(100):
            return False
        return True
    _wig(mb, S, half, rows, "hair", keep=keep, pole=WIG_POLE,
         matfn=lambda r, p, phi: "gold" if r in band else "hair")
    for sx in (1, -1):
        _lappet(mb, sx, [(0.084, 0.022, 0.000), (0.089, 0.046, -0.050), (0.090, 0.074, -0.095),
                         (0.088, 0.094, -0.150), (0.086, 0.104, -0.215)], 0.035, 0.020, "hair", top=0.7)
    return mb.finish("hair_tripartite", sharp=38.0)


@part("hair_cap", "neck", 800)
def hair_cap():
    """Lniana chusta (typu khat): opaska nad brwiami, boki nad uszami, z tyłu luźny worek opadający na kark."""
    mb = MB()
    S = Surf([(-0.050, 0.086, 0.030, -0.112, -0.040, 2.2), (-0.020, 0.104, 0.052, -0.134, -0.034, 2.2),
              (0.020, 0.108, 0.070, -0.142, -0.026, 2.2), (0.060, 0.104, 0.092, -0.140, -0.016, 2.2),
              (0.095, 0.100, 0.103, -0.132, -0.012, 2.2), (0.130, 0.097, 0.105, -0.122, -0.012, 2.2),
              (0.165, 0.086, 0.090, -0.106, -0.012, 2.1), (0.188, 0.064, 0.062, -0.080, -0.012, 2.0),
              (0.202, 0.034, 0.030, -0.046, -0.012, 2.0)])
    edge = angle_keys([(0, 0.121), (48, 0.121), (72, 0.107), (96, 0.102), (112, -0.020), (140, -0.044), (180, -0.050)])
    half = [0, 24, 48, 72, 84, 96, 112, 140, 180]
    rows = [((lambda phi: edge(phi)), 0.0025), ((lambda phi: edge(phi) + 0.018), 0.0025)]
    rows += [((lambda phi, f=f: lerp(edge(phi) + 0.020, 0.202, f)), 0.0) for f in (0.0, 0.22, 0.45, 0.68, 0.87, 1.0)]
    _wig(mb, S, half, rows, "linen", pole=Vector((0, -0.012, 0.208)))
    return mb.finish("hair_cap", sharp=50.0)


@part("hair_headband", "neck", 800)
def hair_headband():
    mb = MB()
    S = Surf([(-0.078, 0.098, 0.060, -0.116, -0.020, 2.2), (-0.040, 0.112, 0.076, -0.136, -0.015, 2.2),
              (0.010, 0.111, 0.088, -0.131, -0.012, 2.2), (0.070, 0.105, 0.098, -0.122, -0.012, 2.2),
              (0.125, 0.100, 0.102, -0.118, -0.012, 2.2), (0.165, 0.090, 0.088, -0.106, -0.012, 2.1),
              (0.190, 0.070, 0.062, -0.084, -0.012, 2.0), (0.203, 0.040, 0.032, -0.050, -0.012, 2.0)])
    hem = angle_keys([(0, -0.030), (82, -0.030), (115, -0.078), (180, -0.078)])
    fr = 0.118
    half = [0, 23, 46, 64, 82, 100, 120, 140, 160, 180]
    rows = [((lambda phi, f=f: lerp(hem(phi), fr, f)), 0.0) for f in (0.0, 0.25, 0.5, 0.75, 1.0)]
    rows += [(0.120, 0.004), (0.141, 0.004), (0.143, 0.0), (0.165, 0.0), (0.190, 0.0), (0.203, 0.0)]
    band = (4, 5, 6)
    keep = lambda p, phi: not (p.z < fr and abs(phi) < deg(46))
    _wig(mb, S, half, rows, "hair", keep=keep, pole=Vector((0, -0.012, 0.209)),
         matfn=lambda r, p, phi: "linen" if r in band else "hair")
    return mb.finish("hair_headband", sharp=45.0)


@part("beard", "neck", 250)
def beard():
    mb = MB()
    S = Surf([(-0.072, 0.020, 0.086, 0.040, 0.062, 2.0), (-0.060, 0.040, 0.100, 0.016, 0.050, 2.0),
              (-0.040, 0.056, 0.1065, -0.008, 0.040, 2.1), (-0.015, 0.067, 0.1085, -0.032, 0.028, 2.2),
              (0.010, 0.0765, 0.1065, -0.058, 0.012, 2.2), (0.040, 0.0845, 0.1040, -0.088, 0.000, 2.2),
              (0.075, 0.0865, 0.1000, -0.102, -0.010, 2.2)])
    top = angle_keys([(0, 0.009), (12, 0.009), (19, 0.024), (27, 0.040), (45, 0.046), (70, 0.058), (92, 0.070),
                      (120, 0.000), (180, -0.012)])
    half = [0, 12, 19, 27, 45, 70, 92, 120, 180]
    rows = [((lambda phi, f=f: lerp(-0.072, top(phi), f)), 0.0) for f in (0.14, 0.34, 0.56, 0.78, 1.0)]
    phis = full_phis(half)
    vr = surf_rows(mb, S, phis, rows)
    faces = mb.grid(vr, "hair")
    mb.cap(vr[0], "hair", up=False, centre=Vector((0, 0.062, -0.0765)))

    def move(v):
        d = Vector((-v.co.x, 0.02 - v.co.y, 0.0))
        return v.co + d.normalized() * min(0.02, 0.8 * d.length)
    mb.skirt(faces, move, "hair")
    # wąsy: łata nad górną wargą
    H = HEAD_SURF_M
    xw = 0.031

    def pt(u, t):
        x = u * xw
        zlo = MOUTH_Z + lip_heights(HEAD_M, abs(x))[0] + 0.0008
        zhi = 0.0405 - 0.0045 * u * u
        return H.phi_at_x(x, lerp(zlo, zhi, t)), lerp(zlo, zhi, t)
    faces, base = overlay(mb, H, pt, [-1, -0.6, -0.2, 0.2, 0.6, 1], [0.0, 1.0], 0.0055, "hair")
    mb.skirt(faces, lambda v: base[v], "hair")
    return mb.finish("beard", sharp=60.0)


# --------------------------------------------------------------------------------------
#  KORONY  (węzeł: neck)
# --------------------------------------------------------------------------------------
def _uraeus(mb, y0, z0, scale=1.0):
    """Kobra (ureusz) wznosząca się nad czołem; (y0, z0) = punkt na przedniej krawędzi opaski."""
    pts = [(0.000, 0.000), (0.006, 0.022), (0.012, 0.047), (0.014, 0.070), (0.021, 0.085), (0.034, 0.090), (0.044, 0.085)]
    sec = [(0.0060, 0.0050), (0.0080, 0.0050), (0.0160, 0.0045), (0.0150, 0.0045), (0.0070, 0.0055),
           (0.0065, 0.0050), (0.0030, 0.0030)]
    path = [Vector((0, y0 + p[0] * scale, z0 + p[1] * scale)) for p in pts]
    mb.tube(path, [(a * scale, b * scale) for a, b in sec], 6, "gold", ref=Vector((1, 0, 0)))


@part("crown_khepresh", "neck", 800)
def crown_khepresh():
    mb = MB()
    S = Surf([(0.030, 0.088, 0.100, -0.118, -0.012, 2.2), (0.110, 0.092, 0.103, -0.125, -0.014, 2.2),
              (0.160, 0.116, 0.111, -0.155, -0.024, 2.3), (0.210, 0.127, 0.108, -0.172, -0.034, 2.3),
              (0.260, 0.112, 0.086, -0.166, -0.042, 2.2), (0.300, 0.072, 0.036, -0.128, -0.048, 2.1),
              (0.318, 0.032, -0.010, -0.088, -0.050, 2.0)])
    edge = angle_keys([(0, 0.120), (50, 0.118), (75, 0.109), (100, 0.105), (125, 0.062), (150, 0.040), (180, 0.036)])
    half = [0, 20, 40, 58, 76, 94, 114, 136, 158, 180]
    rows = [((lambda phi: edge(phi)), 0.0035), ((lambda phi: edge(phi) + 0.027), 0.0035)]
    rows += [((lambda phi, f=f: lerp(edge(phi) + 0.029, 0.318, f)), 0.0) for f in (0.0, 0.18, 0.40, 0.62, 0.81, 0.93, 1.0)]
    _wig(mb, S, half, rows, "crown_blue", pole=Vector((0, -0.050, 0.3245)), inward=0.016,
         matfn=lambda r, p, phi: "gold" if r <= 1 else "crown_blue")
    _uraeus(mb, S.P(0.0, 0.122).y + 0.004, 0.122)
    # ogon kobry wijący się w górę korony
    ribbon(mb, S, lambda s: (0.10 * math.sin(s * 2.6 * PI) * (1 - 0.5 * s), lerp(0.185, 0.300, s)), 7, 0.0042, 0.004, "gold")
    return mb.finish("crown_khepresh", sharp=50.0)


def _nemes_ring(z):
    """18 punktów przekroju nemesu na wysokości z: u góry kopuła (elipsa), niżej kształt litery D
    z płaskimi „skrzydłami" za uszami."""
    dome = interp_keys([(0.118, 0.098, 0.105, -0.120), (0.136, 0.100, 0.104, -0.120), (0.165, 0.098, 0.095, -0.114),
                        (0.190, 0.086, 0.074, -0.096), (0.206, 0.056, 0.044, -0.062)], z)
    wide = interp_keys([(-0.050, 0.176, -0.026, -0.100), (0.000, 0.164, -0.026, -0.114), (0.050, 0.144, -0.026, -0.121),
                        (0.095, 0.116, -0.024, -0.121), (0.118, 0.099, -0.012, -0.120)], z)
    b = smooth(0.128, 0.092, z)
    half = [0, 25, 48, 66, 80, 90, 108, 130, 155, 180]
    w, yf, yb = dome
    W, yF, yB = wide
    E = 0.085
    xs = [0.0, 0.045, E, lerp(E, W, 0.5), lerp(E, W, 0.86), W]
    pts = []
    for i, a in enumerate(half):
        ar = math.radians(a)
        s, c = math.sin(ar), math.cos(ar)
        bb = (yf + 0.012) if c >= 0 else (-0.012 - yb)
        r = ((abs(s) / w) ** 2.3 + (abs(c) / bb) ** 2.3) ** (-1 / 2.3)
        pd = Vector((r * s, -0.012 + r * c, z))
        if i <= 5:
            pw = Vector((xs[i], yF - (0.005 if i == 5 else 0.0), z))
        else:
            yc = yF - 0.005
            bb = yc - yB
            r = ((abs(s) / W) ** 2.2 + (abs(c) / bb) ** 2.2) ** (-1 / 2.2)
            pw = Vector((r * s, yc + r * c, z))
        pts.append(pd.lerp(pw, b))
    return pts + [Vector((-p.x, p.y, p.z)) for p in reversed(pts[1:-1])]


@part("crown_nemes", "neck", 800)
def crown_nemes():
    mb = MB()
    zs = [-0.050, -0.022, 0.006, 0.032, 0.056, 0.078, 0.098, 0.118, 0.136, 0.155, 0.174, 0.192, 0.206]
    vr = mb.rows([_nemes_ring(z) for z in zs])
    n = len(vr[0])

    def mask(r, c):
        return not (zs[r + 1] <= 0.118 and (c in (0, 1) or c in (n - 1, n - 2)))

    def matfn(r, c):
        if r == 7:
            return "gold"
        return "stripe_a" if r % 2 == 0 else "stripe_b"
    faces = mb.grid(vr, "stripe_a", mask=mask, matfn=matfn)
    faces += mb.cap(vr[-1], "stripe_a", up=True, centre=Vector((0, -0.012, 0.214)))

    def move(v):
        d = Vector((-v.co.x, -0.040 - v.co.y, 0.0))
        return v.co + d.normalized() * max(0.0, d.length - 0.040)
    mb.skirt(faces, move, "stripe_b")
    stripes = ["stripe_a", "stripe_b"]
    for sx in (1, -1):
        _lappet(mb, sx, [(0.112, -0.030, -0.020), (0.106, 0.004, -0.056), (0.098, 0.042, -0.084), (0.092, 0.072, -0.112),
                         (0.089, 0.091, -0.146), (0.087, 0.101, -0.184), (0.086, 0.106, -0.225)], 0.032, 0.012, stripes, segs=6)
    # warkocz z tyłu
    mb.tube([(0, -0.092, -0.035), (0, -0.108, -0.075), (0, -0.116, -0.115), (0, -0.120, -0.150)],
            [0.026, 0.021, 0.016, 0.011], 6, "stripe_a", ref=Vector((1, 0, 0)), matfn=lambda r, c: stripes[(r + 1) % 2])
    _uraeus(mb, 0.107, 0.124, scale=0.92)
    return mb.finish("crown_nemes", sharp=48.0)


@part("crown_plumes", "neck", 800)
def crown_plumes():
    mb = MB()
    yc = -0.012
    # modius
    prof = [(0.066, 0.196), (0.072, 0.200), (0.084, 0.262), (0.078, 0.266)]
    rings = [[Vector((r * math.sin(a), yc + r * math.cos(a), z)) for a in uniform_phis(14)] for (r, z) in prof]
    mb.loft(rings, "gold")
    # dwa wysokie pióra
    for sx in (1, -1):
        rings = []
        for (f, hw) in [(0.0, 0.015), (0.12, 0.023), (0.45, 0.029), (0.78, 0.027), (0.93, 0.017), (1.0, 0.006)]:
            z = 0.258 + 0.335 * f
            x = sx * (0.029 + 0.020 * f)
            th = lerp(0.0065, 0.003, f)
            rings.append([Vector((x, yc + th, z)), Vector((x + hw, yc, z)), Vector((x, yc - th, z)), Vector((x - hw, yc, z))])
        mb.loft(rings, "gold")
    # tarcza słoneczna i rogi
    cz, cy, R = 0.322, yc + 0.020, 0.050
    front = mb.v(Vector((0, cy + 0.007, cz)))
    back = mb.v(Vector((0, cy - 0.007, cz)))
    rim = [mb.v(Vector((R * math.sin(a), cy, cz + R * math.cos(a)))) for a in uniform_phis(14)]
    for k in range(14):
        j = (k + 1) % 14
        mb.fo([rim[k], rim[j], front], "crown_red", ref_dir=Vector((0, 1, 0)))
        mb.fo([rim[j], rim[k], back], "crown_red", ref_dir=Vector((0, -1, 0)))
    for sx in (1, -1):
        mb.tube([(sx * 0.040, cy, 0.262), (sx * 0.064, cy, 0.290), (sx * 0.074, cy, 0.330), (sx * 0.068, cy, 0.372),
                 (sx * 0.052, cy, 0.402)], [0.0085, 0.008, 0.007, 0.0055, 0.0025], 4, "gold", ref=Vector((0, 1, 0)))
    return mb.finish("crown_plumes", sharp=40.0)


# --------------------------------------------------------------------------------------
#  OZDOBY TUŁOWIA  (węzeł: spine)
# --------------------------------------------------------------------------------------
@part("collar", "spine", 400)
def collar():
    mb = MB()
    S = TORSO_M
    phis = uniform_phis(22)
    z_in = 0.553
    X0 = 0.176

    def z_out(phi):
        amp = 0.103 + 0.052 * (0.5 + 0.5 * math.cos(phi))
        z = 0.47
        for _ in range(40):
            x = S.base(phi, z).x
            z = 0.5 * z + 0.5 * (z_in - amp * math.sqrt(max(0.04, 1.0 - (x / X0) ** 2)))
        return z
    zo = [z_out(p) for p in phis]
    fr = [0.0, 0.20, 0.42, 0.64, 0.86, 1.0]
    rows = []
    for f in reversed(fr):                 # od zewnętrznego (dolnego) brzegu ku szyi
        rows.append([mb.v(S.P(phi, lerp(z_in, zo[j], f), 0.0085 if f < 1.0 else 0.0075)) for j, phi in enumerate(phis)])
    mats = ["gold", "collar_a", "collar_b", "collar_a", "collar_b"]
    faces = mb.grid(rows, "gold", matfn=lambda r, c: mats[r])
    base = {}
    for j, phi in enumerate(phis):
        base[rows[0][j]] = S.P(phi, zo[j] - 0.004, -0.002)
        p = rows[-1][j].co
        d = Vector((-p.x, -0.012 - p.y, 0.0))
        base[rows[-1][j]] = p + d.normalized() * 0.014 + Vector((0, 0, 0.004))
    mb.skirt(faces, lambda v: base[v], "gold")
    return mb.finish("collar", sharp=50.0)


def _diag_band(mb, S, sign, k, c, width, ncols, off, mat, zmin=0.0, zmax=0.556, edge=0.0020):
    """Skośna szarfa owinięta wokół tułowia: pas między płaszczyznami z + sign*k*x = c ± h."""
    h = 0.5 * width * math.sqrt(1.0 + k * k)
    phis = uniform_phis(ncols)

    def solve(phi, target):
        def f(z):
            return z + sign * k * S.P0(phi, z).x - target
        if f(zmin) >= 0:
            return zmin
        steps = 56
        prev = zmin
        for i in range(1, steps + 1):
            z = zmin + (zmax - zmin) * i / steps
            if f(z) >= 0:
                lo, hi = prev, z
                for _ in range(24):
                    m = 0.5 * (lo + hi)
                    if f(m) >= 0:
                        hi = m
                    else:
                        lo = m
                return 0.5 * (lo + hi)
            prev = z
        return zmax
    cols = []
    for phi in phis:
        zl, zh = solve(phi, c - h), solve(phi, c + h)
        zh = max(zh, zl + 0.02)
        cols.append((zl, zh))
    rows = []
    for (t, o) in [(0.0, edge), (0.3, off), (0.7, off), (1.0, edge)]:
        rows.append([mb.v(S.P(phi, lerp(cols[j][0], cols[j][1], t), o)) for j, phi in enumerate(phis)])
    mb.grid(rows, mat)


@part("sash", "spine", 150)
def sash():
    mb = MB()
    _diag_band(mb, TORSO_M, +1.0, 1.724, 0.3125, 0.088, 22, 0.0090, "linen", zmin=0.040, edge=0.0025)
    return mb.finish("sash", sharp=50.0)


@part("robe_band", "spine", 150)
def robe_band():
    mb = MB()
    _diag_band(mb, TORSO_M, -1.0, 1.60, 0.328, 0.070, 22, 0.0115, "trim1", zmin=0.052, edge=0.0035)
    return mb.finish("robe_band", sharp=50.0)


@part("vizier_straps", "spine", 150)
def vizier_straps():
    mb = MB()
    S = TORSO_M
    phi0 = S.phi_at_x(0.082, 0.40)

    phi1 = S.phi_at_x(0.052, 0.550)

    def path(s):
        # od prawego przodu szaty (s=0) po obojczyku do boku szyi, wokół karku (s=0.5) i symetrycznie w dół
        t = abs(2 * s - 1)                       # 1 z przodu, 0 na karku
        if t > 0.32:
            u = (t - 0.32) / 0.68
            z = lerp(0.550, 0.396, u)
            phi = S.phi_at_x(lerp(0.052, 0.084, u), z)
        else:
            u = t / 0.32
            z = lerp(0.553, 0.550, u)
            phi = lerp(PI, phi1, u)
        return (phi if s < 0.5 else -phi), z
    ribbon(mb, S, path, 22, 0.0125, 0.0055, "garment", edge_off=0.0012)
    return mb.finish("vizier_straps", sharp=50.0)


# --------------------------------------------------------------------------------------
#  SZATY  (węzeł: hips)
# --------------------------------------------------------------------------------------
def _garment_shell(mb, S, phis, rowspec, mat, matfn=None, shade="garment_shade", hem_in=0.014, hem_up=0.030,
                   top_mat=None):
    """Zamknięta powłoka szaty: ściana boczna + denko u góry (schowane w tułowiu) + podwinięty
    rąbek i cofnięte denko u dołu (żeby od spodu nie było widać „na wylot")."""
    vr = surf_rows(mb, S, phis, rowspec)
    mb.grid(vr, mat, matfn=matfn)
    top = vr[-1]
    cen = Vector((0, 0, 0))
    for v in top:
        cen += v.co
    cen /= len(top)
    mb.cap(top, top_mat or shade, up=True, centre=cen - Vector((0, 0, 0.012)))
    bot = vr[0]
    bc = Vector((0, 0, 0))
    for v in bot:
        bc += v.co
    bc /= len(bot)
    inner = []
    for v in bot:
        d = Vector((bc.x - v.co.x, bc.y - v.co.y, 0.0))
        inner.append(mb.v(v.co + d.normalized() * hem_in + Vector((0, 0, hem_up))))
    mb.grid([inner, bot], shade, flip=True)
    mb.cap(inner, shade, up=False, centre=bc + Vector((0, 0, hem_up)))
    return vr


def _pleat(amp):
    return lambda phi, j: amp if j % 2 == 0 else -amp


def _trapezoid(mb, S, z_top, z_bot, hw_top, hw_bot, nrows, us, off, mat, matfn=None, edge="garment_shade"):
    zs = [lerp(z_bot, z_top, i / nrows) for i in range(nrows + 1)]

    def pt(u, z):
        hw = lerp(hw_bot, hw_top, (z - z_bot) / (z_top - z_bot))
        return S.phi_at_x(u * hw, z), z
    faces, base = overlay(mb, S, pt, us, zs, off, mat, matfn=matfn)
    mb.skirt(faces, lambda v: base[v], edge)
    return faces


KILT_SHORT = Surf([(-0.300, 0.200, 0.212, -0.208, 0.000, 2.0), (-0.150, 0.192, 0.180, -0.180, -0.002, 2.1),
                   (-0.040, 0.180, 0.140, -0.145, -0.004, 2.2), (0.050, 0.171, 0.112, -0.118, -0.005, 2.3)])


@part("kilt_short", "hips", 1000)
def kilt_short():
    mb = MB()
    S = KILT_SHORT
    rows = [(-0.300, 0.0), (-0.200, 0.0), (-0.100, 0.0), (-0.006, 0.0), (-0.003, 0.005), (0.050, 0.005)]
    _garment_shell(mb, S, uniform_phis(24), rows, "garment")
    # zakładka: wierzchnia warstwa owinięcia ze skośną, zaokrągloną krawędzią

    def pt(u, z):
        t = clamp((-0.006 - z) / 0.294, 0.0, 1.0)
        edge = deg(lerp(30.0, -6.0, t ** 1.6))
        return lerp(deg(-80.0), edge, u), z
    faces, base = overlay(mb, S, pt, [0.0, 0.25, 0.5, 0.75, 1.0], [-0.300, -0.200, -0.100, -0.006],
                          lambda u, z: 0.0065 * smooth(0.0, 0.4, u), "garment")
    mb.skirt(faces, lambda v: base[v], "garment_shade")
    return mb.finish("kilt_short", sharp=50.0)


KILT_MID = Surf([(-0.420, 0.205, 0.225, -0.220, 0.000, 2.0), (-0.250, 0.198, 0.198, -0.196, -0.002, 2.0),
                 (-0.100, 0.186, 0.160, -0.162, -0.003, 2.1), (-0.020, 0.176, 0.128, -0.132, -0.004, 2.2),
                 (0.050, 0.171, 0.112, -0.118, -0.005, 2.3)])


def _kilt_mid_shell(mb, belt_mat, belt_top=0.050, belt_off=0.006):
    rows = [(-0.420, _pleat(0.0045)), (-0.280, _pleat(0.0038)), (-0.140, _pleat(0.0030)), (-0.014, _pleat(0.0020)),
            (-0.010, belt_off), (belt_top, belt_off)]
    return _garment_shell(mb, KILT_MID, uniform_phis(48), rows, "garment",
                          matfn=lambda r, c: belt_mat if r >= 3 else "garment")


@part("kilt_mid", "hips", 1000)
def kilt_mid():
    mb = MB()
    _kilt_mid_shell(mb, "garment")
    _trapezoid(mb, KILT_MID, -0.012, -0.370, 0.036, 0.080, 3, [-1, -0.5, 0, 0.5, 1], 0.015, "garment")
    return mb.finish("kilt_mid", sharp=24.0)


@part("kilt_royal", "hips", 1000)
def kilt_royal():
    mb = MB()
    _kilt_mid_shell(mb, "gold", belt_top=0.062, belt_off=0.0075)
    _trapezoid(mb, KILT_MID, -0.012, -0.400, 0.028, 0.072, 6, [-1, 0, 1], 0.017, "gold",
               matfn=lambda r, c: "gold" if r % 2 == 0 else "trim1", edge="gold")
    return mb.finish("kilt_royal", sharp=24.0)


KILT_LONG = Surf([(-0.740, 0.225, 0.250, -0.245, 0.000, 2.0), (-0.450, 0.208, 0.215, -0.212, -0.002, 2.0),
                  (-0.200, 0.194, 0.178, -0.180, -0.003, 2.1), (-0.030, 0.177, 0.130, -0.134, -0.004, 2.2),
                  (0.050, 0.171, 0.112, -0.118, -0.005, 2.3)])


@part("kilt_long", "hips", 1000)
def kilt_long():
    mb = MB()
    S = KILT_LONG
    rows = [(-0.740, _pleat(0.0050)), (-0.500, _pleat(0.0042)), (-0.260, _pleat(0.0032)), (-0.014, _pleat(0.0020)),
            (-0.010, 0.006), (0.050, 0.006)]
    _garment_shell(mb, S, uniform_phis(40), rows, "garment", matfn=lambda r, c: "garment_shade" if r >= 3 else "garment")
    # węzeł pasa i dwa zwisające końce
    k = S.P(0.0, 0.020, 0.010)
    mb.ellipsoid(k, (0.024, 0.014, 0.020), "garment_shade", segs=8, rings=4)
    _trapezoid(mb, S, 0.012, -0.330, 0.020, 0.046, 3, [-1, 0, 1], 0.013, "garment_shade")
    return mb.finish("kilt_long", sharp=24.0)


ROBE_VIZIER = Surf([(-0.740, 0.235, 0.260, -0.255, 0.000, 2.0), (-0.400, 0.215, 0.220, -0.215, -0.002, 2.0),
                    (-0.100, 0.198, 0.170, -0.168, -0.003, 2.1), (0.100, 0.190, 0.142, -0.132, -0.004, 2.2),
                    (0.250, 0.183, 0.132, -0.118, -0.005, 2.3), (0.360, 0.181, 0.132, -0.113, -0.005, 2.4),
                    (0.430, 0.186, 0.121, -0.111, -0.006, 2.4)])


@part("robe_vizier", "hips", 1000)
def robe_vizier():
    mb = MB()
    S = ROBE_VIZIER
    rows = [(-0.740, 0.0), (-0.500, 0.0), (-0.250, 0.0), (0.000, 0.0), (0.150, 0.0), (0.280, 0.0), (0.386, 0.0),
            (0.389, 0.004), (0.430, 0.004)]
    _garment_shell(mb, S, uniform_phis(24), rows, "garment", matfn=lambda r, c: "garment_shade" if r >= 6 else "garment")
    ribbon(mb, S, lambda s: (0.0, lerp(0.384, -0.735, s)), 8, 0.017, 0.007, "garment", edge_off=0.0005)
    return mb.finish("robe_vizier", sharp=50.0)


DRESS = Surf([(-0.760, 0.190, 0.200, -0.200, 0.000, 2.0), (-0.450, 0.174, 0.186, -0.180, -0.002, 2.0),
              (-0.250, 0.176, 0.158, -0.160, -0.003, 2.1), (-0.100, 0.176, 0.132, -0.140, -0.004, 2.2),
              (-0.030, 0.169, 0.108, -0.118, -0.005, 2.3), (0.000, 0.162, 0.0965, -0.1085, -0.005, 2.3),
              (0.025, 0.1555, 0.0925, -0.1035, -0.005, 2.3), (0.055, 0.1475, 0.0900, -0.0980, -0.005, 2.3)])


@part("dress", "hips", 1000)
def dress():
    mb = MB()
    rows = [(-0.760, 0.004), (-0.722, 0.004), (-0.719, 0.0), (-0.600, 0.0), (-0.420, 0.0), (-0.250, 0.0),
            (-0.100, 0.0), (-0.030, 0.0), (0.010, 0.0), (0.055, 0.0)]
    _garment_shell(mb, DRESS, uniform_phis(24), rows, "garment", matfn=lambda r, c: "garment_shade" if r <= 1 else "garment",
                   top_mat="garment")
    return mb.finish("dress", sharp=50.0)


ROBE = Surf([(-0.770, 0.245, 0.270, -0.262, 0.000, 2.0), (-0.450, 0.220, 0.225, -0.220, -0.002, 2.0),
             (-0.200, 0.200, 0.180, -0.180, -0.003, 2.1), (-0.030, 0.184, 0.135, -0.140, -0.004, 2.2),
             (0.062, 0.176, 0.116, -0.122, -0.005, 2.3)])


@part("robe", "hips", 1000)
def robe():
    mb = MB()
    S = ROBE
    rows = [(-0.770, 0.012), (-0.715, 0.007), (-0.712, 0.0), (-0.610, 0.0), (-0.607, 0.012), (-0.555, 0.007),
            (-0.552, 0.0), (-0.400, 0.0), (-0.220, 0.0), (-0.060, 0.0), (-0.012, 0.0), (-0.008, 0.011), (0.062, 0.011)]

    def matfn(r, c):
        if r <= 1:
            return "trim1"
        if r in (3, 4, 5):
            return "trim2"
        if r >= 10:
            return "garment_shade"
        return "garment"
    _garment_shell(mb, S, uniform_phis(24), rows, "garment", matfn=matfn)
    # obszyta krawędź owinięcia: od lewego biodra skośnie w dół ku przodowi
    ribbon(mb, S, lambda s: (deg(lerp(-62.0, 18.0, s ** 0.8)), lerp(-0.012, -0.552, s)), 8, 0.017, 0.009, "trim1",
           edge_off=0.002)
    return mb.finish("robe", sharp=50.0)
