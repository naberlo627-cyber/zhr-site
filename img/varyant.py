"""Ürün fotoğraflarından renk varyantı üretir (demo amaçlı).

Krem zemin korunur, sadece ürünün kendi pikselleri hedef renge döndürülür.
"""
import colorsys
import math
import sys

import numpy as np
from PIL import Image

KAYNAK = "hd"
HEDEF = "hd"


def zemin_rengi(im):
    a = np.asarray(im).astype(np.int16)
    kose = np.concatenate([
        a[:20, :20].reshape(-1, 3), a[:20, -20:].reshape(-1, 3),
        a[-20:, :20].reshape(-1, 3), a[-20:, -20:].reshape(-1, 3),
    ])
    return np.median(kose, axis=0)


def maske(im):
    a = np.asarray(im).astype(np.float32)
    z = zemin_rengi(im)
    uzak = np.sqrt(((a - z) ** 2).sum(axis=2))
    alt, ust = 14.0, 46.0
    m = np.clip((uzak - alt) / (ust - alt), 0, 1)
    return m[..., None]


def baskin_ton(im, m):
    a = np.asarray(im).astype(np.float32) / 255.0
    sec = (m[..., 0] > 0.9)
    if sec.sum() < 500:
        return 0.0
    px = a[sec]
    tonlar = []
    for r, g, b in px[::37]:
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        if s > 0.12:
            tonlar.append(h)
    if not tonlar:
        return 0.0
    x = sum(math.cos(2 * math.pi * t) for t in tonlar)
    y = sum(math.sin(2 * math.pi * t) for t in tonlar)
    return (math.atan2(y, x) / (2 * math.pi)) % 1.0


def yumusak(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def varyant(kaynak, hedef_ton=None, doygun=1.0, parlak=1.0, ton=None, esik=(0.04, 0.24), olcek=1.0, ad=None):
    im = Image.open(kaynak).convert("RGB")
    m = maske(im)
    a = np.asarray(im).astype(np.float32) / 255.0

    hsv = np.empty_like(a)
    hsv[..., 0], hsv[..., 1], hsv[..., 2] = colorsys.rgb_to_hsv(0, 0, 0)  # yer tutucu
    # vektörel HSV dönüşümü
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    d = mx - mn
    h = np.zeros_like(mx)
    s = np.where(mx > 0, d / np.maximum(mx, 1e-6), 0)
    idx = d > 1e-6
    rm = (mx == r) & idx
    gm = (mx == g) & idx & ~rm
    bm = idx & ~rm & ~gm
    h[rm] = ((g[rm] - b[rm]) / d[rm]) % 6
    h[gm] = ((b[gm] - r[gm]) / d[gm]) + 2
    h[bm] = ((r[bm] - g[bm]) / d[bm]) + 4
    h = h / 6.0

    if ton is not None:
        # renkli bölgeleri hedef tona boyar, beyaz/yaka gibi soluk yerleri korur
        h = np.where(s > 0.04, ton[0], h)
        s = np.clip(ton[1] * yumusak(s, esik[0], esik[1]), 0, 1)
    elif hedef_ton is not None:
        kaynak_ton = baskin_ton(im, m)
        h = (h + (hedef_ton - kaynak_ton)) % 1.0
        s = np.clip(s * doygun, 0, 1)
    else:
        s = np.clip(s * doygun, 0, 1)
    v = np.clip(mx * parlak, 0, 1)

    # HSV -> RGB
    i = np.floor(h * 6).astype(np.int32) % 6
    f = h * 6 - np.floor(h * 6)
    p = v * (1 - s)
    q = v * (1 - f * s)
    t = v * (1 - (1 - f) * s)
    out = np.zeros_like(a)
    for k, (rr, gg, bb) in enumerate([(v, t, p), (q, v, p), (p, v, t),
                                      (p, q, v), (t, p, v), (v, p, q)]):
        sel = i == k
        out[..., 0][sel] = rr[sel]
        out[..., 1][sel] = gg[sel]
        out[..., 2][sel] = bb[sel]

    yeni = a * (1 - m) + out * m
    sonuc = Image.fromarray((np.clip(yeni, 0, 1) * 255).astype(np.uint8))
    if olcek != 1.0:
        z = tuple(int(c) for c in zemin_rengi(im))
        kucuk = sonuc.resize((int(sonuc.width * olcek), int(sonuc.height * olcek)), Image.LANCZOS)
        tuval = Image.new("RGB", sonuc.size, z)
        tuval.paste(kucuk, ((sonuc.width - kucuk.width) // 2,
                            (sonuc.height - kucuk.height) // 2))
        sonuc = tuval
    sonuc.save(f"{HEDEF}/{ad}.jpg", quality=88, subsampling=0, optimize=True, progressive=True)
    return sonuc


VARLIKLAR = [
    # kadın — yumuşak pastel örgüler
    ("hd/p-kazak.jpg", dict(ton=(0.40, 0.22), parlak=0.98, esik=(0.08, 0.30)), "p-kazak-nane"),
    ("hd/p-kazak.jpg", dict(ton=(0.79, 0.20), parlak=0.99, esik=(0.08, 0.30)), "p-kazak-lila"),
    # kadın — kaban renkleri
    ("hd/p-kaban-kahve.jpg", dict(ton=(0.02, 0.10), parlak=0.62), "p-kaban-siyah"),
    ("hd/p-kaban-gri.jpg", dict(ton=(0.10, 0.40), parlak=1.06, esik=(0.015, 0.09)), "p-kaban-bej"),
    # kadın — hırka renkleri
    ("hd/p-hirka.jpg", dict(ton=(0.38, 0.34), parlak=0.92), "p-hirka-zumrut"),
    ("hd/p-hirka.jpg", dict(ton=(0.63, 0.36), parlak=0.88), "p-hirka-lacivert"),
    # erkek
    ("hd/p-kazak.jpg", dict(ton=(0.0, 0.04), parlak=0.58, esik=(0.08, 0.30)), "p-erkek-triko"),
    ("hd/p-hirka.jpg", dict(ton=(0.17, 0.28), parlak=0.82), "p-erkek-hirka"),
    # kız çocuk
    ("hd/p-kazak.jpg", dict(ton=(0.93, 0.26), parlak=1.0, esik=(0.08, 0.30), olcek=0.76), "p-kiz-triko"),
    ("hd/p-hirka.jpg", dict(ton=(0.05, 0.34), parlak=0.98, olcek=0.76), "p-kiz-hirka"),
    # erkek çocuk
    ("hd/p-kazak.jpg", dict(ton=(0.57, 0.28), parlak=0.98, esik=(0.08, 0.30), olcek=0.72), "p-erkekcocuk-triko"),
    ("hd/p-hirka.jpg", dict(ton=(0.62, 0.32), parlak=0.86, olcek=0.72), "p-erkekcocuk-hirka"),
]

if __name__ == "__main__":
    for kaynak, ayar, ad in VARLIKLAR:
        varyant(kaynak, ad=ad, **ayar)
        print("üretildi:", ad)
