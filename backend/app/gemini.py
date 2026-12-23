"""Gemini ile konuşur: fotoğraftaki kıyafetleri tanır, kombin kurar."""

import base64
import time
from collections.abc import Callable
from typing import Annotated, Any, NamedTuple, get_args

import httpx
from pydantic import BaseModel, Field, RootModel, ValidationError

from . import ayar
from .kiyafet import Mevsim, Ozellikler, Renk, Tarz, Tur

ADRES = "https://generativelanguage.googleapis.com/v1beta/interactions"
EN_FAZLA_PARCA = 8
ANAHTAR_YOK = "anahtar yok"
BEKLEMELER = (1.0, 3.0, 6.0)  # model doluyken denemeler arası saniye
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


class AsistanHatasi(Exception):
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


class Mesajlar(NamedTuple):
    yogun: str
    kota: str
    olmadi: str
    bagli_degil: str


KOTA = "Asistanın ücretsiz sınırı doldu. Birkaç dakika sonra dene; olmazsa yarın yenilenir."
TANIMA = Mesajlar(
    YOGUN,
    KOTA + " Bilgileri kendin de girebilirsin.",
    OLMADI,
    "Asistan bağlı değil. Bilgileri kendin girebilirsin.",
)
KOMBIN = Mesajlar(
    "Asistan şu an yoğun. Biraz sonra tekrar dene.",
    KOTA,
    "Asistan kombin kuramadı. Tekrar dene.",
    "Asistan bağlı değil, kombin öneremiyor.",
)


def _iste[T: BaseModel](girdi: list[dict[str, str]], sema: dict[str, Any], tur: type[T], m: Mesajlar) -> T:
    """Tek istek atar, cevabı `tur` ile doğrular."""
    if not ayar.GEMINI_ANAHTARI:
        raise AsistanHatasi(m.bagli_degil, ANAHTAR_YOK)
    govde = {
        "model": ayar.GEMINI_MODELI,
        "store": False,
        "input": girdi,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": sema},
    }
    basliklar = {"x-goog-api-key": ayar.GEMINI_ANAHTARI, "Api-Revision": "2026-05-20"}
    try:
        yanit = httpx.post(ADRES, json=govde, headers=basliklar, timeout=30)
    except httpx.HTTPError as h:
        raise AsistanHatasi(m.yogun, type(h).__name__) from None
    if yanit.status_code != 200:
        gecici = yanit.status_code in (500, 503)
        # Kota dolunca yeniden denenmez: hemen sormak kalan hakkı da bitirir.
        mesaj = m.kota if yanit.status_code == 429 else m.yogun if gecici else m.olmadi
        raise AsistanHatasi(mesaj, f"HTTP {yanit.status_code}: {yanit.text[:300]}", gecici)
    try:
        metin = "".join(
            p.get("text", "")
            for adim in yanit.json()["steps"]
            if adim["type"] == "model_output"
            for p in adim["content"]
            if p["type"] == "text"
        )
        return tur.model_validate_json(metin)
    except (ValueError, KeyError, TypeError, ValidationError) as h:
        raise AsistanHatasi(m.olmadi, f"cevap okunamadı: {type(h).__name__}") from None


def yeniden_dene[T](is_: Callable[[], T], kaydet: Callable[[float, str | None], None]) -> T:
    """Model doluysa bekleyip yeniden sorar; her deneme süresi ve hatasıyla `kaydet`e verilir."""
    for bekle in (*BEKLEMELER, None):
        basla = time.monotonic()
        try:
            sonuc = is_()
        except AsistanHatasi as h:
            if h.kayit != ANAHTAR_YOK:  # Gemini'ye hiç gidilmediyse istek sayılmaz
                kaydet(time.monotonic() - basla, h.kayit)
            if not h.gecici or bekle is None:
                raise
            time.sleep(bekle)
        else:
            kaydet(time.monotonic() - basla, None)
            return sonuc
    raise AssertionError  # döngü ya döner ya hata verir


def _resim(jpeg: bytes) -> dict[str, str]:
    return {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(jpeg).decode()}


def tani(jpeg: bytes) -> list[Ozellikler]:
    return _iste([{"type": "text", "text": SORU}, _resim(jpeg)], SEMA, Tanima, TANIMA).parcalar


class KombinCevabi(BaseModel):
    parcalar: list[int]
    neden: str = Field(min_length=1, max_length=400)


def _kombin_semasi(numaralar: list[int]) -> dict[str, Any]:
    return {
        "type": "object",
        "required": ["parcalar", "neden"],
        "properties": {
            "parcalar": {
                "type": "array",
                "items": {"type": "string", "enum": [str(n) for n in numaralar]},
                "minItems": 2,
                "maxItems": 5,
            },
            "neden": {"type": "string"},
        },
    }


