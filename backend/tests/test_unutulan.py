"""KABUL.md 33-35: "Unutulan parçalar"."""

from datetime import date, timedelta
from itertools import combinations

import pytest

from app import unutulan
from app.hava import HavaHatasi, havaci
from app.kombin import MEVSIM, TARZLAR, _baska_kombin_var, _yalniz_onunla, ele, kontrol, yerleri
from app.main import app
from app.unutulan import giyilebilir_gun
from app.veritabani import havuz

from .conftest import ekle
from .test_kombin import HEP, TEMEL, bugun, iste, kirlet, parca

BUGUN = date(2026, 1, 20)


@pytest.fixture(autouse=True)
def kis_gunu(monkeypatch):
    monkeypatch.setattr(unutulan, "bugun", lambda: BUGUN)
    monkeypatch.setattr("app.kombin.bugun", lambda: BUGUN)


def ekli(parca_id, gun_once, giyme_once=None):
    with havuz.connection() as b:
        b.execute(
            "UPDATE parca SET olusturuldu = %s WHERE id = %s", (BUGUN - timedelta(days=gun_once), parca_id)
        )
        if giyme_once is not None:
            b.execute(
                "INSERT INTO giyme (parca_id, gun) VALUES (%s, %s)",
                (parca_id, BUGUN - timedelta(days=giyme_once)),
            )


def liste(c):
    y = c.get("/api/unutulan")
    assert y.status_code == 200, y.text
    return [p["id"] for p in y.json()]


def test_33_uzun_suredir_giyilmeyen_cikar_en_eskisi_basta(ben, kombin):
    yeni, hic, eski, sik = ekle(ben, [parca("sweatshirt"), parca("gömlek"), parca("polo"), parca("tişört")])
    ekli(yeni, 29)
    ekli(hic, 30)
    ekli(eski, 100, giyme_once=60)
    ekli(sik, 100, giyme_once=5)
    assert liste(ben) == [eski, hic]
    ilk, ikinci = ben.get("/api/unutulan").json()
    assert ilk["son_giyme"] == str(BUGUN - timedelta(days=60)) and ikinci["son_giyme"] is None


def test_33_mevsimi_disindaki_gunler_sayilmaz():
    ekim, kasim = date(2026, 10, 1), date(2026, 11, 10)
    assert (
        giyilebilir_gun(parca("mont", mevsimler=["kış"]), date(2026, 3, 31), kasim) == 10
    )  # yazın mont giyilmedi diye unutulmaz
    # Üç mevsimlik ceket de sıcakta önerilmez, yaz günleri sayılmaz.
    assert giyilebilir_gun(parca("ceket", mevsimler=HEP), date(2026, 5, 31), ekim) == 1
    assert giyilebilir_gun(parca("şort", mevsimler=["yaz"]), date(2026, 9, 20), ekim) == 10
    assert giyilebilir_gun(parca("tişört", mevsimler=HEP), date(2020, 1, 1), kasim) == 366
    assert giyilebilir_gun(parca("diğer", mevsimler=HEP), date(2020, 1, 1), kasim) == 0


def test_33_bugun_giyilemeyecek_ve_kirli_parca_hatirlatilmaz(ben, kombin):
    yazlik, kirli, ne = p = ekle(ben, [parca("şort", mevsimler=["yaz"]), parca("mont"), parca("diğer")])
    for n in p:
        ekli(n, 300)
    kirlet(ben, kirli)
    assert liste(ben) == []
    kombin.derece = 30  # mont sıcakta giyilmez
    kirlet(ben, kirli, kirli=False)
    assert liste(ben) == [yazlik]


def test_33_hava_alinamazsa_aya_bakar(ben, kombin):
    def yok():
        raise HavaHatasi

    app.dependency_overrides[havaci] = lambda: yok
    (mont,) = ekle(ben, [parca("mont", mevsimler=["kış"])])
    ekli(mont, 40)
    assert liste(ben) == [mont]


def test_33_baskasinin_parcasi_gorunmez(ben, hesap, kombin):
    (n,) = ekle(ben, [parca("mont")])
    ekli(n, 90)
    assert liste(hesap("o@ornek.test")) == []


