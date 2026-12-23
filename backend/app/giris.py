"""Kayıt, giriş ve oturum."""

import hashlib
import hmac
import secrets
import time
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from psycopg.errors import UniqueViolation
from pydantic import BaseModel, Field, StringConstraints

from . import ayar
from .veritabani import Baglanti, Db, havuz, tek

yol = APIRouter(prefix="/api")

CEREZ = "oturum"
OTURUM_GUN = 30
DENEME_SINIRI, DENEME_SURESI = 5, 15 * 60
_yanlislar: dict[str, list[float]] = {}


class Kimlik(BaseModel):
    eposta: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True, to_lower=True, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
        ),
    ]
    sifre: str = Field(min_length=8, max_length=128)


def sifre_hashle(sifre: str, tuz: bytes | None = None) -> str:
    tuz = tuz or secrets.token_bytes(16)
    ozet = hashlib.scrypt(sifre.encode(), salt=tuz, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024)
    return f"{tuz.hex()}${ozet.hex()}"


def sifre_dogru(sifre: str, kayitli: str) -> bool:
    return hmac.compare_digest(sifre_hashle(sifre, bytes.fromhex(kayitli.split("$")[0])), kayitli)


# Kayıtlı olmayan e-postada da aynı hesap yapılır; süreden kimin üye olduğu anlaşılmaz.
_BOS_HASH = sifre_hashle(secrets.token_hex(16))


def _ozet(anahtar: str) -> str:
    return hashlib.sha256(anahtar.encode()).hexdigest()


def _oturum_ac(b: Baglanti, kullanici_id: int, yanit: Response) -> None:
    anahtar = secrets.token_urlsafe(32)
    b.execute("DELETE FROM oturum WHERE bitis < now()")
    b.execute(
        "INSERT INTO oturum VALUES (%s, %s, now() + make_interval(days => %s))",
        (_ozet(anahtar), kullanici_id, OTURUM_GUN),
    )
    yanit.set_cookie(
        CEREZ, anahtar, max_age=OTURUM_GUN * 86400, httponly=True, samesite="lax", secure=ayar.GUVENLI_CEREZ
    )


def kullanici(oturum: Annotated[str | None, Cookie()] = None) -> int:
    """Korunan her adreste çalışır; giriş yapmış kullanıcının numarasını verir."""
    if oturum:
        with havuz.connection() as b:
            satir = tek(
                b,
                "SELECT kullanici_id FROM oturum WHERE anahtar_ozeti = %s AND bitis > now()",
                (_ozet(oturum),),
            )
        if satir:
            return int(satir["kullanici_id"])
    raise HTTPException(401, "Giriş yapman gerekiyor.")


Kullanici = Annotated[int, Depends(kullanici)]


@yol.post("/kayit", status_code=201)
def kayit(k: Kimlik, yanit: Response, b: Db) -> dict[str, str]:
    try:
        satir = tek(
            b,
            "INSERT INTO kullanici (eposta, sifre_hash) VALUES (%s, %s) RETURNING id",
            (k.eposta, sifre_hashle(k.sifre)),
        )
    except UniqueViolation:
        raise HTTPException(409, "Bu e-postayla bir hesap var. Giriş yapmayı dene.") from None
    assert satir  # noqa: S101
    _oturum_ac(b, satir["id"], yanit)
    return {"eposta": k.eposta}


@yol.post("/giris")
def giris(k: Kimlik, yanit: Response, b: Db) -> dict[str, str]:
    simdi = time.monotonic()
    yanlis = [t for t in _yanlislar.get(k.eposta, []) if simdi - t < DENEME_SURESI]
    if len(yanlis) >= DENEME_SINIRI:
        raise HTTPException(429, "Çok fazla yanlış deneme oldu. 15 dakika sonra tekrar dene.")
    satir = tek(b, "SELECT id, sifre_hash FROM kullanici WHERE eposta = %s", (k.eposta,))
    if not sifre_dogru(k.sifre, satir["sifre_hash"] if satir else _BOS_HASH) or not satir:
        _yanlislar[k.eposta] = [*yanlis, simdi]
        raise HTTPException(401, "E-posta ya da şifre yanlış.")
    _yanlislar.pop(k.eposta, None)
    _oturum_ac(b, satir["id"], yanit)
    return {"eposta": k.eposta}


@yol.post("/cikis", status_code=204)
def cikis(yanit: Response, b: Db, oturum: Annotated[str | None, Cookie()] = None) -> None:
    if oturum:
        b.execute("DELETE FROM oturum WHERE anahtar_ozeti = %s", (_ozet(oturum),))
    yanit.delete_cookie(CEREZ)


@yol.get("/ben")
def ben(kullanici_id: Kullanici, b: Db) -> dict[str, str]:
    satir = tek(b, "SELECT eposta FROM kullanici WHERE id = %s", (kullanici_id,))
    assert satir  # noqa: S101
    return {"eposta": satir["eposta"]}
