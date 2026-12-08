"""Architektura egipska (Nowe Państwo, Amenhotep III): kolumny, pylon, mury, bramy, domy, rusztowania.

Wszystkie bryły budowane są z list ścian (klasa Faces) z jawnie wymuszonym zwrotem normalnych
(parametr hint), dzięki czemu wnęki i otwory nie zależą od automatycznego przeliczania normalnych.
"""
import math

import bpy  # musi być przed bmesh/mathutils
import bmesh
from mathutils import Vector

from kit_common import piece, mat, box, beam, cylinder, shade_smooth

Z = Vector((0.0, 0.0, 1.0))

# pasy malowane gzymsu (materiał, waga szerokości)
STRIPES = (("paint_blue", 3), ("paint_white", 1), ("paint_red", 3), ("paint_white", 1),
           ("paint_green", 3), ("paint_white", 1))
STRIPES_Y = (("paint_blue", 3), ("paint_yellow", 1), ("paint_red", 3), ("paint_yellow", 1),
             ("paint_green", 3), ("paint_yellow", 1))


# --------------------------------------------------------------------------- narzędzia siatki

def _normal(pts):
    n = Vector((0.0, 0.0, 0.0))
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


class Faces:
    """Zbiornik ścian (lista punktów + nazwa materiału); hint = przybliżony kierunek normalnej."""

    def __init__(self):
        self.items = []

    def add(self, pts, material, hint=None):
        pts = [Vector(p) for p in pts]
        if hint is not None and _normal(pts).dot(Vector(hint)) < 0:
            pts.reverse()
        self.items.append((pts, material))

    def obj(self, name, smooth=False, angle=40.0):
        bm = bmesh.new()
        cache = {}
        slots = []
        for pts, m in self.items:
            vs = []
            for p in pts:
                key = (round(p.x, 4), round(p.y, 4), round(p.z, 4))
                v = cache.get(key)
                if v is None:
                    v = cache[key] = bm.verts.new(p)
                if v not in vs:
                    vs.append(v)
            if len(vs) < 3:
                continue
            try:
                f = bm.faces.new(vs)
            except ValueError:
                continue
            if m not in slots:
                slots.append(m)
            f.material_index = slots.index(m)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        for m in slots:
            me.materials.append(mat(m))
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        if smooth:
            shade_smooth(ob, angle)
        return ob


def _lerp_fn(a, b, z0, z1):
    if abs(z1 - z0) < 1e-9:
        return lambda z: a
    return lambda z: a + (b - a) * (z - z0) / (z1 - z0)


class Side:
    """Płaszczyzna ściany (może być pochylona): P(u, z, d) = punkt, d = głębokość w głąb muru."""

    def __init__(self, udir, n, off, umin, umax, z0, z1):
        self.udir = Vector(udir)
        self.n = Vector(n)
        self.off = off
        self.umin = umin
        self.umax = umax
        self.z0 = z0
        self.z1 = z1

    def P(self, u, z, d=0.0):
        return self.udir * u + self.n * (self.off(z) - d) + Z * z


def box_sides(r0, r1, z0, z1):
    """r0, r1 = (x0, x1, y0, y1) na poziomach z0 i z1."""
    x0 = _lerp_fn(r0[0], r1[0], z0, z1)
    x1 = _lerp_fn(r0[1], r1[1], z0, z1)
    y0 = _lerp_fn(r0[2], r1[2], z0, z1)
    y1 = _lerp_fn(r0[3], r1[3], z0, z1)
    return {
        "front": Side((1, 0, 0), (0, -1, 0), lambda z: -y0(z), x0, x1, z0, z1),
        "back": Side((1, 0, 0), (0, 1, 0), y1, x0, x1, z0, z1),
        "left": Side((0, 1, 0), (-1, 0, 0), lambda z: -x0(z), y0, y1, z0, z1),
        "right": Side((0, 1, 0), (1, 0, 0), x1, y0, y1, z0, z1),
    }


def op(u0, u1, z0, z1, depth=0.25, back="dark_void", reveal=None):
    """Otwór/wnęka w ścianie; depth=None → otwór na wylot (bez tła i ościeży)."""
    return dict(u0=u0, u1=u1, z0=z0, z1=z1, depth=depth, back=back, reveal=reveal)


def wall(F, side, material, openings=(), bands=()):
    """Ściana z prostokątnymi wnękami (openings) i poziomymi pasami materiału bands=[(z0, z1, mat)]."""
    z0, z1 = side.z0, side.z1
    us = sorted(set([o["u0"] for o in openings] + [o["u1"] for o in openings]))
    zs = set([z0, z1])
    for o in openings:
        zs.update((o["z0"], o["z1"]))
    for b in bands:
        zs.update((b[0], b[1]))
    zs = sorted(z for z in zs if z0 - 1e-9 <= z <= z1 + 1e-9)
    cols = ["min"] + us + ["max"]

    def U(c, z):
        return side.umin(z) if c == "min" else side.umax(z) if c == "max" else c

    P = side.P
    for zi in range(len(zs) - 1):
        za, zb = zs[zi], zs[zi + 1]
        zm = (za + zb) / 2
        for ci in range(len(cols) - 1):
            ca, cb = cols[ci], cols[ci + 1]
            um = (U(ca, zm) + U(cb, zm)) / 2
            o = next((o for o in openings if o["u0"] < um < o["u1"] and o["z0"] < zm < o["z1"]), None)
            if o is None:
                m = material
                for b in bands:
                    if b[0] < zm < b[1]:
                        m = b[2]
                d = 0.0
            elif o["depth"] is None:
                continue
            else:
                m = o["back"]
                d = o["depth"]
            F.add([P(U(ca, za), za, d), P(U(cb, za), za, d), P(U(cb, zb), zb, d), P(U(ca, zb), zb, d)],
                  m, side.n)
    for o in openings:
        d = o["depth"]
        if d is None:
            continue
        rv = o["reveal"] or material
        a, b, c, e = o["u0"], o["u1"], o["z0"], o["z1"]
        zz = [z for z in zs if c - 1e-9 <= z <= e + 1e-9]
        for k in range(len(zz) - 1):
            za, zb = zz[k], zz[k + 1]
            F.add([P(a, za), P(a, za, d), P(a, zb, d), P(a, zb)], rv, side.udir)
            F.add([P(b, za), P(b, za, d), P(b, zb, d), P(b, zb)], rv, -side.udir)
        F.add([P(a, e), P(b, e), P(b, e, d), P(a, e, d)], rv, -Z)
        if c > z0 + 1e-6:
            F.add([P(a, c), P(b, c), P(b, c, d), P(a, c, d)], rv, Z)


def block(F, r0, r1, z0, z1, mats, openings=None, bands=None, top=True, bottom=False, skip=()):
    """Bryła o prostokątnej podstawie r0 (na z0) i r1 (na z1) — mury pochylone, skrzynki.
    mats: nazwa lub słownik front/back/left/right/top/bottom/default."""
    if r1 is None:
        r1 = r0
    sides = box_sides(r0, r1, z0, z1)

    def m(key):
        if isinstance(mats, str):
            return mats
        return mats.get(key, mats.get("default"))

    for key, s in sides.items():
        if key in skip:
            continue
        ops = (openings or {}).get(key, ())
        if isinstance(bands, dict):
            bds = bands.get(key, bands.get("all", ()))
        else:
            bds = bands or ()
        wall(F, s, m(key), ops, bds)
    if top:
        F.add([(r1[0], r1[2], z1), (r1[1], r1[2], z1), (r1[1], r1[3], z1), (r1[0], r1[3], z1)], m("top"), Z)
    if bottom:
        F.add([(r0[0], r0[2], z0), (r0[1], r0[2], z0), (r0[1], r0[3], z0), (r0[0], r0[3], z0)], m("bottom"), -Z)
    return sides


def bx(F, cx, cy, z0, sx, sy, sz, mats, top=True, bottom=False, lean=(0.0, 0.0), top_scale=(1.0, 1.0)):
    """Prostopadłościan o środku podstawy (cx, cy, z0); lean przesuwa górę, top_scale ją zwęża."""
    r0 = (cx - sx / 2, cx + sx / 2, cy - sy / 2, cy + sy / 2)
    tx, ty = sx * top_scale[0], sy * top_scale[1]
    r1 = (cx + lean[0] - tx / 2, cx + lean[0] + tx / 2, cy + lean[1] - ty / 2, cy + lean[1] + ty / 2)
    block(F, r0, r1, z0, z0 + sz, mats, top=top, bottom=bottom)


