"""KABUL.md, 2. adım. Test adlarının başındaki sayı maddenin numarası."""

from datetime import timedelta

import httpx
import pytest

from app import gemini as g
from app import hava as h
from app.hava import HavaHatasi, havaci, ozetle
from app.kombin import bugun as bugunun_tarihi
from app.kombin import ele, kontrol
from app.main import app
from app.veritabani import havuz

from .conftest import ekle

HEP = ["yaz", "bahar", "kış"]


def parca(tur, renk="siyah", mevsimler=HEP, tarzlar=("günlük",)):
    return {"tur": tur, "renkler": [renk], "mevsimler": list(mevsimler), "tarzlar": list(tarzlar)}


TEMEL = [parca("sweatshirt"), parca("pantolon"), parca("ayakkabı"), parca("mont"), parca("gömlek", "mavi")]


def iste(c, yer="okul", **ek):
    return c.post("/api/kombinler", json={"yer": yer, **ek})


def bugun(c):
    return c.get("/api/kombinler/bugun").json()


def sayilar(c):
    return {p["tur"]: p["giyme_sayisi"] for p in c.get("/api/parcalar").json()}


@pytest.fixture
def dolap(ben, kombin):
    """üst, alt, ayakkabı, mont ve ikinci üst; numaraları sırayla."""
    return ekle(ben, TEMEL)


def test_1_baskasinin_kombini_gorunmez(ben, hesap, dolap, kombin):
    kombin.cevaplar = [dolap[:4]]
    k = iste(ben).json()["id"]
    baskasi = hesap("o@ornek.test")
    assert baskasi.get("/api/kombinler/bugun").json() == []
    assert baskasi.post(f"/api/kombinler/{k}/giydim").status_code == 404
    assert baskasi.delete(f"/api/kombinler/{k}/giydim").status_code == 404
    onun = ekle(baskasi, TEMEL)
    kombin.cevaplar = [onun[:4]]
    assert iste(baskasi, istemedigi=k).status_code == 200  # başkasının kombinini "istemedi" yapamaz
    assert not set(kombin.sorular[-1][1]) & set(dolap)
    assert bugun(ben)[0]["id"] == k


def test_13_hava_kendiliginden_gelir_gelmezse_secilir(ben, dolap, kombin):
    assert ben.get("/api/hava").json()["sinif"] == "soğuk"
    kombin.cevaplar = [dolap[:4]]
    assert iste(ben).json()["derece"] == 8
    assert "hissedilen 8 ile 8 derece" in kombin.sorular[0][0]

    def bozuk():
        raise HavaHatasi

    app.dependency_overrides[havaci] = lambda: bozuk
    assert ben.get("/api/hava").status_code == 502 and iste(ben).status_code == 502
    kombin.cevaplar = [dolap[:3]]
    y = iste(ben, hava="ılık").json()
    assert y["hava"] == "ılık" and y["derece"] is None


def test_13_gunun_kalanina_bakilir():
    saatlik = {
        "apparent_temperature": [0] * 9 + [10] * 9 + [16] * 5 + [5],
        "precipitation_probability": [90] * 9 + [0] * 9 + [None, 60, 0, 0, 0, 0],
        "weather_code": [71] * 9 + [3] * 15,
    }
    sabah, aksam, gece = ozetle(saatlik, 7), ozetle(saatlik, 19), ozetle(saatlik, 23)
    assert (sabah.en_dusuk, sabah.en_yuksek, sabah.sinif, sabah.yagis, sabah.kar) == (
        10,
        16,
        "soğuk",
        60,
        False,
    )
    assert (aksam.derece, aksam.sinif) == (16, "ılık") and gece.derece == 5
    assert [h.sinif(d) for d in (13.9, 14, 23.9, 24)] == ["soğuk", "ılık", "ılık", "sıcak"]


