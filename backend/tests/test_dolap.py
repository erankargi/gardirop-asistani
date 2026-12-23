"""KABUL.md içindeki A bölümü. Test adlarının başındaki sayı maddenin numarası."""

import io
import json
import os
from pathlib import Path

import httpx
import pytest
from PIL import Image

from app import ayar, fotograf
from app import gemini as g
from app.veritabani import havuz

from .conftest import KOT, MONT, ekle, gorsel, yukle


def istekler():
    with havuz.connection() as b:
        return b.execute("SELECT * FROM model_istegi ORDER BY id").fetchall()


def test_1_baskasinin_dolabi_gorunmez(hesap, gemini):
    ben, baskasi = hesap("ben@ornek.test"), hesap("o@ornek.test")
    [parca] = ekle(ben)
    foto = ben.get(f"/api/parcalar/{parca}").json()["fotograflar"][0]
    bekleyen = yukle(ben).json()["id"]

    assert baskasi.get("/api/parcalar").json() == []
    assert baskasi.get("/api/fotograflar/bekleyen").json() == []
    assert baskasi.get(f"/api/parcalar/{parca}").status_code == 404
    assert baskasi.put(f"/api/parcalar/{parca}", json=KOT).status_code == 404
    assert baskasi.delete(f"/api/parcalar/{parca}").status_code == 404
    assert ben.get("/api/parcalar").json()[0]["tur"] == "mont"
    onay = {"parcalar": [MONT]}
    for f in (foto, bekleyen):
        assert baskasi.get(f"/api/fotograflar/{f}").status_code == 404
        assert baskasi.delete(f"/api/fotograflar/{f}").status_code == 404
        assert baskasi.post(f"/api/fotograflar/{f}/tani").status_code == 404
        assert baskasi.post(f"/api/fotograflar/{f}/benzerler", json=MONT).status_code == 404
        assert baskasi.post(f"/api/fotograflar/{f}/onayla", json=onay).status_code == 404

    # Başkasının parçasına kendi fotoğrafını bağlayamaz, benzer olarak da göremez.
    onun = yukle(baskasi).json()["id"]
    assert baskasi.post(f"/api/fotograflar/{onun}/tani").json()["parcalar"][0]["benzerler"] == []
    y = baskasi.post(
        f"/api/fotograflar/{onun}/onayla", json={"parcalar": [{**MONT, "mevcut_parca_id": parca}]}
    )
    assert y.status_code == 404
    assert baskasi.get("/api/fotograflar/bekleyen").json() == [{"id": onun, "kaynak": "galeri"}]


@pytest.mark.parametrize("kaynak", ["galeri", "ekran"])
def test_2_onaylanmadan_dolaba_girmez(ben, gemini, kaynak):
    f = yukle(ben, kaynak).json()["id"]
    [oneri] = ben.post(f"/api/fotograflar/{f}/tani").json()["parcalar"]
    assert {k: oneri[k] for k in MONT} == MONT
    assert ben.get("/api/parcalar").json() == []

    duzeltilmis = {**MONT, "renkler": ["lacivert"], "oneri_no": 0}
    assert ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [duzeltilmis]}).status_code == 200
    [parca] = ben.get("/api/parcalar").json()
    assert parca["renkler"] == ["lacivert"] and parca["mevsimler"] == ["kış"]
    assert ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [MONT]}).status_code == 409
    assert len(ben.get("/api/parcalar").json()) == 1


def test_2_listede_olmayan_deger_kabul_edilmez(ben):
    f = yukle(ben).json()["id"]
    for bozuk in ({"tur": "uçak"}, {"renkler": []}, {"renkler": ["fosforlu"]}, {"mevsimler": []}):
        assert (
            ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [{**MONT, **bozuk}]}).status_code
            == 422
        )
    assert ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": []}).status_code == 422


def test_3_ayna_fotografi_kirpilmadan_alinmaz(ben):
    klasor = Path(os.environ["FOTOGRAF_KLASORU"])
    once = len(list(klasor.iterdir())) if klasor.exists() else 0
    assert yukle(ben, "ayna", kirpildi=False).status_code == 400
    assert len(list(klasor.iterdir())) == once
    assert ben.get("/api/fotograflar/bekleyen").json() == []
    assert yukle(ben, "ayna", kirpildi=True).status_code == 201


