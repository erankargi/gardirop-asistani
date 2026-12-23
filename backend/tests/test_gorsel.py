"""Kombinin fotoğraflardan giydirilmesi. KABUL.md madde 19."""

import io
import re
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from app import ayar
from app import kesim as kesim_modulu
from app.gemini import AsistanHatasi, Yerler, yer_bulucu
from app.giydir import ALTLAR, RENK_KODU, SIRA, YERI, Giysi, giydir, tek_basina
from app.kesim import daralt, genislet, kes, kesici
from app.kiyafet import Renk
from app.main import app
from app.veritabani import havuz

from .conftest import ekle
from .test_kombin import TEMEL, iste


class SahteYer:
    def __init__(self):
        self.sorulan, self.hatalar = [], []

    def __call__(self, jpeg, parcalar):
        self.sorulan.append(parcalar)
        if self.hatalar and (h := self.hatalar.pop(0)):
            raise h
        parca = [{"no": n, "kutu": [100, 100, 900, 900], "noktalar": []} for n in parcalar]
        return Yerler.model_validate({"parcalar": parca, "engeller": []})


@pytest.fixture
def yer(kombin):
    sahte = SahteYer()
    sahte.kombin = kombin
    app.dependency_overrides[yer_bulucu] = lambda: sahte
    app.dependency_overrides[kesici] = lambda: (
        lambda resim, yerler: {p.no: Image.new("RGBA", (200, 260), "red") for p in yerler.parcalar}
    )
    return sahte


def kur(c, yer, idler):
    yer.kombin.cevaplar = [idler]
    y = iste(c)
    assert y.status_code == 200, y.text
    return y.json()


def al(c, k):
    return c.get(f"/api/kombinler/{k['id']}/gorsel")


def dosyalar():
    with havuz.connection() as b:
        govdeler = {Path(s["dosya"]).stem for s in b.execute("SELECT dosya FROM fotograf")}
    return sorted(
        d.name for d in ayar.FOTOGRAF_KLASORU.iterdir() if d.name.split("-")[0].split(".")[0] in govdeler
    )


def test_19_gorsel_gelir_ve_her_fotograf_bir_kez_sorulur(ben, yer):
    idler = [ekle(ben, [p])[0] for p in TEMEL[:3]] + ekle(ben, [TEMEL[3]])
    k = kur(ben, yer, idler)
    y = al(ben, k)
    assert y.status_code == 200 and y.headers["content-type"] == "image/webp"
    assert Image.open(io.BytesIO(y.content)).height == 1812
    assert al(ben, k).status_code == 200
    assert sorted(n for s in yer.sorulan for n in s) == sorted(idler)
    assert "siyah mont" in {ad for s in yer.sorulan for ad in s.values()}
    with havuz.connection() as b:
        assert b.execute("SELECT count(*) AS n FROM model_istegi WHERE amac = 'yer'").fetchone()["n"] == 4


def test_19_kesilen_parca_tek_basina_gorunur_baskasina_gorunmez(ben, hesap, yer):
    idler = ekle(ben, TEMEL[:4])
    adres = f"/api/parcalar/{idler[0]}/kesim"
    assert ben.get(adres).status_code == 404  # kombin görseli hazırlanmadan kesim yok
    al(ben, kur(ben, yer, idler))
    y = ben.get(adres)
    assert y.status_code == 200 and Image.open(io.BytesIO(y.content)).size == (200, 260)
    assert hesap("baska@ornek.test").get(adres).status_code == 404


def test_19_baskasinin_kombini_gorunmez(ben, hesap, yer):
    k = kur(ben, yer, ekle(ben, TEMEL[:4]))
    assert al(hesap("baska@ornek.test"), k).status_code == 404
    assert yer.sorulan == []


def test_19_model_inmemisse_gemini_ye_sorulmaz(ben, yer):
    k = kur(ben, yer, ekle(ben, TEMEL[:4]))
    app.dependency_overrides[kesici] = lambda: None
    assert al(ben, k).status_code == 204
    assert yer.sorulan == []


def test_19_gemini_dusunce_yalniz_eksik_kalan_yeniden_sorulur(ben, yer):
    k = kur(ben, yer, [ekle(ben, [p])[0] for p in TEMEL[:4]])
    yer.hatalar = [AsistanHatasi("sınır", "HTTP 429"), None, None, None]
    assert al(ben, k).status_code == 503
    assert al(ben, k).status_code == 200
    assert len(yer.sorulan) == 5