def plate_poly(F, side, pts, proud, material, rim=None):
    """Płaska nakładka o obrysie pts=[(u, z)] wystająca proud przed płaszczyznę ściany."""
    P = side.P
    F.add([P(u, z, -proud) for u, z in pts], material, side.n)
    cu = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    c = P(cu, cz, -proud)
    for i in range(len(pts)):
        (ua, za), (ub, zb) = pts[i], pts[(i + 1) % len(pts)]
        mid = (P(ua, za, -proud) + P(ub, zb, -proud)) / 2
        F.add([P(ua, za, -proud), P(ub, zb, -proud), P(ub, zb, 0.0), P(ua, za, 0.0)], rim or material, mid - c)


def plate(F, side, u0, u1, z0, z1, proud, material, rim=None):
    plate_poly(F, side, [(u0, z0), (u1, z0), (u1, z1), (u0, z1)], proud, material, rim)


def lathe_m(name, profile, segments, material, smooth=True, cap_bottom=None, cap_top=None,
            radial=None, origin=(0.0, 0.0, 0.0), angle=40.0):
    """Bryła obrotowa z materiałem per ściana: material = nazwa albo f(pas k, segment i).
    radial(a) = mnożnik promienia dla kąta a (przekroje falowane)."""
    F = Faces()
    ox, oy, oz = origin
    rings = []
    for (r, z) in profile:
        ring = []
        for i in range(segments):
            a = 2 * math.pi * i / segments
            rr = r * (radial(a) if radial else 1.0)
            ring.append(Vector((ox + rr * math.cos(a), oy + rr * math.sin(a), oz + z)))
        rings.append(ring)
    for k in range(len(rings) - 1):
        a, b = rings[k], rings[k + 1]
        for i in range(segments):
            j = (i + 1) % segments
            m = material(k, i) if callable(material) else material
            if isinstance(m, tuple):
                # (materiał dolnego trójkąta, materiał górnego, przekątna) — spiczaste listki/działki
                m_lo, m_hi, diag = m
                if diag == 0:
                    F.add((a[i], a[j], b[j]), m_lo)
                    F.add((a[i], b[j], b[i]), m_hi)
                else:
                    F.add((a[i], a[j], b[i]), m_lo)
                    F.add((a[j], b[j], b[i]), m_hi)
            else:
                F.add((a[i], a[j], b[j], b[i]), m)
    if cap_bottom:
        F.add(list(reversed(rings[0])), cap_bottom)
    if cap_top:
        F.add(rings[-1], cap_top)
    return F.obj(name, smooth=smooth, angle=angle)


def lathe_bands(name, items, segments, **kw):
    """items = [(r, z, materiał pasa powyżej tego pierścienia), ...]; materiał może być f(i)."""
    profile = [(r, z) for r, z, _ in items]
    mats = [m for _, _, m in items]

    def mf(k, i):
        m = mats[k]
        return m(i) if callable(m) else m

    return lathe_m(name, profile, segments, mf, **kw)


# --------------------------------------------------------------------------- gzymsy i wałki

def cavetto_profile(h, flare, n=4, fillet=0.18):
    """Profil gzymsu z wklęską: [(wysięg, wysokość)] od dołu; na górze prosta listwa."""
    hc = h * (1.0 - fillet)
    th = math.radians(78.0)
    pts = []
    for k in range(n + 1):
        t = th * k / n
        pts.append((flare * (1 - math.cos(t)) / (1 - math.cos(th)), hc * math.sin(t) / math.sin(th)))
    pts.append((flare, h))
    return pts


def cavetto_strip(F, p0, p1, n, z0, h, flare, miter0=1.0, miter1=1.0, unit=1.5, pattern=STRIPES,
                  fillet_mat="sandstone", nseg=4):
    """Odcinek gzymsu od p0 do p1 (xy u podstawy), n = normalna na zewnątrz; miter=1 → narożnik 90°."""
    p0 = Vector((p0[0], p0[1], 0.0))
    p1 = Vector((p1[0], p1[1], 0.0))
    n = Vector(n)
    d = p1 - p0
    length = d.length
    d.normalize()
    prof = cavetto_profile(h, flare, nseg)
    nun = max(1, int(round(length / unit)))
    tot = float(sum(w for _, w in pattern))
    ts, mats = [0.0], []
    for ui in range(nun):
        acc = 0.0
        for m, w in pattern:
            acc += w
            ts.append((ui + acc / tot) / nun)
            mats.append(m)

    def pt(t, k):
        off, dz = prof[k]
        a = p0 - d * (off * miter0)
        b = p1 + d * (off * miter1)
        return a + (b - a) * t + n * off + Z * (z0 + dz)

    last = len(prof) - 2
    for s, m in enumerate(mats):
        for k in range(len(prof) - 1):
            F.add([pt(ts[s], k), pt(ts[s + 1], k), pt(ts[s + 1], k + 1), pt(ts[s], k + 1)],
                  fillet_mat if k == last else m, n)


def cavetto_ring(F, x0, x1, y0, y1, z0, h, flare, unit=1.5, pattern=STRIPES, top_mat="sandstone",
                 fillet_mat="sandstone", bottom_mat=None, nseg=4):
    """Gzyms z wklęską dookoła prostokąta (x0..x1, y0..y1) z płaskim wierzchem."""
    kw = dict(unit=unit, pattern=pattern, fillet_mat=fillet_mat, nseg=nseg)
    cavetto_strip(F, (x0, y0), (x1, y0), (0, -1, 0), z0, h, flare, **kw)
    cavetto_strip(F, (x1, y0), (x1, y1), (1, 0, 0), z0, h, flare, **kw)
    cavetto_strip(F, (x1, y1), (x0, y1), (0, 1, 0), z0, h, flare, **kw)
    cavetto_strip(F, (x0, y1), (x0, y0), (-1, 0, 0), z0, h, flare, **kw)
    zt = z0 + h
    f = flare
    F.add([(x0 - f, y0 - f, zt), (x1 + f, y0 - f, zt), (x1 + f, y1 + f, zt), (x0 - f, y1 + f, zt)], top_mat, Z)
    if bottom_mat:
        F.add([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], bottom_mat, -Z)


def cavetto_wall_top(F, x0, x1, y0, y1, z0, h, flare, unit=1.5, pattern=STRIPES, top_mat="sandstone",
                     end_mat="sandstone", fillet_mat="sandstone", ends=True, nseg=4):
    """Gzyms na dwóch długich bokach muru biegnącego wzdłuż X, z płaskimi końcami (do kafelkowania)."""
    kw = dict(unit=unit, pattern=pattern, fillet_mat=fillet_mat, nseg=nseg, miter0=0.0, miter1=0.0)
    cavetto_strip(F, (x0, y0), (x1, y0), (0, -1, 0), z0, h, flare, **kw)
    cavetto_strip(F, (x1, y1), (x0, y1), (0, 1, 0), z0, h, flare, **kw)
    zt = z0 + h
    f = flare
    F.add([(x0, y0 - f, zt), (x1, y0 - f, zt), (x1, y1 + f, zt), (x0, y1 + f, zt)], top_mat, Z)
    if ends:
        prof = cavetto_profile(h, flare, nseg)
        for x, sgn in ((x0, -1), (x1, 1)):
            for k in range(len(prof) - 1):
                (oa, za), (ob, zb) = prof[k], prof[k + 1]
                F.add([(x, y0 - oa, z0 + za), (x, y1 + oa, z0 + za), (x, y1 + ob, z0 + zb), (x, y0 - ob, z0 + zb)],
                      end_mat, (sgn, 0, 0))


