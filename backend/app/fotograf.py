"""Fotoğraf yükleme, tanıtma ve onay."""

import io
import json
import secrets
import time
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import Image, ImageOps, UnidentifiedImageError
from psycopg.rows import DictRow
from pydantic import BaseModel, Field

from . import ayar
from .gemini import ANAHTAR_YOK, TanimaHatasi, Taniyici, taniyici
from .giris import Kullanici
from .kiyafet import Ozellikler
from .veritabani import Baglanti, Db, havuz, tek

yol = APIRouter(prefix="/api/fotograflar")

EN_BUYUK_DOSYA = 8 * 1024 * 1024
EN_BUYUK_KENAR = 1280
BEKLEMELER = (1.0, 3.0, 6.0)  # model doluyken denemeler arası saniye
Kaynak = Literal["ayna", "galeri", "ekran"]


def _jpeg_yap(icerik: bytes) -> bytes:
    """Küçültür ve yeniden kaydeder; konum gibi gizli fotoğraf bilgileri böylece silinir."""
    try:
        with Image.open(io.BytesIO(icerik), formats=["JPEG", "PNG", "WEBP"]) as acik:
            if acik.width * acik.height > 50_000_000:
                raise HTTPException(413, "Görsel çok büyük.")
            resim = ImageOps.exif_transpose(acik).convert("RGB")
    except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        raise HTTPException(415, "Bu dosya okunamadı. JPEG, PNG ya da WebP seç.") from None
    resim.thumbnail((EN_BUYUK_KENAR, EN_BUYUK_KENAR))
    cikti = io.BytesIO()
    Image.frombytes("RGB", resim.size, resim.tobytes()).save(cikti, "JPEG", quality=85)
    return cikti.getvalue()


def _fotograf(b: Baglanti, fotograf_id: int, kullanici_id: int, kilitle: bool = False) -> DictRow:
    satir = tek(
        b,
        "SELECT * FROM fotograf WHERE id = %s AND kullanici_id = %s FOR UPDATE"
        if kilitle
        else "SELECT * FROM fotograf WHERE id = %s AND kullanici_id = %s",
        (fotograf_id, kullanici_id),
    )
    if not satir:
        raise HTTPException(404, "Fotoğraf bulunamadı.")
    return satir


@yol.post("", status_code=201)
def yukle(
    kullanici_id: Kullanici,
    b: Db,
    dosya: UploadFile,
    kaynak: Annotated[Kaynak, Form()],
    kirpildi: Annotated[bool, Form()] = False,
) -> dict[str, int]:
    if kaynak == "ayna" and not kirpildi:
        raise HTTPException(400, "Ayna fotoğrafını önce kırpman gerekiyor.")
    icerik = dosya.file.read(EN_BUYUK_DOSYA + 1)
    if len(icerik) > EN_BUYUK_DOSYA:
        raise HTTPException(413, "Dosya 8 MB'tan büyük olamaz.")
    jpeg = _jpeg_yap(icerik)
    ad = f"{secrets.token_hex(16)}.jpg"
    ayar.FOTOGRAF_KLASORU.mkdir(parents=True, exist_ok=True)
    (ayar.FOTOGRAF_KLASORU / ad).write_bytes(jpeg)
    satir = tek(
        b,
        "INSERT INTO fotograf (kullanici_id, dosya, kaynak) VALUES (%s, %s, %s) RETURNING id",
        (kullanici_id, ad, kaynak),
    )
    assert satir  # noqa: S101
    return {"id": satir["id"]}


@yol.get("/bekleyen")
def bekleyen(kullanici_id: Kullanici, b: Db) -> list[dict[str, Any]]:
    """Yüklenmiş ama henüz onaylanmamış fotoğraflar; yarıda kalan iş kaybolmaz."""
    return b.execute(
        "SELECT id, kaynak FROM fotograf WHERE kullanici_id = %s AND NOT onaylandi ORDER BY id",
        (kullanici_id,),
    ).fetchall()


