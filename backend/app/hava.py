"""Bugünün havası, Open-Meteo'dan. Anahtar istemez, kart istemez."""

import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal
from zoneinfo import ZoneInfo

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import ayar
from .giris import Kullanici

yol = APIRouter(prefix="/api/hava")

ADRES = "https://api.open-meteo.com/v1/forecast"
SAAT_DILIMI = ZoneInfo("Europe/Istanbul")
SAKLAMA = 60 * 60
PLAN_GUNU = 5  # haftalık plan için bugünden sonraki kaç günün tahmini alınır
HAVA_YOK = "Hava durumu alınamadı. Havayı kendin seç."  # 502 ile gider; ekran elle seçimi açar
KAR_KODLARI = {71, 73, 75, 77, 85, 86}
Sinif = Literal["sıcak", "ılık", "soğuk"]


class HavaHatasi(Exception):
    pass


class Hava(BaseModel):
    sehir: str
    sinif: Sinif
    derece: int
    en_dusuk: int
    en_yuksek: int
    yagis: int  # en yüksek yağış ihtimali, yüzde
    kar: bool


def sinif(derece: float) -> Sinif:
    return "sıcak" if derece >= 24 else "ılık" if derece >= 14 else "soğuk"


def ozetle(saatlik: dict[str, list[Any]], saat: int) -> Hava:
    """Günün kalanına bakar: sabah 09'dan (geç kalındıysa şimdiden) akşam 22'ye kadar."""
    kalan = range(min(max(saat, 9), 22), 23) if saat <= 22 else range(23, 24)
    dereceler = [float(saatlik["apparent_temperature"][s]) for s in kalan]
    yagis = max(int(saatlik["precipitation_probability"][s] or 0) for s in kalan)
    derece = round(sum(dereceler) / len(dereceler))
    return Hava(
        sehir=ayar.SEHIR,
        sinif=sinif(derece),
        derece=derece,
        en_dusuk=round(min(dereceler)),
        en_yuksek=round(max(dereceler)),
        yagis=yagis,
        kar=yagis >= 50 and any(saatlik["weather_code"][s] in KAR_KODLARI for s in kalan),
    )


_son: tuple[float, str, dict[str, list[Any]]] | None = None


def _saatlik(simdi: datetime) -> dict[str, list[Any]]:
    """Bugünün ve sonraki günlerin saatlik tahmini, tek istekle. Cevap bir saat saklanır."""
    global _son
    gun = simdi.date().isoformat()
    if not _son or _son[1] != gun or time.monotonic() - _son[0] > SAKLAMA:
        yanit = httpx.get(
            ADRES,
            params={
                "latitude": ayar.ENLEM,
                "longitude": ayar.BOYLAM,
                "hourly": "apparent_temperature,precipitation_probability,weather_code",
                "timezone": str(SAAT_DILIMI),
                "start_date": gun,
                "end_date": (simdi.date() + timedelta(days=PLAN_GUNU)).isoformat(),
            },
            timeout=8,
        )
        yanit.raise_for_status()
        _son = (time.monotonic(), gun, yanit.json()["hourly"])
    return _son[2]


def _dene[T](oku: Callable[[datetime], T]) -> T:
    global _son
    try:
        return oku(datetime.now(SAAT_DILIMI))
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as h:
        _son = None
        raise HavaHatasi(type(h).__name__) from None


def getir() -> Hava:
    """Bugünün hissedilen sıcaklığı."""
    return _dene(lambda simdi: ozetle(_saatlik(simdi), simdi.hour))


def haftayi_getir() -> dict[date, Hava]:
    """Yarından başlayarak PLAN_GUNU günün tahmini."""

    def oku(simdi: datetime) -> dict[date, Hava]:
        saatlik = _saatlik(simdi)
        return {
            simdi.date() + timedelta(days=n): ozetle(
                {ad: liste[24 * n : 24 * (n + 1)] for ad, liste in saatlik.items()}, 9
            )
            for n in range(1, PLAN_GUNU + 1)
        }

    return _dene(oku)


Havaci = Callable[[], Hava]


def havaci() -> Havaci:
    """Testlerde sahtesiyle değiştirilir."""
    return getir


HaftaHavasi = Callable[[], dict[date, Hava]]


def hafta_havasi() -> HaftaHavasi:
    """Testlerde sahtesiyle değiştirilir."""
    return haftayi_getir


@yol.get("")
def bugun(_: Kullanici, getir: Annotated[Havaci, Depends(havaci)]) -> Hava:
    try:
        return getir()
    except HavaHatasi:
        raise HTTPException(502, HAVA_YOK) from None
