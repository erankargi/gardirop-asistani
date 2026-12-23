"""Tarayıcı testleri için gerçek uygulama + sahte Gemini. Yayında kullanılmaz.

/test/gemini adresine ne gönderilirse sonraki tanıma onu döndürür.
"""

import os
import tempfile

os.environ["DATABASE_URL"] = os.environ.get("E2E_DATABASE_URL", "postgresql:///gardirop_e2e")
os.environ["FOTOGRAF_KLASORU"] = tempfile.mkdtemp()

import uvicorn
from pydantic import BaseModel

from app.gemini import KOMBIN, YOGUN, AsistanHatasi, KombinCevabi, kombinci, taniyici
from app.hava import Hava, HavaHatasi, havaci
from app.kiyafet import Ozellikler
from app.main import app


class Ayar(BaseModel):
    parcalar: list[Ozellikler] = []
    yogun: bool = False
    hava_yok: bool = False


durum = Ayar()


@app.post("/api/test/gemini")
def ayarla(yeni: Ayar) -> None:
    global durum
    durum = yeni


def sahte(_: bytes) -> list[Ozellikler]:
    if durum.yogun:
        raise AsistanHatasi(YOGUN, "HTTP 503: sahte")
    return durum.parcalar


def sahte_kombin(metin: str, numaralar: list[int]) -> KombinCevabi:
    """Listedeki her görevden ilk parçayı alır; aynısı istenmediyse ikinci üstü seçer."""
    if durum.yogun:
        raise AsistanHatasi(KOMBIN.yogun, "HTTP 503: sahte")
    gorev: dict[str, list[int]] = {}
    for satir in metin.splitlines():
        bol = satir.split(" | ")
        if bol[0].isdigit():
            gorev.setdefault(bol[1], []).append(int(bol[0]))
    ust = gorev["üst"][-1] if "Son kombinler" in metin else gorev["üst"][0]
    secilen = [ust, *(gorev[g][0] for g in ("alt", "ayakkabı", "katman") if g in gorev)]
    return KombinCevabi(parcalar=secilen, neden="Koyu tonlar birbirini tamamlıyor, mont da seni sıcak tutar.")


def sahte_hava() -> Hava:
    if durum.hava_yok:
        raise HavaHatasi
    return Hava(sehir="İstanbul", sinif="soğuk", derece=9, en_dusuk=6, en_yuksek=11, yagis=60, kar=False)


app.dependency_overrides[taniyici] = lambda: sahte
app.dependency_overrides[kombinci] = lambda: sahte_kombin
app.dependency_overrides[havaci] = lambda: sahte_hava

if __name__ == "__main__":
    uvicorn.run(app, port=8010, log_level="warning")