@yol.get("/{fotograf_id}")
def goster(fotograf_id: int, kullanici_id: Kullanici, b: Db) -> FileResponse:
    satir = _fotograf(b, fotograf_id, kullanici_id)
    return FileResponse(
        ayar.FOTOGRAF_KLASORU / satir["dosya"],
        media_type="image/jpeg",
        # Vary: aynı tarayıcıda başka hesap açılınca önbellekteki fotoğraf ona verilmez.
        headers={"Cache-Control": "private, max-age=86400", "Vary": "Cookie"},
    )


@yol.delete("/{fotograf_id}", status_code=204)
def vazgec(fotograf_id: int, kullanici_id: Kullanici, b: Db) -> None:
    satir = _fotograf(b, fotograf_id, kullanici_id, kilitle=True)
    if satir["onaylandi"]:
        raise HTTPException(409, "Bu fotoğraf dolaba eklenmiş.")
    b.execute("DELETE FROM fotograf WHERE id = %s", (fotograf_id,))
    (ayar.FOTOGRAF_KLASORU / satir["dosya"]).unlink(missing_ok=True)


def _benzerler(b: Baglanti, kullanici_id: int, o: Ozellikler) -> list[dict[str, Any]]:
    """Dolaptaki aynı türde ve en az bir ortak renkte parçalar."""
    return b.execute(
        """SELECT p.id, p.tur, p.renkler,
                  (SELECT fotograf_id FROM parca_kapak WHERE parca_id = p.id) AS fotograf_id
           FROM parca p
           WHERE kullanici_id = %s AND tur = %s AND renkler && %s::text[]
           ORDER BY p.id DESC LIMIT 6""",
        (kullanici_id, o.tur, o.renkler),
    ).fetchall()


def _istegi_yaz(kullanici_id: int, fotograf_id: int, sure: float, hata: str | None) -> None:
    with havuz.connection() as b:
        b.execute(
            """INSERT INTO model_istegi (kullanici_id, fotograf_id, model, sure_ms, hata)
               SELECT %s, id, %s, %s, %s FROM fotograf WHERE id = %s""",
            (kullanici_id, ayar.GEMINI_MODELI, round(sure * 1000), hata, fotograf_id),
        )


def _sor(tani: Taniyici, jpeg: bytes, kullanici_id: int, fotograf_id: int) -> list[Ozellikler]:
    """Model doluysa bekleyip yeniden sorar; her deneme ayrı kaydedilir."""
    for bekle in (*BEKLEMELER, None):
        basla = time.monotonic()
        try:
            oneriler = tani(jpeg)
        except TanimaHatasi as h:
            if h.kayit != ANAHTAR_YOK:  # Gemini'ye hiç gidilmediyse istek sayılmaz
                _istegi_yaz(kullanici_id, fotograf_id, time.monotonic() - basla, h.kayit)
            if not h.gecici or bekle is None:
                raise
            time.sleep(bekle)
        else:
            _istegi_yaz(kullanici_id, fotograf_id, time.monotonic() - basla, None)
            return oneriler
    raise AssertionError  # döngü ya döner ya hata verir


@yol.post("/{fotograf_id}/tani")
def tanit(
    fotograf_id: int, kullanici_id: Kullanici, tani: Annotated[Taniyici, Depends(taniyici)]
) -> dict[str, Any]:
    """Önerileri verir. Gemini cevap vermezse `hata` dolar, fotoğraf yerinde kalır."""
    with havuz.connection() as b:
        satir = _fotograf(b, fotograf_id, kullanici_id)
    hata = None
    oneriler: list[Ozellikler] = []
    if satir["tanima"] is None:
        # Gemini beklenirken veritabanı bağlantısı tutulmaz.
        jpeg = (ayar.FOTOGRAF_KLASORU / satir["dosya"]).read_bytes()
        try:
            oneriler = _sor(tani, jpeg, kullanici_id, fotograf_id)
        except TanimaHatasi as h:
            hata = str(h)
        else:
            with havuz.connection() as b:
                b.execute(
                    "UPDATE fotograf SET tanima = %s WHERE id = %s",
                    (json.dumps([o.model_dump() for o in oneriler]), fotograf_id),
                )
    else:
        oneriler = [Ozellikler.model_validate(o) for o in satir["tanima"]]
    with havuz.connection() as b:
        return {
            "hata": hata,
            "parcalar": [{**o.model_dump(), "benzerler": _benzerler(b, kullanici_id, o)} for o in oneriler],
        }