def kombin_kur(metin: str, numaralar: list[int]) -> KombinCevabi:
    """`numaralar` dışındaki parçayı şema baştan engeller; kurallara uyup uymadığına kombin.py bakar."""
    return _iste([{"type": "text", "text": metin}], _kombin_semasi(numaralar), KombinCevabi, KOMBIN)


class HaftaCevabi(RootModel[dict[str, Any]]):
    pass


def hafta_kur(metin: str, gunler: dict[str, list[int]]) -> dict[str, KombinCevabi]:
    """Bütün günleri tek istekle sorar; her günün kendi parça listesi vardır. Bozuk gelen gün atlanır."""
    sema = {
        "type": "object",
        "required": list(gunler),
        "properties": {ad: _kombin_semasi(numaralar) for ad, numaralar in gunler.items()},
    }
    cevap = {}
    for ad, gun in _iste([{"type": "text", "text": metin}], sema, HaftaCevabi, KOMBIN).root.items():
        try:
            cevap[ad] = KombinCevabi.model_validate(gun)
        except ValidationError:
            continue
    return cevap


class Yer(BaseModel):
    """Gemini koordinatları 0-1000 arasında ve önce y, sonra x verir."""

    no: int = -1
    kutu: Annotated[list[int], Field(min_length=4, max_length=4)]
    noktalar: list[Annotated[list[int], Field(min_length=2, max_length=2)]] = Field(max_length=4)


class Engel(Yer):
    ad: str


class Yerler(BaseModel):
    parcalar: list[Yer]
    engeller: list[Engel]


_SAYILAR = {"type": "array", "items": {"type": "integer"}}
_YER = {"kutu": _SAYILAR, "noktalar": {"type": "array", "items": _SAYILAR}}
YER_SORUSU = (
    "Aşağıda numarasıyla yazılan her parçanın fotoğraftaki yerini ver. kutu: parçanın görünen kısmını tam "
    "saran [ymin, xmin, ymax, xmax]. noktalar: tam o parçanın kumaşının üstünde, kenardan uzak 2 ya da 3 "
    "[y, x] noktası. Ayakkabının her teki için aynı numarayla ayrı kayıt yaz. "
    "Fotoğrafta görünmeyen parçayı yazma. engeller: görünen baş (boynuyla birlikte), parçaların önünü "
    "kapatan el, telefon ve çanta; her biri için ayrı kutu ve üstünde 1 nokta. Cepteki eli yazma. "
    "Bütün sayılar 0-1000 arasında.\n\n"
)
YER_SEMASI = {
    "type": "object",
    "required": ["parcalar", "engeller"],
    "properties": {
        "parcalar": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["no", "kutu", "noktalar"],
                "properties": {"no": {"type": "integer"}, **_YER},
            },
        },
        "engeller": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["ad", "kutu", "noktalar"],
                "properties": {
                    "ad": {"type": "string", "enum": ["baş", "el", "telefon", "çanta"]},
                    **_YER,
                },
            },
        },
    },
}


def _saglam(kutu: list[int]) -> bool:
    y0, x0, y1, x1 = kutu
    return 0 <= y0 < y1 - 5 and 0 <= x0 < x1 - 5 and y1 <= 1000 and x1 <= 1000


def yer_bul(jpeg: bytes, parcalar: dict[int, str]) -> Yerler:
    """Onaylanmış parçaların fotoğraftaki yeri; kesim.py kenarlarını bununla bulur."""
    liste = "\n".join(f"{n}: {ad}" for n, ad in parcalar.items())
    girdi = [{"type": "text", "text": YER_SORUSU + liste}, _resim(jpeg)]
    yerler = _iste(girdi, YER_SEMASI, Yerler, TANIMA)
    # Bozuk kutu, parça bulunamadı sayılır.
    yerler.parcalar = [p for p in yerler.parcalar if p.no in parcalar and _saglam(p.kutu)]
    yerler.engeller = [e for e in yerler.engeller if _saglam(e.kutu)]
    return yerler


Taniyici = Callable[[bytes], list[Ozellikler]]


def taniyici() -> Taniyici:
    """Testlerde sahtesiyle değiştirilir."""
    return tani


Kombinci = Callable[[str, list[int]], KombinCevabi]


def kombinci() -> Kombinci:
    """Testlerde sahtesiyle değiştirilir."""
    return kombin_kur


HaftaKombinci = Callable[[str, dict[str, list[int]]], dict[str, KombinCevabi]]


def hafta_kombinci() -> HaftaKombinci:
    """Testlerde sahtesiyle değiştirilir."""
    return hafta_kur


YerBulucu = Callable[[bytes, dict[int, str]], Yerler]


def yer_bulucu() -> YerBulucu:
    """Testlerde sahtesiyle değiştirilir."""
    return yer_bul
