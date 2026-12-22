"""Dolabım listesi ve parça detayı."""

from typing import Any

from fastapi import APIRouter, HTTPException

from .giris import Kullanici
from .kiyafet import Mevsim, Renk, Tur
from .veritabani import Db, tek

yol = APIRouter(prefix="/api/parcalar")


@yol.get("")
def listele(
    kullanici_id: Kullanici,
    b: Db,
    tur: Tur | None = None,
    renk: Renk | None = None,
    mevsim: Mevsim | None = None,
) -> list[dict[str, Any]]:
    return b.execute(
        """SELECT p.id, p.tur, p.renkler, p.mevsimler, p.tarzlar,
                  (SELECT fotograf_id FROM parca_kapak WHERE parca_id = p.id) AS fotograf_id,
                  (SELECT count(*) FROM giyme WHERE parca_id = p.id) AS giyme_sayisi
           FROM parca p
           WHERE p.kullanici_id = %(k)s
             AND (%(tur)s::text IS NULL OR p.tur = %(tur)s)
             AND (%(renk)s::text IS NULL OR %(renk)s = ANY (p.renkler))
             AND (%(mevsim)s::text IS NULL OR %(mevsim)s = ANY (p.mevsimler))
           ORDER BY p.id DESC""",
        {"k": kullanici_id, "tur": tur, "renk": renk, "mevsim": mevsim},
    ).fetchall()


@yol.get("/{parca_id}")
def detay(parca_id: int, kullanici_id: Kullanici, b: Db) -> dict[str, Any]:
    parca = tek(
        b,
        "SELECT id, tur, renkler, mevsimler, tarzlar FROM parca WHERE id = %s AND kullanici_id = %s",
        (parca_id, kullanici_id),
    )
    if not parca:
        raise HTTPException(404, "Parça bulunamadı.")
    fotograflar = b.execute(
        """SELECT pf.fotograf_id FROM parca_fotograf pf JOIN parca_kapak k USING (parca_id)
           WHERE pf.parca_id = %s
           ORDER BY pf.fotograf_id = k.fotograf_id DESC, pf.fotograf_id DESC""",
        (parca_id,),
    ).fetchall()
    giyme = tek(b, "SELECT count(*) AS sayi, max(gun) AS son FROM giyme WHERE parca_id = %s", (parca_id,))
    assert giyme  # noqa: S101
    return {
        **parca,
        "fotograflar": [f["fotograf_id"] for f in fotograflar],
        "giyme_sayisi": giyme["sayi"],
        "son_giyme": giyme["son"],
    }
