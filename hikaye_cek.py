#!/usr/bin/env python3
"""Instagram hikâyelerini siteye indirir.

Çıktı: hikaye/ klasörü (orijinal dosyalar) + hikaye/hikaye.json (site bunu okur).

İki yol var, hangisi doluysa onu dener:
  1) IG_TOKEN (+ IG_USER_ID)  — Meta Graph API, kendi işletme/yaratıcı hesabın
  2) IG_SESSIONID (+ IG_USER_ID) — giriş çereziyle web API'si

Kullanım:
    IG_TOKEN=... IG_USER_ID=... python3 hikaye_cek.py
"""

import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent
HEDEF = KOK / "hikaye"
KULLANICI_ADI = os.environ.get("IG_KULLANICI", "zhr.torbali").strip().lstrip("@")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")
ALANLAR = "id,media_type,media_url,thumbnail_url,permalink,timestamp,caption"


def getir(url, basliklar=None, veri=None):
    istek = urllib.request.Request(url, data=veri)
    istek.add_header("User-Agent", UA)
    for ad, deger in (basliklar or {}).items():
        istek.add_header(ad, deger)
    with urllib.request.urlopen(istek, timeout=90) as cevap:
        return cevap.read()


def grafik_hikayeleri(token, kullanici_id):
    """Meta Graph API / Instagram Login API — kendi hesabının hikâyeleri."""
    uclar = []
    if kullanici_id:
        uclar.append(f"https://graph.facebook.com/v21.0/{kullanici_id}/stories")
    uclar.append("https://graph.instagram.com/v21.0/me/stories")
    for uc in uclar:
        url = f"{uc}?fields={ALANLAR}&access_token={token}"
        try:
            govde = json.loads(getir(url).decode("utf-8", "replace"))
        except urllib.error.HTTPError as hata:
            ayrinti = hata.read().decode("utf-8", "replace")[:200]
            print(f"  {uc}: HTTP {hata.code} {ayrinti}")
            continue
        except Exception as hata:
            print(f"  {uc}: {hata}")
            continue
        if isinstance(govde.get("data"), list):
            return [{
                "id": str(o.get("id")),
                "tur": "video" if o.get("media_type") == "VIDEO" else "resim",
                "url": o.get("media_url"),
                "kapak": o.get("thumbnail_url") or o.get("media_url"),
                "zaman": o.get("timestamp"),
                "baglanti": o.get("permalink"),
                "baslik": (o.get("caption") or "").strip(),
            } for o in govde["data"]]
        print(f"  {uc}: {govde.get('error', {}).get('message', govde)}")
    return None


def token_yenile(token):
    """Uzun ömürlü IG token'ını 60 gün daha uzatır (her koşuda bir kez)."""
    if not token:
        return None
    uc = ("https://graph.instagram.com/refresh_access_token"
          f"?grant_type=ig_refresh_token&access_token={token}")
    try:
        govde = json.loads(getir(uc).decode("utf-8", "replace"))
    except Exception as hata:
        print(f"  token yenilenemedi: {hata}")
        return None
    yeni_token = govde.get("access_token")
    if yeni_token and yeni_token != token:
        print(f"  token yenilendi ({govde.get('expires_in', 0) // 86400} gün)")
        return yeni_token
    print("  token yenileme yanıtı boş (Facebook girişli token olabilir)")
    return None


def sir_yaz(ad, deger, pat, depo):
    """Yenilenen token'ı depo sırrı olarak yazar (kalıcılık için)."""
    if not (pat and depo and deger):
        return False
    try:
        import base64
        from nacl import encoding, public
    except ImportError:
        print("  ! pynacl yok, sır güncellenmedi")
        return False
    try:
        anahtar = json.loads(getir(
            f"https://api.github.com/repos/{depo}/actions/secrets/public-key",
            {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}).decode())
        kutu = public.SealedBox(public.PublicKey(anahtar["key"].encode(), encoding.Base64Encoder()))
        sifreli = base64.b64encode(kutu.encrypt(deger.encode())).decode()
        govde = json.dumps({"encrypted_value": sifreli, "key_id": anahtar["key_id"]}).encode()
        istek = urllib.request.Request(
            f"https://api.github.com/repos/{depo}/actions/secrets/{ad}",
            data=govde, method="PUT")
        istek.add_header("Authorization", f"Bearer {pat}")
        istek.add_header("Accept", "application/vnd.github+json")
        istek.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(istek, timeout=30) as cevap:
            return cevap.status in (201, 204)
    except Exception as hata:
        print(f"  ! sır yazılamadı ({ad}): {hata}")
        return False


def oturum_hikayeleri(sessionid, kullanici_id):
    """Giriş çereziyle özel web API'si — uygulama onayı istemez."""
    url = f"https://i.instagram.com/api/v1/feed/reels_media/?reel_ids={kullanici_id}"
    govde = json.loads(getir(url, {
        "Cookie": f"sessionid={sessionid}",
        "X-IG-App-ID": "936619743392459",
        "Accept": "*/*",
    }).decode("utf-8", "replace"))
    reels = govde.get("reels") or {}
    kayit = reels.get(str(kullanici_id)) or (next(iter(reels.values())) if reels else None)
    if not kayit:
        return []
    hikayeler = []
    for o in kayit.get("items", []):
        video = o.get("video_versions") or []
        resimler = (o.get("image_versions2") or {}).get("candidates") or []
        pk = str(o.get("pk") or o.get("id"))
        hikayeler.append({
            "id": pk,
            "tur": "video" if video else "resim",
            "url": video[0]["url"] if video else (resimler[0]["url"] if resimler else None),
            "kapak": resimler[0]["url"] if resimler else None,
            "zaman": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(o.get("taken_at") or 0)),
            "baglanti": f"https://www.instagram.com/stories/{KULLANICI_ADI}/{pk}/",
        })
    return hikayeler