def test_13_hava_bir_saat_saklanir_bozuksa_yeniden_sorulur(monkeypatch):
    gelen = []
    saatlik = {k: [1] * 24 for k in ("apparent_temperature", "precipitation_probability", "weather_code")}
    cevaplar = [
        httpx.Response(500),
        httpx.Response(200, json={}),
        httpx.Response(200, json={"hourly": saatlik}),
    ]

    def get(adres, **k):
        gelen.append(k["params"])
        y = cevaplar.pop(0)
        y.request = httpx.Request("GET", adres)
        return y

    monkeypatch.setattr(h, "_son", None)
    monkeypatch.setattr(h.httpx, "get", get)
    for _ in range(2):
        with pytest.raises(HavaHatasi):
            h.getir()
    assert h.getir().derece == h.getir().derece == 1 and len(gelen) == 3
    monkeypatch.setattr(h, "_son", None)


def test_14_havaya_uymayan_parca_sorulmaz(ben, kombin):
    [tisort, sort, ayakkabi, mont, diger] = ekle(
        ben,
        [
            parca("tişört", mevsimler=["yaz"]),
            parca("şort", mevsimler=["yaz"]),
            parca("ayakkabı"),
            parca("mont"),
            parca("diğer"),
        ],
    )
    kombin.derece = 30
    kombin.cevaplar = [[tisort, sort, ayakkabi]]
    assert [p["tur"] for p in iste(ben).json()["parcalar"]] == ["tişört", "şort", "ayakkabı"]
    assert kombin.sorular[0][1] == [tisort, sort, ayakkabi]  # sıcakta mont, hiçbir zaman "diğer"
    kombin.derece = 5
    assert "üst ve alt" in iste(ben).json()["detail"]


def test_14_kurala_uymayan_cevap_bir_kez_daha_sorulur(ben, dolap, kombin):
    ust, alt, ayakkabi, mont, gomlek = dolap
    kombin.cevaplar = [[ust, gomlek, ayakkabi, mont], [ust, alt, ayakkabi, mont]]
    assert iste(ben).status_code == 200
    assert "üst sayısı 2" in kombin.sorular[1][0]
    kombin.cevaplar = [[ust, alt, ayakkabi], [ust, alt, 999999, mont]]
    y = iste(ben)
    assert y.status_code == 503 and y.json()["detail"] == g.KOMBIN.olmadi
    with havuz.connection() as b:
        hatalar = [
            i["hata"] for i in b.execute("SELECT hata FROM model_istegi WHERE amac = 'kombin' ORDER BY id")
        ]
    assert hatalar[0].startswith("kural:") and hatalar[1] is None and "katman yok" in hatalar[2]


def test_14_kurallar():
    uygun = [
        {"id": i, "rol": r}
        for i, r in enumerate(["üst", "alt", "ayakkabı", "katman", "elbise", "şapka", "katman"])
    ]
    assert kontrol([0, 1, 2, 3], uygun, "soğuk") == [] == kontrol([4, 2, 3, 5], uygun, "soğuk")
    assert kontrol([0, 1, 2], uygun, "ılık") == []
    for bozuk in ([0, 1, 2], [0, 1, 2, 3, 6], [4, 0, 2, 3], [4, 3], [0, 1, 2, 2, 3], [0, 1, 2, 3, 9]):
        assert kontrol(bozuk, uygun, "soğuk")


def test_15_eksik_ve_yakin_tarz_soylenir(ben, dolap, kombin):
    y = iste(ben, "iş görüşmesi")
    assert y.status_code == 409 and "üst ve alt ve ayakkabı" not in y.json()["detail"]
    assert "üst, alt ve ayakkabı yok" in y.json()["detail"] and not kombin.sorular
    kombin.cevaplar = [dolap[:4]]
    [not_] = iste(ben, "akşam yemeği").json()["notlar"]
    assert not_ == (
        "Bu havaya uygun şık ceket ya da mont, üst, alt ve ayakkabı yok, günlük tarzından seçtim."
    )


