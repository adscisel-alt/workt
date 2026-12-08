"""Element wzorcowy zestawu (obelisk) — pokazuje konwencje dla pozostałych modułów."""
from kit_common import piece, box, obj_from_bm
import bmesh


@piece("obelisk")
def obelisk():
    """Obelisk 20 m: cokół granitowy, trzon zwężający się 2,0→1,4 m, złocony piramidion."""
    base = box("base", (3.2, 3.2, 1.2), (0, 0, 0), "granite")
    step = box("step", (2.5, 2.5, 0.4), (0, 0, 1.2), "granite")
    shaft_h = 16.6
    shaft = box("shaft", (2.0, 2.0, shaft_h), (0, 0, 1.6), "granite_relief", top_scale=(0.7, 0.7))
    # piramidion
    bm = bmesh.new()
    s = 0.7
    z0 = 1.6 + shaft_h
    v = [bm.verts.new((x * s, y * s, z0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    tip = bm.verts.new((0, 0, z0 + 1.8))
    for i in range(4):
        bm.faces.new((v[i], v[(i + 1) % 4], tip))
    pyr = obj_from_bm("pyramidion", bm, "gold")
    return [base, step, shaft, pyr]
