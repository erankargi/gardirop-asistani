"""KABUL.md 20-24: "Bunu alayım mı?"."""

import pytest

from app import ayar
from app.alayim import benzer_mi, uyar_mi
from app.veritabani import havuz

from .conftest import MONT, ekle, yukle

HEP = ["yaz", "bahar", "kış"]


def parca(tur, renk="siyah", mevsimler=("kış",), tarzlar=("günlük",)):
    return {"tur": tur, "renkler": renk.split("+"), "mevsimler": list(mevsimler), "tarzlar": list(tarzlar)}


ALT, AYAKKABI, UST = (
    parca("pantolon", "mavi", HEP),
    parca("ayakkabı", "beyaz", HEP),
    parca("tişört", "gri", HEP),
)


def sor(c, aday):
    y = c.post("/api/alayim", json=aday)
    assert y.status_code == 200, y.text
    return y.json()


def giydir(parca_id, gunler):
    with havuz.connection() as b:
        for g in gunler:
            b.execute("INSERT INTO giyme (parca_id, gun) VALUES (%s, current_date - %s::int)", (parca_id, g))


def eskit(parca_id):
    with havuz.connection() as b:
        b.execute("UPDATE parca SET olusturuldu = now() - interval '90 days' WHERE id = %s", (parca_id,))


def test_20_benzeri_varsa_bekle(ben, gemini):
    mont, *_ = ekle(ben, [MONT, ALT, AYAKKABI, UST])
    y = sor(ben, MONT)
    assert y["karar"] == "bekle"
    assert [b["id"] for b in y["benzerler"]] == [mont]
    assert "bir benzeri var" in y["nedenler"][0] and "Bir aydan kısa" in y["nedenler"][1]
    eskit(mont)
    assert sor(ben, MONT)["nedenler"][1] == "Son 30 günde giymedin."


def test_20_benzeri_yoksa_al(ben, gemini):
    ekle(ben, [MONT, ALT, AYAKKABI, UST])
    y = sor(ben, parca("mont", "kahverengi"))
    assert (y["karar"], y["benzerler"]) == ("al", [])
    assert y["nedenler"] == ["Dolabında 1 mont var ama rengi, mevsimi ya da tarzı bununkinden farklı."]
    assert sor(ben, parca("sweatshirt"))["nedenler"] == ["Dolabında hiç sweatshirt yok."]


@pytest.mark.parametrize(("gun", "adet", "karar"), [(8, 1, "al"), (7, 1, "bekle"), (8, 2, "bekle")])
def test_21_sik_giyilenin_ikincisi_alinabilir(ben, gemini, gun, adet, karar):
    idler = ekle(ben, [MONT] * adet + [ALT, AYAKKABI, UST])
    giydir(idler[0], range(gun))
    y = sor(ben, MONT)
    assert y["karar"] == karar
    assert y["benzerler"][0]["giyme_sayisi"] == gun  # en çok giyilen başta


def test_21_eski_giymeler_sik_sayilmaz(ben, gemini):
    mont, *_ = ekle(ben, [MONT, ALT, AYAKKABI, UST])
    giydir(mont, range(30, 45))
    y = sor(ben, MONT)
    assert y["karar"] == "bekle" and y["benzerler"][0]["giyme_sayisi"] == 15


def test_22_giyecek_seyi_yoksa_bekle(ben, gemini):
    ekle(ben, [ALT, UST])
    y = sor(ben, parca("gömlek", "beyaz", HEP))
    assert y["karar"] == "bekle"
    assert "buna uyan ayakkabı yok" in y["nedenler"][-1]
    assert y["uyum"] == [{"gorev": "alt", "sayi": 1}, {"gorev": "ayakkabı", "sayi": 0}]


def test_22_uyanlar_birbiriyle_giyilemiyorsa_bekle(ben, gemini):
    ekle(ben, [parca("şort", "siyah", ["yaz"]), parca("ayakkabı", "siyah", ["kış"])])
    y = sor(ben, parca("gömlek", "beyaz", HEP))
    assert [u["sayi"] for u in y["uyum"]] == [1, 1]
    assert y["karar"] == "bekle" and "birbiriyle aynı mevsimde" in y["nedenler"][-1]


def test_22_sik_giyilse_de_kombin_yoksa_bekle(ben, gemini):
    mont, *_ = ekle(ben, [MONT, ALT])
    giydir(mont, range(10))
    y = sor(ben, MONT)
    assert y["karar"] == "bekle"
    assert y["nedenler"] == [
        "Dolabında bir benzeri var ama son 30 günde 10 kez giydin.",
        "Dolabında buna uyan üst yok, alsan da kombin kuramazsın.",
    ]


