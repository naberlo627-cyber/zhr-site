#!/usr/bin/env python3
"""panel/veri.json üretir: sayaç servisinden son 30 günü, sayfaları ve ürünleri okur.

Kullanım: python3 panel/veri-uret.py
GitHub Actions saatte bir çalıştırır; elle de çalıştırılabilir.
"""

import json
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

NS = "zhr-torbali"
API = "https://abacus.jasoncameron.dev/get"
KOK = Path(__file__).resolve().parent.parent
CIKTI = KOK / "panel" / "veri.json"


def oku(anahtar, deneme=4):
    for i in range(deneme):
        try:
            with urllib.request.urlopen(f"{API}/{NS}/{anahtar}", timeout=15) as c:
                d = json.loads(c.read().decode())
                return d.get("value", 0) if isinstance(d, dict) else 0
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 0
            if e.code == 429:
                time.sleep(2 * (i + 1))
                continue
            return 0
        except Exception:
            time.sleep(1)
    return 0


def urunler():
    kimlikler = []
    for sayfa in ("index.html", "kadin.html", "erkek.html"):
        yol = KOK / sayfa
        if not yol.exists():
            continue
        for kimlik in re.findall(r'<div class="kart" id="(urun-[^"]+)"', yol.read_text(encoding="utf-8")):
            if kimlik not in kimlikler:
                kimlikler.append(kimlik)
    return kimlikler


def main():
    bugun = datetime.now(timezone.utc).date()
    gunler = {}
    for i in range(29, -1, -1):
        g = (bugun - timedelta(days=i)).isoformat()
        gunler[g] = oku(f"g-{g}")
        time.sleep(0.4)

    sayfalar = {}
    for k in ("ana", "kadin", "erkek"):
        sayfalar[k] = oku(f"k-{k}")
        time.sleep(0.4)

    urun = {}
    for uid in urunler():
        urun[uid] = {"bakma": oku(f"u-{uid}"), "dm": oku(f"d-{uid}")}
        time.sleep(0.4)

    CIKTI.write_text(json.dumps({
        "guncelleme": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "gunler": gunler,
        "sayfalar": sayfalar,
        "urunler": urun,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"veri.json yazıldı — 30 gün toplam {sum(gunler.values())} ziyaret")


if __name__ == "__main__":
    main()