def test_19_kesilemeyen_parca_soylenir_ve_istenince_yeniden_sorulur(ben, yer):
    idler = [ekle(ben, [p])[0] for p in TEMEL[:4]]
    k = kur(ben, yer, idler)
    bos = lambda resim, yerler: {}  # noqa: E731
    tam = app.dependency_overrides[kesici]
    app.dependency_overrides[kesici] = lambda: bos
    y = al(ben, k)
    assert y.status_code == 204
    assert sorted(map(int, y.headers["X-Kesilemeyen"].split(","))) == idler
    app.dependency_overrides[kesici] = tam
    assert al(ben, k).status_code == 204 and len(yer.sorulan) == 4  # kendiliğinden yeniden sorulmaz
    y = ben.get(f"/api/kombinler/{k['id']}/gorsel?yeniden=true")
    assert y.status_code == 200 and y.headers["X-Kesilemeyen"] == ""


def test_19_kesilirken_duzeltilen_parca_yeni_rengiyle_yeniden_kesilir(ben, yer):
    idler = ekle(ben, TEMEL[:4])
    k = kur(ben, yer, idler)
    kes = app.dependency_overrides[kesici]()

    def duzelterek_kes(resim, yerler):
        if len(yer.sorulan) == 1:
            ben.put(f"/api/parcalar/{idler[0]}", json={**TEMEL[0], "renkler": ["gri"]})
        return kes(resim, yerler)

    app.dependency_overrides[kesici] = lambda: duzelterek_kes
    assert al(ben, k).status_code == 200
    assert [s[idler[0]] for s in yer.sorulan] == ["siyah sweatshirt", "gri sweatshirt"]


def test_19_kesilirken_silinen_parcanin_dosyasi_kalmaz(ben, yer):
    idler = ekle(ben, TEMEL[:4])
    k = kur(ben, yer, idler)
    kes = app.dependency_overrides[kesici]()

    def silerek_kes(resim, yerler):
        ben.delete(f"/api/parcalar/{idler[3]}")
        return kes(resim, yerler)

    app.dependency_overrides[kesici] = lambda: silerek_kes
    al(ben, k)
    assert len(dosyalar()) == 4  # fotoğraf ve kalan üç kesim


def test_bozuk_kutu_bulunamadi_sayilir(monkeypatch):
    from app import gemini

    kutular = [[100, 100, 900, 900], [100, 100, 100, 900], [900, 100, 100, 900], [0, 0, 1200, 500]]
    parcalar = [{"no": i, "kutu": k, "noktalar": []} for i, k in enumerate(kutular)]
    cevap = Yerler.model_validate({"parcalar": parcalar, "engeller": []})
    monkeypatch.setattr(gemini, "_iste", lambda *_: cevap)
    assert [p.no for p in gemini.yer_bul(b"", dict.fromkeys(range(4), "gri tişört")).parcalar] == [0]


def test_19_tur_ya_da_renk_duzeltilince_yeniden_kesilir(ben, yer):
    idler = ekle(ben, TEMEL[:4])
    k = kur(ben, yer, idler)
    al(ben, k)
    ben.put(f"/api/parcalar/{idler[0]}", json={**TEMEL[0], "tarzlar": ["spor"]})
    al(ben, k)
    assert len(yer.sorulan) == 1
    ben.put(f"/api/parcalar/{idler[0]}", json={**TEMEL[0], "renkler": ["gri"]})
    al(ben, k)
    assert yer.sorulan[1][idler[0]] == "gri sweatshirt"


def test_19_parca_silinince_kesimi_de_silinir(ben, yer):
    idler = ekle(ben, TEMEL[:4])
    al(ben, kur(ben, yer, idler))
    assert len(dosyalar()) == 5  # fotoğraf ve dört kesim
    hepsi = {d.name for d in ayar.FOTOGRAF_KLASORU.iterdir()}
    ben.delete(f"/api/parcalar/{idler[0]}")
    assert len(dosyalar()) == 4
    for i in idler[1:]:
        ben.delete(f"/api/parcalar/{i}")
    kalan = {d.name for d in ayar.FOTOGRAF_KLASORU.iterdir()}
    assert len(hepsi - kalan) == 5


def test_renkler_ekrandakiyle_ayni():
    ts = (Path(__file__).parents[2] / "frontend/src/kiyafet.ts").read_text(encoding="utf-8")
    renkler = re.search(r"RENKLER.*?= \{(.*?)\n\}", ts, re.S)[1]
    assert {a or b: c for a, b, c in re.findall(r"(?:'([^']+)'|(\w+)): '(#\w+)'", renkler)} == RENK_KODU
    assert len(RENK_KODU) == len(Renk.__args__)