def test_3_konum_bilgisi_silinir(ben):
    exif = Image.Exif()
    exif[0x010F] = "GizliTelefon"
    exif.get_ifd(0x8825)[1] = "N"
    icerik = gorsel(exif=exif, boyut=(3000, 2000))
    assert b"GizliTelefon" in icerik
    f = yukle(ben, icerik=icerik).json()["id"]
    y = ben.get(f"/api/fotograflar/{f}")
    assert b"GizliTelefon" not in y.content and y.headers["vary"] == "Cookie"
    with Image.open(io.BytesIO(y.content)) as r:
        assert dict(r.getexif()) == {} and max(r.size) == 1280


def test_4_birden_fazla_parca_ayri_listelenir(ben, gemini):
    gemini.cevap = [MONT, KOT]
    f = yukle(ben, "ayna", kirpildi=True).json()["id"]
    assert [p["tur"] for p in ben.post(f"/api/fotograflar/{f}/tani").json()["parcalar"]] == [
        "mont",
        "pantolon",
    ]
    ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [{**KOT, "oneri_no": 1}]})
    assert [p["tur"] for p in ben.get("/api/parcalar").json()] == ["pantolon"]


def test_5_ayni_parca_ikinci_kez_acilmaz(ben, gemini):
    [parca] = ekle(ben)
    ekle(ben, [{**KOT, "oneri_no": 0}])
    f = yukle(ben).json()["id"]
    [oneri] = ben.post(f"/api/fotograflar/{f}/tani").json()["parcalar"]
    assert [b["id"] for b in oneri["benzerler"]] == [parca]  # kot aday değil

    evet = {**MONT, "oneri_no": 0, "mevcut_parca_id": parca}
    iki = ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [evet, evet]})
    assert iki.status_code == 422
    assert ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [evet]}).json() == {"parcalar": [parca]}
    assert len(ben.get("/api/parcalar").json()) == 2
    assert len(ben.get(f"/api/parcalar/{parca}").json()["fotograflar"]) == 2


def test_5_duzeltince_adaylar_yeniden_aranir(ben, gemini):
    [parca] = ekle(ben)
    f = yukle(ben).json()["id"]
    assert ben.post(f"/api/fotograflar/{f}/benzerler", json=KOT).json() == []
    assert ben.post(f"/api/fotograflar/{f}/benzerler", json=MONT).json()[0]["id"] == parca


def test_6_giyme_sayisini_yalniz_ayna_artirir(ben, gemini):
    [parca] = ekle(ben, kaynak="galeri")
    evet = [{**MONT, "oneri_no": 0, "mevcut_parca_id": parca}]
    ekle(ben, evet, "ekran")
    assert ben.get(f"/api/parcalar/{parca}").json()["giyme_sayisi"] == 0
    ekle(ben, evet, "ayna")
    ekle(ben, evet, "ayna")  # aynı gün ikinci fotoğraf bir kez sayılır
    detay = ben.get(f"/api/parcalar/{parca}").json()
    assert detay["giyme_sayisi"] == 1 and detay["son_giyme"]
    assert len(detay["fotograflar"]) == 4
    with havuz.connection() as b:
        b.execute("UPDATE giyme SET gun = gun - 1")
    ekle(ben, evet, "ayna")
    assert ben.get("/api/parcalar").json()[0]["giyme_sayisi"] == 2


def test_7_filtre(ben, gemini):
    ekle(ben)
    ekle(ben, [KOT])
    turler = lambda **p: [x["tur"] for x in ben.get("/api/parcalar", params=p).json()]  # noqa: E731
    assert turler() == ["pantolon", "mont"]
    assert turler(tur="mont") == ["mont"]
    assert turler(renk="mavi") == ["pantolon"]
    assert turler(mevsim="kış") == ["pantolon", "mont"]
    assert turler(mevsim="bahar", renk="siyah") == []
    assert ben.get("/api/parcalar", params={"tur": "uçak"}).status_code == 422


def test_8_gemini_cevap_vermezse_fotograf_kaybolmaz(ben, gemini):
    gemini.hata = g.TanimaHatasi(g.YOGUN, "HTTP 503: dolu")
    f = yukle(ben).json()["id"]
    y = ben.post(f"/api/fotograflar/{f}/tani")
    assert y.status_code == 200 and y.json() == {"hata": g.YOGUN, "parcalar": []}
    assert ben.get("/api/fotograflar/bekleyen").json() == [{"id": f, "kaynak": "galeri"}]

    gemini.hata = None  # yeniden denenebilir
    assert len(ben.post(f"/api/fotograflar/{f}/tani").json()["parcalar"]) == 1
    f2 = yukle(ben).json()["id"]  # ya da hiç sormadan elle girilir
    assert ben.post(f"/api/fotograflar/{f2}/onayla", json={"parcalar": [KOT]}).status_code == 200


