import io
import os
import tempfile
from datetime import timedelta

# Uygulama yüklenmeden önce: testler gerçek dolaba ve gerçek Gemini'ye dokunmaz.
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "postgresql:///gardirop_test")
os.environ["FOTOGRAF_KLASORU"] = tempfile.mkdtemp()
os.environ["GEMINI_API_KEY"] = ""

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app import giris
from app.gemini import KombinCevabi, hafta_kombinci, kombinci, taniyici
from app.hava import hafta_havasi, havaci, ozetle
from app.kiyafet import Ozellikler
from app.kombin import bugun
from app.main import app
from app.veritabani import havuz

MONT = {"tur": "mont", "renkler": ["siyah"], "mevsimler": ["kış"], "tarzlar": ["günlük"]}
KOT = {"tur": "pantolon", "renkler": ["mavi"], "mevsimler": ["bahar", "kış"], "tarzlar": ["günlük"]}


class SahteGemini:
    def __init__(self):
        self.cevap, self.hata, self.gelen = [MONT], None, []
        self.hatalar = []  # sırayla verilir, bitince normal cevaba dönülür

    def __call__(self, jpeg):
        self.gelen.append(jpeg)
        if self.hatalar:
            raise self.hatalar.pop(0)
        if self.hata:
            raise self.hata
        return [Ozellikler.model_validate(p) for p in self.cevap]


class SahteKombinci:
    """Şemaya uyan ilk parçaları seçer; `cevaplar` doluysa önce onları sırayla verir."""

    def __init__(self):
        self.cevaplar, self.sorular = [], []

    def __call__(self, metin, numaralar):
        self.sorular.append((metin, numaralar))
        c = self.cevaplar.pop(0) if self.cevaplar else None
        if isinstance(c, Exception):
            raise c
        return KombinCevabi(parcalar=c, neden="Renkleri uyumlu.")


class SahteHaftaKombinci:
    """`cevaplar`: her istek için, günlerin sırasıyla parça listeleri; None olan gün cevapsız kalır."""

    def __init__(self):
        self.cevaplar, self.sorular = [], []

    def __call__(self, metin, gunler):
        self.sorular.append((metin, gunler))
        c = self.cevaplar.pop(0)
        if isinstance(c, Exception):
            raise c
        assert len(c) == len(gunler)
        return {
            ad: KombinCevabi(parcalar=p, neden="Renkleri uyumlu.")
            for ad, p in zip(gunler, c, strict=True)
            if p
        }


def hava(derece, yagis=0):
    return ozetle(
        {
            "apparent_temperature": [derece] * 24,
            "precipitation_probability": [yagis] * 24,
            "weather_code": [3] * 24,
        },
        9,
    )


@pytest.fixture(scope="session")
def sunucu():
    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def temiz(sunucu):
    with havuz.connection() as b:
        b.execute("TRUNCATE kullanici RESTART IDENTITY CASCADE")
    giris._yanlislar.clear()


@pytest.fixture
def gemini():
    sahte = SahteGemini()
    app.dependency_overrides[taniyici] = lambda: sahte
    yield sahte
    app.dependency_overrides.clear()


@pytest.fixture
def kombin(gemini):
    """Sahte asistan ve 8 derecelik soğuk bir gün; `kombin.derece` ile değişir."""
    sahte = SahteKombinci()
    sahte.derece = 8
    app.dependency_overrides[kombinci] = lambda: sahte
    app.dependency_overrides[havaci] = lambda: lambda: hava(sahte.derece)
    return sahte


@pytest.fixture
def hafta(kombin):
    """Sahte haftalık asistan; `hafta.dereceler` yarından başlayan 5 günün havası."""
    sahte = SahteHaftaKombinci()
    sahte.dereceler = [8] * 5
    app.dependency_overrides[hafta_kombinci] = lambda: sahte
    app.dependency_overrides[hafta_havasi] = lambda: (
        lambda: {bugun() + timedelta(days=n): hava(d) for n, d in enumerate(sahte.dereceler, 1)}
    )
    return sahte


@pytest.fixture
def hesap(sunucu):
    """Her çağrıda ayrı kullanıcı açar; çerezleri birbirine karışmaz."""

    def ac(eposta):
        c = TestClient(app)
        assert c.post("/api/kayit", json={"eposta": eposta, "sifre": "deneme-sifre"}).status_code == 201
        return c

    return ac


@pytest.fixture
def ben(hesap):
    return hesap("ben@ornek.test")


def gorsel(bicim="JPEG", boyut=(400, 600), **ek):
    d = io.BytesIO()
    Image.new("RGB", boyut, "navy").save(d, bicim, **ek)
    return d.getvalue()


def yukle(c, kaynak="galeri", kirpildi=False, icerik=None, aday=False):
    return c.post(
        "/api/fotograflar",
        data={"kaynak": kaynak, "kirpildi": str(kirpildi).lower(), "aday": str(aday).lower()},
        files={"dosya": ("a.jpg", icerik or gorsel(), "image/jpeg")},
    )


def ekle(c, parcalar=None, kaynak="galeri"):
    """Yükler, tanıtır ve onaylar; eklenen parçaların numaralarını verir."""
    f = yukle(c, kaynak, kirpildi=True).json()["id"]
    c.post(f"/api/fotograflar/{f}/tani")
    y = c.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": parcalar or [{**MONT, "oneri_no": 0}]})
    assert y.status_code == 200, y.text
    return y.json()["parcalar"]
