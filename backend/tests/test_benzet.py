"""KABUL.md 41-44: "Bu kombini bende kur"."""

import pytest

from app import ayar
from app.benzet import acikla, renk_farki, uzaklik
from app.gemini import Yerler
from app.gemini import yer_bulucu as yer_bulucu_bagi
from app.kesim import kesici
from app.main import app
from app.veritabani import havuz

from .conftest import ekle, yukle

HEP = ["yaz", "bahar", "kış"]
YAZLIK = [("tişört", "beyaz"), ("şort", "mavi")]


def parca(tur, renk="siyah", mevsimler=HEP, tarzlar=("günlük",)):
    return {"tur": tur, "renkler": renk.split("+"), "mevsimler": list(mevsimler), "tarzlar": list(tarzlar)}


def sor(c, *parcalar, **ek):
    y = c.post("/api/benzet", json={"parcalar": parcalar, **ek})
    assert y.status_code == 200, y.text
    return y.json()


def kombini(y):
    return [p["id"] for p in y["kombin"]]


@pytest.mark.parametrize(
    ("aranan", "yakin", "uzak"),
    [
        (parca("mont", "siyah"), parca("mont", "lacivert"), parca("mont", "kırmızı")),
        (parca("tişört", "beyaz"), parca("tişört", "krem"), parca("tişört", "gri")),
        (parca("tişört", "beyaz"), parca("gömlek", "beyaz"), parca("tişört", "pembe")),
        (parca("tişört", "beyaz"), parca("polo", "beyaz"), parca("sweatshirt", "beyaz")),
        (parca("pantolon", "mavi"), parca("pantolon", "siyah"), parca("şort", "mavi")),
        (parca("pantolon", "mavi"), parca("pantolon", "siyah"), parca("pantolon", "kahverengi")),
        (parca("pantolon", "mavi"), parca("pantolon", "lacivert"), parca("eşofman", "mavi")),
        (
            parca("ayakkabı", "siyah", tarzlar=["iş"]),
            parca("ayakkabı", "siyah", tarzlar=["iş"]),
            parca("ayakkabı"),
        ),
        (parca("tişört", "siyah"), parca("tişört", "siyah+sarı"), parca("tişört", "sarı")),
    ],
)
def test_41_yakinlik(aranan, yakin, uzak):
    assert uzaklik(aranan, yakin, "bahar") < uzaklik(aranan, uzak, "bahar")
    assert renk_farki(aranan, yakin) == renk_farki(yakin, aranan)


def test_41_farki_dogru_yazar():
    siyah = parca("mont", "siyah", ["kış"])
    assert acikla(siyah, siyah) == "Türü ve rengi aynı."
    assert acikla(siyah, parca("mont", "lacivert", ["kış"])) == "Türü aynı, rengi yakın."
    assert acikla(siyah, parca("mont", "siyah+sarı", ["kış"])) == "Türü aynı, rengi kısmen aynı."
    assert acikla(parca("gömlek", "açık mavi"), parca("gömlek", "lacivert")) == "Rengi farklı."
    assert acikla(siyah, parca("ceket", "lacivert", ["kış"])) == "Türü farklı, rengi yakın."
    assert acikla(siyah, parca("ceket", "sarı", ["yaz"], ["iş"])) == "Türü, rengi, tarzı ve mevsimi farklı."


def test_41_her_parcanin_en_yakini(ben, gemini):
    dolap = [
        parca("sweatshirt", "gri"),
        parca("tişört", "beyaz"),
        parca("pantolon", "mavi"),
        parca("ayakkabı"),
    ]
    _, tisort, kot, ayakkabi = ekle(ben, dolap)
    y = sor(ben, parca("ayakkabı", "beyaz"), parca("polo", "beyaz"), parca("pantolon", "lacivert"))
    assert kombini(y) == [tisort, kot, ayakkabi]  # yukarıdan aşağı
    assert [p["bulunan"]["id"] for p in y["parcalar"]] == [ayakkabi, tisort, kot]
    assert y["parcalar"][1]["notlar"] == ["Sende: beyaz tişört.", "Türü farklı."]
    assert (y["eksik"], y["eklenen"], y["mevsimler"]) == ([], [], HEP)