def torus_ring(name, x0, x1, y0, y1, z, r, material="sandstone", seg=8):
    """Wałek (torus) obiegający prostokąt na wysokości z — narożniki na ucios."""
    F = Faces()
    corners = [(x0, y0, -1, -1), (x1, y0, 1, -1), (x1, y1, 1, 1), (x0, y1, -1, 1)]
    rings, centers = [], []
    for (x, y, sx, sy) in corners:
        ring = []
        for k in range(seg):
            a = 2 * math.pi * k / seg
            c, s = math.cos(a) * r, math.sin(a) * r
            ring.append(Vector((x + sx * c, y + sy * c, z + s)))
        rings.append(ring)
        centers.append(Vector((x, y, z)))
    for i in range(4):
        j = (i + 1) % 4
        mid = (centers[i] + centers[j]) / 2
        d = (centers[j] - centers[i]).normalized()
        for k in range(seg):
            l = (k + 1) % seg
            pts = [rings[i][k], rings[j][k], rings[j][l], rings[i][l]]
            v = (pts[0] + pts[1] + pts[2] + pts[3]) / 4 - mid
            F.add(pts, material, v - d * v.dot(d))
    return F.obj(name, smooth=True, angle=50.0)


def tube(name, p0, p1, r, material="sandstone", seg=8, cap0=False, cap1=True):
    """Wałek między p0 i p1 o poziomych pierścieniach końcowych (wałki narożne pochylonych murów)."""
    F = Faces()
    rings = []
    for p in (Vector(p0), Vector(p1)):
        rings.append([p + Vector((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), 0.0))
                      for k in range(seg)])
    for k in range(seg):
        l = (k + 1) % seg
        F.add((rings[0][k], rings[0][l], rings[1][l], rings[1][k]), material)
    if cap0:
        F.add(list(reversed(rings[0])), material)
    if cap1:
        F.add(rings[1], material)
    return F.obj(name, smooth=True, angle=50.0)


def stairs(F, p0, run, wdir, width, n, rise, tread, m_tread, m_riser, m_side, landing=0.0, back=True):
    """Pełne (masywne) schody: p0 = dolny narożnik pierwszego stopnia, run = kierunek wchodzenia."""
    p0, run, wdir = Vector(p0), Vector(run), Vector(wdir)
    w = wdir * width
    for i in range(n):
        a = p0 + run * (tread * i)
        b = a + run * (tread + (landing if i == n - 1 else 0.0))
        za, zb = Z * (rise * i), Z * (rise * (i + 1))
        F.add([a + za, a + w + za, a + w + zb, a + zb], m_riser, -run)
        F.add([a + zb, a + w + zb, b + w + zb, b + zb], m_tread, Z)
        F.add([a, b, b + zb, a + zb], m_side, -wdir)
        F.add([a + w, b + w, b + w + zb, a + w + zb], m_side, wdir)
    if back:
        e = p0 + run * (tread * n + landing)
        zt = Z * (rise * n)
        F.add([e, e + w, e + w + zt, e + zt], m_side, run)


def cloth_slab(F, xs, ys, zfun, th, material):
    """Cienka dwustronna płachta: siatka xs × ys, z = zfun(x, y), grubość th."""
    def top(i, j):
        return Vector((xs[i], ys[j], zfun(xs[i], ys[j])))

    def bot(i, j):
        return top(i, j) - Z * th

    nx, ny = len(xs), len(ys)
    for i in range(nx - 1):
        for j in range(ny - 1):
            # trójkąty po tej samej przekątnej u góry i u dołu (warstwy nie mogą się przenikać)
            for f, hint in ((top, Z), (bot, -Z)):
                F.add([f(i, j), f(i + 1, j), f(i + 1, j + 1)], material, hint)
                F.add([f(i, j), f(i + 1, j + 1), f(i, j + 1)], material, hint)
    for i in range(nx - 1):
        F.add([top(i, 0), top(i + 1, 0), bot(i + 1, 0), bot(i, 0)], material, (0, -1, 0))
        F.add([top(i, ny - 1), top(i + 1, ny - 1), bot(i + 1, ny - 1), bot(i, ny - 1)], material, (0, 1, 0))
    for j in range(ny - 1):
        F.add([top(0, j), top(0, j + 1), bot(0, j + 1), bot(0, j)], material, (-1, 0, 0))
        F.add([top(nx - 1, j), top(nx - 1, j + 1), bot(nx - 1, j + 1), bot(nx - 1, j)], material, (1, 0, 0))


