"""KABUL.md 36-40: "Haftalık plan"."""

from datetime import date, datetime, timedelta

import httpx
import pytest

from app import gemini as g
from app import hafta as modul
from app import hava as h
from app.gemini import KOTA, YOGUN, AsistanHatasi
from app.hava import HavaHatasi, hafta_havasi
from app.kombin import bugun as bugunun_tarihi
from app.main import app
from app.veritabani import havuz

from .conftest import ekle
from .test_kombin import TEMEL, bugun, iste, kirlet, parca

BOL = [*TEMEL, parca("tişört", "beyaz"), parca("pantolon", "bej")]


def gun(n):
    return str(bugunun_tarihi() + timedelta(days=n))


def planla(c, yerler, **ek):
    """`yerler`: {kaçıncı gün: yer}; None planı kaldırır."""
    return c.post("/api/hafta", json={"gunler": [{"gun": gun(n), "yer": y, **ek} for n, y in yerler.items()]})


def plan(c):
    """{kaçıncı gün: parça numaraları}"""
    y = c.get("/api/hafta")
    assert y.status_code == 200, y.text
    return {
        n: {p["id"] for p in g["kombin"]["parcalar"]}
        for n, g in enumerate(y.json()["gunler"], 1)
        if g["kombin"]
    }


def uyarilar(c, n):
    return " ".join(c.get("/api/hafta").json()["gunler"][n - 1]["uyarilar"])


@pytest.fixture
def dolap(ben, hafta):
    """üst, alt, ayakkabı, mont, 2. üst, 3. üst, 2. alt"""
    return ekle(ben, BOL)


def test_36_bes_gun_tek_istekle_kurulur_ve_kalir(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    cevap = [[u1, a1, ay, m], [u2, a2, ay, m], [u3, a1, ay, m], [u1, a2, ay, m], [u2, a1, ay, m]]
    hafta.cevaplar = [cevap]
    y = planla(ben, dict.fromkeys(range(1, 6), "okul"))
    assert y.status_code == 200 and y.json()["hatalar"] == {}
    assert plan(ben) == {n: set(c) for n, c in enumerate(cevap, 1)}
    assert len(hafta.sorular) == 1
    with havuz.connection() as b:
        assert b.execute("SELECT count(*) AS n FROM model_istegi WHERE amac = 'kombin'").fetchone()["n"] == 1
    metin, _ = hafta.sorular[0]
    assert "gun1: " in metin and "Katman zorunlu" in metin and "numaralarını kullan" in metin


def test_36_her_gunun_kendi_havasina_bakilir(ben, hafta):
    kislik, yazlik, alt, ayakkabi, mont = ekle(
        ben, [parca("sweatshirt", mevsimler=["kış"]), parca("tişört", mevsimler=["yaz"]), *TEMEL[1:4]]
    )
    hafta.dereceler = [8, 30, 8, 8, 8]
    hafta.cevaplar = [[[kislik, alt, ayakkabi, mont], [yazlik, alt, ayakkabi]]]
    assert planla(ben, {1: "okul", 2: "okul"}).json()["hatalar"] == {}
    soguk, sicak = hafta.sorular[0][1].values()
    assert kislik in soguk and yazlik not in soguk and yazlik in sicak and mont not in sicak


def test_36_yalnizca_onumuzdeki_bes_gun(ben, dolap, hafta):
    for n in (-1, 0, 6):
        assert planla(ben, {n: "okul"}).status_code == 409
    ayni = {"gunler": [{"gun": gun(1), "yer": "okul"}] * 2}
    assert ben.post("/api/hafta", json=ayni).status_code == 422
    assert not hafta.sorular


def test_36_baskasinin_plani_gorunmez(ben, hesap, dolap, hafta):
    hafta.cevaplar = [[dolap[:4]]]
    planla(ben, {1: "okul"})
    o = hesap("o@ornek.test")
    assert plan(o) == {}
    assert planla(o, {1: None}).status_code == 200
    assert 1 in plan(ben)


def test_37_kurala_uymayan_gun_yeniden_sorulur(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u2, a2, ay]], [[u2, a2, ay, m]]]  # ikinci gün montsuz
    assert planla(ben, {1: "okul", 2: "okul"}).json()["hatalar"] == {}
    assert plan(ben) == {1: {u1, a1, ay, m}, 2: {u2, a2, ay, m}}
    metin, gunler = hafta.sorular[1]
    assert len(gunler) == 1 and "hava soğuk, katman yok" in metin
    assert u1 not in gunler["gun1"] and a1 not in gunler["gun1"]  # komşu günde giyilen sorulmaz


