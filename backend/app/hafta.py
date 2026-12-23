"""Haftalık plan: yarından başlayarak 5 günün kombinleri.

Bütün günler Gemini'ye tek istekle sorulur. Kurallara uymayan gün olursa yalnızca o günler bir kez daha
sorulur. Plan, günün kendi tarihiyle `kombin` tablosuna yazılır; o gün gelince "Bugün ne giysem?"de çıkar.
"""

from collections.abc import Callable
from datetime import date, timedelta
from typing import Annotated, Any, NamedTuple

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .gemini import AsistanHatasi, HaftaKombinci, KombinCevabi, hafta_kombinci, yeniden_dene
from .giris import Kullanici
from .hava import PLAN_GUNU, HaftaHavasi, Hava, HavaHatasi, hafta_havasi
from .kombin import (
    KURALLAR,
    ROL,
    Aday,
    KuralHatasi,
    Yer,
    adaylari_bul,
    adlari,
    baska_kombin_var,
    bugun,
    hava_yaz,
    istek_yazici,
    kombin_yaz,
    kontrol,
    notlari_topla,
    oku,
    satir_yaz,
)
from .veritabani import Baglanti, havuz

yol = APIRouter(prefix="/api/hafta")

GOVDE = ("üst", "alt", "elbise")  # art arda iki gün giyilmeyecek görevler
HAVA_YOK = "Hava tahmini alınamadı. Biraz sonra tekrar dene."
SORU = (
    "Sen bir kombin asistanısın. Aşağıdaki her gün için ayrı bir kombin kur; o gün yalnızca o günün "
    f"numaralarını kullan. {KURALLAR} Aynı üstü, altı ya da elbiseyi art arda iki gün seçme. Üstleri hafta "
    "boyunca olabildiğince tekrarlama."
)
GUNLER = ("Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar")
Takimlar = dict[date, set[int]]


class Gun(NamedTuple):
    """Kombini istenen gün."""

    gun: date
    yer: Yer
    hava: Hava
    aday: Aday
    yasak: list[set[int]]  # "Başka öner" denilenler


def _tekrarsiz(g: Gun, takimlar: Takimlar) -> list[dict[str, Any]]:
    """Komşu günlerde giyilenleri listeden çıkarır.

    Kombin kalmıyorsa önce alt, sonra üst tekrar edebilir; görevin tek parçası ise hiç çıkarılmaz.
    """
    komsu = takimlar.get(g.gun - timedelta(days=1), set()) | takimlar.get(g.gun + timedelta(days=1), set())
    baska = {p["rol"] for p in g.aday.uygun if p["id"] not in komsu}
    for roller in (GOVDE, ("üst", "elbise")):
        kalan = [
            p for p in g.aday.uygun if p["id"] not in komsu or p["rol"] not in baska.intersection(roller)
        ]
        if baska_kombin_var(kalan, g.hava.sinif, g.yasak, None):
            return kalan
    return g.aday.uygun


def soru_yaz(gunler: list[Gun], sabit: Takimlar, son: list[set[int]]) -> tuple[str, dict[str, list[int]]]:
    """Soruyu ve her günün seçebileceği parça numaralarını verir."""
    listeler = {f"gun{n}": _tekrarsiz(g, sabit) for n, g in enumerate(gunler, 1)}
    parcalar = {p["id"]: p for liste in listeler.values() for p in liste}
    metin = SORU + "\n\nnumara | görevi | parça | tarzı\n"
    metin += "\n".join(satir_yaz(parcalar[n]) for n in sorted(parcalar)) + "\n"
    for g, (ad, liste) in zip(gunler, listeler.items(), strict=True):
        metin += f"\n{ad}: {GUNLER[g.gun.weekday()]}, {g.yer}. Hava: {hava_yaz(g.hava, g.hava.sinif)}."
        if g.hava.sinif == "soğuk" and any(p["rol"] == "katman" for p in liste):
            metin += " Katman zorunlu."
        metin += f" Numaralar: {', '.join(str(p['id']) for p in liste)}"
    if eski := [*sabit.values(), *son, *(y for g in gunler for y in g.yasak)]:
        metin += "\n\nBunlar zaten giyilecek ya da önerildi, aynısını kurma:\n"
        metin += "\n".join(", ".join(map(str, sorted(k))) for k in eski if k)
    return metin, {ad: sorted(p["id"] for p in liste) for ad, liste in listeler.items()}