def test_34_secilen_parca_mutlaka_olur(ben, kombin):
    ust, alt, ayakkabi, mont, gomlek, elbise = ekle(ben, [*TEMEL, parca("elbise")])
    kombin.cevaplar = [[gomlek, alt, ayakkabi, mont]]
    y = iste(ben, parca=gomlek)
    assert y.status_code == 200 and gomlek in [p["id"] for p in y.json()["parcalar"]]
    metin, numaralar = kombin.sorular[-1]
    assert numaralar == [alt, ayakkabi, mont, gomlek]  # yerini tutacak üst ve elbise sorulmaz
    assert f"{gomlek} numaralı parça mutlaka olsun" in metin
    kombin.cevaplar = [[elbise, ayakkabi, mont]]
    assert iste(ben, parca=elbise).status_code == 200
    assert kombin.sorular[-1][1] == [ayakkabi, mont, elbise]


def test_34_istege_bagli_parca_unutulursa_yeniden_sorulur(ben, kombin):
    *temel, _, sapka = ekle(ben, [*TEMEL, parca("şapka")])
    kombin.cevaplar = [temel, [*temel, sapka]]
    y = iste(ben, parca=sapka).json()
    assert sapka in [p["id"] for p in y["parcalar"]]
    assert f"{sapka} numaralı parça mutlaka olmalı" in kombin.sorular[-1][0]


def test_34_baska_tarzdan_secilen_parca_kusur_gibi_yazilmaz(ben, kombin):
    spor, *_ = p = ekle(ben, [parca("tişört", tarzlar=["spor"]), *TEMEL[1:4]])
    kombin.cevaplar = [p]
    assert iste(ben, parca=spor).json()["notlar"] == []


def test_34_uygun_olmayan_parca(ben, hesap, kombin):
    spor, yazlik, mont, *_ = ekle(
        ben, [parca("tişört", tarzlar=["spor"]), parca("şort", mevsimler=["yaz"]), *TEMEL[1:4]]
    )
    y = iste(ben, "iş görüşmesi", parca=spor)
    assert y.status_code == 409 and "Şunları seçebilirsin: okul, yürüyüş." in y.json()["detail"]
    assert "havaya uygun değil" in iste(ben, parca=yazlik).json()["detail"]
    kirlet(ben, spor)
    assert "kirlide" in iste(ben, parca=spor).json()["detail"]
    assert iste(hesap("o@ornek.test"), parca=mont).status_code == 404
    assert not kombin.sorular and bugun(ben) == []


def test_34_yerler_kombin_kurallariyla_ayni():
    """`yerleri` "olur" diyorsa `ele` parçayı gerçekten seçiyor, "olmaz" diyorsa seçmiyor."""
    for tur in ("gömlek", "etek", "elbise", "ayakkabı", "ceket", "şapka"):
        for tarz in ("günlük", "spor", "iş", "şık"):
            for sinif, mevsim in MEVSIM.items():
                p = {**parca(tur, mevsimler=[mevsim], tarzlar=[tarz]), "id": 1, "dun": False}
                for yer in TARZLAR:
                    secilen = {x["id"] for x in ele(_yalniz_onunla([p], p), sinif, yer)[0]}
                    assert (yer in yerleri(p, sinif)) == (1 in secilen), (tur, tarz, sinif, yer)


def test_35_giyince_listeden_cikar(ben, kombin):
    p = ekle(ben, TEMEL)
    for n in p:
        ekli(n, 90)
    assert set(liste(ben)) == set(p)
    kombin.cevaplar = [p[:4]]
    k = iste(ben, parca=p[0]).json()["id"]
    ben.post(f"/api/kombinler/{k}/giydim")
    assert liste(ben) == [p[4]]
    with havuz.connection() as b:
        assert {s["gun"] for s in b.execute("SELECT gun FROM giyme")} == {BUGUN}
    ben.delete(f"/api/kombinler/{k}/giydim")
    assert set(liste(ben)) == set(p)


def test_33_sira_tarihe_gore(ben, kombin):
    kislik, hep = ekle(ben, [parca("sweatshirt", mevsimler=["kış"]), parca("gömlek", mevsimler=HEP)])
    ekli(kislik, 300)  # giyilebileceği gün daha az ama daha uzun süredir bekliyor
    ekli(hep, 290)
    assert liste(ben) == [kislik, hep]


