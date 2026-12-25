"""Kombinin fotoğraflardan giydirilmesi. KABUL.md madde 19."""

import io
import re
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from app import ayar
from app import kesim as kesim_modulu
from app.gemini import AsistanHatasi, Yerler, yer_bulucu
from app.giydir import ALTLAR, RENK_KODU, SIRA, Giysi, aynala, giydir, puruzsuz, tek_basina
from app.kesim import daralt, genislet, kes, kesici, saglam_yari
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
    assert Image.open(io.BytesIO(y.content)).height > 1400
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
    assert ((a[..., 0] > 180) & (a[..., 1] < 60) & (a[..., 2] < 60)).sum() > 20_000
    assert (a[:6] == 255).all()  # figürün başı yok, en üstte giysi başlar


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


def ayakkabi_cifti(sol="red", sag="red"):
    """Solda önden, sağda yandan görünen tek; soldakinin üstünde ince bir ip kalmış."""
    cift = Image.new("RGBA", (400, 160))
    ciz = ImageDraw.Draw(cift)
    ciz.polygon([(40, 40), (110, 40), (90, 159), (0, 159)], fill=sol)  # burnu sola bakıyor
    ciz.line([(75, 0), (75, 40)], fill=sol, width=3)
    ciz.rectangle([200, 80, 399, 159], fill=sag)
    return cift