def test_37_art_arda_ayni_ust_giyilmez(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u1, a2, ay, m]], [[u3, a2, ay, m]]]
    planla(ben, {1: "okul", 2: "okul"})
    assert plan(ben)[2] == {u3, a2, ay, m} and len(hafta.sorular) == 2


def test_37_baska_ust_yoksa_tekrar_edilir_ve_soylenir(ben, hafta):
    ust, alt, ayakkabi, mont = p = ekle(ben, TEMEL[:4])
    hafta.cevaplar = [[p, p]]
    assert planla(ben, {1: "okul", 2: "okul"}).json()["hatalar"] == {}
    assert len(hafta.sorular) == 1  # kaçınılamayacak tekrar için ikinci istek harcanmaz
    assert "Bir gün öncekiyle aynı: siyah sweatshirt, siyah pantolon." in uyarilar(ben, 2) and not uyarilar(
        ben, 1
    )


def test_37_ayni_kombin_haftada_iki_kez_olmaz(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    ilk, orta = [u1, a1, ay, m], [u2, a2, ay, m]
    hafta.cevaplar = [[ilk, orta, ilk], [[u3, a1, ay, m]]]
    planla(ben, dict.fromkeys((1, 2, 3), "okul"))
    assert plan(ben)[3] == {u3, a1, ay, m}
    assert "başka bir günün aynısı" in hafta.sorular[1][0]


def test_37_kucuk_dolapta_bosuna_yeniden_sorulmaz(ben, hafta):
    u1, a1, ay, m, u2, a2 = ekle(ben, [*TEMEL, parca("pantolon", "bej")])
    hafta.cevaplar = [[[u1, a1, ay, m], [u2, a2, ay, m], [u1, a2, ay, m]]]
    planla(ben, {1: "okul", 2: "okul", 4: "okul"})
    # Dünkü ve beğenilmeyen kombin dışında tek seçenek, 4. gününkinin aynısı.
    hafta.cevaplar = [[[u1, a2, ay, m]]]
    assert planla(ben, {1: "okul"}, yenile=True).json()["hatalar"] == {} and len(hafta.sorular) == 2
    assert plan(ben)[1] == plan(ben)[4]


def test_37_bugun_giyilen_yarin_sorulmaz(ben, dolap, hafta, kombin):
    u1, a1, ay, m, u2, u3, a2 = dolap
    kombin.cevaplar = [[u1, a1, ay, m]]
    ben.post(f"/api/kombinler/{iste(ben).json()['id']}/giydim")
    hafta.cevaplar = [[[u2, a2, ay, m]]]
    planla(ben, {1: "okul"})
    assert set(hafta.sorular[0][1]["gun1"]) == {ay, m, u2, u3, a2}


def test_37_ikinci_cevap_da_tekrar_ederse_kaydedilir_ve_soylenir(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    ilk, ikinci = [u1, a1, ay, m], [u2, a2, ay, m]
    hafta.cevaplar = [[ilk, ilk, ilk, ilk], [ikinci, ikinci, ikinci]]
    assert planla(ben, dict.fromkeys((1, 2, 3, 4), "okul")).json()["hatalar"] == {}
    assert len(hafta.sorular) == 2 and len(plan(ben)) == 4
    assert not uyarilar(ben, 2) and "Bir gün öncekiyle aynı" in uyarilar(ben, 3)
    assert "daha önce de var" in uyarilar(ben, 4)


def test_37_alt_ve_elbise_de_art_arda_gelmez(ben, hafta):
    u1, a1, ay, m, u2, a2, e1, e2 = ekle(
        ben, [*TEMEL, parca("pantolon", "bej"), parca("elbise"), parca("elbise", "mavi")]
    )
    hafta.cevaplar = [
        [[u1, a1, ay, m], [u2, a1, ay, m], [e1, ay, m], [e1, ay, m]],
        [[u2, a2, ay, m], [e2, ay, m]],
    ]
    planla(ben, dict.fromkeys((1, 2, 3, 4), "okul"))
    assert plan(ben)[2] == {u2, a2, ay, m} and plan(ben)[4] == {e2, ay, m}


def test_37_yeni_cevap_bozuksa_gecerli_eskisi_kalir(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u1, a2, ay, m]], [[u2, a2, ay]]]  # yenisi montsuz
    assert planla(ben, {1: "okul", 2: "okul"}).json()["hatalar"] == {}
    assert plan(ben)[2] == {u1, a2, ay, m}


def test_37_plandan_sonra_bugun_giyilen_soylenir(ben, dolap, hafta, kombin):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m]]]
    planla(ben, {1: "okul"})
    kombin.cevaplar = [[u1, a2, ay, m]]
    iste(ben)
    assert "Bir gün öncekiyle aynı: siyah sweatshirt." in uyarilar(ben, 1)
    hafta.cevaplar = [[[u2, a1, ay, m]]]  # henüz giyilmedi ama bugünün kombini belli
    planla(ben, {1: "okul"}, yenile=True)
    assert u1 not in hafta.sorular[-1][1]["gun1"]


