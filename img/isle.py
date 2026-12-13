"""Fotoğraf iyileştirme hattı.

img/ içine atılan her fotoğrafı büyütür, keskinleştirir, rengini toparlar ve
img/hd/ altına kaydeder. Site img/hd/ dosyalarını kullanır.

Kullanım:  python3 img/isle.py
"""

import os
from PIL import Image, ImageEnhance, ImageFilter

KOK = os.path.dirname(os.path.abspath(__file__))
CIKIS = os.path.join(KOK, "hd")

# dosya öneki -> (genişlik, kalite)
KURALLAR = {
    "f": (1200, 86),
    "p-": (1200, 88),
}


def kural(ad):
    for onek, (gen, kalite) in KURALLAR.items():
        if ad.startswith(onek):
            return gen, kalite
    return 1200, 86


def isle(ad):
    gen, kalite = kural(ad)
    im = Image.open(os.path.join(KOK, ad)).convert("RGB")
    oran = gen / min(im.width, im.height)
    im = im.resize((round(im.width * oran), round(im.height * oran)), Image.LANCZOS)
    im = ImageEnhance.Color(im).enhance(1.06)
    im = ImageEnhance.Contrast(im).enhance(1.04)
    im = ImageEnhance.Brightness(im).enhance(1.01)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=90, threshold=3))
    im = im.filter(ImageFilter.UnsharpMask(radius=2.0, percent=35, threshold=2))
    im.save(os.path.join(CIKIS, ad), "JPEG", quality=kalite, subsampling=0,
            optimize=True, progressive=True)
    return im.size


def main():
    os.makedirs(CIKIS, exist_ok=True)
    for ad in sorted(os.listdir(KOK)):
        if not ad.lower().endswith((".jpg", ".jpeg")):
            continue
        boy = isle(ad)
        kb = round(os.path.getsize(os.path.join(CIKIS, ad)) / 1024)
        print(f"{ad:24} {boy[0]}x{boy[1]}  {kb} KB")


if __name__ == "__main__":
    main()
