"""Generuje proceduralne tekstury gry (assets/textures) — bez zewnętrznych źródeł.

  python tools/textures/make_textures.py        (wymaga: numpy, pillow)

Wszystkie tekstury są kafelkowalne (szum z odwrotnej FFT jest okresowy).
UWAGA merytoryczna: „hieroglify" na teksturach reliefu to znaki DEKORACYJNE,
ułożone losowo — nie są prawdziwymi inskrypcjami. Jedynym celowym zapisem jest
uproszczony kartusz Neb-Maat-Re (tarcza słoneczna, pióro Maat, kosz „neb").
"""
import math
import os
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "..", "assets", "textures"))
os.makedirs(OUT, exist_ok=True)


# --------------------------------------------------------------------------- szum
def fbm(n, beta=2.2, seed=0):
    """Kafelkowalny szum fraktalny 0..1 (widmo 1/f^beta, losowe fazy)."""
    rng = np.random.default_rng(seed)
    fx = np.fft.fftfreq(n)[:, None]
    fy = np.fft.fftfreq(n)[None, :]
    f = np.sqrt(fx * fx + fy * fy)
    f[0, 0] = 1.0
    amp = 1.0 / np.power(f, beta / 2.0)
    amp[0, 0] = 0.0
    phase = rng.uniform(0, 2 * math.pi, (n, n))
    spec = amp * np.exp(1j * phase)
    img = np.real(np.fft.ifft2(spec))
    img -= img.min()
    img /= img.max()
    return img


def grain(n, seed=0, amount=1.0):
    rng = np.random.default_rng(seed)
    return rng.uniform(-amount, amount, (n, n))


def to_img(arr):
    return Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8))


def colorize(v, dark, light):
    """v: 0..1 -> RGB między dark a light."""
    v = np.clip(v, 0, 1)[..., None]
    d = np.array(dark, dtype=np.float64)[None, None, :]
    l = np.array(light, dtype=np.float64)[None, None, :]
    return d + (l - d) * v


def normal_from_height(h, strength=2.0):
    """Mapa normalnych (OpenGL, +Y w górę) z mapy wysokości 0..1 (okresowo)."""
    dx = (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1)) * strength
    dy = (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0)) * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)
    l = np.sqrt(nx * nx + ny * ny + nz * nz)
    out = np.stack([nx / l, ny / l, nz / l], axis=-1) * 0.5 + 0.5
    return out