@pytest.mark.parametrize("tur", [t for t in SIRA if t != "ayakkabı"])
def test_her_tur_figure_giydirilir(tur):
    kirmizi = Image.new("RGBA", (300, 400), "red")
    mavi = Image.new("RGBA", (300, 400), "blue")
    digerleri = [Giysi("ayakkabı", ["siyah"], mavi)]
    if tur not in (*ALTLAR, "elbise"):
        digerleri.append(Giysi("pantolon", ["mavi"], mavi))
    resim = giydir([Giysi(tur, ["kırmızı"], kirmizi), *digerleri])
    a = np.asarray(resim).astype(int)
    orta = slice(a.shape[1] // 2 - 20, a.shape[1] // 2 + 20)
    y = 200 if tur == "şapka" else (YERI[tur][0] + 60) * 3
    assert a[y - 60 : y - 30, orta, 0].mean() > 180 and a[y - 60 : y - 30, orta, 1].mean() < 60


def test_kesimi_olmayan_ust_rengiyle_cizilir_alt_ise_gorseli_kurdurmaz():
    k = Image.new("RGBA", (300, 400), "blue")
    ust, alt = Giysi("tişört", ["kırmızı"], None), Giysi("pantolon", ["mavi"], k)
    ayak = Giysi("ayakkabı", ["siyah"], k)
    assert giydir([ust, alt, ayak]) is not None
    assert giydir([ust, alt._replace(kesim=None), ayak]) is None
    assert giydir([ust, alt._replace(tur="diğer"), ayak]) is None
    assert giydir([ust, ayak]) is None  # pantolonu sonradan silinmiş kombin


@pytest.mark.parametrize(("sag", "montta"), [(200, True), (120, False)])
def test_ust_uste_binen_yer(monkeypatch, sag, montta):
    """Montun yarısını kaplayan "sweatshirt" montta kalır; aralıktan görünen ince şerit sweatshirt'ündür."""
    kutular = {0: (30, 30, 230, 230), 1: (30, 100, 230, sag)}

    def bul(_kod, yer):
        harita = np.full((256, 256), -10, np.float32)
        y0, x0, y1, x1 = kutular[yer.no]
        harita[y0:y1, x0:x1] = 10
        return harita, 0.9

    monkeypatch.setattr(kesim_modulu, "_kodla", lambda resim: None)
    monkeypatch.setattr(kesim_modulu, "_bul", bul)
    yer = {"kutu": [100, 100, 900, 900], "noktalar": [[500, 500]]}
    yerler = Yerler.model_validate({"parcalar": [{"no": 0, **yer}, {"no": 1, **yer}], "engeller": []})
    mont = kes(Image.new("RGB", (256, 256), "red"), yerler)[0]
    assert (mont.getpixel((80, 100))[3] > 200) is montta
    assert mont.getpixel((20, 100))[3] > 200


def test_kumas_ornegine_fermuar_girmez():
    serit = Image.new("RGBA", (100, 400), "white")
    serit.paste("black", (45, 0, 52, 300))  # fermuar; yalnızca altında düz kumaş var
    ust = np.asarray(tek_basina(Giysi("sweatshirt", ["beyaz"], serit)).convert("RGB"))
    y, x = ust.shape[0] // 2, ust.shape[1] // 2
    assert ust[y - 60 : y + 60, x - 60 : x + 60].min() > 200


def test_yarim_gorunen_ust_listede_tam_gorunur():
    serit, tam = Image.new("RGBA", (60, 400), "red"), Image.new("RGBA", (300, 400), "red")
    ust = tek_basina(Giysi("uzun kollu", ["kırmızı"], serit))
    assert ust.width > 0.9 * ust.height and ust.getpixel((ust.width // 2, ust.height // 2))[0] > 200
    assert tek_basina(Giysi("uzun kollu", ["kırmızı"], tam)) is tam
    assert tek_basina(Giysi("pantolon", ["kırmızı"], serit)) is serit
    assert tek_basina(Giysi("uzun kollu", ["kırmızı"], None)) is None


def test_genislet_ve_daralt():
    m = np.zeros((9, 9), bool)
    m[4, 4] = True
    assert genislet(m, 1).sum() == 9
    assert (daralt(genislet(m, 2), 2) == m).all()


@pytest.mark.skipif(kesici() is None, reason="kesme modeli inmemiş")
def test_gercek_model_kiyafeti_zeminden_ayirir():
    resim = Image.new("RGB", (600, 800), "#c9b79a")
    resim.paste("navy", (150, 200, 450, 600))
    yer = {"no": 7, "kutu": [250, 250, 750, 750], "noktalar": [[500, 500]]}
    kesim = kes(resim, Yerler.model_validate({"parcalar": [yer], "engeller": []}))[7]
    assert abs(kesim.width - 300) < 25 and abs(kesim.height - 400) < 25
    assert np.asarray(kesim)[200, 150, 3] == 255