def test_ayakkabida_onden_gorunen_tek_eslenir():
    tam = tek_basina(Giysi("ayakkabı", ["kırmızı"], ayakkabi_cifti(sag="blue")))
    a = np.asarray(tam).astype(int)
    assert (a[a[..., 3] > 200][:, 2] < 60).all()  # yandan görünen mavi tek kullanılmadı
    assert np.abs(a[..., 3] - a[:, ::-1, 3]).max() < 10  # iki tek birbirinin eşi
    assert tam.height < 130  # ip silindi
    alt, ust = (np.nonzero(s[:, : tam.width // 2, 3] > 128)[1].mean() for s in (a[-20:], a[:20]))
    assert alt < ust  # burunlar dışa bakıyor


def test_yarim_kesilmis_tek_yerine_saglam_olan_kullanilir():
    cift = ayakkabi_cifti(sol="blue")
    for y in range(40, 160, 14):
        cift.paste((0, 0, 0, 0), (0, y, 120, y + 8))
    a = np.asarray(tek_basina(Giysi("ayakkabı", ["kırmızı"], cift)))
    assert (a[a[..., 3] > 200][:, 2] < 60).all()


def test_ayakkabi_pacalarin_altina_oturur():
    """Pantolonun paçaları ortada değilse ve biri kısaysa da ayakkabıyla arasında boşluk kalmaz."""
    alt = Image.new("RGBA", (300, 600))
    ImageDraw.Draw(alt).rectangle([0, 0, 299, 200], fill="blue")
    ImageDraw.Draw(alt).rectangle([0, 200, 100, 599], fill="blue")
    ImageDraw.Draw(alt).rectangle([180, 200, 280, 580], fill="blue")
    pantolon = Giysi("pantolon", ["mavi"], alt)
    ust = Giysi("tişört", ["yeşil"], None)
    a = np.asarray(giydir([ust, pantolon, Giysi("ayakkabı", ["kırmızı"], ayakkabi_cifti())])).astype(int)
    mavi = (a[..., 2] > 200) & (a[..., 0] < 60)
    kirmizi = (a[..., 0] > 200) & (a[..., 2] < 60)
    satir = np.nonzero(mavi.any(1))[0][-1] - 60
    xs = np.nonzero(mavi[satir])[0]
    bol = int(np.argmax(np.diff(xs)))
    for paca in (xs[: bol + 1], xs[bol + 1 :]):
        x = int(paca.mean())
        son = np.nonzero(mavi[:, x])[0][-1]
        assert kirmizi[son + 12 : son + 30, x].all()


def test_birbirine_degen_cift_oldugu_gibi_kalir():
    cift = Image.new("RGBA", (240, 200), "red")
    assert tek_basina(Giysi("ayakkabı", ["kırmızı"], cift)) is cift


@pytest.mark.parametrize("boyut", [(3, 3), (60, 2), (2, 60)])
def test_kirinti_kadar_ayakkabi_gorseli_bozmaz(boyut):
    ayak = Giysi("ayakkabı", ["kırmızı"], Image.new("RGBA", boyut, "red"))
    pantolon = Giysi("pantolon", ["mavi"], Image.new("RGBA", (300, 600), "blue"))
    assert giydir([Giysi("tişört", ["yeşil"], None), pantolon, ayak]) is not None
    assert tek_basina(ayak) is not None


def renkte(resim, renk):
    a = np.asarray(resim).astype(int)[..., :3]
    return (np.abs(a - renk) < 60).all(-1)


def test_onu_kapali_mont_acilir_icindeki_montun_disina_tasmaz():
    mont = Image.new("RGBA", (300, 300), "red")
    mont.paste((0, 0, 0, 0), (0, 0, 60, 60))  # omuzlar
    mont.paste((0, 0, 0, 0), (240, 0, 300, 60))
    pantolon = Giysi("pantolon", ["mavi"], Image.new("RGBA", (200, 600), "blue"))
    ayak = Giysi("ayakkabı", ["mavi"], ayakkabi_cifti("blue", "blue"))
    ic = Giysi("sweatshirt", ["yeşil"], Image.new("RGBA", (400, 300), (0, 200, 0)))  # monttan geniş
    resim = giydir([Giysi("mont", ["kırmızı"], mont), ic, pantolon, ayak])
    kirmizi, yesil = renkte(resim, (255, 0, 0)), renkte(resim, (0, 200, 0))
    en = yesil.sum(1)
    assert en[600] > en[300] > 0  # aşağı indikçe açılır
    ys, xs = np.nonzero(yesil)
    for y in np.unique(ys):
        assert np.nonzero(kirmizi[y])[0].min() < xs[ys == y].min()
        assert np.nonzero(kirmizi[y])[0].max() > xs[ys == y].max()


@pytest.mark.parametrize("ust", [Image.new("RGBA", (400, 300), (0, 200, 0)), None])
def test_yelegin_yanindan_icteki_ustun_kollari_gorunur(ust):
    yelek = Giysi("yelek", ["kırmızı"], Image.new("RGBA", (150, 300), "red"))
    pantolon = Giysi("pantolon", ["mavi"], Image.new("RGBA", (200, 600), "blue"))
    ayak = Giysi("ayakkabı", ["mavi"], ayakkabi_cifti("blue", "blue"))
    resim = giydir([yelek, Giysi("uzun kollu", ["yeşil"], ust), pantolon, ayak])
    a = np.asarray(resim).astype(int)
    yesil = (a[..., 1] > a[..., 0] + 20) & (a[..., 1] > a[..., 2] + 20)
    kirmizi = np.nonzero(renkte(resim, (255, 0, 0)).any(0))[0]
    assert yesil[:, : kirmizi[0] - 20].sum() > 5000 and yesil[:, kirmizi[-1] + 20 :].sum() > 5000


def test_acik_montun_tirtikli_kenari_duzelir_ici_astarla_dolar():
    mont = Image.new("RGBA", (300, 300), "red")
    for y in range(300):
        mont.paste((0, 0, 0, 0), (110 + (y // 10 % 3) * 5, y, 190 - (y // 7 % 3) * 5, y + 1))
    tam = tek_basina(Giysi("mont", ["kırmızı"], mont))
    kirmizi = renkte(tam, (255, 0, 0))
    sol_kenar = np.array([np.nonzero(~satir)[0][0] for satir in kirmizi[80:280]])
    assert np.abs(np.diff(sol_kenar)).max() <= 2
    a = np.asarray(tam)
    assert a[150, 150, 3] == 255 and a[150, 150, 0] < 180  # montun koyusu bir astar


def test_duz_serilen_pantolonun_beli_oldugu_gibi_kalir():
    pantolon = Image.new("RGBA", (300, 600))
    ImageDraw.Draw(pantolon).polygon([(40, 0), (260, 0), (299, 599), (0, 599)], fill="blue")
    assert tek_basina(Giysi("pantolon", ["mavi"], pantolon)) is pantolon
    pantolon.paste((0, 0, 0, 0), (0, 0, 90, 80))  # cepteki el beli kapatmış
    tam = np.asarray(tek_basina(Giysi("pantolon", ["mavi"], pantolon)))
    assert (tam[4:80, 60:90, 3] > 200).all()
    dizde = Image.new("RGBA", (300, 240), "blue")
    dizde.paste((0, 0, 0, 0), (100, 0, 200, 90))  # uzun sweatshirt'ün ucu dörtte birden aşağı iniyor
    tam = np.asarray(tek_basina(Giysi("eşofman", ["mavi"], dizde)))
    assert (tam[4:40, tam.shape[1] // 2, 3] > 200).all()


def test_ust_uste_duran_ayakkabilarda_ondeki_tek_giyilir():
    """Ürün görselinde iki tek birbirine değer; figürde dört ayakkabı çıkmasın."""
    cift = Image.new("RGBA", (400, 160))
    cift.paste("blue", (0, 40, 250, 130))
    cift.paste("red", (160, 60, 400, 160))
    g = Giysi("ayakkabı", ["kırmızı"], cift, ((0.4, 1.0), (0.0, 0.625)))
    assert tek_basina(g) is cift
    pantolon = Giysi("pantolon", ["yeşil"], Image.new("RGBA", (200, 600), (0, 200, 0)))
    resim = giydir([Giysi("tişört", ["yeşil"], None), pantolon, g])
    assert renkte(resim, (255, 0, 0)).sum() > 5 * renkte(resim, (0, 0, 255)).sum()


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


def yerler_kur(*engeller):
    return Yerler.model_validate(
        {
            "parcalar": [{"no": 3, "kutu": [0, 100, 600, 900], "noktalar": []}],
            "engeller": [{"ad": ad, "kutu": kutu, "noktalar": []} for ad, kutu in engeller],
        }
    )


BAS = ("baş", [0, 400, 50, 500])  # ortası 450: kesimin eninin 0.4375'i
SOL_EL, SAG_EL = ("el", [100, 200, 250, 350]), ("el", [100, 520, 250, 650])
TELEFON = ("telefon", [30, 400, 200, 500])  # yüzün tam önünde: tarafı belli etmez


@pytest.mark.parametrize(
    ("engeller", "beklenen"),
    [
        ([BAS, SAG_EL, TELEFON], (0.4375, True)),
        ([BAS, SOL_EL, TELEFON], (0.4375, False)),
        ([BAS, ("telefon", [30, 500, 200, 600])], (0.4375, True)),  # el bulunmadı, telefon yeter
        ([BAS, SAG_EL, TELEFON, ("el", [500, 100, 640, 180])], (0.4375, True)),  # öbür kol inik
        ([BAS, SOL_EL, SAG_EL, TELEFON], None),  # iki kol da kalkık
        ([BAS, SAG_EL], None),  # telefon yok: uzun paltoda sarkan el de böyle görünür
        ([BAS], None),
        ([SAG_EL, TELEFON], None),  # baş görünmüyor, orta bilinmiyor
        ([("baş", [0, 100, 50, 200]), SAG_EL, TELEFON], None),  # baş kenarda: ortaya güvenilmez
    ],
)
def test_telefon_tutmayan_yari_bulunur(engeller, beklenen):
    assert saglam_yari(yerler_kur(*engeller), 3, 790) == beklenen
    assert saglam_yari(yerler_kur(*engeller), 4, 790) is None
    assert saglam_yari(yerler_kur(*engeller), 3, 600) is None  # kolun bir bölümü kesilememiş


@pytest.mark.parametrize("sol", [True, False])
def test_saglam_yari_aynalanir(sol):
    mont = Image.new("RGBA", (200, 100), "blue")
    mont.paste("red", (0, 0, 80, 100) if sol else (80, 0, 200, 100))
    tam = aynala(mont, 0.4, sol)
    assert tam.size == ((160 if sol else 240), 100)
    a = np.asarray(tam)
    assert (a[..., :3] == [255, 0, 0]).all() and (a == a[:, ::-1]).all()


def test_aynalanan_acik_yakada_serit_kalmaz():
    mont = Image.new("RGBA", (200, 100), "red")
    mont.paste((0, 0, 0, 0), (60, 96, 200, 100))  # etek ucu düz değil
    mont.paste((0, 0, 0, 0), (40, 0, 76, 50))  # üstte yaka açık; 76-80 arası öbür yarıdan kalan şerit
    a = np.asarray(aynala(mont, 0.4, True))[..., 3]
    assert (a[:50, 40:120] == 0).all() and (a[:50, :40] == 255).all()
    en = (a[50:96] == 0).sum(1)  # açıklık aşağıda köşeli bitmez, daralarak kapanır
    assert en[0] >= 70 and (np.diff(en) <= 0).all() and en[-1] < 40


def test_19_kolu_telefondaki_mont_aynalanir(ben, yer):
    """Daha önce kesilmiş parçada da çalışır, yeni bir Gemini isteği gerekmez."""
    [mont] = ekle(ben)
    with havuz.connection() as b:
        foto = b.execute(
            "SELECT f.id, f.dosya FROM fotograf f JOIN parca_fotograf pf ON pf.fotograf_id = f.id"
            " WHERE pf.parca_id = %s",
            (mont,),
        ).fetchone()
        yerler = yerler_kur(BAS, SAG_EL, TELEFON)
        yerler.parcalar[0].no = mont
        b.execute(
            "UPDATE fotograf SET yerler = %s::jsonb WHERE id = %s", (yerler.model_dump_json(), foto["id"])
        )
    with Image.open(ayar.FOTOGRAF_KLASORU / foto["dosya"]) as acik:
        en = round(acik.width * 0.8)  # kutunun eni binde 800
    kesim = Image.new("RGBA", (en, en), "red")
    kesim.paste("blue", (round(en * 0.45), 0, en, en))
    kesim.save(ayar.FOTOGRAF_KLASORU / f"{Path(foto['dosya']).stem}-{mont}.webp", lossless=True)
    resim = Image.open(io.BytesIO(ben.get(f"/api/parcalar/{mont}/kesim").content)).convert("RGB")
    assert resim.width == 2 * round(en * 0.4375)
    assert np.asarray(resim)[en // 2, 10:-10, 2].max() < 60
    assert yer.sorulan == []


def test_basamakli_kenar_duzelir_ici_ve_boyu_degismez():
    a = np.zeros((200, 200, 4), np.uint8)
    for y in range(200):
        a[y, : 90 + (y // 5 % 2) * 4] = (200, 0, 0, 255)  # 4 piksellik basamaklar
    b = np.asarray(puruzsuz(Image.fromarray(a)))
    en = lambda x: (x[20:180, :, 3] > 128).sum(1)  # noqa: E731
    assert np.ptp(en(b)) < np.ptp(en(a)) and b.shape == a.shape and (b[20:180, :80, 3] == 255).all()


@pytest.mark.parametrize(
    ("renk", "kumas", "acik", "beklenen"),
    [
        ("krem", 120, 215, (200, 230)),  # gölgede çekilmiş: aydınlık yerinin rengi alınır
        ("siyah", 40, 90, (30, 50)),  # koyu parça açılmaz
        ("gri", 60, 70, (50, 70)),  # antrasit de "gri"dir: açık griye çevrilmez
        ("beyaz", 90, 110, (250, 255)),  # aydınlık yeri de gölgede: kayıtlı renk
    ],
)
def test_golgede_kalan_kumas_kendi_rengine_gelir(renk, kumas, acik, beklenen):
    serit = Image.new("RGBA", (100, 400), (kumas,) * 3)
    serit.paste((acik,) * 3, (0, 260, 100, 400))
    for y in range(260, 400, 6):  # aydınlık yer kıvrımlı: düz kumaş örneği koyu yerden seçilir
        serit.paste((acik - 40,) * 3, (0, y, 100, y + 1))
    ust = np.asarray(tek_basina(Giysi("sweatshirt", [renk], serit)).convert("RGB"))
    y, x = ust.shape[0] // 2, ust.shape[1] // 2
    assert beklenen[0] <= ust[y - 30 : y + 30, x - 30 : x + 30].mean() <= beklenen[1]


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