def tekrarlar(gunler: list[Gun], takimlar: Takimlar) -> dict[date, list[str]]:
    """Kaçınılabilecek tekrarlar, düzeltebilecek günün altında."""
    istenen = {g.gun: g for g in gunler}
    hatalar: dict[date, list[str]] = {}

    def kacinilir(gun: date, n: int) -> bool:
        if gun not in istenen:
            return False
        obur = {t: k for t, k in takimlar.items() if t != gun}
        return all(p["id"] != n for p in _tekrarsiz(istenen[gun], obur))

    for gun in sorted(takimlar):
        onceki = gun - timedelta(days=1)
        for n in takimlar[gun] & takimlar.get(onceki, set()):
            for suclu in (gun, onceki):
                if kacinilir(suclu, n):
                    hatalar.setdefault(suclu, []).append(f"{n} komşu günde de var")
                    break
    for g in gunler:
        obur = {t: k for t, k in takimlar.items() if t != g.gun}
        duran = [k for t, k in obur.items() if t < g.gun or t not in istenen]
        baska_var = baska_kombin_var(_tekrarsiz(g, obur), g.hava.sinif, [*obur.values(), *g.yasak], None)
        if takimlar.get(g.gun) in duran and baska_var:
            hatalar.setdefault(g.gun, []).append("başka bir günün aynısı")
    return hatalar


def planla(
    gunler: list[Gun],
    sabit: Takimlar,
    son: list[set[int]],
    kur: HaftaKombinci,
    kaydet: Callable[[float, str | None], None],
) -> dict[date, KombinCevabi]:
    """Kuralına uyan günleri verir. Tekrar iki denemede de kaçınılamadıysa gün yine de verilir."""
    secilen: dict[date, KombinCevabi] = {}

    def bozuk(g: Gun) -> list[str]:
        if g.gun not in secilen:
            return ["cevap yok"]
        parcalar = secilen[g.gun].parcalar
        ayni = ["daha önce önerilenin aynısı"] if set(parcalar) in g.yasak else []
        return kontrol(parcalar, g.aday.uygun, g.hava.sinif) + ayni

    def sor(kalan: list[Gun], ek: str) -> dict[date, list[str]]:
        """Sorar, `secilen`i günceller; düzeltilmesi gereken günleri verir."""
        duran = sabit | {t: set(c.parcalar) for t, c in secilen.items() if t not in {g.gun for g in kalan}}
        metin, numaralar = soru_yaz(kalan, duran, son)
        hatalar: dict[date, list[str]] = {}

        def dene() -> None:
            cevap = kur(metin + ek, numaralar)
            for ad, g in zip(numaralar, kalan, strict=True):
                eski = secilen.get(g.gun) if not bozuk(g) else None
                if ad in cevap:
                    secilen[g.gun] = cevap[ad]
                if eski and bozuk(
                    g
                ):  # yalnızca tekrar yüzünden sorulmuştu; yenisi kurala uymuyorsa eskisi kalır
                    secilen[g.gun] = eski
            hatalar.update({g.gun: h for g in gunler if (h := bozuk(g))})
            saglam = {t: set(c.parcalar) for t, c in secilen.items() if t not in hatalar}
            for gun, h in tekrarlar(gunler, sabit | saglam).items():
                hatalar.setdefault(gun, []).extend(h)
            if hatalar:
                raise KuralHatasi([f"{gun}: {', '.join(h)}" for gun, h in sorted(hatalar.items())])

        try:
            yeniden_dene(dene, kaydet)
        except KuralHatasi:
            pass
        return hatalar

    if hatalar := sor(gunler, ""):
        kalan = [g for g in gunler if g.gun in hatalar]
        ek = "\n\nÖnceki cevabın kurala uymadı:\n"
        ek += "\n".join(f"gun{n}: {'; '.join(hatalar[g.gun])}" for n, g in enumerate(kalan, 1))
        try:
            sor(kalan, ek)
        except AsistanHatasi:  # ikinci soruda kota doldu ya da model yoğun: sağlam günler boşa gitmesin
            pass
    return {g.gun: secilen[g.gun] for g in gunler if not bozuk(g)}


def _bugunku(b: Baglanti, kullanici_id: int) -> set[int]:
    """Bugün giyilenler; henüz kaydedilmediyse bugün için önerilen son kombin."""
    satirlar = b.execute(
        """SELECT parca_id FROM giyme JOIN parca p ON p.id = parca_id
           WHERE p.kullanici_id = %s AND gun = %s""",
        (kullanici_id, bugun()),
    ).fetchall()
    if not satirlar:
        satirlar = b.execute(
            """SELECT parca_id FROM kombin_parca WHERE kombin_id = (
                   SELECT id FROM kombin WHERE kullanici_id = %s AND gun = %s AND durum IS NULL
                   ORDER BY id DESC LIMIT 1)""",
            (kullanici_id, bugun()),
        ).fetchall()
    return {s["parca_id"] for s in satirlar}


