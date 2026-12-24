"""Dolabım listesi, parça detayı, düzeltme ve silme."""

from typing import Any

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel

from .giris import Kullanici
from .giydir import tek_basina
from .gorsel import dosyalari_sil, giysi_oku, kesimi_sil, webp, yeniden_kesilsin
from .kiyafet import Mevsim, Ozellikler, Renk, Tur
from .veritabani import Baglanti, Db, havuz, tek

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
        """SELECT p.id, p.tur, p.renkler, p.mevsimler, p.tarzlar, p.kirli,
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


def _kilitle(b: Baglanti, parca_id: int, kullanici_id: int) -> dict[str, Any]:
    parca = tek(
        b,
        """SELECT id, tur, renkler, mevsimler, tarzlar FROM parca
           WHERE id = %s AND kullanici_id = %s FOR UPDATE""",
        (parca_id, kullanici_id),
    )
    if not parca:
        raise HTTPException(404, "Parça bulunamadı.")
    return parca


@yol.put("/{parca_id}", status_code=204)
def duzelt(parca_id: int, yeni: Ozellikler, kullanici_id: Kullanici, b: Db) -> None:
    eski = Ozellikler.model_validate(_kilitle(b, parca_id, kullanici_id))
    if yeni.ayni(eski):
        return
    if (yeni.tur, yeni.renkler) != (eski.tur, eski.renkler):
        yeniden_kesilsin(b, parca_id)
    b.execute(
        "UPDATE parca SET tur = %s, renkler = %s, mevsimler = %s, tarzlar = %s WHERE id = %s",
        (yeni.tur, yeni.renkler, yeni.mevsimler, yeni.tarzlar, parca_id),
    )
    # Onayda gözden kaçan hata da ölçüme girsin: parçanın ilk fotoğrafının tanıması düzeltilmiş sayılır.
    b.execute(
        """UPDATE model_istegi SET duzeltildi = true
           WHERE duzeltildi IS NOT NULL
             AND fotograf_id = (SELECT min(fotograf_id) FROM parca_fotograf WHERE parca_id = %s)""",
        (parca_id,),
    )


class Kirli(BaseModel):
    kirli: bool


@yol.put("/{parca_id}/kirli", status_code=204)
def kirliyi_isaretle(parca_id: int, istek: Kirli, kullanici_id: Kullanici, b: Db) -> None:
    _kilitle(b, parca_id, kullanici_id)
    b.execute("UPDATE parca SET kirli = %s WHERE id = %s", (istek.kirli, parca_id))


@yol.post("/yikandi", status_code=204)
def hepsi_yikandi(kullanici_id: Kullanici, b: Db) -> None:
    b.execute("UPDATE parca SET kirli = false WHERE kullanici_id = %s AND kirli", (kullanici_id,))


@yol.delete("/{parca_id}", status_code=204)
def sil(parca_id: int, kullanici_id: Kullanici) -> None:
    """Parçayı ve başka parçada kullanılmayan fotoğraflarını kalıcı olarak siler."""
    with havuz.connection() as b:
        _kilitle(b, parca_id, kullanici_id)
        # Kilit: aynı fotoğraftaki iki parça aynı anda silinirse fotoğraf arada kalmasın.
        fotograflar = b.execute(
            """SELECT id, dosya FROM fotograf
               WHERE id IN (SELECT fotograf_id FROM parca_fotograf WHERE parca_id = %s)
               ORDER BY id FOR UPDATE""",
            (parca_id,),
        ).fetchall()
        b.execute("DELETE FROM parca WHERE id = %s", (parca_id,))
        silinen = b.execute(
            """DELETE FROM fotograf f WHERE id = ANY (%s)
               AND NOT EXISTS (SELECT FROM parca_fotograf WHERE fotograf_id = f.id) RETURNING dosya""",
            ([f["id"] for f in fotograflar],),
        ).fetchall()
    # Dosyalar, veritabanı kaydı kesinleştikten sonra silinir.
    for f in fotograflar:
        kesimi_sil(f["dosya"], parca_id)
    for f in silinen:
        dosyalari_sil(f["dosya"])


@yol.get("/{parca_id}/kesim")
def kesim(parca_id: int, kullanici_id: Kullanici, b: Db) -> Response:
    """Parçanın kapak fotoğrafından kesilmiş hâli. Burada kesilmez; kombin görseli hazırlanırken oluşur."""
    parca = tek(
        b,
        """SELECT p.id, p.tur, p.renkler, f.dosya, f.yerler
           FROM parca p JOIN parca_kapak k ON k.parca_id = p.id
           JOIN fotograf f ON f.id = k.fotograf_id WHERE p.id = %s AND p.kullanici_id = %s""",
        (parca_id, kullanici_id),
    )
    resim = tek_basina(giysi_oku(parca)) if parca else None
    if resim is None:
        raise HTTPException(404, "Bu parçanın kesilmiş hâli yok.")
    return webp(resim, {"Cache-Control": "no-store"})


@yol.get("/{parca_id}")
def detay(parca_id: int, kullanici_id: Kullanici, b: Db) -> dict[str, Any]:
    parca = tek(
        b,
        "SELECT id, tur, renkler, mevsimler, tarzlar, kirli FROM parca WHERE id = %s AND kullanici_id = %s",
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