@yol.post("/{fotograf_id}/benzerler")
def benzer_bul(
    fotograf_id: int, ozellikler: Ozellikler, kullanici_id: Kullanici, b: Db
) -> list[dict[str, Any]]:
    """Kullanıcı türü ya da rengi değiştirince adaylar yeniden aranır."""
    _fotograf(b, fotograf_id, kullanici_id)
    return _benzerler(b, kullanici_id, ozellikler)


class OnaylananParca(Ozellikler):
    oneri_no: int | None = None  # Gemini'nin kaçıncı önerisi; elle eklenende boş
    mevcut_parca_id: int | None = None  # "Bu, şu parça mı?" sorusuna evet denirse dolu


class Onay(BaseModel):
    parcalar: list[OnaylananParca] = Field(min_length=1, max_length=12)


def _duzeltildi(oneriler: list[Any], onaylanan: list[OnaylananParca]) -> bool:
    """Seçilmeyen öneri düzeltme sayılmaz: fotoğraftaki başkasının kıyafeti olabilir."""
    for p in onaylanan:
        if p.oneri_no is None or not 0 <= p.oneri_no < len(oneriler):
            return True
        if not p.ayni(Ozellikler.model_validate(oneriler[p.oneri_no])):
            return True
    return False


@yol.post("/{fotograf_id}/onayla")
def onayla(fotograf_id: int, onay: Onay, kullanici_id: Kullanici, b: Db) -> dict[str, list[int]]:
    foto = _fotograf(b, fotograf_id, kullanici_id, kilitle=True)
    if foto["onaylandi"]:
        raise HTTPException(409, "Bu fotoğraf zaten eklendi.")
    idler: list[int] = []
    for p in onay.parcalar:
        if p.mevcut_parca_id is not None:
            satir = tek(
                b,
                "SELECT id FROM parca WHERE id = %s AND kullanici_id = %s FOR KEY SHARE",  # silinemesin
                (p.mevcut_parca_id, kullanici_id),
            )
            if not satir:
                raise HTTPException(404, "Seçtiğin parça dolabında yok.")
        else:
            satir = tek(
                b,
                """INSERT INTO parca (kullanici_id, tur, renkler, mevsimler, tarzlar)
                   VALUES (%s, %s, %s, %s, %s) RETURNING id""",
                (kullanici_id, p.tur, p.renkler, p.mevsimler, p.tarzlar),
            )
            assert satir  # noqa: S101
        idler.append(satir["id"])
    if len(set(idler)) != len(idler):
        raise HTTPException(422, "Aynı parçayı iki kez seçtin.")
    for parca_id in idler:
        b.execute("INSERT INTO parca_fotograf VALUES (%s, %s)", (parca_id, fotograf_id))
        if foto["kaynak"] == "ayna":
            b.execute(
                """INSERT INTO giyme VALUES (%s, (%s AT TIME ZONE 'Europe/Istanbul')::date)
                   ON CONFLICT DO NOTHING""",
                (parca_id, foto["olusturuldu"]),  # onay ertesi güne kalsa da giyildiği gün doğru yazılır
            )
    b.execute("UPDATE fotograf SET onaylandi = true WHERE id = %s", (fotograf_id,))
    if foto["tanima"] is not None:
        b.execute(
            "UPDATE model_istegi SET duzeltildi = %s WHERE fotograf_id = %s AND hata IS NULL",
            (_duzeltildi(foto["tanima"], onay.parcalar), fotograf_id),
        )
    return {"parcalar": idler}