def test_15_mont_yoksa_yine_onerir_ama_soyler(ben, kombin):
    kombin.cevaplar = [ekle(ben, TEMEL[:3])]
    assert "mont" in iste(ben).json()["notlar"][0]


def test_14_sogukta_mont_tarzi_uymasa_da_secilir(ben, kombin):
    is_ = [parca(t, tarzlar=["iş"]) for t in ("gömlek", "pantolon", "ayakkabı")]
    kombin.cevaplar = [ekle(ben, [*is_, parca("mont")])]
    assert iste(ben, "iş görüşmesi").json()["notlar"] == [
        "Bu havaya uygun iş ceket ya da mont yok, günlük tarzından seçtim."
    ]


def test_15_elbise_varsa_ust_ve_alt_aranmaz():
    p = lambda i, tur, *t: {**parca(tur, tarzlar=t), "id": i, "dun": False}  # noqa: E731
    dolap = [p(1, "elbise", "günlük"), p(2, "ayakkabı", "şık")]
    uygun, yakin, eksik = ele(dolap, "sıcak", "akşam yemeği")
    assert [u["id"] for u in uygun] == [1, 2] and yakin == {"elbise": "günlük"} and not eksik
    # Şık üst ve alt varken günlük elbise listeye girmez.
    uygun, _, _ = ele([*dolap, p(3, "gömlek", "şık"), p(4, "etek", "şık")], "sıcak", "akşam yemeği")
    assert {u["id"] for u in uygun} == {2, 3, 4}


def test_16_ayni_kombin_o_gun_yeniden_gelmez(ben, dolap, kombin):
    ust, alt, ayakkabi, mont, gomlek = dolap
    ilk, ikinci = [ust, alt, ayakkabi, mont], [gomlek, alt, ayakkabi, mont]
    kombin.cevaplar = [ilk, ilk[::-1], ikinci]
    a = iste(ben).json()["id"]
    b_ = iste(ben, istemedigi=a).json()["id"]
    assert "Son kombinler" in kombin.sorular[1][0] and len(kombin.sorular) == 3
    assert bugun(ben)[0]["id"] == b_
    kombin.cevaplar = [ilk, ikinci]
    y = iste(ben, istemedigi=b_)
    assert y.status_code == 409 and "başka bir kombin" in y.json()["detail"]
    assert bugun(ben)[0]["id"] == b_  # yenisi çıkmadıysa eldeki kalır
    kombin.cevaplar = [ikinci]
    assert iste(ben, "arkadaşlarla kahve").status_code == 200  # başka yer için aynı kombin olur


def test_16_dun_giyilen_ust_ve_alt_baskasi_varken_onerilmez(ben, dolap, kombin):
    ust, alt, ayakkabi, mont, gomlek = dolap
    with havuz.connection() as b:
        for p in (ust, alt, ayakkabi, mont):
            b.execute("INSERT INTO giyme VALUES (%s, %s)", (p, bugunun_tarihi() - timedelta(days=1)))
    kombin.cevaplar = [[gomlek, alt, ayakkabi, mont]]
    assert iste(ben).status_code == 200
    assert kombin.sorular[0][1] == sorted([alt, ayakkabi, mont, gomlek])  # tek alt o, listede kalır