def test_41_parcalar_ayni_mevsimde_giyilir(ben, gemini):
    """Tek tek en yakını alınsaydı kışlık mont yazlık şortla eşleşirdi."""
    dolap = [
        parca("tişört", "beyaz", ["yaz"]), parca("sweatshirt", "beyaz", ["kış"]),
        parca("şort", "mavi", ["yaz"]), parca("pantolon", "mavi", ["kış"]),
        parca("mont", "siyah", ["kış"]), parca("ayakkabı"),
    ]  # fmt: skip
    _, kazak, _, kot, mont, ayakkabi = ekle(ben, dolap)
    y = sor(
        ben,
        parca("mont", "siyah", ["kış"]),
        parca("tişört", "beyaz"),
        parca("pantolon", "mavi"),
        parca("ayakkabı"),
    )
    assert kombini(y) == [mont, kazak, kot, ayakkabi] and y["mevsimler"] == ["kış"]
    neden = "Daha yakını beyaz tişört var ama öbür parçalarla aynı mevsimde giyilmiyor."
    assert y["parcalar"][1]["notlar"][-1] == neden


def test_42_mevsimi_uymayana_yok_denmez(ben, gemini):
    yazlik = [parca(t, r, ["yaz"]) for t, r in YAZLIK]
    ekle(ben, [*yazlik, parca("mont", "siyah", ["kış"]), parca("ayakkabı")])
    y = sor(ben, parca("mont", "siyah", ["kış"]), *yazlik, parca("ayakkabı"))
    assert y["mevsimler"] == ["yaz"] and y["parcalar"][0]["bulunan"] is None
    assert y["parcalar"][0]["notlar"] == [
        "Dolabında bu kombine uyan temiz ceket ya da mont bulamadım.",
        "Dolabında siyah mont var ama öbür parçalarla aynı mevsimde giyilmiyor.",
    ]


def test_42_sapka_ugruna_ayakkabisiz_kalinmaz(ben, gemini):
    dolap = [
        parca("şapka", mevsimler=["yaz"]), parca("tişört", mevsimler=["yaz", "bahar"]),
        parca("pantolon"), parca("ayakkabı", mevsimler=["bahar", "kış"]),
    ]  # fmt: skip
    _, *gerekli = ekle(ben, dolap)
    yaz = [parca(t, mevsimler=["yaz"]) for t in ("şapka", "tişört")]
    y = sor(ben, *yaz, *(parca(t, mevsimler=["yaz", "bahar"]) for t in ("pantolon", "ayakkabı")))
    assert kombini(y) == gerekli and y["eksik"] == []


def test_42_eklenenler_birbirine_uyar(ben, gemini):
    dolap = [parca("mont"), parca("ayakkabı"), parca("sweatshirt", "kırmızı"), parca("sweatshirt", "gri")]
    mont, ayakkabi, kirmizi, gri, yesil = ekle(ben, [*dolap, parca("pantolon", "yeşil")])
    with havuz.connection() as b:
        b.execute("INSERT INTO giyme (parca_id, gun) VALUES (%s, current_date)", (kirmizi,))
    assert kombini(sor(ben, parca("mont"), parca("ayakkabı"))) == [mont, gri, yesil, ayakkabi]


def test_42_gorselde_olmayan_ayakkabi_eklenir(ben, gemini):
    dolap = [
        parca("tişört"),
        parca("pantolon"),
        parca("ayakkabı", "beyaz"),
        parca("ayakkabı", "siyah", tarzlar=["şık"]),
    ]
    ust, alt, spor, _ = ekle(ben, dolap)
    y = sor(ben, parca("tişört"), parca("pantolon"))
    assert kombini(y) == [ust, alt, spor] and y["eklenen"] == ["beyaz ayakkabı"]


def test_42_karsiligi_olmayan_soylenir(ben, gemini):
    ekle(ben, [parca("tişört"), parca("pantolon")])
    y = sor(ben, parca("tişört"), parca("pantolon"), parca("ayakkabı"), parca("şapka"))
    assert y["eksik"] == ["ayakkabı"]  # şapkasız kombin olur, ayakkabısız olmaz
    assert [bool(p["bulunan"]) for p in y["parcalar"]] == [True, True, False, False]
    y = sor(ben, parca("elbise"))
    assert (y["eksik"], y["kombin"]) == (["elbise", "ayakkabı"], [])