def _plan(b: Baglanti, kullanici_id: int) -> dict[date, dict[str, Any]]:
    """Önümüzdeki günlerin geçerli kombinleri."""
    satirlar = b.execute(
        """SELECT DISTINCT ON (gun) id, gun, parca_sayisi FROM kombin
           WHERE kullanici_id = %s AND gun > %s AND durum IS NULL
             AND EXISTS (SELECT FROM kombin_parca WHERE kombin_id = kombin.id)
           ORDER BY gun, id DESC""",
        (kullanici_id, bugun()),
    ).fetchall()
    plan = {s["gun"]: oku(b, s["id"]) for s in satirlar}
    for s in satirlar:
        plan[s["gun"]]["eksik"] = len(plan[s["gun"]]["parcalar"]) < s["parca_sayisi"]
    return plan


def _uyarilar(gun: date, plan: dict[date, dict[str, Any]], dun: set[int], hava: Hava | None) -> list[str]:
    """Plan yapıldıktan sonra değişenler ve tekrarlar; her açılışta yeniden bakılır."""
    k, uyari = plan[gun], []
    roller = {ROL.get(p["tur"]) for p in k["parcalar"]}
    if k["eksik"] or "ayakkabı" not in roller or not (roller >= {"üst", "alt"} or "elbise" in roller):
        uyari.append('Bu kombinin bir parçası dolabından silindi ya da değişti. "Başka öner" de.')
    if kirliler := [p for p in k["parcalar"] if p["kirli"]]:
        uyari.append(f"Kirlide: {adlari(kirliler)}. O güne kadar yıkanmazsa bu kombin önerilmez.")
    if hava and hava.sinif != k["hava"]:
        uyari.append(f"Tahmin değişti: kombin {k['hava']} havaya göreydi, şimdi {hava.sinif} görünüyor.")
    if ayni := [p for p in k["parcalar"] if p["id"] in dun and ROL.get(p["tur"]) in GOVDE]:
        uyari.append(f"Bir gün öncekiyle aynı: {adlari(ayni)}.")
    takim = {p["id"] for p in k["parcalar"]}
    if any({p["id"] for p in plan[t]["parcalar"]} == takim for t in plan if t < gun - timedelta(days=1)):
        uyari.append("Bu kombin bu planda daha önce de var.")
    return uyari


def _goster(kullanici_id: int, hava: dict[date, Hava]) -> list[dict[str, Any]]:
    with havuz.connection() as b:
        plan = _plan(b, kullanici_id)
        giyilen = _bugunku(b, kullanici_id)
        kirli = {
            s["id"]
            for s in b.execute("SELECT id FROM parca WHERE kullanici_id = %s AND kirli", (kullanici_id,))
        }
    for k in plan.values():
        k["parcalar"] = [{**p, "kirli": p["id"] in kirli} for p in k["parcalar"]]
    sonuc = []
    for n in range(1, PLAN_GUNU + 1):
        gun = bugun() + timedelta(days=n)
        dunku = plan.get(gun - timedelta(days=1))
        dun = giyilen if n == 1 else {p["id"] for p in dunku["parcalar"]} if dunku else set()
        uyarilar = _uyarilar(gun, plan, dun, hava.get(gun)) if gun in plan else []
        sonuc.append({"gun": gun, "hava": hava.get(gun), "kombin": plan.get(gun), "uyarilar": uyarilar})
    return sonuc


@yol.get("")
def hafta(
    kullanici_id: Kullanici, havayi_getir: Annotated[HaftaHavasi, Depends(hafta_havasi)]
) -> dict[str, Any]:
    try:
        hava = havayi_getir()
    except HavaHatasi:  # plan yine de görünsün
        hava = {}
    return {"gunler": _goster(kullanici_id, hava), "hatalar": {}}


def _eskiyi_kaldir(b: Baglanti, kullanici_id: int, gun: date, begenilmedi: bool = False) -> None:
    """Beğenilmeyen kombin bir daha önerilmesin diye kalır; yalnızca plandan çıkarılan silinir."""
    kosul = "WHERE kullanici_id = %s AND gun = %s AND durum IS NULL"
    islem = "UPDATE kombin SET durum = 'istemedi'" if begenilmedi else "DELETE FROM kombin"
    b.execute(f"{islem} {kosul}".encode(), (kullanici_id, gun))


class GunIstegi(BaseModel):
    gun: date
    yer: Yer | None = None  # boşsa o günün planı kaldırılır
    yenile: bool = False  # "Başka öner"


class PlanIstegi(BaseModel):
    gunler: list[GunIstegi] = Field(min_length=1, max_length=PLAN_GUNU)