def linspace(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def beam_ends(parts, side, us, z, r=0.07, out=0.18, material="wood"):
    """Rząd wystających końców belek stropowych na ścianie."""
    for u in us:
        parts.append(beam("beam_end", side.P(u, z, 0.15), side.P(u, z, -out), r, material, 6))


# --------------------------------------------------------------------------- kolumny

@piece("column_papyrus_open")
def column_papyrus_open():
    """Kolumna papirusowa z otwartym kielichem (kolumnada Amenhotepa III w Luksorze): wys. 16,0 m,
    baza Ø3,9, trzon Ø2,7, kapitel dzwonowy Ø5,2 × 3,3 m, abakus 2,4 × 2,4 × 0,9."""
    seg = 24
    base = lathe_m("base", [(1.87, 0.0), (1.95, 0.10), (1.95, 0.40), (1.88, 0.50)], seg, "sandstone",
                   cap_top="sandstone")
    sepal = lambda i: ("paint_green", "paint_blue", "paint_yellow")[i % 3]
    z0, zb = 11.8, 14.98
    items = [
        (1.16, 0.50, "sandstone_relief"),
        (1.28, 1.00, "sandstone_relief"),
        (1.35, 2.00, "sandstone_relief"),
        (1.35, 3.00, "sandstone_relief"),
        (1.30, 11.0, "paint_yellow"),
        (1.345, 11.0, "paint_yellow"),
        (1.345, 11.16, "paint_blue"),
        (1.345, 11.32, "paint_red"),
        (1.345, 11.48, "paint_blue"),
        (1.345, 11.64, "paint_yellow"),
        (1.345, 11.80, "paint_yellow"),
    ]
    leaf = lambda i: ("paint_green", "paint_yellow", i % 2)      # wieniec spiczastych działek u nasady
    for t in (0.0, 0.2, 0.4, 0.6, 0.8):
        items.append((1.28 + 1.32 * t * t, z0 + (zb - z0) * t, leaf if t == 0.0 else sepal))
    items.append((2.60, zb, "paint_red"))
    items.append((2.60, 15.1, None))
    shaft = lathe_bands("shaft", items, seg, cap_top="sandstone")
    abacus = box("abacus", (2.4, 2.4, 0.9), (0, 0, 15.1), "sandstone")
    return [base, shaft, abacus]


@piece("column_papyrus_bud")
def column_papyrus_bud():
    """Kolumna papirusowa wiązkowa z zamkniętym pąkiem (dziedziniec słoneczny w Luksorze): wys. 10,0 m,
    baza Ø2,6, trzon z 8 łodyg Ø1,7, kapitel-pąk 2,2 m, abakus 1,2 × 1,2 × 0,5."""
    seg = 48
    lobes = lambda a: 1.0 - 0.12 * (1.0 - abs(math.cos(4.0 * a)))
    base = lathe_m("base", [(1.22, 0.0), (1.30, 0.08), (1.30, 0.32), (1.24, 0.40)], 24, "sandstone",
                   cap_top="sandstone")
    shaft = lathe_m("shaft", [(0.60, 0.40), (0.80, 1.15), (0.85, 2.3), (0.78, 6.6)], seg, "sandstone_relief",
                    radial=lobes)
    bands = lathe_bands("bands", [
        (0.70, 6.6, "paint_yellow"),
        (0.81, 6.6, "paint_yellow"),
        (0.81, 6.74, "paint_blue"),
        (0.81, 6.88, "paint_red"),
        (0.81, 7.02, "paint_blue"),
        (0.81, 7.16, "paint_yellow"),
        (0.81, 7.30, "paint_yellow"),
        (0.70, 7.30, None)], 24)

    def bud(k, i):
        # spiczaste działki u nasady pąka: podstawa 4 ściany przy grzbiecie łodygi, wierzchołek na grzbiecie
        q = i % 6                          # 5 i 0 = ściany przy grzbiecie łodygi
        c = "paint_green" if (int(round((i + 0.5) / 6.0)) % 2 == 0) else "paint_blue"
        if k == 0:
            if q in (5, 0):
                return c
            if q == 4:
                return (c, "sandstone", 0)
            if q == 1:
                return (c, "sandstone", 1)
        elif k == 1:
            if q == 5:
                return (c, "sandstone", 0)
            if q == 0:
                return (c, "sandstone", 1)
        return "sandstone"

    cap = lathe_m("capital", [(0.80, 7.3), (0.93, 7.7), (0.96, 8.1), (0.90, 8.6), (0.76, 9.1), (0.62, 9.5)],
                  seg, bud, radial=lobes, cap_top="sandstone")
    abacus = box("abacus", (1.2, 1.2, 0.5), (0, 0, 9.5), "sandstone")
    return [base, shaft, bands, cap, abacus]


def palace_column(h=6.0, k=1.0, seg=16, origin=(0.0, 0.0, 0.0), base_mat="limestone", abacus_mat="wood"):
    """Smukła malowana kolumna lotosowa; k = skala przekroju, h = wysokość całkowita."""
    petal = lambda i: ("paint_blue", "paint_yellow", "paint_green", "paint_yellow")[i % 4]
    bh, ah, ch = 0.25 * k, 0.25 * k, 0.9 * k          # baza, abakus, kapitel
    r = 0.25 * k
    zc = h - ah - ch                                   # spód kapitelu
    bw = 0.11 * k                                      # szerokość opaski
    parts = [lathe_m("base", [(0.47 * k, 0.0), (0.5 * k, 0.05 * k), (0.5 * k, 0.2 * k), (0.46 * k, bh)], seg,
                     base_mat, cap_top=base_mat, origin=origin)]
    items = [
        (r, bh, "paint_blue"),
        (r, bh + bw, "paint_yellow"),
        (r, bh + 2 * bw, "paint_blue"),
        (r, bh + 3 * bw, "paint_red"),
        (r * 0.96, zc - 5 * bw, "paint_yellow"),
        (r * 0.96, zc - 4 * bw, "paint_blue"),
        (r * 0.96, zc - 3 * bw, "paint_green"),
        (r * 0.96, zc - 2 * bw, "paint_blue"),
        (r * 0.96, zc - bw, "paint_yellow"),
        (r * 0.96, zc, petal),
        (r * 1.10, zc + 0.28 * ch, petal),
        (r * 1.38, zc + 0.56 * ch, petal),
        (r * 1.72, zc + 0.82 * ch, petal),
        (r * 2.00, zc + 0.96 * ch, "paint_red"),
        (r * 2.00, zc + ch, None),
    ]
    parts.append(lathe_bands("shaft", items, seg, cap_top=abacus_mat, origin=origin))
    parts.append(box("abacus", (0.5 * k, 0.5 * k, ah), (origin[0], origin[1], origin[2] + h - ah), abacus_mat))
    return parts


@piece("column_palace")
def column_palace():
    """Smukła drewniana kolumna pałacowa (Malkata): wys. 6,0 m, baza Ø1,0 z wapienia, trzon Ø0,5 czerwony
    z opaskami, kapitel lotosowy 0,9 m, abakus 0,5 × 0,5 × 0,25."""
    return palace_column(6.0, 1.0, 16)


# --------------------------------------------------------------------------- pylon

@piece("pylon_tower")
def pylon_tower():
    """Jedno skrzydło (wieża) pylonu: podstawa 22 × 9 m, wys. 20,0 m z gzymsem, ściany pochylone,
    wałki na krawędziach, dwie wnęki na maszty flagowe (x = ±5,5) na froncie."""
    F = Faces()
    zt = 18.2
    r0 = (-10.9, 10.9, -4.4, 4.4)
    r1 = (-9.7, 9.7, -2.9, 2.9)
    rec = dict(z0=0.0, z1=14.0, depth=0.6, back="sandstone_dark", reveal="sandstone_dark")
    ops = {"front": [dict(rec, u0=-6.1, u1=-4.9), dict(rec, u0=4.9, u1=6.1)]}
    block(F, r0, r1, 0.0, zt, {"default": "sandstone", "front": "sandstone_relief", "back": "sandstone_relief"},
          openings=ops, top=False)
    cavetto_ring(F, r1[0], r1[1], r1[2], r1[3], zt, 1.8, 0.9, unit=2.0)
    parts = [F.obj("body")]
    r, ins = 0.225, 0.125
    zr = zt - 0.12
    hx = 10.9 - 1.2 * zr / zt - ins
    hy = 4.4 - 1.5 * zr / zt - ins
    for sx in (-1, 1):
        for sy in (-1, 1):
            parts.append(tube("roll", (sx * (10.9 - ins), sy * (4.4 - ins), 0.0), (sx * hx, sy * hy, zr), r))
    parts.append(torus_ring("roll_top", -hx, hx, -hy, hy, zr, r))
    return parts


def winged_disc(F, side, zc, s=1.0):
    """Uskrzydlony dysk słoneczny na płaszczyźnie ściany (środek u=0, wysokość zc)."""
    rows = [
        ("paint_blue", [(0.4, 0.10), (3.4, 0.22), (3.5, 0.40), (0.4, 0.40)]),
        ("paint_red", [(0.4, -0.16), (2.7, 0.0), (2.9, 0.20), (0.4, 0.10)]),
        ("paint_green", [(0.4, -0.40), (1.9, -0.26), (2.1, -0.042), (0.4, -0.16)]),
    ]
    for sgn in (-1, 1):
        for m, pts in rows:
            plate_poly(F, side, [(sgn * u * s, zc + z * s) for u, z in pts], 0.06, m)
    disc = [(0.5 * s * math.cos(2 * math.pi * k / 16), zc + 0.5 * s * math.sin(2 * math.pi * k / 16))
            for k in range(16)]
    plate_poly(F, side, disc, 0.12, "gold")


@piece("pylon_gate")
def pylon_gate():
    """Brama między wieżami pylonu: blok 8,0 × 7,0 × 13,0 m, przejście 4,6 × 9,0 m na wylot,
    gzyms z wklęską, uskrzydlony dysk słoneczny na nadprożu z przodu i z tyłu."""
    F = Faces()
    zt, hw, dh = 11.6, 2.3, 9.0
    r0 = (-4.0, 4.0, -3.38, 3.38)
    r1 = (-4.0, 4.0, -3.0, 3.0)
    door = [op(-hw, hw, 0.0, dh, depth=None)]
    sides = block(F, r0, r1, 0.0, zt, {"default": "sandstone", "front": "sandstone_relief",
                                       "back": "sandstone_relief"},
                  openings={"front": door, "back": door}, top=False)
    y0 = sides["front"].off
    # ściany i sufit przejścia
    for sx in (-1, 1):
        x = sx * hw
        F.add([(x, -y0(0), 0), (x, y0(0), 0), (x, y0(dh), dh), (x, -y0(dh), dh)], "sandstone_relief", (-sx, 0, 0))
    F.add([(-hw, -y0(dh), dh), (hw, -y0(dh), dh), (hw, y0(dh), dh), (-hw, y0(dh), dh)], "sandstone_relief", -Z)
    # obramienie otworu i dysk słoneczny
    for key in ("front", "back"):
        s = sides[key]
        plate(F, s, -hw - 0.55, -hw, 0.0, dh, 0.12, "sandstone")
        plate(F, s, hw, hw + 0.55, 0.0, dh, 0.12, "sandstone")
        plate(F, s, -hw - 0.55, hw + 0.55, dh, dh + 0.5, 0.12, "sandstone")
        winged_disc(F, s, 10.5, 1.08)
    cavetto_wall_top(F, -4.0, 4.0, -3.0, 3.0, zt, 1.4, 0.5, unit=1.6)
    parts = [F.obj("gate")]
    for sy in (-1, 1):
        y = sy * (y0(zt - 0.1) - 0.1)
        parts.append(beam("roll", (-3.998, y, zt - 0.1), (3.998, y, zt - 0.1), 0.2, "sandstone", 8))
    return parts


def ribbon(F, x0, z0, length, h0, h1, material, phase, amp=0.2, droop=0.4, nseg=8, th=0.012):
    def pt(t, top, sgn):
        x = x0 + length * t * (1.0 - 0.05 * t)
        y = amp * math.sin(t * 2.3 * math.pi + phase) * t + sgn * th / 2
        h = h0 + (h1 - h0) * t
        zc = z0 - droop * t * t + 0.05 * math.sin(t * 3.1 * math.pi + phase) * t
        return Vector((x, y, zc + (h / 2 if top else -h / 2)))

    for s in range(nseg):
        ta, tb = s / nseg, (s + 1) / nseg
        for sgn in (-1, 1):
            F.add([pt(ta, 0, sgn), pt(tb, 0, sgn), pt(tb, 1, sgn), pt(ta, 1, sgn)], material, (0, sgn, 0))
        F.add([pt(ta, 1, -1), pt(tb, 1, -1), pt(tb, 1, 1), pt(ta, 1, 1)], material, Z)
        F.add([pt(ta, 0, -1), pt(tb, 0, -1), pt(tb, 0, 1), pt(ta, 0, 1)], material, -Z)
    F.add([pt(1, 0, -1), pt(1, 0, 1), pt(1, 1, 1), pt(1, 1, -1)], material, (1, 0, 0))


@piece("flagpole")
def flagpole():
    """Maszt flagowy pylonu z cedru: wys. 24,0 m, Ø0,55 → 0,25, złocony szczyt, trzy wąskie
    proporce (ok. 3 m) powiewające w stronę +X."""
    pole = lathe_m("pole", [(0.275, 0.0), (0.262, 5.0), (0.20, 15.0), (0.125, 23.35)], 10, "wood")
    tip = lathe_m("tip", [(0.125, 23.3), (0.16, 23.36), (0.16, 23.48), (0.10, 23.68), (0.0, 24.0)], 10, "gold")
    F = Faces()
    ribbon(F, 0.10, 22.95, 3.1, 0.30, 0.14, "cloth_red", 0.0)
    ribbon(F, 0.10, 22.62, 2.7, 0.30, 0.14, "linen", 0.9, amp=0.26)
    ribbon(F, 0.10, 22.29, 3.0, 0.30, 0.14, "cloth_blue", 1.9)
    flags = F.obj("flags", smooth=True, angle=60.0)
    ties = [cylinder("tie", 0.15, 0.06, (0, 0, z), "rope", 10) for z in (23.12, 22.1)]
    return [pole, tip, flags] + ties


# --------------------------------------------------------------------------- mury i bramy

@piece("wall_cavetto")
def wall_cavetto():
    """Segment muru świątynnego wzdłuż X: dł. 6,0 m, grubość 1,6 m u podstawy, wys. 9,0 m z gzymsem;
    wałek i malowany gzyms po obu stronach, płaskie końce do łączenia segmentów."""
    F = Faces()
    zt = 7.9
    sides = block(F, (-3.0, 3.0, -0.8, 0.8), (-3.0, 3.0, -0.72, 0.72), 0.0, zt,
                  {"default": "sandstone", "front": "sandstone_relief", "back": "sandstone_relief"}, top=False)
    cavetto_wall_top(F, -3.0, 3.0, -0.72, 0.72, zt, 1.1, 0.42, unit=1.5)
    parts = [F.obj("wall")]
    zr = zt - 0.08
    for sy in (-1, 1):
        y = sy * (sides["front"].off(zr) - 0.05)
        parts.append(beam("roll", (-2.998, y, zr), (2.998, y, zr), 0.14, "sandstone", 8))
    return parts


@piece("wall_mudbrick")
def wall_mudbrick():
    """Segment muru obwodowego z cegły mułowej wzdłuż X: dł. 10,0 m, grubość 2,4 → 1,6 m, wys. 7,0 m,
    zaokrąglona korona, płaskie końce."""
    F = Faces()
    prof = [(-1.2, 0.0), (-0.8, 6.55)]
    n = 8
    for k in range(1, n):
        a = math.pi - math.pi * k / n
        prof.append((0.8 * math.cos(a), 6.55 + 0.45 * math.sin(a)))
    prof += [(0.8, 6.55), (1.2, 0.0)]
    for k in range(len(prof) - 1):
        (ya, za), (yb, zb) = prof[k], prof[k + 1]
        hint = (0.0, (ya + yb) / 2, max(0.0, (za + zb) / 2 - 6.4))
        F.add([(-5, ya, za), (5, ya, za), (5, yb, zb), (-5, yb, zb)], "mudbrick", hint)
    for x, sgn in ((-5.0, -1), (5.0, 1)):
        F.add([(x, y, z) for y, z in prof], "mudbrick", (sgn, 0, 0))
    return F.obj("wall", smooth=True, angle=30.0)


@piece("gate_palace")
def gate_palace():
    """Brama pałacowa (Malkata) z bielonej cegły: 10,0 × 3,0 × 7,0 m, dwie niskie pochylone wieże,
    przejście 3,2 × 4,5 m, malowany fryz i gzyms nad wejściem, otwarte skrzydła drewnianych wrót."""
    F = Faces()
    hw, dh, ht = 1.6, 4.5, 6.45
    bands = [(5.2, 5.3, "paint_blue"), (5.3, 6.05, "plaster_painted"), (6.05, 6.15, "paint_blue"),
             (0.0, 0.35, "plaster_painted")]
    rolls = []
    for sx in (-1, 1):
        xa, xb = sorted((sx * hw, sx * 5.0))
        ta, tb = sorted((sx * hw, sx * 4.8))
        sides = block(F, (xa, xb, -1.45, 1.45), (ta, tb, -1.27, 1.27), 0.0, ht, "plaster", bands=bands, top=False)
        for key in ("front", "back"):
            ja, jb = sorted((sx * hw, sx * (hw + 0.4)))
            plate(F, sides[key], ja, jb, 0.0, dh + 0.7, 0.05, "plaster_painted")
        # gładki gzyms z wklęską na wieży (do wys. 7,0 m)
        cavetto_ring(F, ta, tb, -1.27, 1.27, ht, 0.55, 0.2, unit=99.0, pattern=(("plaster", 1),),
                     top_mat="plaster", fillet_mat="paint_blue", nseg=3)
        rolls.append(torus_ring("roll", ta + 0.03, tb - 0.03, -1.24, 1.24, ht - 0.04, 0.08, "plaster"))
    # nadproże z gzymsem
    yl, zl = 0.95, 5.5
    F.add([(-hw, -yl, dh), (hw, -yl, dh), (hw, -yl, zl), (-hw, -yl, zl)], "plaster_painted", (0, -1, 0))
    F.add([(-hw, yl, dh), (hw, yl, dh), (hw, yl, zl), (-hw, yl, zl)], "plaster_painted", (0, 1, 0))
    F.add([(-hw, -yl, dh), (hw, -yl, dh), (hw, yl, dh), (-hw, yl, dh)], "plaster", -Z)
    cavetto_wall_top(F, -hw, hw, -yl, yl, zl, 0.75, 0.3, unit=0.8, pattern=STRIPES_Y, top_mat="plaster",
                     fillet_mat="plaster", ends=False)
    parts = [F.obj("gate")] + rolls
    for sy in (-1, 1):
        parts.append(beam("roll", (-hw, sy * (yl + 0.02), zl - 0.05), (hw, sy * (yl + 0.02), zl - 0.05), 0.09,
                          "plaster", 8))
    # skrzydła wrót otwarte do wewnątrz, przy ścianach przejścia
    for sx in (-1, 1):
        x = sx * (hw - 0.05)
        parts.append(box("leaf", (0.08, 1.56, 4.38), (x, 0.2, 0.04), "wood"))
        for z in (0.5, 2.2, 3.9):
            parts.append(box("batten", (0.12, 1.5, 0.16), (x, 0.2, z), "wood_dark"))
    return parts


# --------------------------------------------------------------------------- stacja barki

@piece("barque_station")
def barque_station():
    """Stacja barki przy drodze procesyjnej (kiosk na filarach): platforma 9,0 × 7,0 × 0,8 m z rampami
    z przodu i z tyłu, 8 filarów 0,8 × 0,8 × 4,0 m, architraw, gzyms, płaski dach, granitowy cokół barki."""
    F = Faces()
    pz = 0.8
    block(F, (-4.5, 4.5, -3.5, 3.5), None, 0.0, pz, "sandstone")
    # rampy z krawężnikami
    for sy in (-1, 1):
        ya, yb = sy * 3.5, sy * 7.5
        F.add([(-1.2, ya, pz), (1.2, ya, pz), (1.2, yb, 0), (-1.2, yb, 0)], "sandstone", Z)
        for sx in (-1, 1):
            xi, xo = sx * 1.2, sx * 1.55
            kh = 0.25
            F.add([(xi, ya, pz + kh), (xo, ya, pz + kh), (xo, yb, kh), (xi, yb, kh)], "sandstone_dark", Z)
            F.add([(xo, ya, 0), (xo, yb, 0), (xo, yb, kh), (xo, ya, pz + kh)], "sandstone_dark", (sx, 0, 0))
            F.add([(xi, ya, pz), (xi, yb, 0), (xi, yb, kh), (xi, ya, pz + kh)], "sandstone_dark", (-sx, 0, 0))
            F.add([(xi, yb, 0), (xo, yb, 0), (xo, yb, kh), (xi, yb, kh)], "sandstone_dark", (0, sy, 0))
            F.add([(xi, ya, pz), (xo, ya, pz), (xo, ya, pz + kh), (xi, ya, pz + kh)], "sandstone_dark", (0, -sy, 0))
    # filary
    px, py = 3.7, 2.7
    pts = [(x, sy * py) for sy in (-1, 1) for x in (-px, -1.75, 1.75, px)]
    for (x, y) in pts:
        bx(F, x, y, pz, 0.8, 0.8, 4.0, "sandstone_relief", top=False)
    # niskie balustrady między filarami (poza środkowymi przęsłami)
    bh = 1.3
    for sx in (-1, 1):
        bx(F, sx * px, 0.0, pz, 0.4, 2 * py - 0.8, bh, "sandstone_relief", top="sandstone")
        for sy in (-1, 1):
            bx(F, sx * (1.75 + px) / 2, sy * py, pz, px - 1.75 - 0.8, 0.4, bh, "sandstone_relief")
    # architraw (pierścień belek)
    za, zb = pz + 4.0, pz + 4.7
    xo, yo, xi, yi = px + 0.4, py + 0.4, px - 0.4, py - 0.4
    block(F, (-xo, xo, -yo, yo), None, za, zb, "sandstone_relief", top=False)
    for (a, b, hint) in (((-xi, -yi), (xi, -yi), (0, 1, 0)), ((xi, -yi), (xi, yi), (-1, 0, 0)),
                         ((xi, yi), (-xi, yi), (0, -1, 0)), ((-xi, yi), (-xi, -yi), (1, 0, 0))):
        F.add([(a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb)], "sandstone", hint)
    for (r) in ((-xo, xo, -yo, -yi), (-xo, xo, yi, yo), (-xo, -xi, -yi, yi), (xi, xo, -yi, yi)):
        F.add([(r[0], r[2], za), (r[1], r[2], za), (r[1], r[3], za), (r[0], r[3], za)], "sandstone", -Z)
    F.add([(-xi, -yi, zb), (xi, -yi, zb), (xi, yi, zb), (-xi, yi, zb)], "paint_blue", -Z)
    cavetto_ring(F, -xo, xo, -yo, yo, zb, 0.9, 0.4, unit=1.2)
    # cokół barki
    bx(F, 0, 0, pz, 2.2, 1.2, 0.14, "granite")
    bx(F, 0, 0, pz + 0.14, 2.0, 1.0, 0.36, "granite", top=False, top_scale=(0.97, 0.95))
    cavetto_ring(F, -0.97, 0.97, -0.475, 0.475, pz + 0.5, 0.2, 0.125, unit=9.0, pattern=(("granite", 1),),
                 top_mat="granite", fillet_mat="granite", nseg=3)
    parts = [F.obj("station")]
    parts.append(torus_ring("roll", -xo + 0.05, xo - 0.05, -yo + 0.05, yo - 0.05, zb - 0.08, 0.14))
    for sx in (-1, 1):
        parts.append(beam("rail", (sx * px, -py + 0.4, pz + bh), (sx * px, py - 0.4, pz + bh), 0.2, "sandstone", 8))
    return parts


# --------------------------------------------------------------------------- tron

def throne(F, parts, cx, cy, z, w, d, back_h, m_main, m_leg, m_panel, m_cushion, arms=True, stool=None):
    """Tron sześcienny na lwich łapach, zwrócony w stronę -Y; siedzisko 0,55 m nad poziomem z."""
    sh = 0.55                      # wierzch siedziska
    st = 0.07                      # grubość ramy siedziska
    lz = sh - 0.04 - st            # wys. nóg (bez poduszki)
    for sx in (-1, 1):
        for sy in (-1, 1):
            lx, ly = cx + sx * (w / 2 - 0.07), cy + sy * (d / 2 - 0.07)
            parts.append(cylinder("drum", 0.05, 0.05, (lx, ly, z), m_main, 8))
            bx(F, lx, ly - 0.02, z + 0.05, 0.12, 0.16, 0.07, m_leg)
            bx(F, lx, ly, z + 0.12, 0.08, 0.09, lz - 0.12, m_leg, top=False, top_scale=(1.25, 1.25))
        # panel boczny
        bx(F, cx + sx * (w / 2 - 0.07), cy, z + 0.16, 0.03, d - 0.2, lz - 0.16, m_panel, top=False, bottom=True)
    bx(F, cx, cy + d / 2 - 0.07, z + 0.16, w - 0.2, 0.03, lz - 0.16, m_panel, top=False, bottom=True)
    bx(F, cx, cy, z + lz, w, d, st, m_main, bottom=True)
    bx(F, cx, cy - 0.02, z + lz + st, w - 0.1, d - 0.14, 0.04, m_cushion)
    # oparcie (lekko odchylone)
    bx(F, cx, cy + d / 2 - 0.04, z + lz + st, w, 0.07, back_h, {"default": m_main, "front": m_panel},
       lean=(0.0, 0.07))
    bx(F, cx, cy + d / 2 + 0.03, z + lz + st + back_h, w + 0.04, 0.10, 0.05, m_main, bottom=True)
    if arms:
        for sx in (-1, 1):
            bx(F, cx + sx * (w / 2 - 0.035), cy - 0.02, z + lz + st, 0.07, d - 0.1, 0.2,
               {"default": m_main, "left": m_panel, "right": m_panel})
    if stool:
        sw, sd = stool
        bx(F, cx, cy - d / 2 - 0.12 - sd / 2, z, sw, sd, 0.13, {"default": m_main, "top": m_panel})


@piece("throne_dais")
def throne_dais():
    """Podwyższenie tronowe z baldachimem (sala audiencyjna pałacu): podest 6,0 × 5,0 × 0,9 m, 5 stopni
    szer. 2,4 m z przodu, kiosk na 4 kolumnach lotosowych 4,2 m z gzymsem i fryzem ureuszy, złoty tron
    króla (x≈-0,7) z podnóżkiem i mniejsze krzesło królowej (x≈+0,9); siedziska 0,55 m nad podestem."""
    F = Faces()
    dz = 0.9
    bands = [(0.0, 0.1, "paint_blue"), (0.6, 0.7, "paint_yellow"), (0.7, 0.82, "paint_blue"),
             (0.82, 0.9, "paint_yellow")]
    block(F, (-3.0, 3.0, -2.5, 2.5), None, 0.0, dz, {"default": "plaster_painted", "top": "wood"}, bands=bands)
    stairs(F, (-1.2, -4.0, 0.0), (0, 1, 0), (1, 0, 0), 2.4, 5, 0.15, 0.3, "wood", "paint_yellow",
           "plaster_painted", back=False)
    parts = []
    # baldachim
    kx, ky0, ky1, ch = 2.35, -1.45, 2.05, 4.2
    for x in (-kx, kx):
        for y in (ky0, ky1):
            parts += palace_column(ch, 0.52, 10, origin=(x, y, dz), base_mat="limestone", abacus_mat="gold")
    za, zb = dz + ch, dz + ch + 0.22
    xo, yo0, yo1 = kx + 0.15, ky0 - 0.15, ky1 + 0.15
    xi, yi0, yi1 = kx - 0.15, ky0 + 0.15, ky1 - 0.15
    block(F, (-xo, xo, yo0, yo1), None, za, zb, "gold", top=False)
    for (a, b, hint) in (((-xi, yi0), (xi, yi0), (0, 1, 0)), ((xi, yi0), (xi, yi1), (-1, 0, 0)),
                         ((xi, yi1), (-xi, yi1), (0, -1, 0)), ((-xi, yi1), (-xi, yi0), (1, 0, 0))):
        F.add([(a[0], a[1], za), (b[0], b[1], za), (b[0], b[1], zb), (a[0], a[1], zb)], "gold", hint)
    for r in ((-xo, xo, yo0, yi0), (-xo, xo, yi1, yo1), (-xo, -xi, yi0, yi1), (xi, xo, yi0, yi1)):
        F.add([(r[0], r[2], za), (r[1], r[2], za), (r[1], r[3], za), (r[0], r[3], za)], "gold", -Z)
    F.add([(-xi, yi0, zb), (xi, yi0, zb), (xi, yi1, zb), (-xi, yi1, zb)], "paint_blue", -Z)
    ch_h, fl = 0.5, 0.25
    cavetto_ring(F, -xo, xo, yo0, yo1, zb, ch_h, fl, unit=0.6, pattern=STRIPES_Y, top_mat="wood",
                 fillet_mat="gold")
    parts.append(torus_ring("roll", -xo + 0.02, xo - 0.02, yo0 + 0.02, yo1 - 0.02, zb - 0.03, 0.06, "gold", 6))
    # fryz ureuszy nad frontem
    zr = zb + ch_h
    n = 21
    for i in range(n):
        x = -(xo + fl - 0.14) + 2 * (xo + fl - 0.14) * i / (n - 1)
        y = yo0 - fl + 0.1
        u = lathe_m("uraeus", [(0.05, 0.0), (0.085, 0.10), (0.105, 0.21), (0.075, 0.30), (0.04, 0.35), (0.0, 0.39)],
                    6, "gold")
        u.scale = (1.0, 0.5, 1.0)
        u.location = (x, y, zr)
        parts.append(u)
        parts.append(beam("disc", (x, y - 0.02, zr + 0.44), (x, y + 0.02, zr + 0.44), 0.055, "paint_red", 8))
    # trony
    throne(F, parts, -0.7, 0.55, dz, 0.82, 0.76, 0.6, "gold", "gold", "paint_blue", "cloth_red",
           arms=True, stool=(0.55, 0.32))
    throne(F, parts, 0.9, 0.6, dz, 0.66, 0.62, 0.5, "gold", "wood_dark", "wood_dark", "linen", arms=False)
    parts.insert(0, F.obj("dais"))
    return parts


# --------------------------------------------------------------------------- domy

@piece("house_a")
def house_a():
    """Parterowy dom miejski z cegły mułowej: 7,0 × 6,0 × 3,6 m, lekko pochylone ściany, attyka wokół
    płaskiego dachu, wnęka drzwi 1,0 × 2,0 m z drewnianym nadprożem, małe okienka, końce belek stropu."""
    F = Faces()
    h, zr = 3.6, 3.3
    r0 = (-3.5, 3.5, -3.0, 3.0)
    r1 = (-3.42, 3.42, -2.92, 2.92)
    win = lambda a: op(a, a + 0.5, 2.25, 2.7, 0.25)
    ops = {
        "front": [op(-1.7, -0.7, 0.0, 2.0, 0.3, reveal="plaster"), win(0.7), win(2.2)],
        "back": [win(-2.0), win(1.2)],
        "left": [win(-0.25)],
        "right": [win(-1.4), win(0.9)],
    }
    sides = block(F, r0, r1, 0.0, h, "mudbrick", openings=ops, top=False)
    # attyka i dach
    t = 0.3
    o, i = r1, (r1[0] + t, r1[1] - t, r1[2] + t, r1[3] - t)
    for rr in ((o[0], o[1], o[2], i[2]), (o[0], o[1], i[3], o[3]), (o[0], i[0], i[2], i[3]), (i[1], o[1], i[2], i[3])):
        F.add([(rr[0], rr[2], h), (rr[1], rr[2], h), (rr[1], rr[3], h), (rr[0], rr[3], h)], "mudbrick", Z)
    for (a, b, hint) in (((i[0], i[2]), (i[1], i[2]), (0, 1, 0)), ((i[1], i[2]), (i[1], i[3]), (-1, 0, 0)),
                         ((i[1], i[3]), (i[0], i[3]), (0, -1, 0)), ((i[0], i[3]), (i[0], i[2]), (1, 0, 0))):
        F.add([(a[0], a[1], zr), (b[0], b[1], zr), (b[0], b[1], h), (a[0], a[1], h)], "mudbrick", hint)
    F.add([(i[0], i[2], zr), (i[1], i[2], zr), (i[1], i[3], zr), (i[0], i[3], zr)], "reed", Z)
    # bielone obramienie drzwi i nadproże
    f = sides["front"]
    plate(F, f, -1.95, -1.7, 0.0, 2.0, 0.03, "plaster")
    plate(F, f, -0.7, -0.45, 0.0, 2.0, 0.03, "plaster")
    plate(F, f, -1.95, -0.45, 2.2, 2.42, 0.03, "plaster")
    plate(F, f, -2.05, -0.35, 2.0, 2.2, 0.07, "wood")
    parts = [F.obj("house")]
    us = [-3.0 + 0.6 * k for k in range(11)]
    beam_ends(parts, sides["front"], us, 3.1)
    beam_ends(parts, sides["back"], us, 3.1)
    return parts


@piece("house_b")
def house_b():
    """Piętrowy dom miejski 8,0 × 7,0 × 6,6 m: bielony parter, piętro z cegły mułowej, zewnętrzne schody
    wzdłuż prawego boku na dach, taras z trzcinowym zadaszeniem na 4 słupach."""
    F = Faces()
    zr, h = 6.3, 6.6
    r0 = (-4.0, 2.8, -3.5, 3.5)
    r1 = (-3.9, 2.7, -3.4, 3.4)
    lo = lambda a: op(a, a + 0.5, 2.15, 2.55, 0.25)
    up = lambda a: op(a, a + 0.7, 4.3, 5.1, 0.25)
    ops = {
        "front": [op(-2.5, -1.4, 0.0, 2.1, 0.3), lo(0.4), up(-2.7), up(-0.95), up(0.8)],
        "back": [lo(-2.5), lo(0.8), up(-2.4), up(0.6)],
        "left": [lo(-1.8), up(-2.0), up(1.0)],
    }
    sides = block(F, r0, r1, 0.0, zr, {"default": "mudbrick", "top": "mudbrick"}, openings=ops,
                  bands=[(0.0, 3.2, "plaster")])
    # attyka (z przerwą przy wyjściu ze schodów)
    t = 0.3
    x0, x1, y0, y1 = r1
    block(F, (x0, x1, y0, y0 + t), None, zr, h, "mudbrick")
    block(F, (x0, x1, y1 - t, y1), None, zr, h, "mudbrick")
    block(F, (x0, x0 + t, y0 + t, y1 - t), None, zr, h, "mudbrick")
    block(F, (x1 - t, x1, y0 + t, 2.2), None, zr, h, "mudbrick")
    # schody zewnętrzne (masywne, z cegły)
    stairs(F, (2.6, -3.5, 0.0), (0, 1, 0), (1, 0, 0), 1.4, 21, 0.3, 0.29, "mudbrick", "mudbrick", "mudbrick",
           landing=0.91)
    # drzwi: nadproże i próg
    f = sides["front"]
    plate(F, f, -2.7, -1.2, 2.1, 2.3, 0.07, "wood")
    parts = [F.obj("house")]
    us = [-3.6 + 0.6 * k for k in range(11)]
    for key in ("front", "back"):
        beam_ends(parts, sides[key], us, 3.02)
        beam_ends(parts, sides[key], us, 6.05)
    # zadaszenie trzcinowe na tarasie
    ax0, ax1, ay0, ay1, ah = -3.3, -0.3, -0.4, 2.8, 1.95
    for x in (ax0, ax1):
        for y in (ay0, ay1):
            parts.append(cylinder("post", 0.06, ah, (x, y, zr), "wood", 6))
    zt = zr + ah
    for x in (ax0, ax1):
        parts.append(beam("rail", (x, ay0 - 0.2, zt), (x, ay1 + 0.2, zt), 0.045, "wood", 6))
    for y in (ay0, (ay0 + ay1) / 2, ay1):
        parts.append(beam("rail", (ax0 - 0.2, y, zt + 0.08), (ax1 + 0.2, y, zt + 0.08), 0.04, "wood", 6))
    A = Faces()
    cloth_slab(A, linspace(ax0 - 0.3, ax1 + 0.3, 5), linspace(ay0 - 0.3, ay1 + 0.3, 5),
               lambda x, y: zt + 0.19 - 0.03 * math.cos((y - ay0) * 2.0), 0.06, "reed")
    parts.append(A.obj("awning"))
    return parts


# --------------------------------------------------------------------------- budowa i targ

@piece("scaffold")
def scaffold():
    """Drewniane rusztowanie budowlane 4,0 × 1,6 × 6,0 m: słupy, podłużnice, zastrzały, dwa pomosty
    z desek (2,8 i 5,6 m), wiązania z liny, drabina od frontu."""
    parts = []
    xs, ys = (-1.9, 0.0, 1.9), (-0.66, 0.66)
    for x in xs:
        for y in ys:
            parts.append(cylinder("pole", 0.06, 6.0, (x, y, 0.0), "wood", 6, radius_top=0.05))
    ledger_z = (1.4, 2.615, 4.2, 5.415)
    for z in ledger_z:
        for sy in (-1, 1):
            y = sy * 0.555
            parts.append(beam("ledger", (-2.0, y, z), (2.0, y, z), 0.045, "wood", 6))
            for x in xs:
                parts.append(cylinder("lash", 0.085, 0.14, (x, sy * 0.66, z - 0.07), "rope", 6))
    parts.append(beam("guard", (-2.0, 0.555, 5.97), (2.0, 0.555, 5.97), 0.03, "wood", 6))
    for z in (2.705, 5.505):
        for x in (-1.78, 0.12, 1.78):
            parts.append(beam("transom", (x, -0.8, z), (x, 0.8, z), 0.045, "wood", 6))
    # pomosty z desek
    for pz, seed in ((2.75, 0), (5.55, 1)):
        for k in range(4):
            y = -0.48 + 0.32 * k
            dx = 0.03 * ((k * 7 + seed * 3) % 3 - 1)
            parts.append(box("plank", (3.9, 0.29, 0.05), (dx, y, pz), "wood"))
    # zastrzały: tył (+Y) i boki
    yb = 0.745
    for (a, b) in (((-1.9, 0.15), (0.0, 2.6)), ((1.9, 0.15), (0.0, 2.6)), ((-1.9, 5.4), (0.0, 2.95)),
                   ((1.9, 5.4), (0.0, 2.95))):
        parts.append(beam("brace", (a[0], yb, a[1]), (b[0], yb, b[1]), 0.035, "wood", 6))
    for x in (-1.9 - 0.0, 1.9):
        sx = 1 if x > 0 else -1
        xo = x + sx * 0.06
        parts.append(beam("brace", (xo, -0.66, 0.15), (xo, 0.66, 2.55), 0.035, "wood", 6))
        parts.append(beam("brace", (xo, 0.66, 2.95), (xo, -0.66, 5.35), 0.035, "wood", 6))
    # drabina od frontu
    yl = -0.765
    a0, a1 = Vector((0.45, yl, 0.0)), Vector((0.85, yl, 5.97))
    b0, b1 = Vector((0.93, yl, 0.0)), Vector((1.33, yl, 5.97))
    parts.append(beam("rail", a0, a1, 0.032, "wood", 6))
    parts.append(beam("rail", b0, b1, 0.032, "wood", 6))
    n = 16
    for k in range(n):
        t = (k + 0.7) / n
        parts.append(beam("rung", a0.lerp(a1, t), b0.lerp(b1, t), 0.022, "wood", 5))
    return parts


@piece("ramp_mudbrick")
def ramp_mudbrick():
    """Rampa budowlana z cegły mułowej: klin 20,0 × 4,0 m, od 0 (x=-10) do 5,0 m (x=+10), boki lekko
    pochylone, poprzeczne belki drewniane w nawierzchni."""
    F = Faces()
    L, hw, H, bat = 10.0, 2.0, 5.0, 0.08
    tw = hw - bat * H
    F.add([(-L, -hw, 0), (-L, hw, 0), (L, tw, H), (L, -tw, H)], "mudbrick", Z)
    for sy in (-1, 1):
        F.add([(-L, sy * hw, 0), (L, sy * hw, 0), (L, sy * tw, H)], "mudbrick", (0, sy, 0))
    F.add([(L, -hw, 0), (L, hw, 0), (L, tw, H), (L, -tw, H)], "mudbrick", (1, 0, 0))
    slope = math.atan2(H, 2 * L)
    ux = Vector((math.cos(slope), 0, math.sin(slope)))
    un = Vector((-math.sin(slope), 0, math.cos(slope)))
    for k in range(8):
        x = -8.0 + 2.4 * k
        z = (x + L) / (2 * L) * H
        w = hw - bat * z + 0.04
        c = Vector((x, 0, z))
        a, b = 0.14, 0.05          # połowa szerokości belki, wystawanie nad nawierzchnię
        p = [c - ux * a - un * 0.2, c + ux * a - un * 0.2, c + ux * a + un * b, c - ux * a + un * b]
        for sy in (-1, 1):
            F.add([q + Vector((0, sy * w, 0)) for q in p], "wood", (0, sy, 0))
        for i, hint in ((0, -un), (1, ux), (2, un), (3, -ux)):
            q0, q1 = p[i], p[(i + 1) % 4]
            F.add([q0 + Vector((0, -w, 0)), q1 + Vector((0, -w, 0)), q1 + Vector((0, w, 0)), q0 + Vector((0, w, 0))],
                  "wood", hint)
    return F.obj("ramp")


@piece("market_stall")
def market_stall():
    """Stragan targowy 3,2 × 2,2 m: 4 drewniane słupki ok. 2,4 m, zwisająca markiza z pasiastej tkaniny,
    niski podest z maty trzcinowej (0,35 m)."""
    parts = []
    px, py = 1.54, 1.04
    hf, hb = 2.4, 2.15
    for sx in (-1, 1):
        parts.append(cylinder("post", 0.055, hf, (sx * px, -py, 0), "wood", 6, radius_top=0.045))
        parts.append(cylinder("post", 0.055, hb, (sx * px, py, 0), "wood", 6, radius_top=0.045))
        parts.append(beam("rail", (sx * px, -py, hf - 0.06), (sx * px, py, hb - 0.06), 0.035, "wood", 6))
    parts.append(beam("rail", (-px, py, hb - 0.06), (px, py, hb - 0.06), 0.035, "wood", 6))

    def zf(x, y):
        t = (y + 1.1) / 2.2
        edge = hf + (hb - hf) * t
        sx = 1 - (x / 1.6) ** 2
        sy = 1 - (2 * t - 1) ** 2
        front = max(0.0, 1 - t * 2.5)           # przednia krawędź zwisa mocniej niż tylna (na żerdzi)
        return edge + 0.02 - 0.13 * sx * front - 0.03 * sy - 0.24 * sx * sy

    F = Faces()
    xs = linspace(-1.6, 1.6, 11)
    cloth_slab(F, xs, linspace(-1.1, 1.1, 7), zf, 0.02, "cloth_stripe")
    # falbana z przodu
    def flap(i):
        x = xs[i]
        top = Vector((x, -1.1, zf(x, -1.1) - 0.01))
        drop = 0.2 + 0.07 * math.cos(i * math.pi)
        return top, top + Vector((0, 0.0, -drop))

    for i in range(len(xs) - 1):
        (ta, ba), (tb, bb) = flap(i), flap(i + 1)
        for dy, hint in ((0.0, (0, -1, 0)), (0.02, (0, 1, 0))):
            o = Vector((0, dy, 0))
            F.add([ta + o, tb + o, bb + o, ba + o], "cloth_stripe", hint)
        o = Vector((0, 0.02, 0))
        F.add([ba, bb, bb + o, ba + o], "cloth_stripe", -Z)
    for i, sgn in ((0, -1), (len(xs) - 1, 1)):
        t, b = flap(i)
        o = Vector((0, 0.02, 0))
        F.add([t, t + o, b + o, b], "cloth_stripe", (sgn, 0, 0))
    parts.append(F.obj("awning", smooth=True, angle=60.0))
    P = Faces()
    bx(P, 0.0, 0.15, 0.0, 2.7, 1.5, 0.31, "reed", top=False, top_scale=(0.985, 0.975))
    bx(P, 0.0, 0.15, 0.31, 2.72, 1.52, 0.04, "reed", bottom=True)
    parts.append(P.obj("mat"))
    return parts