def test_38_kurulamayan_gun_oburlerini_bozmaz(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.dereceler = [8, 30, 8, 8, 8]
    hafta.cevaplar = [[[u1, a1, ay, m], None], [None]]
    y = planla(ben, {1: "okul", 2: "okul", 3: "iş görüşmesi"}).json()
    assert set(y["hatalar"]) == {gun(2), gun(3)}
    assert "Tekrar dene" in y["hatalar"][gun(2)] and "uygun" in y["hatalar"][gun(3)]
    assert plan(ben) == {1: {u1, a1, ay, m}}


def test_38_asistan_calismazsa_eski_plan_durur(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u2, a2, ay, m]]]
    planla(ben, {1: "okul", 2: "okul"})
    onceki = plan(ben)
    hafta.cevaplar = [AsistanHatasi(KOTA, "HTTP 429")]
    y = ben.post(
        "/api/hafta",
        json={"gunler": [{"gun": gun(1), "yer": None}, {"gun": gun(2), "yer": "yürüyüş"}]},
    )
    assert y.status_code == 503 and y.json()["detail"] == KOTA
    assert plan(ben) == onceki


def test_38_ikinci_istek_olmazsa_saglam_gunler_kaydedilir(ben, dolap, hafta):
    u1, a1, ay, m, *_ = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u1]], AsistanHatasi(KOTA, "HTTP 429")]
    y = planla(ben, {1: "okul", 3: "okul"}).json()
    assert list(y["hatalar"]) == [gun(3)] and list(plan(ben)) == [1]


def test_38_hava_alinamazsa(ben, dolap, hafta):
    hafta.cevaplar = [[dolap[:4]]]
    planla(ben, {1: "okul"})

    def yok():
        raise HavaHatasi

    app.dependency_overrides[hafta_havasi] = lambda: yok
    assert planla(ben, {2: "okul"}).status_code == 502
    assert list(plan(ben)) == [1]  # plan yine görünür
    assert ben.get("/api/hafta").json()["gunler"][0]["hava"] is None
    assert planla(ben, {1: None}).status_code == 200 and plan(ben) == {}  # kaldırmak için hava gerekmez


