"""Bugün ne giysem? Kod uygun parçaları eler, Gemini kombini kurar, kod kurallara uyduğuna bakar."""

from collections import Counter
from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal, NamedTuple, get_args

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import ayar
from .gemini import KOMBIN, AsistanHatasi, KombinCevabi, Kombinci, kombinci, yeniden_dene
from .giris import Kullanici
from .hava import HAVA_YOK, SAAT_DILIMI, Hava, Havaci, HavaHatasi, Sinif, havaci
from .kiyafet import Tarz
from .veritabani import Baglanti, Db, havuz, tek

yol = APIRouter(prefix="/api/kombinler")

Yer = Literal["okul", "arkadaşlarla kahve", "iş görüşmesi", "yürüyüş", "akşam yemeği"]
# Yere uyan tarzlar, en uygunundan başlayarak. İlkinde parça yoksa sıradakine bakılır.
TARZLAR: dict[Yer, tuple[str, ...]] = {
    "okul": ("günlük", "spor"),
    "arkadaşlarla kahve": ("günlük", "şık"),
    "iş görüşmesi": ("iş", "şık"),
    "yürüyüş": ("spor", "günlük"),
    "akşam yemeği": ("şık", "iş", "günlük"),
}
MEVSIM: dict[Sinif, str] = {"sıcak": "yaz", "ılık": "bahar", "soğuk": "kış"}
# "diğer" burada yok: ne olduğu bilinmeyen parça kombine konmaz.
ROL = {
    "tişört": "üst", "polo": "üst", "gömlek": "üst", "uzun kollu": "üst", "sweatshirt": "üst",
    "pantolon": "alt", "eşofman": "alt", "şort": "alt", "etek": "alt", "elbise": "elbise",
    "ceket": "katman", "yelek": "katman", "mont": "katman", "ayakkabı": "ayakkabı", "şapka": "şapka",
}  # fmt: skip
KURALLAR = (
    "Bir ayakkabı ve ya bir üst ile bir alt ya da tek bir elbise seç. Katman ve şapka isteğe bağlı, en fazla "
    "birer tane. Renkler, tarz ve hava birbirine uyumlu olsun. Nedenini Türkçe, tek kısa cümleyle yaz; parça "
    "numarası yazma."
)
SORU = f"Sen bir kombin asistanısın. Yalnızca listedeki parçalardan tek bir kombin kur. {KURALLAR}"
ROL_ADI = {"katman": "ceket ya da mont"}
SIRA = ("şapka", "katman", "üst", "elbise", "alt", "ayakkabı")  # ekranda yukarıdan aşağı


class KuralHatasi(AsistanHatasi):
    def __init__(self, hatalar: list[str]) -> None:
        super().__init__(KOMBIN.olmadi, "kural: " + "; ".join(hatalar))
        self.hatalar = hatalar


class TekrarHatasi(KuralHatasi):
    pass


def ele(
    parcalar: list[dict[str, Any]], hava: Sinif, yer: Yer
) -> tuple[list[dict[str, Any]], dict[str, str], list[str]]:
    """Uygun parçaları, yere tam uymayan tarzdan seçilen görevleri ve eksik görevleri verir."""
    uygun: dict[str, list[dict[str, Any]]] = {}
    yakin: dict[str, str] = {}
    for rol in ("üst", "alt", "elbise", "ayakkabı", "katman", "şapka"):
        if rol == "katman" and hava == "sıcak":
            continue
        # Kombin onsuz kurulamıyorsa yere tam uymayan tarzlara da bakılır.
        sart = (
            rol in ("üst", "alt", "ayakkabı")
            or (rol == "katman" and hava == "soğuk")
            or (rol == "elbise" and not {"üst", "alt"} <= uygun.keys())
        )
        mevsimlik = [p for p in parcalar if ROL.get(p["tur"]) == rol and MEVSIM[hava] in p["mevsimler"]]
        tarzlar = TARZLAR[yer] if sart else TARZLAR[yer][:1]
        if rol == "katman" and sart:  # soğukta tarzı uymayan mont, montsuz çıkmaktan iyidir
            tarzlar = tuple(dict.fromkeys(tarzlar + get_args(Tarz)))
        for tarz in tarzlar:
            secilen = [p for p in mevsimlik if tarz in p["tarzlar"]]
            if not secilen:
                continue
            if rol in ("üst", "alt", "elbise"):
                secilen = [p for p in secilen if not p["dun"]] or secilen
            uygun[rol] = [{**p, "rol": rol} for p in secilen]
            if tarz != TARZLAR[yer][0]:
                yakin[rol] = tarz
            break
    eksik = [r for r in ("üst", "alt") if r not in uygun and "elbise" not in uygun]
    eksik += [r for r in ("ayakkabı",) if r not in uygun]
    return [p for liste in uygun.values() for p in liste], yakin, eksik


