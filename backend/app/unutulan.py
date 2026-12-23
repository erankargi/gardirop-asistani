"""Unutulan parçalar: mevsimi olduğu hâlde uzun süredir giyilmeyenler. Kurallar bulur, model kullanılmaz."""

from datetime import date, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from .giris import Kullanici
from .hava import SAAT_DILIMI, Havaci, HavaHatasi, Sinif, havaci
from .kombin import bugun, yerleri
from .veritabani import havuz

yol = APIRouter(prefix="/api/unutulan")

UNUTMA = 30  # gün; yalnızca parçanın giyilebileceği günler sayılır
# Ayların İstanbul'da genelde hangi havaya denk geldiği. Geçmiş günlerin gerçek havası saklanmıyor.
AY_HAVASI: dict[int, Sinif] = {
    **dict.fromkeys((11, 12, 1, 2, 3), "soğuk"),
    **dict.fromkeys((4, 5, 10), "ılık"),
    **dict.fromkeys((6, 7, 8, 9), "sıcak"),
}


def giyilebilir_gun(p: dict[str, Any], son: date, simdi: date) -> int:
    """`son` gününden beri parçanın giyilebileceği günler. Mont, yazın giyilmedi diye unutulmuş sayılmaz."""
    aylar = {ay for ay, hava in AY_HAVASI.items() if yerleri(p, hava)}
    return sum((simdi - timedelta(days=n)).month in aylar for n in range(min((simdi - son).days, 366)))


@yol.get("")
def unutulan(
    kullanici_id: Kullanici, havayi_getir: Annotated[Havaci, Depends(havaci)]
) -> list[dict[str, Any]]:
    """Bugün giyilebilecek unutulmuş parçalar; en uzun süredir bekleyen başta. Hava alınamazsa aya bakılır."""
    simdi = bugun()
    try:
        hava = havayi_getir().sinif
    except HavaHatasi:
        hava = AY_HAVASI[simdi.month]
    with havuz.connection() as b:
        parcalar = b.execute(
            """SELECT p.id, p.tur, p.renkler, p.mevsimler, p.tarzlar, k.fotograf_id, max(g.gun) AS son_giyme,
                      greatest(max(g.gun), (p.olusturuldu AT TIME ZONE %s)::date) AS bekliyor
               FROM parca p
               LEFT JOIN parca_kapak k ON k.parca_id = p.id
               LEFT JOIN giyme g ON g.parca_id = p.id
               WHERE p.kullanici_id = %s AND NOT p.kirli
               GROUP BY p.id, k.fotograf_id ORDER BY bekliyor, p.id""",
            (str(SAAT_DILIMI), kullanici_id),
        ).fetchall()
    return [
        {k: p[k] for k in ("id", "tur", "renkler", "fotograf_id", "son_giyme")}
        for p in parcalar
        if yerleri(p, hava) and giyilebilir_gun(p, p["bekliyor"], simdi) >= UNUTMA
    ]