def test_22_elbiseyle_de_giyilir(ben, gemini):
    ekle(ben, [parca("elbise", "siyah", HEP)])
    y = sor(ben, parca("ayakkabı", "siyah", HEP))
    assert y["karar"] == "al" and {"gorev": "elbise", "sayi": 1} in y["uyum"]


@pytest.mark.parametrize(
    ("a", "b", "sonuc"),
    [
        (parca("tişört", "krem"), parca("tişört", "beyaz"), True),
        (parca("tişört", "siyah+beyaz"), parca("tişört", "beyaz"), True),
        (parca("pantolon", "mavi"), parca("pantolon", "açık mavi"), True),
        (parca("tişört", "siyah"), parca("tişört", "beyaz"), False),
        (parca("tişört", "siyah"), parca("tişört", "siyah+sarı"), False),
        (parca("mont"), parca("ceket"), False),
        (parca("mont"), parca("mont", mevsimler=["bahar"]), False),
        (parca("ayakkabı", tarzlar=["spor"]), parca("ayakkabı", tarzlar=["şık"]), False),
    ],
)
def test_benzerlik(a, b, sonuc):
    assert benzer_mi(a, b) is benzer_mi(b, a) is sonuc


@pytest.mark.parametrize(
    ("a", "b", "sonuc"),
    [
        (parca("tişört", "kırmızı"), parca("pantolon", "siyah"), True),
        (parca("tişört", "kırmızı"), parca("pantolon", "mavi"), True),  # kot
        (parca("tişört", "kırmızı"), parca("pantolon", "yeşil"), False),
        (parca("tişört", "yeşil"), parca("şort", "yeşil+siyah"), True),
        (parca("gömlek", "beyaz", tarzlar=["iş"]), parca("pantolon", "mavi"), True),  # akşam yemeği
        (parca("tişört", "siyah", tarzlar=["spor"]), parca("pantolon", "siyah", tarzlar=["şık"]), False),
        (parca("tişört", "siyah", ["yaz"]), parca("pantolon", "siyah", ["kış"]), False),
    ],
)
def test_uyum(a, b, sonuc):
    assert uyar_mi(a, b) is uyar_mi(b, a) is sonuc


def test_23_sorulan_urun_dolaba_girmez(ben, gemini):
    ekle(ben, [ALT])
    ilk = yukle(ben, "ekran", aday=True).json()["id"]
    assert ben.get("/api/fotograflar/bekleyen").json() == []
    assert len(ben.get("/api/parcalar").json()) == 1
    normal = yukle(ben).json()["id"]
    once = len(list(ayar.FOTOGRAF_KLASORU.iterdir()))
    ikinci = yukle(ben, "ekran", aday=True).json()["id"]
    assert ben.get(f"/api/fotograflar/{ilk}").status_code == 404
    assert len(list(ayar.FOTOGRAF_KLASORU.iterdir())) == once  # eskisinin dosyası da gitti
    assert ben.get(f"/api/fotograflar/{normal}").status_code == 200
    assert ben.get(f"/api/fotograflar/{ikinci}").status_code == 200


def test_23_baskasinin_sorusu_silinmez(ben, hesap, gemini):
    benim = yukle(ben, "ekran", aday=True).json()["id"]
    yukle(hesap("baska@ornek.test"), "ekran", aday=True)
    assert ben.get(f"/api/fotograflar/{benim}").status_code == 200


def test_23_alinca_dolaba_eklenir_ama_giyilmis_sayilmaz(ben, gemini):
    f = yukle(ben, "ayna", kirpildi=True, aday=True).json()["id"]
    ben.post(f"/api/fotograflar/{f}/tani")
    y = ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [{**MONT, "oneri_no": 0}]})
    assert ben.get(f"/api/parcalar/{y.json()['parcalar'][0]}").json()["giyme_sayisi"] == 0
    yukle(ben, "ekran", aday=True)
    assert ben.get(f"/api/fotograflar/{f}").status_code == 200  # artık dolabın fotoğrafı, silinmez


def test_24_yalnizca_kendi_dolabina_bakar(ben, hesap, gemini, sunucu):
    ekle(hesap("baska@ornek.test"), [MONT])
    y = ben.post("/api/alayim", json=MONT)
    assert y.status_code == 409 and "Dolabın boş" in y.json()["detail"]
    ekle(ben, [ALT, AYAKKABI, UST])
    assert sor(ben, MONT)["benzerler"] == []
    assert sunucu.post("/api/alayim", json=MONT).status_code == 401


def test_turu_belirsiz_parca(ben, gemini):
    ekle(ben, [ALT])
    assert ben.post("/api/alayim", json=parca("diğer")).status_code == 422