@yol.post("")
def hazirla(
    istek: PlanIstegi,
    kullanici_id: Kullanici,
    kur: Annotated[HaftaKombinci, Depends(hafta_kombinci)],
    havayi_getir: Annotated[HaftaHavasi, Depends(hafta_havasi)],
) -> dict[str, Any]:
    """Yalnızca değişen günleri hazırlar. Kurulamayan günün nedeni `hatalar`da; o günün eski planı durur."""
    simdi = bugun()
    tarihler = {i.gun for i in istek.gunler}
    if len(tarihler) != len(istek.gunler):
        raise HTTPException(422, "Aynı gün iki kez yazılmış.")
    if not all(simdi < t <= simdi + timedelta(days=PLAN_GUNU) for t in tarihler):
        raise HTTPException(409, "Gün değişti, plan yenilendi. Seçimlerine bakıp tekrar dene.")
    try:
        hava = havayi_getir()
    except HavaHatasi:
        if any(i.yer for i in istek.gunler):
            raise HTTPException(502, HAVA_YOK) from None
        hava = {}  # yalnızca plan kaldırılıyor

    with havuz.connection() as b:
        plan = _plan(b, kullanici_id)
        parcalar = b.execute(
            """SELECT id, tur, renkler, mevsimler, tarzlar, kirli, false AS dun
               FROM parca WHERE kullanici_id = %s ORDER BY id""",
            (kullanici_id,),
        ).fetchall()
        giyilen = _bugunku(b, kullanici_id)
        gecmis = b.execute(
            """SELECT k.gun, k.yer, array_agg(kp.parca_id) AS parcalar
               FROM kombin k JOIN kombin_parca kp ON kp.kombin_id = k.id
               WHERE k.kullanici_id = %s AND k.gun > %s GROUP BY k.id ORDER BY k.id DESC""",
            (kullanici_id, simdi - timedelta(days=7)),
        ).fetchall()

    istenen = [
        i for i in istek.gunler if i.yer and (i.yenile or i.gun not in plan or plan[i.gun]["yer"] != i.yer)
    ]
    kaldirilan = [i.gun for i in istek.gunler if not i.yer]
    gunler: list[Gun] = []
    hatalar: dict[date, str] = {}
    for i in sorted(istenen, key=lambda i: i.gun):
        assert i.yer  # noqa: S101
        if not (h := hava.get(i.gun)):
            hatalar[i.gun] = HAVA_YOK
            continue
        yasak = [set(k["parcalar"]) for k in gecmis if (k["gun"], k["yer"]) == (i.gun, i.yer)]
        try:
            g = Gun(i.gun, i.yer, h, adaylari_bul(parcalar, h.sinif, i.yer), yasak if i.yenile else [])
        except HTTPException as e:
            hatalar[i.gun] = e.detail
            continue
        if baska_kombin_var(g.aday.uygun, h.sinif, g.yasak, None):
            gunler.append(g)
        else:
            hatalar[i.gun] = "Bu gün ve yer için başka bir kombin çıkmadı."

    secilen: dict[date, KombinCevabi] = {}
    if gunler:
        degisen = {g.gun for g in gunler} | set(kaldirilan)
        sabit = {t: {p["id"] for p in k["parcalar"]} for t, k in plan.items() if t not in degisen}
        son = [set(k["parcalar"]) for k in gecmis if k["gun"] <= simdi][:10]
        try:
            secilen = planla(gunler, sabit | {simdi: giyilen}, son, kur, istek_yazici(kullanici_id))
        except AsistanHatasi as a:
            raise HTTPException(503, str(a)) from None
        hatalar |= {
            g.gun: "Asistan bu gün için kombin kuramadı. Tekrar dene." for g in gunler if g.gun not in secilen
        }

    yenilenen = {i.gun for i in istenen if i.yenile}
    with havuz.connection() as b:
        # İki sekme aynı anda kaydederse sıraya girsinler.
        b.execute("SELECT 1 FROM kullanici WHERE id = %s FOR NO KEY UPDATE", (kullanici_id,))
        for gun in kaldirilan:
            _eskiyi_kaldir(b, kullanici_id, gun)
        for g in gunler:
            if not (c := secilen.get(g.gun)):
                continue
            notlar = notlari_topla(g.aday, c.parcalar, g.hava.sinif, g.yer)
            try:
                with b.transaction():  # biri kaydedilemezse öbür günler kalsın
                    _eskiyi_kaldir(b, kullanici_id, g.gun, begenilmedi=g.gun in yenilenen)
                    kombin_yaz(b, kullanici_id, g.gun, g.yer, g.hava.sinif, g.hava.derece, c, notlar)
            except HTTPException as e:
                hatalar[g.gun] = e.detail
    return {"gunler": _goster(kullanici_id, hava), "hatalar": hatalar}
