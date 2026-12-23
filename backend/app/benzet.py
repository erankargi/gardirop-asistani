"""Bu kombini bende kur: görseldeki her parçanın dolaptaki en yakınını kurallar bulur, model kullanılmaz."""

from itertools import combinations, product
from typing import Annotated, Any, NamedTuple, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field

from .alayim import NOTR, YAKIN_RENK, dolabi_oku, renk_uyar
from .gemini import YerBulucu, yer_bulucu
from .giris import Kullanici
from .gorsel import figur
from .kesim import Kesici, kesici
from .kiyafet import Mevsim, Ozellikler
from .kombin import ROL, ROL_ADI, SIRA, birlestir
from .veritabani import Db, havuz

yol = APIRouter(prefix="/api/benzet")

# Uzaklık puanı: 0 aynısı. Tür, renk, tarz ve mevsim farkları toplanır, en düşük puanlı parça seçilir.
YAKIN_TUR = ({"tişört", "polo"}, {"uzun kollu", "sweatshirt"}, {"ceket", "mont"})
KISA_ALT = {"şort", "etek"}  # pantolon yerine şort, renginden bağımsız olarak kombini değiştirir
YAKIN_RENKLER = (
    {"siyah", "lacivert"}, {"siyah", "gri"}, {"gri", "beyaz"}, {"bej", "kahverengi"}, {"lacivert", "mavi"},
    {"mavi", "turkuaz"}, {"turkuaz", "yeşil"}, {"lila", "pembe"}, {"lila", "mor"}, {"pembe", "kırmızı"},
    {"kırmızı", "turuncu"}, {"turuncu", "sarı"},
)  # fmt: skip
BULUNAMADI = 10.0  # karşılığı olmayan parçanın puanı; her gerçek uzaklıktan pahalıdır


def tur_farki(a: str, b: str) -> int:
    if a == b:
        return 0
    if KISA_ALT & {a, b}:
        return 4
    return 1 if {a, b} in YAKIN_TUR else 2


def _iki_renk(a: str, b: str, pantolon: bool) -> float:
    if a == b:
        return 0
    # Mavi pantolon kottur: her renkle giyilir, yerini en iyi siyah pantolon tutar.
    if pantolon and {a, b} == {"mavi", "siyah"}:
        return 1.5
    notr = NOTR | ({"mavi"} if pantolon else set())
    x, y = YAKIN_RENK.get(a, a), YAKIN_RENK.get(b, b)
    if x == y:
        return 0.5
    if {a, b} in YAKIN_RENKLER:
        return 1
    return 2 if {x, y} <= notr else 3


def renk_farki(a: dict[str, Any], b: dict[str, Any]) -> float:
    """Her rengin öbür parçadaki en yakınına uzaklığı, iki yönün ortalaması."""
    pantolon = a["tur"] == b["tur"] == "pantolon"

    def yon(x: list[str], y: list[str]) -> float:
        return sum(min(_iki_renk(r, q, pantolon) for q in y) for r in x) / len(x)

    return (yon(a["renkler"], b["renkler"]) + yon(b["renkler"], a["renkler"])) / 2


def fark(aranan: dict[str, Any], p: dict[str, Any]) -> float:
    return (
        tur_farki(aranan["tur"], p["tur"])
        + renk_farki(aranan, p)
        + (not set(aranan["tarzlar"]) & set(p["tarzlar"]))
    )


def uzaklik(aranan: dict[str, Any], p: dict[str, Any], mevsim: Mevsim) -> float:
    return fark(aranan, p) + (mevsim not in aranan["mevsimler"])


def acikla(aranan: dict[str, Any], p: dict[str, Any]) -> str:
    renk = renk_farki(aranan, p)
    ortak_renk = bool(set(aranan["renkler"]) & set(p["renkler"]))
    farkli = [
        ad
        for ad, var in (
            ("türü", aranan["tur"] != p["tur"]),
            ("rengi", renk > 1 and not ortak_renk),
            ("tarzı", not set(aranan["tarzlar"]) & set(p["tarzlar"])),
            ("mevsimi", not set(aranan["mevsimler"]) & set(p["mevsimler"])),
        )
        if var
    ]
    ek = "" if not renk or "rengi" in farkli else "rengi kısmen aynı" if ortak_renk else "rengi yakın"
    if not farkli:
        return f"Türü aynı, {ek}." if ek else "Türü ve rengi aynı."
    metin = f"{birlestir(farkli)} farklı" + (f", {ek}." if ek else ".")
    return metin[0].upper() + metin[1:]


def cakisir(a: str, b: str) -> bool:
    """Kombinde her görevden bir parça olur; elbise üstün ve altın yerini tutar."""
    return a == b or ("elbise" in (a, b) and bool({a, b} & {"üst", "alt"}))


def ilk_secim(parcalar: list[dict[str, Any]]) -> list[int]:
    secili: list[int] = []
    for i, p in enumerate(parcalar):
        rol = ROL.get(p["tur"])
        if rol and not any(cakisir(rol, ROL[parcalar[n]["tur"]]) for n in secili):
            secili.append(i)
    return secili