def save_rgb(arr, name, quality=88):
    img = Image.fromarray(np.clip(arr * 255.0, 0, 255).astype(np.uint8), "RGB")
    path = os.path.join(OUT, name)
    if name.endswith(".jpg"):
        img.save(path, quality=quality, subsampling=0)
    else:
        img.save(path, optimize=True)
    print("[tex] %-28s %4d kB" % (name, os.path.getsize(path) // 1024))


def blur(arr, r):
    """Rozmycie okresowe (kafelkowalne)."""
    n = arr.shape[0]
    big = np.tile(arr, (3, 3))
    img = to_img(big).filter(ImageFilter.GaussianBlur(r))
    out = np.asarray(img, dtype=np.float64) / 255.0
    return out[n:2 * n, n:2 * n]


# ------------------------------------------------------------------ mur ciosowy
def masonry_height(n, course_px, block_px, seed=1, joint=3, jitter=0.35):
    """Mapa wysokości spoin muru: 1 = lico kamienia, 0 = spoina. Kafelkowalna."""
    rnd = random.Random(seed)
    img = Image.new("L", (n, n), 255)
    d = ImageDraw.Draw(img)
    rows = n // course_px
    for r in range(rows):
        y = r * course_px
        d.line([(0, y), (n, y)], fill=0, width=joint)
        x = rnd.uniform(0, block_px)
        xs = []
        while x < n:
            xs.append(x)
            x += block_px * (1.0 + rnd.uniform(-jitter, jitter))
        for x in xs:
            d.line([(x, y), (x, y + course_px)], fill=0, width=joint)
    arr = np.asarray(img, dtype=np.float64) / 255.0
    return blur(arr, 1.2)


def make_sandstone():
    n = 1024
    base = fbm(n, 2.4, 11)
    fine = fbm(n, 1.2, 12)
    strata = fbm(n, 2.8, 13)
    strata = np.tile(strata.mean(axis=1, keepdims=True), (1, n)) * 0.6 + strata * 0.4   # poziome warstwowanie
    joints = masonry_height(n, 128, 300, seed=5)
    v = 0.45 * base + 0.25 * fine + 0.30 * strata
    v = (v - v.min()) / (v.max() - v.min())
    rgb = colorize(v, (0.62, 0.47, 0.30), (0.90, 0.77, 0.56))
    rgb *= (0.72 + 0.28 * joints)[..., None]
    rgb += grain(n, 3, 0.025)[..., None]
    save_rgb(rgb, "sandstone_albedo.jpg")
    h = 0.55 * joints + 0.25 * fine + 0.2 * base
    save_rgb(normal_from_height(h, 5.0), "sandstone_normal.jpg", 92)
    return v, joints


# -------------------------------------------------------------------- hieroglify
INK = 40           # „głębokość" rytu w mapie wysokości (0..255)


def _glyph_sun(d, x, y, s, f):
    d.ellipse([x + s * .2, y + s * .2, x + s * .8, y + s * .8], outline=f, width=3)
    d.ellipse([x + s * .44, y + s * .44, x + s * .56, y + s * .56], fill=f)


def _glyph_water(d, x, y, s, f):
    for k in range(3):
        yy = y + s * (.3 + .2 * k)
        pts = [(x + s * (.1 + .1 * i), yy + (s * .06 if i % 2 else -s * .06)) for i in range(9)]
        d.line(pts, fill=f, width=3)


def _glyph_reed(d, x, y, s, f):
    d.line([(x + s * .5, y + s * .9), (x + s * .5, y + s * .2)], fill=f, width=3)
    d.polygon([(x + s * .5, y + s * .1), (x + s * .72, y + s * .45), (x + s * .5, y + s * .6)], outline=f)


def _glyph_eye(d, x, y, s, f):
    d.arc([x + s * .1, y + s * .3, x + s * .9, y + s * .8], 200, 340, fill=f, width=3)
    d.arc([x + s * .1, y + s * .15, x + s * .9, y + s * .65], 20, 160, fill=f, width=3)
    d.ellipse([x + s * .42, y + s * .38, x + s * .58, y + s * .54], fill=f)
    d.line([(x + s * .5, y + s * .6), (x + s * .45, y + s * .85)], fill=f, width=3)


def _glyph_ankh(d, x, y, s, f):
    d.ellipse([x + s * .36, y + s * .1, x + s * .64, y + s * .45], outline=f, width=3)
    d.line([(x + s * .5, y + s * .45), (x + s * .5, y + s * .9)], fill=f, width=4)
    d.line([(x + s * .25, y + s * .55), (x + s * .75, y + s * .55)], fill=f, width=4)


def _glyph_loaf(d, x, y, s, f):
    d.pieslice([x + s * .2, y + s * .35, x + s * .8, y + s * .95], 180, 360, fill=f)


def _glyph_basket(d, x, y, s, f):
    d.pieslice([x + s * .1, y + s * .1, x + s * .9, y + s * .8], 0, 180, outline=f, width=3)
    d.line([(x + s * .1, y + s * .45), (x + s * .9, y + s * .45)], fill=f, width=3)


def _glyph_bird(d, x, y, s, f):
    d.polygon([(x + s * .2, y + s * .35), (x + s * .38, y + s * .2), (x + s * .5, y + s * .3),
               (x + s * .85, y + s * .62), (x + s * .6, y + s * .7), (x + s * .5, y + s * .9),
               (x + s * .42, y + s * .7), (x + s * .3, y + s * .55)], outline=f)
    d.line([(x + s * .2, y + s * .35), (x + s * .08, y + s * .4)], fill=f, width=3)


def _glyph_snake(d, x, y, s, f):
    pts = [(x + s * (.1 + .08 * i), y + s * (.6 + .12 * math.sin(i * 1.3))) for i in range(11)]
    d.line(pts, fill=f, width=4)
    d.ellipse([x + s * .05, y + s * .5, x + s * .2, y + s * .65], outline=f, width=2)


def _glyph_was(d, x, y, s, f):
    d.line([(x + s * .5, y + s * .92), (x + s * .5, y + s * .22)], fill=f, width=3)
    d.line([(x + s * .5, y + s * .22), (x + s * .3, y + s * .12), (x + s * .26, y + s * .26)], fill=f, width=3)
    d.line([(x + s * .5, y + s * .92), (x + s * .42, y + s * .98)], fill=f, width=3)
    d.line([(x + s * .5, y + s * .92), (x + s * .58, y + s * .98)], fill=f, width=3)


def _glyph_djed(d, x, y, s, f):
    d.line([(x + s * .5, y + s * .92), (x + s * .5, y + s * .3)], fill=f, width=6)
    for k in range(4):
        yy = y + s * (.2 + .09 * k)
        d.line([(x + s * .28, yy), (x + s * .72, yy)], fill=f, width=3)


def _glyph_feather(d, x, y, s, f):
    d.arc([x + s * .3, y + s * .08, x + s * .8, y + s * 1.2], 180, 300, fill=f, width=4)
    d.line([(x + s * .3, y + s * .65), (x + s * .3, y + s * .92)], fill=f, width=3)
    d.arc([x + s * .36, y + s * .14, x + s * .7, y + s * 1.1], 190, 290, fill=f, width=2)


def _glyph_mouth(d, x, y, s, f):
    d.ellipse([x + s * .12, y + s * .38, x + s * .88, y + s * .66], outline=f, width=3)


def _glyph_house(d, x, y, s, f):
    d.line([(x + s * .2, y + s * .8), (x + s * .2, y + s * .3), (x + s * .8, y + s * .3), (x + s * .8, y + s * .8),
            (x + s * .58, y + s * .8)], fill=f, width=3)
    d.line([(x + s * .2, y + s * .8), (x + s * .42, y + s * .8)], fill=f, width=3)


def _glyph_strokes(d, x, y, s, f):
    for k in range(3):
        xx = x + s * (.3 + .2 * k)
        d.line([(xx, y + s * .35), (xx, y + s * .7)], fill=f, width=4)


def _glyph_scarab(d, x, y, s, f):
    d.ellipse([x + s * .3, y + s * .3, x + s * .7, y + s * .85], outline=f, width=3)
    d.ellipse([x + s * .38, y + s * .14, x + s * .62, y + s * .34], outline=f, width=3)
    d.line([(x + s * .5, y + s * .34), (x + s * .5, y + s * .85)], fill=f, width=2)
    for sx in (-1, 1):
        d.line([(x + s * (.5 + sx * .2), y + s * .45), (x + s * (.5 + sx * .38), y + s * .3)], fill=f, width=2)
        d.line([(x + s * (.5 + sx * .2), y + s * .7), (x + s * (.5 + sx * .38), y + s * .86)], fill=f, width=2)


GLYPHS = [_glyph_sun, _glyph_water, _glyph_reed, _glyph_eye, _glyph_ankh, _glyph_loaf, _glyph_basket,
          _glyph_bird, _glyph_snake, _glyph_was, _glyph_djed, _glyph_feather, _glyph_mouth, _glyph_house,
          _glyph_strokes, _glyph_scarab, _glyph_bird, _glyph_reed, _glyph_water]


def cartouche_nebmaatre(d, x, y, w, h, f):
    """Uproszczony kartusz imienia tronowego Amenhotepa III: Neb-Maat-Re
    (zapis od góry: tarcza słoneczna Re, pióro Maat, kosz neb)."""
    d.rounded_rectangle([x, y, x + w, y + h], radius=w // 2, outline=f, width=4)
    d.line([(x - 4, y + h + 6), (x + w + 4, y + h + 6)], fill=f, width=4)
    s = w * 0.8
    cx = x + (w - s) / 2
    _glyph_sun(d, cx, y + h * 0.06, s, f)
    _glyph_feather(d, cx, y + h * 0.36, s, f)
    _glyph_basket(d, cx, y + h * 0.66, s, f)


def glyph_layers(n, cell, seed, columns=True, cartouche_every=5):
    """Zwraca (ryt L 0..255: 255 = ryt, kolor RGBA: farba w rytach)."""
    rnd = random.Random(seed)
    cut = Image.new("L", (n, n), 0)
    paint = Image.new("RGB", (n, n), (0, 0, 0))
    dc = ImageDraw.Draw(cut)
    dp = ImageDraw.Draw(paint)
    colors = [(150, 45, 30), (35, 75, 135), (45, 110, 70), (190, 150, 50), (60, 40, 30)]
    cols = n // cell
    rows = n // cell
    for c in range(cols):
        x0 = c * cell
        if columns:
            dc.line([(x0, 0), (x0, n)], fill=200, width=3)
            dp.line([(x0, 0), (x0, n)], fill=(90, 50, 30), width=3)
        r = 0
        while r < rows:
            y0 = r * cell
            pad = cell * 0.12
            col = rnd.choice(colors)
            if cartouche_every and rnd.randrange(cartouche_every * 3) == 0 and r + 3 <= rows:
                cartouche_nebmaatre(dc, x0 + cell * .2, y0 + cell * .15, cell * .6, cell * 2.6, 255)
                cartouche_nebmaatre(dp, x0 + cell * .2, y0 + cell * .15, cell * .6, cell * 2.6, (190, 150, 50))
                r += 3
                continue
            g = rnd.choice(GLYPHS)
            g(dc, x0 + pad, y0 + pad, cell - 2 * pad, 255)
            g(dp, x0 + pad, y0 + pad, cell - 2 * pad, col)
            r += 1
    return cut, paint


def make_relief(v, joints):
    """Piaskowiec z rytym, częściowo polichromowanym reliefem (kolumny znaków)."""
    n = 1024
    cut, paint = glyph_layers(n, 64, seed=21)
    cutf = np.asarray(cut.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float64) / 255.0
    paintf = np.asarray(paint.filter(ImageFilter.GaussianBlur(0.6)), dtype=np.float64) / 255.0
    rgb = colorize(v, (0.66, 0.51, 0.33), (0.92, 0.80, 0.60))
    rgb *= (0.80 + 0.20 * joints)[..., None]
    wear = np.clip(fbm(n, 2.0, 31) * 1.6 - 0.25, 0, 1)[..., None]       # farba miejscami wytarta
    a = cutf[..., None]
    painted = rgb * (1 - a) + (paintf * 0.85 + rgb * 0.15) * a
    worn = rgb * (1 - 0.45 * a)                                           # sam cień rytu
    rgb = painted * wear + worn * (1 - wear)
    rgb += grain(n, 4, 0.02)[..., None]
    save_rgb(rgb, "sandstone_relief_albedo.jpg")
    h = 0.5 * joints + 0.2 * v + 0.5 * (1 - cutf)
    save_rgb(normal_from_height(h, 6.0), "sandstone_relief_normal.jpg", 92)


def make_granite():
    n = 512
    sp = fbm(n, 0.6, 41)
    blot = fbm(n, 2.0, 42)
    v = 0.6 * sp + 0.4 * blot
    rgb = colorize(v, (0.36, 0.17, 0.15), (0.80, 0.52, 0.46))
    dark = (fbm(n, 0.4, 43) > 0.66)[..., None]
    rgb = np.where(dark, rgb * 0.45, rgb)
    save_rgb(rgb, "granite_albedo.jpg")
    cut, _ = glyph_layers(n, 64, seed=47, cartouche_every=3)
    cutf = np.asarray(cut.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float64) / 255.0
    rgb2 = rgb * (1 - 0.55 * cutf[..., None])
    save_rgb(rgb2, "granite_relief_albedo.jpg")
    save_rgb(normal_from_height(1 - cutf, 5.0), "granite_relief_normal.jpg", 92)
    # granodioryt i kwarcyt
    v2 = 0.5 * fbm(n, 0.8, 44) + 0.5 * fbm(n, 2.2, 45)
    save_rgb(colorize(v2, (0.07, 0.07, 0.08), (0.30, 0.30, 0.32)), "granite_black_albedo.jpg")
    v3 = 0.5 * fbm(n, 1.4, 46) + 0.5 * fbm(n, 2.6, 48)
    save_rgb(colorize(v3, (0.50, 0.33, 0.24), (0.80, 0.60, 0.46)), "quartzite_albedo.jpg")


def make_mudbrick():
    n = 512
    joints = masonry_height(n, 32, 80, seed=7, joint=3, jitter=0.12)
    v = 0.6 * fbm(n, 2.0, 51) + 0.4 * fbm(n, 1.0, 52)
    rgb = colorize(v, (0.38, 0.28, 0.19), (0.66, 0.52, 0.37))
    rgb *= (0.70 + 0.30 * joints)[..., None]
    straw = (fbm(n, 0.3, 53) > 0.72)[..., None]
    rgb = np.where(straw, rgb * 1.18, rgb)
    save_rgb(rgb, "mudbrick_albedo.jpg")
    save_rgb(normal_from_height(0.7 * joints + 0.3 * v, 5.0), "mudbrick_normal.jpg", 92)


def make_plaster():
    n = 512
    v = 0.7 * fbm(n, 2.6, 61) + 0.3 * fbm(n, 1.2, 62)
    rgb = colorize(v, (0.80, 0.75, 0.64), (0.97, 0.95, 0.89))
    save_rgb(rgb, "plaster_albedo.jpg")
    save_rgb(normal_from_height(v, 2.0), "plaster_normal.jpg", 92)
    # tynk malowany: rozety i szachownica (motywy znane z dekoracji pałacowej Nowego Państwa — stylizacja)
    img = Image.fromarray(np.clip(colorize(v, (0.86, 0.78, 0.55), (0.96, 0.90, 0.70)) * 255, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    c = 128
    for iy in range(n // c):
        for ix in range(n // c):
            x, y = ix * c, iy * c
            col = [(40, 80, 140), (160, 50, 35)][(ix + iy) % 2]
            d.rectangle([x + 6, y + 6, x + c - 6, y + c - 6], outline=col, width=5)
            cx, cy = x + c / 2, y + c / 2
            for k in range(8):
                a = k * math.pi / 4
                px, py = cx + math.cos(a) * 26, cy + math.sin(a) * 26
                d.ellipse([px - 13, py - 13, px + 13, py + 13], fill=[(45, 110, 70), (190, 150, 50)][k % 2])
            d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=(160, 50, 35))
    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(0.7)), dtype=np.float64) / 255.0
    arr = arr * (0.9 + 0.1 * fbm(n, 2.0, 63)[..., None])
    save_rgb(arr, "plaster_painted_albedo.jpg")


def make_paving_and_sand():
    n = 1024
    joints = masonry_height(n, 256, 380, seed=9, joint=5, jitter=0.3)
    v = 0.6 * fbm(n, 2.2, 71) + 0.4 * fbm(n, 1.0, 72)
    rgb = colorize(v, (0.55, 0.45, 0.32), (0.82, 0.72, 0.55)) * (0.65 + 0.35 * joints)[..., None]
    save_rgb(rgb, "paving_albedo.jpg")
    save_rgb(normal_from_height(0.7 * joints + 0.3 * v, 4.0), "paving_normal.jpg", 92)
    # piasek
    a = fbm(n, 2.6, 73)
    b = fbm(n, 1.0, 74)
    yy = np.arange(n)[:, None] / n
    ripple = 0.5 + 0.5 * np.sin(2 * math.pi * (yy * 24 + a * 3.0))
    v = 0.55 * a + 0.25 * b + 0.20 * ripple
    save_rgb(colorize(v, (0.66, 0.52, 0.34), (0.93, 0.82, 0.60)) + grain(n, 5, 0.02)[..., None], "sand_albedo.jpg")
    save_rgb(normal_from_height(0.5 * ripple + 0.3 * b + 0.2 * a, 3.0), "sand_normal.jpg", 92)
    # ubita ziemia / muł nadbrzeżny
    v = 0.6 * fbm(n // 2, 2.4, 75) + 0.4 * fbm(n // 2, 0.8, 76)
    save_rgb(colorize(v, (0.24, 0.19, 0.13), (0.50, 0.41, 0.28)), "silt_albedo.jpg")
    # zieleń pól (pas uprawny nad Nilem)
    v = 0.6 * fbm(n // 2, 2.2, 77) + 0.4 * fbm(n // 2, 0.7, 78)
    save_rgb(colorize(v, (0.20, 0.33, 0.12), (0.46, 0.58, 0.24)), "field_albedo.jpg")


def make_wood_reed_cloth():
    n = 512
    a = fbm(n, 2.4, 81)
    xx = np.arange(n)[None, :] / n
    rings = 0.5 + 0.5 * np.sin(2 * math.pi * (xx * 18 + a * 2.5))
    v = 0.6 * rings + 0.4 * fbm(n, 1.0, 82)
    save_rgb(colorize(v, (0.24, 0.14, 0.07), (0.55, 0.37, 0.20)), "wood_albedo.jpg")
    # mata trzcinowa
    yy = np.arange(n)[:, None] / n
    weave = (0.5 + 0.5 * np.sin(2 * math.pi * xx * 64)) * (0.5 + 0.5 * np.sin(2 * math.pi * yy * 16 + np.floor(xx * 64) * math.pi))
    v = 0.6 * weave + 0.4 * fbm(n, 1.2, 83)
    save_rgb(colorize(v, (0.46, 0.38, 0.18), (0.86, 0.76, 0.44)), "reed_albedo.jpg")
    # tkanina pasiasta
    stripe = (np.floor(xx * 16) % 2)
    v = fbm(n, 1.4, 84)[..., None]
    rgb = np.where(stripe[..., None].repeat(n, 0)[:, :, :1] > 0.5, np.array([0.72, 0.22, 0.14]), np.array([0.92, 0.86, 0.72]))
    save_rgb(rgb * (0.85 + 0.15 * v), "cloth_stripe_albedo.jpg")
    # len
    wv = 0.5 + 0.25 * np.sin(2 * math.pi * xx * 128) + 0.25 * np.sin(2 * math.pi * yy * 128)
    save_rgb(colorize(0.7 * wv + 0.3 * fbm(n, 1.5, 85), (0.80, 0.76, 0.66), (0.98, 0.96, 0.90)), "linen_albedo.jpg")
    # pień palmy (łuski)
    sc = np.abs(np.sin(2 * math.pi * (yy * 14 + 0.5 * np.sin(2 * math.pi * xx * 6))))
    v = 0.6 * sc + 0.4 * fbm(n, 1.6, 86)
    save_rgb(colorize(v, (0.20, 0.15, 0.10), (0.56, 0.45, 0.32)), "palm_trunk_albedo.jpg")
    save_rgb(normal_from_height(v, 4.0), "palm_trunk_normal.jpg", 92)


def make_water_normals():
    n = 512
    save_rgb(normal_from_height(fbm(n, 2.0, 91), 6.0), "water_normal_a.jpg", 92)
    save_rgb(normal_from_height(fbm(n, 1.6, 92), 6.0), "water_normal_b.jpg", 92)


def make_ceiling_stars():
    """Strop świątynny: żółte pięcioramienne gwiazdy na błękitnym tle (motyw nieba)."""
    n = 512
    img = Image.new("RGB", (n, n), (22, 48, 110))
    d = ImageDraw.Draw(img)
    c = 64
    for iy in range(n // c):
        for ix in range(n // c):
            cx = ix * c + c / 2 + (c / 2 if iy % 2 else 0)
            cy = iy * c + c / 2
            for wrap in (-n, 0, n):
                pts = []
                for k in range(10):
                    a = -math.pi / 2 + k * math.pi / 5
                    r = 22 if k % 2 == 0 else 6
                    pts.append((cx + wrap + math.cos(a) * r, cy + math.sin(a) * r))
                d.polygon(pts, fill=(226, 180, 60))
    arr = np.asarray(img, dtype=np.float64) / 255.0
    arr *= (0.85 + 0.15 * fbm(n, 2.0, 95)[..., None])
    save_rgb(arr, "ceiling_stars_albedo.jpg")


def make_palace_floor():
    """Malowana posadzka pałacowa: sadzawka z lotosami i ptactwem w obramieniu
    (stylizacja inspirowana malowanymi posadzkami pałaców Nowego Państwa)."""
    n = 1024
    img = Image.new("RGB", (n, n), (214, 196, 150))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, n - 40, n - 40], outline=(150, 50, 35), width=14)
    d.rectangle([70, 70, n - 70, n - 70], outline=(40, 80, 140), width=8)
    d.rectangle([110, 110, n - 110, n - 110], fill=(70, 125, 150))
    rnd = random.Random(5)
    for row in range(14):                       # zygzaki wody
        y = 130 + row * 56
        pts = [(110 + i * 20, y + (8 if i % 2 else -8)) for i in range((n - 220) // 20 + 1)]
        d.line(pts, fill=(40, 85, 120), width=4)
    for _ in range(26):                         # lotosy
        x, y = rnd.randint(170, n - 170), rnd.randint(170, n - 170)
        d.ellipse([x - 30, y - 16, x + 30, y + 16], fill=(60, 120, 70))
        for k in (-1, 0, 1):
            d.polygon([(x + k * 12, y - 4), (x + k * 22, y - 40), (x + k * 2, y - 30)], fill=(235, 232, 225))
        d.polygon([(x - 6, y - 4), (x, y - 46), (x + 6, y - 4)], fill=(120, 150, 210))
    for _ in range(10):                         # ryby
        x, y = rnd.randint(170, n - 170), rnd.randint(170, n - 170)
        d.ellipse([x - 26, y - 9, x + 20, y + 9], fill=(190, 150, 50))
        d.polygon([(x + 18, y), (x + 36, y - 12), (x + 36, y + 12)], fill=(190, 150, 50))
    for i in range(12):                         # kępy papirusu w obramieniu
        x = 130 + i * 70
        for yb in (104, n - 104):
            d.line([(x, yb), (x, yb - 26 if yb < n / 2 else yb + 26)], fill=(45, 110, 70), width=4)
    arr = np.asarray(img.filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float64) / 255.0
    arr *= (0.88 + 0.12 * fbm(n, 2.0, 96)[..., None])
    save_rgb(arr, "palace_floor_albedo.jpg")


def make_papyrus_ui():
    """Tło paneli interfejsu — arkusz papirusu (włókna poziome i pionowe)."""
    n = 512
    a = fbm(n, 2.2, 101)
    xx = np.arange(n)[None, :] / n
    yy = np.arange(n)[:, None] / n
    fib = 0.5 + 0.25 * np.sin(2 * math.pi * (yy * 90 + a * 2)) + 0.25 * np.sin(2 * math.pi * (xx * 70 + a * 2))
    v = 0.55 * a + 0.45 * fib
    rgb = colorize(v, (0.74, 0.62, 0.40), (0.93, 0.85, 0.64))
    save_rgb(rgb, "ui_papyrus.jpg", 90)


if __name__ == "__main__":
    v, joints = make_sandstone()
    make_relief(v, joints)
    make_granite()
    make_mudbrick()
    make_plaster()
    make_paving_and_sand()
    make_wood_reed_cloth()
    make_water_normals()
    make_ceiling_stars()
    make_palace_floor()
    make_papyrus_ui()
    print("Gotowe:", OUT)