def test_8_vazgecilen_fotograf_silinir(ben, gemini):
    f = yukle(ben).json()["id"]
    assert ben.delete(f"/api/fotograflar/{f}").status_code == 204
    assert ben.get(f"/api/fotograflar/{f}").status_code == 404
    [parca] = ekle(ben)
    eklenmis = ben.get(f"/api/parcalar/{parca}").json()["fotograflar"][0]
    assert ben.delete(f"/api/fotograflar/{eklenmis}").status_code == 409


def test_9_her_istek_kaydedilir_ve_fotograf_bir_kez_sorulur(ben, gemini):
    gemini.hata = g.TanimaHatasi(g.YOGUN, "HTTP 503: dolu")
    f = yukle(ben).json()["id"]
    ben.post(f"/api/fotograflar/{f}/tani")
    gemini.hata = None
    ben.post(f"/api/fotograflar/{f}/tani")
    ben.post(f"/api/fotograflar/{f}/tani")
    assert len(gemini.gelen) == 2
    hatali, iyi = istekler()
    assert hatali["hata"] == "HTTP 503: dolu" and iyi["hata"] is None
    assert iyi["model"] == ayar.GEMINI_MODELI and iyi["sure_ms"] >= 0 and iyi["duzeltildi"] is None
    ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [{**MONT, "tur": "ceket", "oneri_no": 0}]})
    hatali, iyi = istekler()
    assert iyi["duzeltildi"] is True and hatali["duzeltildi"] is None


@pytest.mark.parametrize(("dolu_kez", "istek", "olur"), [(1, 2, True), (3, 4, True), (9, 4, False)])
def test_8_model_doluysa_kendisi_yeniden_dener(ben, gemini, monkeypatch, dolu_kez, istek, olur):
    beklenen = []
    monkeypatch.setattr(fotograf.time, "sleep", beklenen.append)
    gemini.hatalar = [g.TanimaHatasi(g.YOGUN, "HTTP 503: dolu", gecici=True)] * dolu_kez
    f = yukle(ben).json()["id"]
    y = ben.post(f"/api/fotograflar/{f}/tani").json()
    assert (y["hata"], len(y["parcalar"])) == ((None, 1) if olur else (g.YOGUN, 0))
    assert beklenen == list(fotograf.BEKLEMELER[: istek - 1])
    hatalar = [i["hata"] for i in istekler()]  # her deneme ayrı kaydedilir
    assert hatalar == ["HTTP 503: dolu"] * (istek - olur) + [None] * olur


def test_9_duzeltme_ne_zaman_sayilir(ben, gemini):
    gemini.cevap = [{**MONT, "renkler": ["siyah", "sarı"]}, KOT]
    ekle(
        ben, [{**MONT, "renkler": ["sarı", "siyah"], "oneri_no": 0}]
    )  # sıra farkı ve seçilmeyen kot sayılmaz
    ekle(ben, [{**KOT, "oneri_no": 1}, MONT])  # elle parça eklemek sayılır
    assert [i["duzeltildi"] for i in istekler()] == [False, True]


def test_bozuk_dosyalar_alinmaz(ben):
    assert yukle(ben, icerik=b"<svg onload=alert(1)>").status_code == 415
    assert yukle(ben, icerik=gorsel()[:200]).status_code == 415
    assert yukle(ben, icerik=gorsel("GIF")).status_code == 415
    assert yukle(ben, icerik=b"x" * (8 * 1024 * 1024 + 1)).status_code == 413
    assert yukle(ben, icerik=gorsel("PNG")).status_code == 201


@pytest.fixture
def ag(monkeypatch):
    """Gerçek istemcinin gönderdiğini yakalar, ağa çıkmaz."""
    monkeypatch.setattr(ayar, "GEMINI_ANAHTARI", "sahte-anahtar")
    gelen = {}

    def kur(durum=200, govde=None, hata=None):
        def post(adres, **k):
            gelen.update(k, adres=adres)
            if hata:
                raise hata
            return httpx.Response(durum, json=govde)

        monkeypatch.setattr(g.httpx, "post", post)
        return gelen

    return kur


def cikti(metin):
    return {
        "steps": [{"type": "thought"}, {"type": "model_output", "content": [{"type": "text", "text": metin}]}]
    }


def test_gemini_istegi_ve_cevabi(ag):
    gelen = ag(govde=cikti(json.dumps({"parcalar": [MONT, KOT]})))
    assert [p.model_dump() for p in g.tani(b"resim")] == [MONT, KOT]
    assert gelen["headers"]["x-goog-api-key"] == "sahte-anahtar" and "sahte-anahtar" not in gelen["adres"]
    assert gelen["json"]["store"] is False