def test_17_giyince_sayi_artar_ayna_ikinci_kez_saymaz_geri_alinir(ben, dolap, kombin):
    ust, alt, ayakkabi, mont, gomlek = dolap
    kombin.cevaplar = [[ust, alt, ayakkabi, mont], [gomlek, alt, ayakkabi, mont]]
    a, b_ = (iste(ben).json()["id"] for _ in range(2))
    for _ in range(2):
        assert ben.post(f"/api/kombinler/{a}/giydim").status_code == 204
    assert sayilar(ben) == {"sweatshirt": 1, "pantolon": 1, "ayakkabı": 1, "mont": 1, "gömlek": 0}
    assert bugun(ben)[0] | {"parcalar": 0} == iste_sonucu(a, giyildi=True)

    ben.post(f"/api/kombinler/{b_}/giydim")
    ekle(ben, [{**TEMEL[3], "mevcut_parca_id": mont}], "ayna")
    assert sayilar(ben)["mont"] == 1
    assert ben.delete(f"/api/kombinler/{a}/giydim").status_code == 204
    # Ortak parçalar ikinci kombinden, mont ayrıca aynadan yazılı; yalnızca sweatshirt düşer.
    assert sayilar(ben) == {"sweatshirt": 0, "pantolon": 1, "ayakkabı": 1, "mont": 1, "gömlek": 1}
    ben.delete(f"/api/kombinler/{b_}/giydim")
    assert sayilar(ben) == {"sweatshirt": 0, "pantolon": 0, "ayakkabı": 0, "mont": 1, "gömlek": 0}


def iste_sonucu(numara, giyildi):
    return {
        "id": numara, "yer": "okul", "hava": "soğuk", "derece": 8, "neden": "Renkleri uyumlu.",
        "notlar": [], "giyildi": giyildi, "parcalar": 0,
    }  # fmt: skip


def test_16_her_yerin_kombini_durur(ben, dolap, kombin):
    kombin.cevaplar = [dolap[:4], dolap[:4], [dolap[4], *dolap[1:4]]]
    okul, kahve = iste(ben).json()["id"], iste(ben, "arkadaşlarla kahve").json()["id"]
    assert [k["id"] for k in bugun(ben)] == [kahve, okul]
    ben.post(f"/api/kombinler/{okul}/giydim")
    iste(ben)  # giyilen, aynı yerin sonraki önerisinin önünde kalır
    assert [k["id"] for k in bugun(ben)] == [kahve, okul]


def test_16_cok_oneriden_sonra_da_ayni_kombin_gelmez(ben, dolap, kombin):
    kombin.cevaplar = [dolap[:4]]
    iste(ben)
    with havuz.connection() as b:
        for _ in range(12):
            b.execute(
                """WITH k AS (INSERT INTO kombin (kullanici_id, gun, yer, hava, neden)
                              SELECT kullanici_id, gun, 'yürüyüş', hava, neden FROM kombin LIMIT 1
                              RETURNING id)
                   INSERT INTO kombin_parca SELECT id, %s FROM k""",
                (dolap[4],),
            )
    kombin.cevaplar = [dolap[:4]] * 2
    assert iste(ben).status_code == 409


def test_17_dunden_kalan_kombin_bugune_yazilmaz(ben, dolap, kombin):
    kombin.cevaplar = [dolap[:4]]
    k = iste(ben).json()["id"]
    with havuz.connection() as b:
        b.execute("UPDATE kombin SET gun = gun - 1")
    assert ben.post(f"/api/kombinler/{k}/giydim").status_code == 409
    assert bugun(ben) == [] and set(sayilar(ben).values()) == {0}


def test_17_parca_silinince_kombin_bozulmaz(ben, dolap, kombin):
    kombin.cevaplar = [dolap[:4]]
    k = iste(ben).json()["id"]
    ben.post(f"/api/kombinler/{k}/giydim")
    for p in dolap[:3]:
        ben.delete(f"/api/parcalar/{p}")
    assert len(bugun(ben)[0]["parcalar"]) == 1  # giyildiyse kalan parçasıyla durur
    ben.delete(f"/api/kombinler/{k}/giydim")
    assert bugun(ben) == []  # giyilmediyse eksik kombin önerilmez
    ben.post(f"/api/kombinler/{k}/giydim")
    ben.delete(f"/api/parcalar/{dolap[3]}")
    assert bugun(ben) == []


