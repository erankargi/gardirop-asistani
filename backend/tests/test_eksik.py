"""KABUL.md 25-28: "Dolabımda ne eksik?"."""

from app.alayim import karar_ver
from app.eksik import KATALOG, bul
from app.kiyafet import Ozellikler

from .conftest import ekle
from .test_alayim import HEP, parca

IS = ["günlük", "iş"]
# Her yere ve mevsime yeten küçük bir dolap: 2 üst, 3 alt, 1 ayakkabı, 1 mont
TAM = [
    parca("gömlek", "beyaz", HEP, IS),
    parca("uzun kollu", "gri", HEP, IS),
    parca("pantolon", "siyah", HEP, IS),
    parca("pantolon", "mavi", HEP),
    parca("eşofman", "gri", HEP),
    parca("ayakkabı", "siyah", HEP, IS),
    parca("mont", "siyah", ["kış"]),
]


def dolap(parcalar):
    ek = {"fotograf_id": 1, "giyme_sayisi": 0, "son_ay": 0, "yeni": True}
    return [{**p, **ek, "id": i} for i, p in enumerate(parcalar, 1)]


def olmadan(*turler):
    return [p for p in TAM if p["tur"] not in turler]


def test_25_eksik_parcayi_nedeni_ve_ornegiyle_soyler(ben):
    ekle(ben, [parca("tişört", "beyaz", HEP), *olmadan("gömlek", "uzun kollu")])
    y = ben.get("/api/eksik").json()
    assert y["sonuc"] == "al" and y["oneri"]["ad"] == "gömlek"
    assert "Yazın, baharda ve kışın iş görüşmesi için hiç kombinin yok." in y["nedenler"]
    assert y["ornek"]["baslik"] == "Yazın iş görüşmesi için örnek"
    assert [(p["tur"], p["renkler"]) for p in y["ornek"]["parcalar"]] == [
        ("pantolon", ["siyah"]),
        ("ayakkabı", ["siyah"]),
    ]


def test_25_kislik_katman_yoksa_mont():
    y = bul(dolap(olmadan("mont")))
    assert y["oneri"]["ad"] == "mont" and "Kışın üstüne giyecek" in y["nedenler"][0]
    assert len(y["ornek"]["parcalar"]) == 3


def test_25_yazlik_ust_yoksa_tisort_onerir():
    """Gömlek, zaten yeten kışa da uyduğu için öne geçmemeli."""
    kislik = [parca("sweatshirt", k, ["bahar", "kış"]) for k in ("siyah", "gri", "lacivert")]
    diger = [p for p in TAM if p["tur"] not in ("gömlek", "uzun kollu")]
    y = bul(dolap([*kislik, *[{**p, "tarzlar": ["günlük"]} for p in diger]]))
    assert y["oneri"]["ad"] == "tişört"
    assert "Bu parçayla 3 kombin kurabilirsin." in y["nedenler"]


def test_25_mevsimi_eksik_girilmis_parcayi_hatirlatir():
    d = [p if p["tur"] not in ("gömlek", "uzun kollu") else {**p, "mevsimler": ["bahar", "kış"]} for p in TAM]
    y = bul(dolap([*d, parca("tişört", "beyaz", HEP), parca("tişört", "gri", HEP)]))
    assert y["oneri"]["ad"] == "gömlek" and "beyaz" not in y["oneri"]["renkler"]
    assert y["nedenler"] == [
        "Yazın iş görüşmesi için hiç kombinin yok.",
        "Bu parçayla 1 kombin kurabilirsin.",
        "Dolabında beyaz gömlek var. Yazın da giyiyorsan mevsimini düzelt.",
        "Yakında iş görüşmen yoksa almana gerek yok.",
    ]


def test_25_onerilen_parcaya_alayim_mi_al_der():
    """İki ekran birbirini yalanlamasın."""
    for eksik in ("mont", "ayakkabı", "pantolon", "eşofman"):  # sonuncuda siyah ayakkabı elenir
        d = dolap(olmadan(eksik))
        o = bul(d)["oneri"]
        tur = next(k[1] for k in KATALOG if k[0] == o["ad"])
        for renk in o["renkler"]:
            aday = {"tur": tur, "renkler": [renk], "mevsimler": o["mevsimler"], "tarzlar": o["tarzlar"]}
            assert karar_ver(aday, d)["karar"] == "al"


def test_26_az_eksik_sart_diye_sunulmaz():
    y = bul(dolap(olmadan("eşofman")))  # okul için 5 yerine 4 kombin
    assert y["baslik"].startswith("Şart değil") and "yalnızca 4 kombinin var" in y["nedenler"][0]


def test_26_gunluk_dolabi_tam_olana_is_kiyafeti_aldirmaz():
    y = bul(dolap([{**p, "tarzlar": ["günlük"]} for p in TAM]))
    assert (y["sonuc"], y["baslik"]) == ("alma", "Günlük dolabın yeterli")
    assert y["nedenler"] == [
        "Yazın, baharda ve kışın iş görüşmesi için giyecek üst, alt ve ayakkabı yok.",
        "Yakında iş görüşmen yoksa bir şey almana gerek yok.",
    ]


def test_26_yeterince_kombin_varsa_bir_sey_alma():
    y = bul(dolap(TAM))
    assert (y["sonuc"], y["oneri"]) == ("alma", None)


def test_26_onerilenleri_alinca_oneri_biter():
    d = dolap([parca("tişört", "beyaz", HEP), *olmadan("gömlek", "uzun kollu", "mont")])
    adlar = []
    while o := bul(d)["oneri"]:
        adlar.append(o["ad"])
        assert len(adlar) < 6, adlar
        tur = next(k[1] for k in KATALOG if k[0] == o["ad"])
        d += dolap([{"tur": tur, **{k: o[k] for k in ("mevsimler", "tarzlar")}, "renkler": o["renkler"][:1]}])
    assert bul(d)["sonuc"] == "alma"


def test_27_tek_parca_yetmiyorsa_neyin_eksik_oldugunu_yazar():
    y = bul(dolap([parca("tişört")]))
    assert y["sonuc"] == "yetmez"
    assert y["nedenler"] == [
        "Kombin kurmak için dolabında alt ve ayakkabı eksik.",
        "Kışın bir de mont gerekir.",
    ]
    kisa = [{**p, "mevsimler": ["kış"]} for p in olmadan("mont", "ayakkabı")]
    assert bul(dolap(kisa))["nedenler"][1] == "Kışın bir de mont gerekir."


def test_27_etek_ve_elbise_yalnizca_giyene_onerilir():
    d = [parca("ayakkabı", "siyah", HEP, IS), parca("mont", "siyah", ["kış"])]
    assert bul(dolap(d))["sonuc"] == "yetmez"
    # Elbisesi olana, ayakkabıyla tek başına yettiği için ikinci elbise önerilebilir.
    y = bul(dolap([*d, parca("elbise", "kırmızı", ["yaz"], ["şık"])]))
    assert y["oneri"]["ad"] == "elbise"


def test_28_yalnizca_kendi_dolabina_bakar(ben, hesap):
    ekle(ben, TAM)
    o = hesap("o@ornek.test")
    assert o.get("/api/eksik").status_code == 409
    ekle(o, [parca("tişört")])
    assert o.get("/api/eksik").json()["sonuc"] == "yetmez"


def test_katalogdaki_degerler_gecerli():
    for _, tur, renkler, mevsimler, tarzlar in KATALOG:
        for renk in renkler:
            Ozellikler(tur=tur, renkler=[renk], mevsimler=mevsimler, tarzlar=tarzlar)