@pytest.mark.parametrize(
    ("kurulum", "mesaj", "gecici"),
    [
        ({"durum": 429, "govde": {}}, g.YOGUN, False),
        ({"durum": 503, "govde": {}}, g.YOGUN, True),
        ({"durum": 400, "govde": {}}, g.OLMADI, False),
        ({"hata": httpx.ReadTimeout("x")}, g.YOGUN, False),
        ({"govde": cikti("bozuk")}, g.OLMADI, False),
        ({"govde": cikti('{"parcalar": [{"tur": "uçak"}]}')}, g.OLMADI, False),
        ({"govde": {}}, g.OLMADI, False),
    ],
)
def test_gemini_hatalari_anlasilir_mesaja_doner(ag, kurulum, mesaj, gecici):
    ag(**kurulum)
    with pytest.raises(g.TanimaHatasi, match=mesaj[:20]) as h:
        g.tani(b"resim")
    assert h.value.gecici is gecici


def test_kapak_parcanin_tek_basina_gorundugu_fotograftir(ben, gemini):
    [parca] = ekle(ben)
    tek_foto = ben.get(f"/api/parcalar/{parca}").json()["fotograflar"][0]
    ekle(ben, [{**MONT, "oneri_no": 0, "mevcut_parca_id": parca}, KOT], "ayna")
    kapak = {p["tur"]: p["fotograf_id"] for p in ben.get("/api/parcalar").json()}
    assert kapak["mont"] == tek_foto and kapak["pantolon"] != tek_foto
    assert ben.get(f"/api/parcalar/{parca}").json()["fotograflar"] == [tek_foto, kapak["pantolon"]]


def test_6_ertesi_gun_onaylanan_ayna_fotografi_kendi_gunune_yazilir(ben, gemini):
    f = yukle(ben, "ayna", kirpildi=True).json()["id"]
    with havuz.connection() as b:
        b.execute("UPDATE fotograf SET olusturuldu = '2026-03-09 22:30+03'")
    [parca] = ben.post(f"/api/fotograflar/{f}/onayla", json={"parcalar": [MONT]}).json()["parcalar"]
    assert ben.get(f"/api/parcalar/{parca}").json()["son_giyme"] == "2026-03-09"


def test_9_anahtar_yoksa_istek_kaydedilmez(ben):
    f = yukle(ben).json()["id"]
    assert "kendin girebilirsin" in ben.post(f"/api/fotograflar/{f}/tani").json()["hata"]
    assert istekler() == []


def test_10_parca_sonradan_duzeltilir(ben, gemini):
    [parca] = ekle(ben)
    assert istekler()[0]["duzeltildi"] is False
    assert ben.put(f"/api/parcalar/{parca}", json=MONT).status_code == 204
    assert istekler()[0]["duzeltildi"] is False  # değişiklik yoksa düzeltme sayılmaz
    assert ben.put(f"/api/parcalar/{parca}", json={**KOT, "tur": "uçak"}).status_code == 422
    assert ben.put(f"/api/parcalar/{parca}", json=KOT).status_code == 204
    detay = ben.get(f"/api/parcalar/{parca}").json()
    assert {k: detay[k] for k in KOT} == KOT and len(detay["fotograflar"]) == 1
    assert istekler()[0]["duzeltildi"] is True


def test_10_silinen_parcanin_fotografi_da_gider(ben, gemini):
    klasor = Path(os.environ["FOTOGRAF_KLASORU"])
    once = set(klasor.iterdir()) if klasor.exists() else set()
    [mont] = ekle(ben)
    yalniz = set(klasor.iterdir()) - once
    _, kot = ekle(ben, [{**MONT, "oneri_no": 0, "mevcut_parca_id": mont}, KOT], "ayna")
    ortak = set(klasor.iterdir()) - once - yalniz

    assert ben.delete(f"/api/parcalar/{mont}").status_code == 204
    assert ben.get(f"/api/parcalar/{mont}").status_code == 404
    assert set(klasor.iterdir()) - once == ortak  # ayna fotoğrafı kotta hâlâ kullanılıyor
    detay = ben.get(f"/api/parcalar/{kot}").json()
    assert detay["giyme_sayisi"] == 1 and len(detay["fotograflar"]) == 1

    assert ben.delete(f"/api/parcalar/{kot}").status_code == 204
    assert set(klasor.iterdir()) == once
    assert ben.delete(f"/api/parcalar/{kot}").status_code == 404
    assert len(istekler()) == 2  # ölçüm kayıtları kalır