def yerleri(p: dict[str, Any], hava: Sinif) -> list[Yer]:
    """Parça bu havada nerelerde giyilebilir? `ele` ile aynı kurallar."""
    rol = ROL.get(p["tur"])
    if rol is None or MEVSIM[hava] not in p["mevsimler"] or (rol == "katman" and hava == "sıcak"):
        return []
    if rol == "katman" and hava == "soğuk":
        return list(TARZLAR)
    ilk_tarz = rol in ("katman", "şapka")  # isteğe bağlı parça yalnızca yere tam uyuyorsa konur
    return [y for y, t in TARZLAR.items() if set(t[:1] if ilk_tarz else t) & set(p["tarzlar"])]


def _yalniz_onunla(parcalar: list[dict[str, Any]], secili: dict[str, Any]) -> list[dict[str, Any]]:
    """Seçilen parçanın yerini tutacak öbür parçaları çıkarır; geriye yalnızca onun olduğu kombinler kalır."""
    rol = ROL[secili["tur"]]
    cikan = {"elbise": {"elbise", "üst", "alt"}, "üst": {"üst", "elbise"}, "alt": {"alt", "elbise"}}.get(
        rol, {rol}
    )
    return [p for p in parcalar if p["id"] == secili["id"] or ROL.get(p["tur"]) not in cikan]


def _yanina_bulunan(parcalar: list[dict[str, Any]], secili: dict[str, Any], hava: Sinif) -> list[Yer]:
    """Seçilen parçayla temiz ve tam bir kombin kurulabilen yerler."""
    temiz = [p for p in _yalniz_onunla(parcalar, secili) if not p["kirli"]]
    return [y for y in yerleri(secili, hava) if not ele(temiz, hava, y)[2]]


def baska_kombin_var(
    uygun: list[dict[str, Any]], hava: Sinif, yasak: list[set[int]], zorunlu: int | None
) -> bool:
    """Bugün önerilmemiş kombin kaldı mı? Kalmadıysa asistana boşuna sorulmaz."""
    say = Counter(p["rol"] for p in uygun)
    sart = {p["rol"] for p in uygun if p["id"] == zorunlu} | ({"katman"} if hava == "soğuk" else set())
    toplam = (say["üst"] * say["alt"] + say["elbise"]) * say["ayakkabı"]
    for rol in ("katman", "şapka"):
        toplam *= say[rol] + (not (rol in sart and say[rol]))  # şart değilse hiç konmayabilir de
    onerilen = {frozenset(y) for y in yasak if not kontrol(list(y), uygun, hava, zorunlu)}
    return len(onerilen) < toplam


def kontrol(
    secilen: list[int], uygun: list[dict[str, Any]], hava: Sinif, zorunlu: int | None = None
) -> list[str]:
    """Kombindeki kural hatalarını döndürür; boş liste sorun yok demek."""
    rol = {p["id"]: p["rol"] for p in uygun}
    hata = [f"{n} listede yok" for n in secilen if n not in rol]
    if len(set(secilen)) != len(secilen):
        hata.append("aynı parça iki kez yazılmış")
    say = {r: sum(rol.get(n) == r for n in set(secilen)) for r in {*ROL.values()}}
    if say["elbise"]:
        beklenen = {"elbise": 1, "üst": 0, "alt": 0, "ayakkabı": 1}
    else:
        beklenen = {"üst": 1, "alt": 1, "ayakkabı": 1}
    hata += [f"{r} sayısı {say[r]}, {n} olmalı" for r, n in beklenen.items() if say[r] != n]
    hata += [f"{r} sayısı {say[r]}, en fazla 1 olmalı" for r in ("katman", "şapka") if say[r] > 1]
    if hava == "soğuk" and not say["katman"] and "katman" in rol.values():
        hata.append("hava soğuk, katman yok")
    if zorunlu is not None and zorunlu not in secilen:
        hata.append(f"{zorunlu} numaralı parça mutlaka olmalı")
    return hata