def test_42_kirlideki_secilmez_ama_soylenir(ben, gemini):
    siyah, lacivert, *_ = ekle(ben, [parca("mont"), parca("mont", "lacivert"), parca("ayakkabı")])
    ben.put(f"/api/parcalar/{siyah}/kirli", json={"kirli": True})
    p = sor(ben, parca("mont"))["parcalar"][0]
    assert (p["bulunan"]["id"], p["notlar"][-1]) == (lacivert, "Daha yakını kirlide: siyah mont.")
    assert len(sor(ben, parca("mont", "lacivert"))["parcalar"][0]["notlar"]) == 2
    ben.put(f"/api/parcalar/{lacivert}/kirli", json={"kirli": True})
    p = sor(ben, parca("mont"))["parcalar"][0]
    assert (p["bulunan"], p["notlar"][-1]) == (None, "Kirlide olan var: siyah mont.")


def test_43_her_gorevden_bir_parca_secilir(ben, gemini):
    ekle(ben, [parca("tişört"), parca("gömlek"), parca("pantolon"), parca("ayakkabı"), parca("elbise")])
    hedef = [parca("gömlek"), parca("tişört"), parca("diğer"), parca("elbise"), parca("pantolon")]

    def secili(**ek):
        return [i for i, p in enumerate(sor(ben, *hedef, **ek)["parcalar"]) if p["secili"]]

    assert secili() == [0, 4]
    notlar = [p["notlar"] for p in sor(ben, *hedef)["parcalar"]]
    assert notlar[1] == ["Seçersen şunun yerine geçer: siyah gömlek."]
    assert notlar[2] == ["Ne olduğunu bilmediğim için kombine koymadım."]
    assert notlar[3] == ["Seçersen şunun yerine geçer: siyah gömlek, siyah pantolon."]
    assert secili(secili=[0, 4], ekle=1) == [1, 4]
    assert secili(secili=[1, 4], ekle=3) == [3]  # elbise üstün ve altın yerini tutar
    assert secili(secili=[1, 4], ekle=2) == [1, 4]  # ne olduğu bilinmeyen parça konmaz
    assert secili(secili=[]) == []
    for yanlis in ([0, 1], [2], [9], [-1]):
        y = ben.post("/api/benzet", json={"parcalar": hedef, "secili": yanlis})
        assert y.status_code == 422 and isinstance(y.json()["detail"], str)


def test_44_yalniz_kendi_dolabi_ve_gemini_ye_sorulmaz(ben, hesap, gemini):
    ekle(ben, [parca("tişört"), parca("pantolon"), parca("ayakkabı")])
    once = len(gemini.gelen)
    baska = hesap("baska@ornek.test")
    assert baska.post("/api/benzet", json={"parcalar": [parca("tişört")]}).status_code == 409
    sor(ben, parca("tişört"))
    assert len(gemini.gelen) == once


def test_44_gorsel_dolaba_girmez(ben, gemini):
    ilk = yukle(ben, "ekran", aday=True).json()["id"]
    assert ben.post(f"/api/fotograflar/{ilk}/tani").json()["parcalar"]
    assert ben.get("/api/parcalar").json() == [] and ben.get("/api/fotograflar/bekleyen").json() == []
    yukle(ben, "ekran", aday=True)
    assert ben.get(f"/api/fotograflar/{ilk}").status_code == 404
    assert len(list(ayar.FOTOGRAF_KLASORU.glob("*.jpg"))) >= 1


def test_44_figur_kaydedilmeden_gelir(ben, hesap, gemini):
    yer = {"engeller": []}
    app.dependency_overrides[yer_bulucu_bagi] = lambda: (
        lambda _, adlar: Yerler.model_validate(
            {**yer, "parcalar": [{"no": n, "kutu": [0, 0, 900, 900], "noktalar": []} for n in adlar]}
        )
    )
    app.dependency_overrides[kesici] = lambda: (
        lambda resim, y: {p.no: resim.resize((200, 260)).convert("RGBA") for p in y.parcalar}
    )
    idler = ekle(ben, [parca("tişört"), parca("pantolon"), parca("ayakkabı")])
    adres = "/api/benzet/gorsel?" + "&".join(f"parca={n}" for n in idler)
    y = ben.get(adres)
    assert y.status_code == 200 and y.headers["content-type"] == "image/webp"
    assert hesap("baska@ornek.test").get(adres).status_code == 404
    assert ben.get("/api/benzet/gorsel").status_code == 422
    with havuz.connection() as b:
        assert b.execute("SELECT count(*) AS n FROM kombin").fetchone()["n"] == 0