class Kurulan(NamedTuple):
    mevsim: Mevsim
    puan: float
    eslesen: dict[int, dict[str, Any]]  # görseldeki parçanın sırası → dolaptaki
    eklenen: list[dict[str, Any]]  # görselde olmayan ama kombin için gereken parçalar
    eksik: list[str]


def _gereken(roller: set[str]) -> list[str]:
    return ["elbise", "ayakkabı"] if "elbise" in roller else ["üst", "alt", "ayakkabı"]


def _mevsimde_kur(aranan: dict[int, dict[str, Any]], dolap: list[dict[str, Any]], mevsim: Mevsim) -> Kurulan:
    adaylar = [p for p in dolap if mevsim in p["mevsimler"]]
    puan = 0.0
    eslesen: dict[int, dict[str, Any]] = {}
    for i, a in aranan.items():
        ayni_gorev = [p for p in adaylar if ROL.get(p["tur"]) == ROL[a["tur"]]]
        if not ayni_gorev:
            puan += BULUNAMADI
            continue
        # Eşitse türü aynı olan, o da eşitse daha çok giyilen seçilir.
        en_yakin = min(
            ayni_gorev,
            key=lambda p: (uzaklik(a, p, mevsim), tur_farki(a["tur"], p["tur"]), -p["giyme_sayisi"]),
        )
        eslesen[i] = en_yakin
        puan += uzaklik(a, en_yakin, mevsim)
    roller = {ROL[a["tur"]] for a in aranan.values()}
    tarzlar = {t for a in aranan.values() for t in a["tarzlar"]}
    eklenen = _tamamla(
        [r for r in _gereken(roller) if r not in roller],
        [
            p
            for p in adaylar
            if tarzlar & set(p["tarzlar"]) and all(renk_uyar(p, q) for q in eslesen.values())
        ],
    )
    olan = {ROL[p["tur"]] for p in [*eslesen.values(), *eklenen]}
    return Kurulan(mevsim, puan, eslesen, eklenen, [r for r in _gereken(roller) if r not in olan])


