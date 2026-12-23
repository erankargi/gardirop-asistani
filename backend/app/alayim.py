"""Bunu alayım mı? Kararı model değil, aşağıdaki kurallar verir; her karar nedenleriyle döner."""

from datetime import timedelta
from typing import Any

from fastapi import APIRouter, HTTPException

from .giris import Kullanici
from .kiyafet import Ozellikler
from .kombin import ROL, TARZLAR, Yer, birlestir, bugun
from .veritabani import Baglanti, Db

yol = APIRouter(prefix="/api/alayim")

# Asistan aynı kumaşa bir gün krem, bir gün bej diyebiliyor; bunlar tek renk sayılır.
YAKIN_RENK = {"krem": "beyaz", "bej": "beyaz", "açık mavi": "mavi"}
# Her renkle giyilebilenler. İki canlı renk yalnızca aynıysa uyumlu sayılır.
NOTR = {"siyah", "beyaz", "gri", "lacivert", "kahverengi"}
SIK_GIYME = 8  # son 30 günde; haftada iki kez
# Parçanın giyilebilmesi için dolapta hangi görevler olmalı? Listedeki seçeneklerden biri yeter.
GEREKEN: dict[str, list[tuple[str, ...]]] = {
    "üst": [("alt", "ayakkabı")],
    "alt": [("üst", "ayakkabı")],
    "elbise": [("ayakkabı",)],
    "ayakkabı": [("üst", "alt"), ("elbise",)],
    "katman": [("üst", "alt"), ("elbise",)],
    "şapka": [("üst", "alt"), ("elbise",)],
}


def _renkler(p: dict[str, Any]) -> set[str]:
    return {YAKIN_RENK.get(r, r) for r in p["renkler"]}


def _canli(p: dict[str, Any]) -> set[str]:
    return _renkler(p) - NOTR


def benzer_mi(aday: dict[str, Any], p: dict[str, Any]) -> bool:
    """Aynı işi görür mü? Siyah tişört, siyah-sarı tişörtün yerini tutmaz: canlı renkler aynı olmalı."""
    return (
        aday["tur"] == p["tur"]
        and bool(_renkler(aday) & _renkler(p))
        and _canli(aday) == _canli(p)
        and bool(set(aday["mevsimler"]) & set(p["mevsimler"]))
        and bool(set(aday["tarzlar"]) & set(p["tarzlar"]))
    )


def durumlar(p: dict[str, Any]) -> set[tuple[str, Yer]]:
    """Parçanın giyilebildiği (mevsim, yer) çiftleri; "Bugün ne giysem?" ile aynı tarz kuralı."""
    return {(m, yer) for m in p["mevsimler"] for yer, t in TARZLAR.items() if set(t) & set(p["tarzlar"])}


def renk_uyar(aday: dict[str, Any], p: dict[str, Any]) -> bool:
    # Mavi pantolon kottur, her renkle giyilir.
    a, b = (_canli(x) - ({"mavi"} if x["tur"] == "pantolon" else set()) for x in (aday, p))
    return not a or not b or bool(a & b)


def uyar_mi(aday: dict[str, Any], p: dict[str, Any]) -> bool:
    return renk_uyar(aday, p) and bool(durumlar(aday) & durumlar(p))