def hava_yaz(h: Hava | None, sinif: Sinif) -> str:
    if not h:
        return sinif
    yagis = "kar bekleniyor" if h.kar else "yağmur bekleniyor" if h.yagis >= 50 else "yağış beklenmiyor"
    return f"{sinif}, hissedilen {h.en_dusuk} ile {h.en_yuksek} derece arası, {yagis}"


def oner(
    metin: str,
    uygun: list[dict[str, Any]],
    hava: Sinif,
    yasak: list[set[int]],
    kur: Kombinci,
    kaydet: Callable[[float, str | None], None],
    zorunlu: int | None = None,
) -> KombinCevabi:
    """Kombin ister; cevap kurala uymazsa nedenini yazıp bir kez daha sorar.

    `yasak`: bugün aynı yer için önerilenler.
    """
    numaralar = sorted(p["id"] for p in uygun)

    def dene(soru: str) -> KombinCevabi:
        c = kur(soru, numaralar)
        if hatalar := kontrol(c.parcalar, uygun, hava, zorunlu):
            raise KuralHatasi(hatalar)
        if set(c.parcalar) in yasak:
            raise TekrarHatasi(["bugün bu yer için önerilen kombinin aynısı"])
        return c

    try:
        return yeniden_dene(lambda: dene(metin), kaydet)
    except KuralHatasi as h:
        ek = f"\n\nÖnceki cevabın kurala uymadı: {'; '.join(h.hatalar)}. Farklı bir kombin kur."
        return yeniden_dene(lambda: dene(metin + ek), kaydet)


def satir_yaz(p: dict[str, Any]) -> str:
    return f"{p['id']} | {p['rol']} | {' ve '.join(p['renkler'])} {p['tur']} | {', '.join(p['tarzlar'])}"


def soru_yaz(
    uygun: list[dict[str, Any]],
    hava: Sinif,
    h: Hava | None,
    yer: Yer,
    son: list[set[int]],
    zorunlu: int | None = None,
) -> str:
    metin = SORU
    if zorunlu is not None:
        metin += f" {zorunlu} numaralı parça mutlaka olsun, öbürlerini ona göre seç."
    if hava == "soğuk" and any(p["rol"] == "katman" for p in uygun):
        metin += " Hava soğuk, katman zorunlu."
    metin += f"\n\nHava: {hava_yaz(h, hava)}\nGidilecek yer: {yer}\n\nnumara | görevi | parça | tarzı\n"
    metin += "\n".join(map(satir_yaz, uygun))
    if son:
        metin += "\n\nSon kombinler, bunlardan farklı bir şey kur:\n"
        metin += "\n".join(", ".join(map(str, sorted(k))) for k in son)
    return metin


def birlestir(adlar: list[str]) -> str:
    """üst, alt ve ayakkabı"""
    return " ve ".join(filter(None, [", ".join(adlar[:-1]), adlar[-1]]))


def notlari_yaz(
    roller: set[str], yakin: dict[str, str], hava: Sinif, yer: Yer, kirliden: set[str]
) -> list[str]:
    """`kirliden`: uygun parçası olan ama o parça kirlide olduğu için başkasına bakılan görevler."""
    notlar = []
    for tarz in dict.fromkeys(yakin.values()):
        secilen = [r for r in SIRA if r in roller and yakin.get(r) == tarz]
        adlar = [ROL_ADI.get(r, r) for r in secilen]
        if adlar:
            temiz = "temiz " if kirliden & set(secilen) else ""
            notlar.append(
                f"Bu havaya uygun {temiz}{TARZLAR[yer][0]} {birlestir(adlar)} yok, {tarz} tarzından seçtim."
            )
    if hava == "soğuk" and "katman" not in roller | kirliden:
        notlar.append("Dolabında bu havaya uygun mont, ceket ya da yelek yok.")
    return notlar