def test_18_gemini_cevap_vermezse(ben, dolap, kombin, monkeypatch):
    monkeypatch.setattr(g.time, "sleep", lambda _: None)
    dolu = g.AsistanHatasi(g.KOMBIN.yogun, "HTTP 503: dolu", gecici=True)
    kombin.cevaplar = [dolu, dolap[:4]]
    assert iste(ben).status_code == 200  # kendisi yeniden dener
    kombin.cevaplar = [dolu] * 4
    y = iste(ben)
    assert y.status_code == 503 and y.json()["detail"] == g.KOMBIN.yogun
    with havuz.connection() as b:
        n = b.execute("SELECT count(*) AS n FROM model_istegi WHERE amac = 'kombin'").fetchone()["n"]
    assert n == 6


def test_18_gercek_istemcinin_istegi(monkeypatch):
    monkeypatch.setattr(g.ayar, "GEMINI_ANAHTARI", "")
    with pytest.raises(g.AsistanHatasi, match="bağlı değil"):
        g.kombin_kur("soru", [1])
    monkeypatch.setattr(g.ayar, "GEMINI_ANAHTARI", "sahte-anahtar")
    gelen = {}

    def post(adres, **k):
        gelen.update(k)
        metin = '{"parcalar": ["4", "7"], "neden": "Uyumlu."}'
        icerik = [{"type": "model_output", "content": [{"type": "text", "text": metin}]}]
        return httpx.Response(200, json={"steps": icerik})

    monkeypatch.setattr(g.httpx, "post", post)
    assert g.kombin_kur("soru", [4, 7]).parcalar == [4, 7]
    assert gelen["json"]["response_format"]["schema"]["properties"]["parcalar"]["items"]["enum"] == ["4", "7"]


def kirlet(c, *numaralar, kirli=True):
    for n in numaralar:
        assert c.put(f"/api/parcalar/{n}/kirli", json={"kirli": kirli}).status_code == 204


def test_29_kirli_parca_sorulmaz_yikaninca_doner(ben, dolap, kombin):
    diger = ekle(ben, [parca("eşofman"), parca("şapka")])
    kirlet(ben, dolap[0], *diger)
    kombin.cevaplar = [dolap[1:], dolap[:4], [*dolap[:4], diger[1]]]
    assert iste(ben).status_code == 200
    assert kombin.sorular[-1][1] == dolap[1:]
    assert {p["id"] for p in ben.get("/api/parcalar").json() if p["kirli"]} == {dolap[0], *diger}
    assert ben.get(f"/api/parcalar/{dolap[0]}").json()["kirli"]
    kirlet(ben, dolap[0], kirli=False)  # tek tek
    assert iste(ben).status_code == 200
    assert kombin.sorular[-1][1] == dolap
    assert ben.post("/api/parcalar/yikandi").status_code == 204  # kalanların hepsi
    assert iste(ben).status_code == 200
    assert kombin.sorular[-1][1] == [*dolap, *diger]


def test_30_temiz_parca_kalmadiysa_kirlidekileri_yazar(ben, dolap, kombin):
    kirlet(ben, dolap[0], dolap[4])
    y = iste(ben)
    assert y.status_code == 409 and not kombin.sorular
    assert "temiz üst kalmadı. Kirlide olanlar: siyah sweatshirt, mavi gömlek." in y.json()["detail"]
    ben.delete(f"/api/parcalar/{dolap[2]}")  # ayakkabı hiç yoksa asıl eksik odur
    y = iste(ben).json()["detail"]
    assert "uygun ayakkabı yok. Ayrıca temiz üst kalmadı." in y and "Ekleyince" not in y


