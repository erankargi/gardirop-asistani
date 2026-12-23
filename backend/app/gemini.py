"""Fotoğraftaki kıyafetleri Gemini'ye tanıtır."""

import base64
from collections.abc import Callable
from typing import get_args

import httpx
from pydantic import BaseModel, Field, ValidationError

from . import ayar
from .kiyafet import Mevsim, Ozellikler, Renk, Tarz, Tur

ADRES = "https://generativelanguage.googleapis.com/v1beta/interactions"
EN_FAZLA_PARCA = 8
ANAHTAR_YOK = "anahtar yok"
SORU = (
    "Fotoğraftaki kıyafetleri, ayakkabıları ve şapkaları listele; her parça için bir kayıt yaz, bir çift "
    "ayakkabı tek parçadır. Kıyafet yoksa boş liste döndür. Arka planı ve eşyaları yazma. "
    "Tür: beli lastikli ya da ipli, yumuşak kumaşlı uzun spor altlar eşofmandır; kot, kumaş ve kargo uzun "
    "altlar pantolondur; dizde ya da üstünde biten altlar şorttur. "
    "Renk: parçanın ana rengi. Baskıyı ve ince çizgiyi sayma; iki büyük renk bloğu varsa ya da iki renk eşit "
    "dağılmışsa iki renk yaz. "
    "Mevsim: parçanın kalınlığına bak. Kalın, içi tüylü ya da örgü parça yaz için değildir; şort yalnızca "
    "yaz içindir; kısa kollu parça kış için değildir; ince pantolon, uzun kollu gömlek ve kapalı ayakkabı "
    "her mevsim giyilir. "
    "Tarz: yalnızca gerçekten uyanları yaz, emin değilsen ekleme. günlük: okulda, arkadaşlarla. "
    "spor: antrenmanda ya da eşofmanla giyilen rahat parça; kot, gömlek, kazak ve kumaş pantolon spor "
    "değildir. iş: ofiste giyilen düz ve sade parça. şık: davette, akşam yemeğinde; kot ve baskılı parça "
    "şık değildir."
)


class TanimaHatasi(Exception):
    """Mesajı kullanıcıya gösterilir; `kayit` yalnızca model_istegi tablosuna yazılır.

    `gecici`: model o an doluydu, birkaç saniye sonra yeniden sormaya değer.
    """

    def __init__(self, mesaj: str, kayit: str, gecici: bool = False) -> None:
        super().__init__(mesaj)
        self.kayit = kayit
        self.gecici = gecici


class Tanima(BaseModel):
    parcalar: list[Ozellikler] = Field(max_length=EN_FAZLA_PARCA)


def _secenekler(degerler: tuple[str, ...], en_fazla: int) -> dict[str, object]:
    return {
        "type": "array",
        "items": {"type": "string", "enum": list(degerler)},
        "minItems": 1,
        "maxItems": en_fazla,
    }


SEMA = {
    "type": "object",
    "required": ["parcalar"],
    "properties": {
        "parcalar": {
            "type": "array",
            "maxItems": EN_FAZLA_PARCA,
            "items": {
                "type": "object",
                "required": ["tur", "renkler", "mevsimler", "tarzlar"],
                "properties": {
                    "tur": {"type": "string", "enum": list(get_args(Tur))},
                    "renkler": _secenekler(get_args(Renk), 2),
                    "mevsimler": _secenekler(get_args(Mevsim), 3),
                    "tarzlar": _secenekler(get_args(Tarz), 4),
                },
            },
        }
    },
}

YOGUN = "Asistan şu an yoğun. Biraz sonra tekrar dene ya da bilgileri kendin gir."
OLMADI = "Asistan bu fotoğrafa bakamadı. Tekrar dene ya da bilgileri kendin gir."


def tani(jpeg: bytes) -> list[Ozellikler]:
    if not ayar.GEMINI_ANAHTARI:
        raise TanimaHatasi("Asistan bağlı değil. Bilgileri kendin girebilirsin.", ANAHTAR_YOK)
    govde = {
        "model": ayar.GEMINI_MODELI,
        "store": False,
        "input": [
            {"type": "text", "text": SORU},
            {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()},
        ],
        "response_format": {"type": "text", "mime_type": "application/json", "schema": SEMA},
    }
    basliklar = {"x-goog-api-key": ayar.GEMINI_ANAHTARI, "Api-Revision": "2026-05-20"}
    try:
        yanit = httpx.post(ADRES, json=govde, headers=basliklar, timeout=30)
    except httpx.HTTPError as h:
        raise TanimaHatasi(YOGUN, type(h).__name__) from None
    if yanit.status_code != 200:
        mesaj = YOGUN if yanit.status_code in (429, 500, 503) else OLMADI
        # 429 (kota) burada yok: hemen yeniden sormak kotayı daha çabuk bitirir.
        gecici = yanit.status_code in (500, 503)
        raise TanimaHatasi(mesaj, f"HTTP {yanit.status_code}: {yanit.text[:300]}", gecici)
    try:
        metin = "".join(
            p.get("text", "")
            for adim in yanit.json()["steps"]
            if adim["type"] == "model_output"
            for p in adim["content"]
            if p["type"] == "text"
        )
        return Tanima.model_validate_json(metin).parcalar
    except (ValueError, KeyError, TypeError, ValidationError) as h:
        raise TanimaHatasi(OLMADI, f"cevap okunamadı: {type(h).__name__}") from None


Taniyici = Callable[[bytes], list[Ozellikler]]


def taniyici() -> Taniyici:
    """Testlerde sahtesiyle değiştirilir."""
    return tani
