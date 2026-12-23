"""Uygulamanın kendi sorusuyla mevsim ve tarz önerilerini ölçer.

Uygulama açıkken (basla.sh) çalıştır:  backend/.venv/bin/python deneme/ozellik.py --ad son
Doğru cevaplar dolap.csv'de. Geçici bir hesap açar, bitince siler. Sonuç ozellik_sonuclari.csv'ye eklenir.
"""

import argparse
import csv
import secrets
import time
from pathlib import Path

import httpx
import psycopg

KLASOR = Path(__file__).parent
SONUC = KLASOR / "ozellik_sonuclari.csv"
HAVA = {"sıcak": "yaz", "ılık": "bahar", "soğuk": "kış"}
ALANLAR = ["ad", "no", "tur", "mevsim_dogru", "mevsim_gelen", "tarz_dogru", "tarz_gelen", "hata"]


def say(satirlar: list[dict[str, str]], alan: str) -> dict[str, int]:
    """Tam tutan parça sayısı, fazladan yazılan ve eksik kalan değer sayısı."""
    ciftler = [(set(s[f"{alan}_dogru"].split("|")), set(s[f"{alan}_gelen"].split("|"))) for s in satirlar]
    return {
        "tam": sum(d == g for d, g in ciftler),
        "fazla": sum(len(g - d) for d, g in ciftler),
        "eksik": sum(len(d - g) for d, g in ciftler),
    }


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--ad", required=True, help="sonuçlara yazılacak ad")
    a.add_argument("--adres", default="http://127.0.0.1:8000")
    a.add_argument("--veritabani", default="postgresql:///gardirop")
    a.add_argument(
        "--ara", type=float, default=4.5, help="iki istek arası en az saniye (dakikalık sınır için)"
    )
    s = a.parse_args()

    with open(KLASOR / "dolap.csv", encoding="utf-8") as f:
        dolap = list(csv.DictReader(f))
    eposta = f"olcum-{secrets.token_hex(4)}@deneme.test"
    satirlar = []
    with httpx.Client(base_url=s.adres, timeout=150) as c:
        c.post("/api/kayit", json={"eposta": eposta, "sifre": secrets.token_urlsafe(16)}).raise_for_status()
        try:
            for p in dolap:
                basla = time.monotonic()
                resim = (KLASOR / "fotograflar" / f"{p['no']}.jpg").read_bytes()
                y = c.post("/api/fotograflar", data={"kaynak": "galeri"}, files={"dosya": ("a.jpg", resim)})
                y.raise_for_status()
                foto = f"/api/fotograflar/{y.json()['id']}"
                cevap = c.post(f"{foto}/tani").json()
                c.delete(foto)
                ilk = (cevap["parcalar"] or [{"tur": "", "mevsimler": [], "tarzlar": []}])[0]
                hata = cevap["hata"] or (
                    "" if len(cevap["parcalar"]) == 1 else f"{len(cevap['parcalar'])} parça"
                )
                degerler = [
                    s.ad, p["no"], ilk["tur"],
                    "|".join(HAVA[h] for h in p["hava"].split("|")), "|".join(ilk["mevsimler"]),
                    p["tarz"], "|".join(ilk["tarzlar"]), hata,
                ]  # fmt: skip
                satirlar.append(dict(zip(ALANLAR, degerler, strict=True)))
                print(*degerler, sep="  ", flush=True)
                time.sleep(max(0, s.ara - (time.monotonic() - basla)))
        finally:
            with psycopg.connect(s.veritabani) as b:
                b.execute("DELETE FROM kullanici WHERE eposta = %s", (eposta,))
    yeni = not SONUC.exists()
    with open(SONUC, "a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, ALANLAR)
        if yeni:
            w.writeheader()
        w.writerows(satirlar)
    iyi = [x for x in satirlar if x["tur"]]
    print(f"\n{s.ad}: {len(satirlar)} görsel, {len(satirlar) - len(iyi)} cevapsız")
    for alan in ("mevsim", "tarz"):
        print(alan, say(iyi, alan))


if __name__ == "__main__":
    main()