def test_38_dusunurken_kirlenen_parca_yalnizca_o_gunu_bozar(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap

    def kur(metin, gunler):
        kirlet(ben, u2)
        return hafta(metin, gunler)

    app.dependency_overrides[g.hafta_kombinci] = lambda: kur
    hafta.cevaplar = [[[u1, a1, ay, m], [u2, a2, ay, m]]]
    y = planla(ben, {1: "okul", 2: "okul"}).json()
    assert "değişti" in y["hatalar"][gun(2)] and list(plan(ben)) == [1]


def test_38_bozuk_gelen_gun_atlanir(monkeypatch):
    metin = '{"gun1": {"parcalar": ["1", "2"], "neden": "Uyumlu."}, "gun2": {"parcalar": ["1"], "neden": ""}}'
    govde = {"steps": [{"type": "model_output", "content": [{"type": "text", "text": metin}]}]}
    monkeypatch.setattr(g.ayar, "GEMINI_ANAHTARI", "deneme")
    monkeypatch.setattr(g.httpx, "post", lambda *a, **k: httpx.Response(200, json=govde))
    cevap = g.hafta_kur("soru", {"gun1": [1, 2], "gun2": [1]})
    assert list(cevap) == ["gun1"] and cevap["gun1"].parcalar == [1, 2]


def test_39_yalnizca_degisen_gun_sorulur(ben, dolap, hafta):
    u1, a1, ay, m, u2, u3, a2 = dolap
    hafta.cevaplar = [[[u1, a1, ay, m], [u2, a2, ay, m], [u3, a1, ay, m]]]
    planla(ben, dict.fromkeys((1, 2, 3), "okul"))
    assert planla(ben, {1: "okul"}).status_code == 200 and len(hafta.sorular) == 1  # değişen yok

    hafta.cevaplar = [[[u2, a1, ay, m]]]
    planla(ben, {2: "okul"}, yenile=True)
    assert plan(ben) == {1: {u1, a1, ay, m}, 2: {u2, a1, ay, m}, 3: {u3, a1, ay, m}}
    # Komşu günlerin üstleri sorulmaz. Alt tekrar edebilir: iki gününkinden farklı tek kombin beğenilmedi.
    assert len(hafta.sorular) == 2 and set(hafta.sorular[1][1]["gun1"]) == {u2, a1, a2, ay, m}

    planla(ben, {2: None})
    assert sorted(plan(ben)) == [1, 3]
    hafta.cevaplar = [[[u2, a2, ay, m]]]  # kaldırılan gün yeniden istenince aynı kombin de olur
    assert planla(ben, {2: "okul"}).json()["hatalar"] == {}


def test_39_baska_kombin_kalmadiysa_sorulmaz(ben, hafta):
    p = ekle(ben, TEMEL[:4])
    hafta.cevaplar = [[p]]
    planla(ben, {1: "okul"})
    y = planla(ben, {1: "okul"}, yenile=True).json()
    assert "başka bir kombin çıkmadı" in y["hatalar"][gun(1)] and len(hafta.sorular) == 1
    assert plan(ben) == {1: set(p)}


def test_39_sonradan_degisen_soylenir(ben, dolap, hafta):
    u1, a1, ay, m, *_ = dolap
    hafta.cevaplar = [[[u1, a1, ay, m]]]
    planla(ben, {1: "okul"})
    assert uyarilar(ben, 1) == ""
    ben.delete(f"/api/parcalar/{m}")  # montsuz da giyilebilir görünür, yine de söylenir
    assert "silindi" in uyarilar(ben, 1)
    kirlet(ben, u1)
    hafta.dereceler = [18] * 5
    assert "Kirlide: siyah sweatshirt." in uyarilar(ben, 1) and "Tahmin değişti" in uyarilar(ben, 1)
    ben.delete(f"/api/parcalar/{u1}")
    assert "silindi" in uyarilar(ben, 1)


def test_40_gunu_gelince_bugun_ekraninda_cikar(ben, dolap, hafta, monkeypatch):
    hafta.cevaplar = [[dolap[:4]]]
    planla(ben, {1: "okul"})
    assert bugun(ben) == []
    ertesi_gun(monkeypatch)
    (k,) = bugun(ben)
    assert {p["id"] for p in k["parcalar"]} == set(dolap[:4])
    assert ben.post(f"/api/kombinler/{k['id']}/giydim").status_code == 204
    assert 1 not in plan(ben)


def ertesi_gun(monkeypatch):
    yarin = bugunun_tarihi() + timedelta(days=1)
    monkeypatch.setattr("app.kombin.bugun", lambda: yarin)
    monkeypatch.setattr(modul, "bugun", lambda: yarin)


def test_40_plandan_cikarilan_kombin_gunu_gelince_istenebilir(ben, hafta, kombin, monkeypatch):
    p = ekle(ben, TEMEL[:4])
    hafta.cevaplar = [[p]]
    planla(ben, {1: "okul"})
    planla(ben, {1: None})
    ertesi_gun(monkeypatch)
    kombin.cevaplar = [p]
    assert iste(ben).status_code == 200


def test_40_parcasi_silinen_kombin_gunu_gelince_cikmaz(ben, dolap, hafta, monkeypatch):
    hafta.cevaplar = [[dolap[:4]]]
    planla(ben, {1: "okul"})
    ben.delete(f"/api/parcalar/{dolap[3]}")
    ertesi_gun(monkeypatch)
    assert bugun(ben) == []


def test_36_tahmin_tek_istekle_gelir(monkeypatch):
    gelen = []

    def get(adres, **k):
        gelen.append(k["params"])
        saatlik = {
            "time": [""] * 144,
            "apparent_temperature": [g * 10 for g in range(6) for _ in range(24)],
            "precipitation_probability": [0] * 144,
            "weather_code": [3] * 144,
        }
        return httpx.Response(200, json={"hourly": saatlik}, request=httpx.Request("GET", adres))

    monkeypatch.setattr(h, "_son", None)
    monkeypatch.setattr(h.httpx, "get", get)
    bugunku = datetime.now(h.SAAT_DILIMI).date()
    assert h.getir().derece == 0
    assert {(t - bugunku).days: x.derece for t, x in h.haftayi_getir().items()} == {
        1: 10, 2: 20, 3: 30, 4: 40, 5: 50,
    }  # fmt: skip
    assert len(gelen) == 1
    assert date.fromisoformat(gelen[0]["end_date"]) - bugunku == timedelta(days=5)
    monkeypatch.setattr(h, "_son", None)


def test_38_yogunken_yeniden_denenir(ben, dolap, hafta, monkeypatch):
    monkeypatch.setattr("app.gemini.time.sleep", lambda _: None)
    hafta.cevaplar = [AsistanHatasi(YOGUN, "HTTP 503", gecici=True), [dolap[:4]]]
    assert planla(ben, {1: "okul"}).json()["hatalar"] == {} and len(hafta.sorular) == 2
