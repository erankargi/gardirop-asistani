"""Tarayıcı testleri için gerçek uygulama + sahte Gemini. Yayında kullanılmaz.

/test/gemini adresine ne gönderilirse sonraki tanıma onu döndürür.
"""

import os
import tempfile
from datetime import date, timedelta
from itertools import product

os.environ["DATABASE_URL"] = os.environ.get("E2E_DATABASE_URL", "postgresql:///gardirop_e2e")
os.environ["FOTOGRAF_KLASORU"] = tempfile.mkdtemp()

import uvicorn
from PIL import Image
from pydantic import BaseModel

from app.gemini import (
    KOMBIN,
    YOGUN,
    AsistanHatasi,
    KombinCevabi,
    Yerler,
    hafta_kombinci,
    kombinci,
    taniyici,
    yer_bulucu,
)
from app.hava import PLAN_GUNU, Hava, HavaHatasi, hafta_havasi, havaci
from app.kesim import kesici
from app.kiyafet import Ozellikler
from app.kombin import bugun
from app.main import app
from app.veritabani import havuz


class Ayar(BaseModel):
    parcalar: list[Ozellikler] = []
    yogun: bool = False
    hava_yok: bool = False
    gorsel_yok: bool = False


durum = Ayar()


@app.post("/api/test/gemini")
def ayarla(yeni: Ayar) -> None:
    global durum
    durum = yeni


@app.post("/api/test/eskit")
def eskit() -> None:
    """Bütün parçalar 400 gün önce eklenmiş gibi olur."""
    with havuz.connection() as b:
        b.execute("UPDATE parca SET olusturuldu = now() - interval '400 days'")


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


def sahte_hafta(metin: str, gunler: dict[str, list[int]]) -> dict[str, KombinCevabi]:
    """Her güne bir kombin; üst ve alt günden güne değişir, sorudaki "aynısını kurma" listesine uyar."""
    if durum.yogun:
        raise AsistanHatasi(KOMBIN.yogun, "HTTP 503: sahte")
    gorev = {int(b[0]): b[1] for s in metin.splitlines() if (b := s.split(" | "))[0].isdigit()}
    eski = [
        set(map(int, s.split(", ")))
        for s in metin.partition("aynısını kurma:\n")[2].splitlines()
        if s[:1].isdigit()
    ]
    cevap = {}
    for sira, (ad, numaralar) in enumerate(gunler.items()):
        gruplar = [[n for n in numaralar if gorev[n] == g] for g in ("üst", "alt", "ayakkabı", "katman")]
        donen = [g[sira % len(g) :] + g[: sira % len(g)] for g in gruplar if g]
        secenekler = list(product(*donen))
        secilen = next((k for k in secenekler if set(k) not in eski), secenekler[-1])
        cevap[ad] = KombinCevabi(parcalar=list(secilen), neden="Koyu tonlar birbirini tamamlıyor.")
    return cevap


def sahte_hafta_havasi() -> dict[date, Hava]:
    if durum.hava_yok:
        raise HavaHatasi
    return {bugun() + timedelta(days=n): sahte_hava() for n in range(1, PLAN_GUNU + 1)}


def sahte_yer(_: bytes, parcalar: dict[int, str]) -> Yerler:
    if durum.gorsel_yok:
        raise AsistanHatasi(YOGUN, "HTTP 503: sahte")
    return Yerler.model_validate(
        {
            "parcalar": [{"no": n, "kutu": [100, 100, 900, 900], "noktalar": []} for n in parcalar],
            "engeller": [],
        }
    )


def sahte_kes(resim: Image.Image, yerler: Yerler) -> dict[int, Image.Image]:
    """Kesmeden, fotoğrafın ortasını verir."""
    w, h = resim.size
    return {
        y.no: resim.crop((w // 5, h // 5, w * 4 // 5, h * 4 // 5)).convert("RGBA") for y in yerler.parcalar
    }


app.dependency_overrides[yer_bulucu] = lambda: sahte_yer
app.dependency_overrides[kesici] = lambda: sahte_kes
app.dependency_overrides[taniyici] = lambda: sahte
app.dependency_overrides[kombinci] = lambda: sahte_kombin
app.dependency_overrides[havaci] = lambda: sahte_hava
app.dependency_overrides[hafta_kombinci] = lambda: sahte_hafta
app.dependency_overrides[hafta_havasi] = lambda: sahte_hafta_havasi

if __name__ == "__main__":
    uvicorn.run(app, port=8031, log_level="warning")