def test_34_baska_parcayla_kurulan_kombin_oncekini_gizlemez(ben, kombin):
    ust, alt, ayakkabi, mont, gomlek = ekle(ben, TEMEL)
    ilk, ikinci = [gomlek, alt, ayakkabi, mont], [ust, alt, ayakkabi, mont]
    kombin.cevaplar = [ilk]
    a = iste(ben, parca=gomlek).json()["id"]
    kombin.cevaplar = [ikinci]
    b = iste(ben, parca=ust).json()["id"]

    def gorunen(n):
        return [k["id"] for k in ben.get("/api/kombinler/bugun", params={"parca": n}).json()]

    assert (gorunen(gomlek), gorunen(ust)) == ([a], [b])
    ben.post(f"/api/kombinler/{b}/giydim")
    ben.post(f"/api/kombinler/{a}/giydim")
    ben.delete(f"/api/kombinler/{a}/giydim")
    assert gorunen(gomlek) == [a]  # "Geri al" sonrası öbür giyilen kombin araya girmez


def test_34_baska_kombin_kalmadiysa_asistana_sorulmaz(ben, kombin):
    ust, alt, ayakkabi, mont, gomlek = ekle(ben, TEMEL)
    kombin.cevaplar = [[gomlek, alt, ayakkabi, mont]]
    iste(ben, parca=gomlek)
    soru = len(kombin.sorular)
    y = iste(ben, parca=gomlek)
    assert y.status_code == 409 and "Bu parçayla bugün okul için başka kombin çıkmadı" in y.json()["detail"]
    assert len(kombin.sorular) == soru
    kombin.cevaplar = [[ust, alt, ayakkabi, mont]]
    assert iste(ben).status_code == 200  # parça seçilmezse başka kombin var


def test_34_kombin_sayisi_kurallarla_ayni():
    """`_baska_kombin_var` sayısı, `kontrol`den geçen bütün kombinlerin sayısıyla aynı."""
    roller = ["üst", "üst", "alt", "elbise", "ayakkabı", "ayakkabı", "katman", "katman", "şapka"]
    for hava in ("soğuk", "ılık"):
        for zorunlu in (None, 1, 3, 4, 5, 7, 9):
            uygun = [{"id": n, "rol": r} for n, r in enumerate(roller, 1)]
            if zorunlu:
                rol = roller[zorunlu - 1]
                cikan = {
                    "üst": {"üst", "elbise"},
                    "alt": {"alt", "elbise"},
                    "elbise": {"elbise", "üst", "alt"},
                }
                uygun = [p for p in uygun if p["id"] == zorunlu or p["rol"] not in cikan.get(rol, {rol})]
            numaralar = [p["id"] for p in uygun]
            hepsi = [
                set(k)
                for n in range(2, 6)
                for k in combinations(numaralar, n)
                if not kontrol(list(k), uygun, hava, zorunlu)
            ]
            assert hepsi and not _baska_kombin_var(uygun, hava, hepsi, zorunlu)
            assert _baska_kombin_var(uygun, hava, hepsi[1:], zorunlu)


def test_34_uygun_yerler_bastan_soylenir(ben, hesap, kombin):
    def yerler(n, c=ben, **p):
        return c.get(f"/api/kombinler/yerler/{n}", params=p)

    ust, alt, ayakkabi, mont, gomlek, sort, ceket = ekle(
        ben, [*TEMEL, parca("şort", mevsimler=["yaz"]), parca("ceket", tarzlar=["iş"])]
    )
    y = yerler(gomlek).json()
    assert "okul" in y["yerler"] and "iş görüşmesi" not in y["yerler"] and y["neden"] is None
    assert "havaya uygun değil" in yerler(sort).json()["neden"]
    y = yerler(ceket, hava="ılık").json()  # tarzı yalnızca iş görüşmesine uyuyor, yanına giyecek yok
    assert y["yerler"] == [] and "yanına" in y["neden"]
    kirlet(ben, gomlek)
    assert "kirlide" in yerler(gomlek).json()["neden"]
    assert yerler(ust, hesap("o@ornek.test")).status_code == 404
    assert not kombin.sorular