def karar_ver(aday: dict[str, Any], dolap: list[dict[str, Any]]) -> dict[str, Any]:
    """`dolap`: parçalar; `son_ay` son 30 günde kaç kez giyildiği, `yeni` 30 günden az kayıtlı olduğu."""
    rol = ROL[aday["tur"]]
    ad = f"{' ve '.join(aday['renkler'])} {aday['tur']}"
    benzerler = sorted((p for p in dolap if benzer_mi(aday, p)), key=lambda p: -p["giyme_sayisi"])
    ayni_tur = sum(p["tur"] == aday["tur"] for p in dolap)
    gorevler = dict.fromkeys(g for secenek in GEREKEN[rol] for g in secenek)
    uyanlar = {g: [p for p in dolap if ROL.get(p["tur"]) == g and uyar_mi(aday, p)] for g in gorevler}
    # Uyanların birbiriyle de giyilebilmesi gerekir: yazlık şort ile kışlık bot kombin olmaz.
    giyilir = any(
        all(any(d in durumlar(p) for p in uyanlar[g]) for g in secenek)
        for secenek in GEREKEN[rol]
        for d in durumlar(aday)
    )
    # Dolapta hiç elbise yokken "0 elbise" yazmak bir şey anlatmaz.
    elbise_var = any(p["tur"] == "elbise" for p in dolap)

    nedenler = []
    al = True
    if len(benzerler) == 1 and benzerler[0]["son_ay"] >= SIK_GIYME:
        nedenler.append(
            f"Dolabında bir benzeri var ama son 30 günde {benzerler[0]['son_ay']} kez giydin"
            + (", ikincisi işine yarar." if giyilir else ".")
        )
    elif benzerler:
        al = False
        cok = len(benzerler) > 1
        nedenler.append(f"Dolabında aynı işi gören {len(benzerler) if cok else 'bir'} benzeri var.")
        if all(p["yeni"] for p in benzerler):
            kayit = "oldukları için giyme sayıları" if cok else "olduğu için giyme sayısı"
            nedenler.append(f"Bir aydan kısa süredir kayıtlı {kayit} henüz az şey söylüyor.")
        elif not any(p["son_ay"] for p in benzerler):
            nedenler.append("Son 30 günde hiçbirini giymedin." if cok else "Son 30 günde giymedin.")
    elif ayni_tur:
        nedenler.append(
            f"Dolabında {ayni_tur} {aday['tur']} var ama rengi, mevsimi ya da tarzı bununkinden farklı."
        )
    else:
        nedenler.append(f"Dolabında hiç {aday['tur']} yok.")
    if not giyilir:
        al = False
        eksik = [g for g in GEREKEN[rol][0] if not uyanlar[g]]
        nedenler.append(
            f"Dolabında buna uyan {birlestir(eksik)} yok, alsan da kombin kuramazsın."
            if eksik
            else "Buna uyan parçaların birbiriyle aynı mevsimde ya da yerde giyilmiyor, kombin kuramazsın."
        )
    return {
        "karar": "al" if al else "bekle",
        "ad": ad,
        "nedenler": nedenler,
        "benzerler": [
            {k: p[k] for k in ("id", "tur", "renkler", "fotograf_id", "giyme_sayisi")} for p in benzerler
        ],
        "uyum": [{"gorev": g, "sayi": len(u)} for g, u in uyanlar.items() if g != "elbise" or elbise_var],
    }


def dolabi_oku(b: Baglanti, kullanici_id: int) -> list[dict[str, Any]]:
    return b.execute(
        """SELECT p.id, p.tur, p.renkler, p.mevsimler, p.tarzlar, p.kirli, k.fotograf_id,
                  p.olusturuldu > now() - interval '30 days' AS yeni,
                  count(g.gun) AS giyme_sayisi,
                  count(g.gun) FILTER (WHERE g.gun > %s) AS son_ay
           FROM parca p
           LEFT JOIN parca_kapak k ON k.parca_id = p.id
           LEFT JOIN giyme g ON g.parca_id = p.id
           WHERE p.kullanici_id = %s
           GROUP BY p.id, k.fotograf_id ORDER BY p.id DESC""",
        (bugun() - timedelta(days=30), kullanici_id),
    ).fetchall()


@yol.post("")
def sor(aday: Ozellikler, kullanici_id: Kullanici, b: Db) -> dict[str, Any]:
    if aday.tur not in ROL:
        raise HTTPException(422, "Parçanın türünü seçersen dolabınla karşılaştırabilirim.")
    dolap = dolabi_oku(b, kullanici_id)
    if not dolap:
        raise HTTPException(409, "Dolabın boş, karşılaştıracak bir şey yok. Önce birkaç parça ekle.")
    return karar_ver(aday.model_dump(), dolap)