def profil_fotografi(oturum, kullanici_id):
    """Hesabın Instagram profil fotoğrafını hikaye/profil.jpg olarak indirir."""
    if not (oturum and kullanici_id):
        return False
    url = None
    try:
        govde = json.loads(getir(
            f"https://i.instagram.com/api/v1/users/{kullanici_id}/info/",
            {"Cookie": f"sessionid={oturum}", "X-IG-App-ID": "936619743392459",
             "Accept": "*/*"}).decode("utf-8", "replace"))
        kullanici = govde.get("user") or {}
        url = (kullanici.get("hd_profile_pic_url_info") or {}).get("url") \
            or kullanici.get("profile_pic_url")
    except Exception as hata:
        print(f"  ! profil fotoğrafı alınamadı: {hata}")
        return False
    if not url:
        return False
    return indir(url, HEDEF / "profil.jpg")


def uzanti(tur, url):
    if tur == "video":
        return ".mp4"
    temiz = (url or "").split("?")[0].lower()
    for ad in (".jpg", ".jpeg", ".png", ".webp"):
        if temiz.endswith(ad):
            return ".jpg" if ad == ".jpeg" else ad
    return ".jpg"


def indir(url, yol):
    if not url:
        return False
    try:
        icerik = getir(url)
    except Exception as hata:
        print(f"  ! indirilemedi {yol.name}: {hata}")
        return False
    if len(icerik) < 1024:
        print(f"  ! {yol.name} çok küçük ({len(icerik)} bayt), atlandı")
        return False
    yol.write_bytes(icerik)
    print(f"  {yol.name} — {len(icerik) / 1024:.0f} KB")
    return True


def main():
    token = os.environ.get("IG_TOKEN", "").strip()
    oturum = os.environ.get("IG_SESSIONID", "").strip()
    kullanici_id = os.environ.get("IG_USER_ID", "").strip()

    if not token and not oturum:
        print("IG_TOKEN ya da IG_SESSIONID tanımlı değil — hikâye çekme atlandı.")
        return 0
    if oturum and not kullanici_id:
        print("IG_SESSIONID için IG_USER_ID de gerekli.")
        return 1

    if token:
        yeni_token = token_yenile(token)
        if yeni_token:
            pat = os.environ.get("SIR_ANAHTAR", "").strip()
            depo = os.environ.get("GITHUB_REPOSITORY", "").strip()
            if sir_yaz("IG_TOKEN", yeni_token, pat, depo):
                print("  yeni token depo sırrına yazıldı (kalıcı)")
            token = yeni_token

    print("Hikâyeler çekiliyor…")
    hikayeler = grafik_hikayeleri(token, kullanici_id) if token else None
    if hikayeler is None:
        if oturum:
            hikayeler = oturum_hikayeleri(oturum, kullanici_id)
        else:
            print("Grafik API yanıt vermedi, oturum çerezi de yok.")
            return 1

    HEDEF.mkdir(exist_ok=True)
    print("Profil fotoğrafı…")
    if not profil_fotografi(oturum, kullanici_id):
        print("  profil fotoğrafı atlandı")
    kayitlar = []
    for hikaye in hikayeler:
        if not hikaye.get("url"):
            continue
        ad = hikaye["id"].replace("/", "_")
        dosya = HEDEF / (ad + uzanti(hikaye["tur"], hikaye["url"]))
        if dosya.exists() and dosya.stat().st_size > 1024:
            print(f"  {dosya.name} — zaten var")
        elif not indir(hikaye["url"], dosya):
            continue
        kayit = {
            "id": hikaye["id"],
            "tur": hikaye["tur"],
            "dosya": f"hikaye/{dosya.name}",
            "zaman": hikaye.get("zaman"),
            "baglanti": hikaye.get("baglanti"),
        }
        if hikaye.get("baslik"):
            kayit["baslik"] = hikaye["baslik"]
        if hikaye["tur"] == "video":
            kapak = HEDEF / (ad + "-kapak.jpg")
            if not kapak.exists() and hikaye.get("kapak"):
                indir(hikaye["kapak"], kapak)
            if kapak.exists():
                kayit["kapak"] = f"hikaye/{kapak.name}"
        kayitlar.append(kayit)

    # 24 saatten eski olanlar Instagram'da da yok; dosyalarını temizle.
    kalanlar = {Path(k["dosya"]).name for k in kayitlar}
    kalanlar |= {Path(k["kapak"]).name for k in kayitlar if k.get("kapak")}
    kalanlar.add("profil.jpg")
    for dosya in HEDEF.iterdir():
        if dosya.name != "hikaye.json" and dosya.name not in kalanlar:
            dosya.unlink()
            print(f"  silindi: {dosya.name}")

    veri = {
        "guncelleme": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "hesap": KULLANICI_ADI,
        "hikayeler": kayitlar,
    }
    (HEDEF / "hikaye.json").write_text(
        json.dumps(veri, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Bitti: {len(kayitlar)} hikâye.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