def adlari(parcalar: list[dict[str, Any]]) -> str:
    adlar = [f"{' ve '.join(p['renkler'])} {p['tur']}" for p in parcalar]
    return ", ".join([*adlar[:3], f"{len(adlar) - 3} parça daha"] if len(adlar) > 4 else adlar)


def _temiz_kalmadi(eksik: list[str], kirliyle: list[dict[str, Any]]) -> str:
    """`eksik`: yalnızca parçaları kirlide olduğu için boş kalan görevler."""
    govde = [r for r in eksik if r != "ayakkabı"]
    if not set(govde) <= {
        p["rol"] for p in kirliyle
    }:  # üst ya da alt zaten yok; giyilebilecek olan elbiseydi
        govde = ["elbise"]
    bakilan = [r for r in eksik if r == "ayakkabı"]
    kirliler = [p for r in (*govde, *bakilan) for p in kirliyle if p["kirli"] and p["rol"] == r]
    if govde and govde != ["elbise"]:  # temiz bir elbise de aynı işi görürdü
        kirliler += [p for p in kirliyle if p["kirli"] and p["rol"] == "elbise"]
    return (
        f"temiz {birlestir([*govde, *bakilan])} kalmadı. Kirlide olanlar: {adlari(kirliler)}. "
        'Yıkandıysa Dolabım\'da parçaya dokunup "Yıkandı" de.'
    )


class Aday(NamedTuple):
    uygun: list[dict[str, Any]]
    yakin: dict[str, str]
    kirliyle: list[dict[str, Any]]  # kirlidekiler de temiz olsaydı seçilebilecekler
    kirliyle_yakin: dict[str, str]


def adaylari_bul(parcalar: list[dict[str, Any]], hava: Sinif, yer: Yer) -> Aday:
    """Kombine girebilecek parçalar; kombin kurulamıyorsa nedenini söyleyen 409."""
    uygun, yakin, eksik = ele([p for p in parcalar if not p["kirli"]], hava, yer)
    # Kirliler de sayılsaydı ne olurdu? Uyarıda "yok" ile "kirlide" karışmasın diye bakılır.
    kirliyle, kirliyle_yakin, hic_yok = ele([{**p, "dun": False} for p in parcalar], hava, yer)
    kirlide_kalan = [r for r in eksik if r not in hic_yok]
    if hic_yok:
        ek = (
            f"Ayrıca {_temiz_kalmadi(kirlide_kalan, kirliyle)}"
            if kirlide_kalan
            else "Ekleyince kombin kurabilirim."
        )
        raise HTTPException(409, f"Dolabında bu hava ve yer için uygun {birlestir(hic_yok)} yok. {ek}")
    if kirlide_kalan:
        raise HTTPException(409, f"Bu hava ve yer için {_temiz_kalmadi(kirlide_kalan, kirliyle)}")
    return Aday(uygun, yakin, kirliyle, kirliyle_yakin)


def notlari_topla(
    a: Aday, secilen: list[int], hava: Sinif, yer: Yer, kullanicinin: str | None = None
) -> list[str]:
    """`kullanicinin`: parçasını kullanıcının seçtiği görev; ona "başka tarzdan seçtim" denmez."""
    temiz_tarz = {p["rol"]: a.yakin.get(p["rol"]) for p in a.uygun}
    kirliden = {
        p["rol"] for p in a.kirliyle if temiz_tarz.get(p["rol"], "yok") != a.kirliyle_yakin.get(p["rol"])
    }
    roller = {p["rol"] for p in a.uygun if p["id"] in secilen}
    yakin = {r: t for r, t in a.yakin.items() if r != kullanicinin}
    notlar = notlari_yaz(roller, yakin, hava, yer, kirliden)
    onemli = {"üst", "alt", "ayakkabı"} | (roller & {"elbise"}) | ({"katman"} if hava == "soğuk" else set())
    if secilemeyen := [p for p in a.kirliyle if p["kirli"] and p["rol"] in kirliden & onemli]:
        notlar.append(f"Kirlide olduğu için seçemedim: {adlari(secilemeyen)}.")
    return notlar