def _tamamla(roller: list[str], adaylar: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Gereken görevlere renkleri birbiriyle de uyan parçalar: önce çok görevi dolduran, sonra çok giyilen."""
    adaylar = sorted(adaylar, key=lambda p: -p["giyme_sayisi"])
    # Boş seçenek: o görevde uyan yoksa öbürleri yine de eklenir.
    secenekler = [[*[p for p in adaylar if ROL.get(p["tur"]) == r][:20], None] for r in roller]
    en_iyi: list[dict[str, Any]] = []
    for secim in product(*secenekler):
        dolu = [p for p in secim if p]
        if (len(dolu), sum(p["giyme_sayisi"] for p in dolu)) > (
            len(en_iyi),
            sum(p["giyme_sayisi"] for p in en_iyi),
        ) and all(renk_uyar(p, q) for p, q in combinations(dolu, 2)):
            en_iyi = dolu
    return en_iyi


def kur(aranan: dict[int, dict[str, Any]], dolap: list[dict[str, Any]]) -> Kurulan:
    """Her mevsim ayrı denenir; önce eksiği en az, sonra en yakını alınır.

    Böylece kışlık mont yazlık şortla eşleşmez, şapka uğruna ayakkabısız da kalınmaz.
    """
    # Eşitlikte görseldeki parçaların çoğunun mevsimi kazanır.
    mevsimler = sorted(get_args(Mevsim), key=lambda m: -sum(m in a["mevsimler"] for a in aranan.values()))
    return min((_mevsimde_kur(aranan, dolap, m) for m in mevsimler), key=lambda k: (len(k.eksik), k.puan))


def _ozet(p: dict[str, Any]) -> dict[str, Any]:
    return {k: p[k] for k in ("id", "tur", "renkler", "fotograf_id")}


def _ad(p: dict[str, Any]) -> str:
    return f"{' ve '.join(p['renkler'])} {p['tur']}"


def _notlar(i: int, a: dict[str, Any], k: Kurulan, dolap: list[dict[str, Any]]) -> list[str]:
    """Ne seçildi, neyi farklı; daha yakını varsa neden seçilmedi?"""
    bulunan = k.eslesen.get(i)
    ayni_gorev = [p for p in dolap if ROL.get(p["tur"]) == ROL[a["tur"]]]
    digerleri = [p for n, p in k.eslesen.items() if n != i] + k.eklenen

    def daha_yakin(adaylar: list[dict[str, Any]]) -> dict[str, Any] | None:
        p = min(adaylar, key=lambda p: fark(a, p), default=None)
        return p if p and (not bulunan or fark(a, p) < fark(a, bulunan)) else None

    if bulunan:
        notlar = [f"Sende: {_ad(bulunan)}.", acikla(a, bulunan)]
    else:
        gorev = ROL_ADI.get(ROL[a["tur"]], ROL[a["tur"]])
        notlar = [f"Dolabında bu kombine uyan temiz {gorev} bulamadım."]
    if p := daha_yakin([p for p in ayni_gorev if p["kirli"] and k.mevsim in p["mevsimler"]]):
        notlar.append(f"{'Daha yakını kirlide' if bulunan else 'Kirlide olan var'}: {_ad(p)}.")
    # Öbür parçaların hepsiyle ortak mevsimi olmayanlar
    mevsimler = set(get_args(Mevsim)).intersection(*(p["mevsimler"] for p in digerleri))
    if p := daha_yakin([p for p in ayni_gorev if not p["kirli"] and not mevsimler & set(p["mevsimler"])]):
        notlar.append(
            f"{'Daha yakını' if bulunan else 'Dolabında'} {_ad(p)} var ama "
            "öbür parçalarla aynı mevsimde giyilmiyor."
        )
    return notlar


def _secilmedi(a: dict[str, Any], secilenler: list[dict[str, Any]]) -> list[str]:
    if a["tur"] not in ROL:
        return ["Ne olduğunu bilmediğim için kombine koymadım."]
    yerine = [_ad(s) for s in secilenler if cakisir(ROL[a["tur"]], ROL[s["tur"]])]
    return [f"Seçersen şunun yerine geçer: {', '.join(yerine)}."] if yerine else []


class Istek(BaseModel):
    parcalar: Annotated[list[Ozellikler], Field(min_length=1, max_length=12)]
    secili: list[int] | None = None  # boşsa her görevden ilk parça alınır
    ekle: int | None = None  # seçime katılacak parça; aynı görevdeki seçili parçanın yerine geçer


@yol.post("")
def benzet(istek: Istek, kullanici_id: Kullanici, b: Db) -> dict[str, Any]:
    parcalar = [p.model_dump() for p in istek.parcalar]
    secili = ilk_secim(parcalar) if istek.secili is None else sorted(set(istek.secili))
    if istek.ekle is not None and 0 <= istek.ekle < len(parcalar):
        rol = ROL.get(parcalar[istek.ekle]["tur"])
        secili = [i for i in secili if i != istek.ekle]
        if rol:
            kalan = [i for i in secili if not cakisir(rol, ROL.get(parcalar[i]["tur"], ""))]
            secili = sorted([*kalan, istek.ekle])
    if any(not 0 <= i < len(parcalar) or parcalar[i]["tur"] not in ROL for i in secili):
        raise HTTPException(422, "Bu parça kombine konamıyor. Türünü düzelt ya da seçimini kaldır.")
    roller = [ROL[parcalar[i]["tur"]] for i in secili]
    if any(cakisir(r, s) for n, r in enumerate(roller) for s in roller[:n]):
        raise HTTPException(422, "Kombinde her görevden bir parça olur. Fazla olanın seçimini kaldır.")
    dolap = dolabi_oku(b, kullanici_id)
    if not dolap:
        raise HTTPException(409, "Dolabın boş, kombin kuracak bir şey yok. Önce birkaç parça ekle.")
    aranan = {i: parcalar[i] for i in secili}
    k = kur(aranan, [p for p in dolap if not p["kirli"]]) if secili else Kurulan("yaz", 0, {}, [], [])
    kombin = [*k.eslesen.values(), *k.eklenen]
    ortak = [m for m in get_args(Mevsim) if kombin and all(m in p["mevsimler"] for p in kombin)]
    return {
        "parcalar": [
            {
                "kombine_girer": p["tur"] in ROL,
                "secili": i in aranan,
                "bulunan": _ozet(k.eslesen[i]) if i in k.eslesen else None,
                "notlar": _notlar(i, p, k, dolap) if i in aranan else _secilmedi(p, list(aranan.values())),
            }
            for i, p in enumerate(parcalar)
        ],
        "kombin": [_ozet(p) for p in sorted(kombin, key=lambda p: SIRA.index(ROL[p["tur"]]))],
        "eklenen": [_ad(p) for p in k.eklenen],
        "eksik": k.eksik,
        "mevsimler": ortak,
    }


@yol.get("/gorsel")
def gorsel(
    parca: Annotated[list[int], Query(min_length=1, max_length=6)],
    kullanici_id: Kullanici,
    yer_bul: Annotated[YerBulucu, Depends(yer_bulucu)],
    kes: Annotated[Kesici | None, Depends(kesici)],
    yeniden: bool = False,
) -> Response:
    """Kaydedilmemiş kombinin figürü; cevabı kombin görseliyle aynı."""
    with havuz.connection() as b:
        parcalar = b.execute(
            """SELECT p.id, p.tur, p.renkler, f.id AS fotograf_id, f.dosya
               FROM parca p JOIN parca_kapak k ON k.parca_id = p.id JOIN fotograf f ON f.id = k.fotograf_id
               WHERE p.id = ANY (%s) AND p.kullanici_id = %s""",
            (parca, kullanici_id),
        ).fetchall()
    if len(parcalar) != len(set(parca)):
        raise HTTPException(404, "Parça bulunamadı.")
    return figur(parcalar, kullanici_id, yer_bul, kes, yeniden)