def test_30_elbise_yalnizca_ise_yarayacaksa_yazilir(ben, kombin):
    ust, alt, ayakkabi, _, elbise = ekle(ben, [*TEMEL[:4], parca("elbise")])
    kirlet(ben, ayakkabi, elbise)
    assert "temiz ayakkabı kalmadı. Kirlide olanlar: siyah ayakkabı." in iste(ben).json()["detail"]
    kirlet(ben, ayakkabi, kirli=False)
    kirlet(ben, ust)
    assert "temiz üst kalmadı. Kirlide olanlar: siyah sweatshirt, siyah elbise." in iste(ben).json()["detail"]
    ben.delete(f"/api/parcalar/{ust}")  # üst hiç yok: giyebileceği tek şey elbiseydi
    assert "temiz elbise kalmadı. Kirlide olanlar: siyah elbise." in iste(ben).json()["detail"]


def test_30_kirli_yuzunden_elbise_secilince_yazar(ben, kombin):
    p = [parca("gömlek", tarzlar=["şık"]), parca("etek", tarzlar=["şık"]), parca("elbise"), *TEMEL[2:4]]
    _, etek, elbise, ayakkabi, mont = ekle(ben, p)
    kirlet(ben, etek)
    kombin.cevaplar = [[elbise, ayakkabi, mont]]
    assert iste(ben, "akşam yemeği").json()["notlar"][-1] == "Kirlide olduğu için seçemedim: siyah etek."


def test_30_kirli_mont_yok_sanilmaz(ben, dolap, kombin):
    kirlet(ben, dolap[3])
    kombin.cevaplar = [dolap[:3]]
    assert iste(ben).json()["notlar"] == ["Kirlide olduğu için seçemedim: siyah mont."]


def test_30_kirli_yuzunden_baska_tarz_secilince_yazar(ben, kombin):
    ust, spor, *_ = p = ekle(ben, [TEMEL[0], parca("tişört", tarzlar=["spor"]), *TEMEL[1:4]])
    kirlet(ben, ust)
    kombin.cevaplar = [p[1:]]
    y = iste(ben).json()
    assert spor in [x["id"] for x in y["parcalar"]]
    assert y["notlar"] == [
        "Bu havaya uygun temiz günlük üst yok, spor tarzından seçtim.",
        "Kirlide olduğu için seçemedim: siyah sweatshirt.",
    ]


def test_31_onerilen_kombinin_parcasi_kirlenirse(ben, dolap, kombin):
    kombin.cevaplar = [dolap[:4], dolap[:4]]
    k = iste(ben).json()["id"]
    kirlet(ben, dolap[0])
    assert bugun(ben) == []  # henüz giyilmemiş, artık gösterilmez
    kirlet(ben, dolap[0], kirli=False)
    ben.post(f"/api/kombinler/{k}/giydim")
    kirlet(ben, dolap[0])
    assert bugun(ben)[0]["giyildi"]  # giyilen kombin akşam kirliye atılınca kaybolmaz


def test_31_asistan_dusunurken_kirlenen_parca(ben, dolap, kombin):
    class Kirleten:
        def __call__(self, metin, numaralar):
            kirlet(ben, dolap[0])
            return g.KombinCevabi(parcalar=dolap[:4], neden="Uyumlu.")

    app.dependency_overrides[g.kombinci] = Kirleten
    assert iste(ben).status_code == 409
    assert bugun(ben) == []


def test_32_yalnizca_kendi_parcasini_isaretler(ben, hesap, dolap, kombin):
    baskasi = hesap("o@ornek.test")
    assert baskasi.put(f"/api/parcalar/{dolap[0]}/kirli", json={"kirli": True}).status_code == 404
    kirlet(ben, dolap[0])
    baskasi.post("/api/parcalar/yikandi")
    assert ben.get(f"/api/parcalar/{dolap[0]}").json()["kirli"]


def test_32_kirli_parca_alisveriste_dolapta_sayilir(ben, dolap, kombin):
    kirlet(ben, dolap[3])
    assert ben.post("/api/alayim", json=TEMEL[3]).json()["karar"] == "bekle"
    oneri = ben.get("/api/eksik").json()["oneri"]
    assert not oneri or oneri["ad"] != "mont"