def istek_yazici(kullanici_id: int) -> Callable[[float, str | None], None]:
    """Gemini'ye giden her kombin isteğini kaydeder."""

    def kaydet(sure: float, hata: str | None) -> None:
        with havuz.connection() as b:
            b.execute(
                """INSERT INTO model_istegi (kullanici_id, model, sure_ms, hata, amac)
                   VALUES (%s, %s, %s, %s, 'kombin')""",
                (kullanici_id, ayar.GEMINI_MODELI, round(sure * 1000), hata),
            )

    return kaydet


def kombin_yaz(
    b: Baglanti,
    kullanici_id: int,
    gun: date,
    yer: Yer,
    hava: Sinif,
    derece: int | None,
    cevap: KombinCevabi,
    notlar: list[str],
) -> int:
    yeni = tek(
        b,
        """INSERT INTO kombin (kullanici_id, gun, yer, hava, derece, neden, notlar, parca_sayisi)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (kullanici_id, gun, yer, hava, derece, cevap.neden, notlar, len(cevap.parcalar)),
    )
    assert yeni  # noqa: S101
    eklenen = b.execute(
        """INSERT INTO kombin_parca
           SELECT %s, id FROM parca WHERE id = ANY (%s) AND kullanici_id = %s AND NOT kirli
           FOR KEY SHARE""",
        (yeni["id"], cevap.parcalar, kullanici_id),
    )
    if eklenen.rowcount != len(cevap.parcalar):  # asistan düşünürken parça silinmiş ya da kirliye atılmış
        raise HTTPException(409, "Dolabın bu sırada değişti. Tekrar dene.")
    return int(yeni["id"])


def bugun() -> date:
    return datetime.now(SAAT_DILIMI).date()


def oku(b: Baglanti, kombin_id: int) -> dict[str, Any]:
    k = tek(
        b,
        """SELECT id, yer, hava, derece, neden, notlar, durum IS NOT DISTINCT FROM 'giyildi' AS giyildi
           FROM kombin WHERE id = %s""",
        (kombin_id,),
    )
    assert k  # noqa: S101
    parcalar = b.execute(
        """SELECT p.id, p.tur, p.renkler, k.fotograf_id
           FROM kombin_parca kp JOIN parca p ON p.id = kp.parca_id
           LEFT JOIN parca_kapak k ON k.parca_id = p.id
           WHERE kp.kombin_id = %s""",
        (kombin_id,),
    ).fetchall()
    # Parça sonradan "diğer" yapılmış olabilir; o en sona gider.
    sira = {tur: SIRA.index(rol) for tur, rol in ROL.items()}
    return {**k, "parcalar": sorted(parcalar, key=lambda p: sira.get(p["tur"], len(SIRA)))}


@yol.get("/bugun")
def bugunku(kullanici_id: Kullanici, b: Db, parca: int | None = None) -> list[dict[str, Any]]:
    """Bugün her yer için son kombin; giyilen varsa o. Sayfa yeniden açılınca kaybolmaz. En yenisi başta.

    Önerildikten sonra parçası silinen ya da kirliye atılan, giyilmemiş kombin gösterilmez.
    `parca` verilirse yalnızca o parçanın olduğu kombinlere bakılır.
    """
    satirlar = b.execute(
        """SELECT DISTINCT ON (yer) id FROM kombin
           WHERE kullanici_id = %s AND gun = %s AND durum IS DISTINCT FROM 'istemedi'
             AND EXISTS (SELECT FROM kombin_parca
                         WHERE kombin_id = kombin.id AND parca_id = coalesce(%s, parca_id))
             AND (durum = 'giyildi' OR (
                 SELECT NOT bool_or(p.kirli) AND count(*) = coalesce(kombin.parca_sayisi, count(*))
                 FROM kombin_parca kp JOIN parca p ON p.id = kp.parca_id
                 WHERE kp.kombin_id = kombin.id))
           ORDER BY yer, (durum IS NOT DISTINCT FROM 'giyildi') DESC, id DESC""",
        (kullanici_id, bugun(), parca),
    ).fetchall()
    return [oku(b, k) for k in sorted((s["id"] for s in satirlar), reverse=True)]


HAVAYA_UYMAZ = "Bu parça bugünkü havaya uygun değil."
KIRLIDE = "Bu parça kirlide. Yıkanınca onunla kombin kurabilirim."


@yol.get("/yerler/{parca_id}")
def yerler(
    parca_id: int,
    kullanici_id: Kullanici,
    havayi_getir: Annotated[Havaci, Depends(havaci)],
    hava: Sinif | None = None,
) -> dict[str, Any]:
    """Bu parçayla bugün nereler için kombin kurulabilir? Hiçbiri yoksa `neden` dolu gelir."""
    if hava is None:
        try:
            hava = havayi_getir().sinif
        except HavaHatasi:
            raise HTTPException(502, HAVA_YOK) from None
    with havuz.connection() as b:
        parcalar = b.execute(
            """SELECT id, tur, renkler, mevsimler, tarzlar, kirli, false AS dun
               FROM parca WHERE kullanici_id = %s ORDER BY id""",
            (kullanici_id,),
        ).fetchall()
    secili = next((p for p in parcalar if p["id"] == parca_id), None)
    if not secili:
        raise HTTPException(404, "Parça bulunamadı.")
    olur = [] if secili["kirli"] else _yanina_bulunan(parcalar, secili, hava)
    neden = None
    if secili["kirli"]:
        neden = KIRLIDE
    elif not yerleri(secili, hava):
        neden = HAVAYA_UYMAZ
    elif not olur:
        neden = "Dolabında bu parçanın yanına bugün giyebileceğin temiz ve uygun parçalar eksik."
    return {"yerler": olur, "neden": neden}


class Istek(BaseModel):
    yer: Yer
    hava: Sinif | None = None  # hava durumu alınamadıysa kullanıcı seçer
    istemedigi: int | None = None  # "Başka öner" denilen kombin
    parca: int | None = None  # kombinde mutlaka olması istenen parça


@yol.post("")
def kombin_oner(
    istek: Istek,
    kullanici_id: Kullanici,
    kur: Annotated[Kombinci, Depends(kombinci)],
    havayi_getir: Annotated[Havaci, Depends(havaci)],
) -> dict[str, Any]:
    h = None
    if istek.hava is None:
        try:
            h = havayi_getir()
        except HavaHatasi:
            raise HTTPException(502, HAVA_YOK) from None
    hava = h.sinif if h else istek.hava
    assert hava  # noqa: S101
    gun = bugun()
    with havuz.connection() as b:
        parcalar = b.execute(
            """SELECT id, tur, renkler, mevsimler, tarzlar, kirli,
                      EXISTS (SELECT FROM giyme WHERE parca_id = parca.id AND gun = %s) AS dun
               FROM parca WHERE kullanici_id = %s ORDER BY id""",
            (gun - timedelta(days=1), kullanici_id),
        ).fetchall()
        oncekiler = b.execute(
            """SELECT k.gun, k.yer, k.hava, array_agg(kp.parca_id) AS parcalar
               FROM kombin k JOIN kombin_parca kp ON kp.kombin_id = k.id
               WHERE k.kullanici_id = %s AND k.gun > %s
               GROUP BY k.id ORDER BY k.id DESC""",
            (kullanici_id, gun - timedelta(days=7)),
        ).fetchall()
    secili = None
    if istek.parca is not None:
        secili = next((p for p in parcalar if p["id"] == istek.parca), None)
        if not secili:
            raise HTTPException(404, "Parça bulunamadı.")
        if secili["kirli"]:
            raise HTTPException(409, KIRLIDE)
        if not (tarzi_uyan := yerleri(secili, hava)):
            raise HTTPException(409, HAVAYA_UYMAZ)
        if istek.yer not in tarzi_uyan:
            olur = _yanina_bulunan(parcalar, secili, hava)
            ek = f" Şunları seçebilirsin: {', '.join(olur)}." if olur else ""
            raise HTTPException(409, f"Bu parçanın tarzı {istek.yer} için uygun değil.{ek}")
        parcalar = _yalniz_onunla(parcalar, secili)
    aday = adaylari_bul(parcalar, hava, istek.yer)
    uygun = aday.uygun
    numaralar = {p["id"] for p in uygun}
    son = [set(k["parcalar"]) for k in oncekiler if set(k["parcalar"]) <= numaralar][:10]
    ayni = (gun, istek.yer, hava)
    yasak = [set(k["parcalar"]) for k in oncekiler if (k["gun"], k["yer"], k["hava"]) == ayni]

    baska_yok = (
        f"Bu parçayla bugün {istek.yer} için başka kombin çıkmadı."
        if secili
        else "Bu hava ve yer için bugün başka bir kombin çıkmadı."
    )
    if not baska_kombin_var(uygun, hava, yasak, istek.parca):
        raise HTTPException(409, baska_yok)

    try:
        cevap = oner(
            soru_yaz(uygun, hava, h, istek.yer, son, istek.parca),
            uygun,
            hava,
            yasak,
            kur,
            istek_yazici(kullanici_id),
            istek.parca,
        )
    except TekrarHatasi:
        raise HTTPException(409, baska_yok) from None
    except AsistanHatasi as a:
        raise HTTPException(503, str(a)) from None

    notlar = notlari_topla(aday, cevap.parcalar, hava, istek.yer, ROL[secili["tur"]] if secili else None)
    with havuz.connection() as b:
        yeni = kombin_yaz(b, kullanici_id, gun, istek.yer, hava, h.derece if h else None, cevap, notlar)
        if istek.istemedigi is not None:
            b.execute(
                "UPDATE kombin SET durum = 'istemedi' WHERE id = %s AND kullanici_id = %s AND durum IS NULL",
                (istek.istemedigi, kullanici_id),
            )
        return oku(b, yeni)


def _kilitle(b: Baglanti, kombin_id: int, kullanici_id: int) -> dict[str, Any]:
    k = tek(
        b,
        "SELECT id, gun FROM kombin WHERE id = %s AND kullanici_id = %s FOR UPDATE",
        (kombin_id, kullanici_id),
    )
    if not k:
        raise HTTPException(404, "Kombin bulunamadı.")
    return k


def _giyilenleri_yaz(b: Baglanti, kullanici_id: int, gun: date) -> None:
    """O gün giyildi denilen kombinlerin parçalarını yazar; zaten yazılı olana dokunmaz."""
    b.execute(
        """INSERT INTO giyme (parca_id, gun, kombin_id)
           SELECT kp.parca_id, k.gun, k.id FROM kombin k JOIN kombin_parca kp ON kp.kombin_id = k.id
           WHERE k.kullanici_id = %s AND k.gun = %s AND k.durum = 'giyildi' ORDER BY k.id
           ON CONFLICT DO NOTHING""",
        (kullanici_id, gun),
    )


@yol.post("/{kombin_id}/giydim", status_code=204)
def giydim(kombin_id: int, kullanici_id: Kullanici, b: Db) -> None:
    k = _kilitle(b, kombin_id, kullanici_id)
    if k["gun"] != bugun():  # sayfa dünden açık kalmış; giyme yanlış güne yazılmasın
        raise HTTPException(409, "Bu kombin önceki günden kaldı. Bugün için yenisini iste.")
    b.execute("UPDATE kombin SET durum = 'giyildi' WHERE id = %s", (kombin_id,))
    _giyilenleri_yaz(b, kullanici_id, k["gun"])


@yol.delete("/{kombin_id}/giydim", status_code=204)
def giymedim(kombin_id: int, kullanici_id: Kullanici, b: Db) -> None:
    """Yanlış basıldıysa geri alır. Ayna fotoğrafından gelen kayıt durur."""
    k = _kilitle(b, kombin_id, kullanici_id)
    b.execute("UPDATE kombin SET durum = NULL WHERE id = %s", (kombin_id,))
    b.execute("DELETE FROM giyme WHERE kombin_id = %s", (kombin_id,))
    _giyilenleri_yaz(b, kullanici_id, k["gun"])  # aynı gün giyilen başka kombindeki ortak parça kalsın
