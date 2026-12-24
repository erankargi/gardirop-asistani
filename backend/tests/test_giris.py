from app.veritabani import havuz

K = {"eposta": "ben@ornek.test", "sifre": "deneme-sifre"}


def test_giris_yapmadan_hicbir_seye_erisilmez(sunucu):
    sunucu.cookies.clear()
    for metot, adres in [
        ("GET", "/api/ben"), ("GET", "/api/parcalar"), ("GET", "/api/parcalar/1"),
        ("PUT", "/api/parcalar/1"), ("DELETE", "/api/parcalar/1"),
        ("GET", "/api/fotograflar/bekleyen"), ("GET", "/api/fotograflar/1"), ("POST", "/api/fotograflar"),
        ("POST", "/api/fotograflar/1/tani"), ("POST", "/api/fotograflar/1/onayla"),
        ("POST", "/api/fotograflar/1/benzerler"), ("DELETE", "/api/fotograflar/1"),
        ("POST", "/api/benzet"), ("GET", "/api/benzet/gorsel?parca=1"),
        ("GET", "/api/hava"), ("GET", "/api/kombinler/bugun"), ("POST", "/api/kombinler"),
        ("POST", "/api/kombinler/1/giydim"), ("DELETE", "/api/kombinler/1/giydim"),
    ]:  # fmt: skip
        assert sunucu.request(metot, adres).status_code == 401, adres


def test_kayit_giris_cikis(ben):
    assert ben.get("/api/ben").json() == {"eposta": K["eposta"]}
    eski = ben.cookies["oturum"]
    assert ben.post("/api/cikis").status_code == 204
    ben.cookies.set("oturum", eski)  # kopyalanmış çerez de çıkıştan sonra işe yaramaz
    assert ben.get("/api/ben").status_code == 401
    ben.cookies.clear()
    assert ben.post("/api/giris", json={**K, "eposta": " BEN@ornek.test "}).status_code == 200
    assert ben.get("/api/ben").status_code == 200


def test_hatali_kayit_ve_giris(ben):
    assert ben.post("/api/kayit", json=K).status_code == 409
    assert ben.post("/api/kayit", json={"eposta": "x@ornek.test", "sifre": "kisa"}).status_code == 422
    assert ben.post("/api/kayit", json={"eposta": "eposta-degil", "sifre": "deneme-sifre"}).status_code == 422
    yanlis = ben.post("/api/giris", json={**K, "sifre": "yanlis-sifre"})
    yok = ben.post("/api/giris", json={**K, "eposta": "yok@ornek.test"})
    assert yanlis.status_code == yok.status_code == 401
    assert yanlis.json() == yok.json()


def test_cok_yanlis_denemede_giris_kapanir(ben):
    for _ in range(5):
        assert ben.post("/api/giris", json={**K, "sifre": "yanlis-sifre"}).status_code == 401
    assert ben.post("/api/giris", json=K).status_code == 429


def test_sure_dolunca_oturum_biter(ben):
    with havuz.connection() as b:
        b.execute("UPDATE oturum SET bitis = now() - interval '1 minute'")
    assert ben.get("/api/ben").status_code == 401


def test_sifre_ve_oturum_acik_yazilmaz(ben):
    with havuz.connection() as b:
        kayit = str(
            b.execute("SELECT * FROM kullanici").fetchall() + b.execute("SELECT * FROM oturum").fetchall()
        )
    assert K["sifre"] not in kayit and ben.cookies["oturum"] not in kayit
