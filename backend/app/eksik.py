"""Dolabımda ne eksik? En çok işe yarayacak tek parçayı kurallar bulur; model kullanılmaz."""

from collections import Counter, defaultdict
from collections.abc import Iterator
from typing import Any

from fastapi import APIRouter, HTTPException

from .alayim import dolabi_oku, durumlar, karar_ver, renk_uyar
from .giris import Kullanici
from .kombin import ROL, TARZLAR, Yer, birlestir
from .veritabani import Db

yol = APIRouter(prefix="/api/eksik")

Durum = tuple[str, Yer]  # (mevsim, yer)
Parca = dict[str, Any]
# Bir yer için bu kadar kombin varsa orada eksik yok sayılır.
# Okula haftada beş gün gidilir, iş görüşmesi seyrektir.
YETER: dict[Yer, int] = {
    "okul": 5, "arkadaşlarla kahve": 2, "iş görüşmesi": 1, "yürüyüş": 2, "akşam yemeği": 2,
}  # fmt: skip
MEVSIMDE = {"yaz": "yazın", "bahar": "baharda", "kış": "kışın"}
HEP = list(MEVSIMDE)
# Önerilebilecek parçalar: ad, tür, renkler, mevsimler, tarzlar. Renkler her şeyle giyilebilenlerden.
# İki parça aynı işi görüyorsa listede önce gelen önerilir.
KATALOG: list[tuple[str, str, list[str], list[str], list[str]]] = [
    ("tişört", "tişört", ["beyaz", "siyah", "gri", "lacivert"], ["yaz", "bahar"], ["günlük", "spor"]),
    ("gömlek", "gömlek", ["beyaz", "gri", "lacivert"], HEP, ["günlük", "iş", "şık"]),
    ("polo tişört", "polo", ["lacivert", "beyaz", "siyah"], ["yaz", "bahar"], ["günlük", "iş"]),
    ("uzun kollu üst", "uzun kollu", ["siyah", "gri", "beyaz", "lacivert"], ["bahar", "kış"], ["günlük"]),
    ("sweatshirt", "sweatshirt", ["gri", "siyah", "lacivert"], ["bahar", "kış"], ["günlük", "spor"]),
    ("kot pantolon", "pantolon", ["mavi", "siyah", "gri"], HEP, ["günlük"]),
    ("kumaş pantolon", "pantolon", ["siyah", "lacivert", "gri"], HEP, ["iş", "şık"]),
    ("eşofman altı", "eşofman", ["gri", "siyah", "lacivert"], HEP, ["günlük", "spor"]),
    ("şort", "şort", ["lacivert", "siyah", "gri", "bej"], ["yaz"], ["günlük", "spor"]),
    ("etek", "etek", ["siyah", "lacivert", "gri"], HEP, ["günlük", "iş", "şık"]),
    ("elbise", "elbise", ["siyah", "lacivert"], HEP, ["günlük", "iş", "şık"]),
    ("spor ayakkabı", "ayakkabı", ["beyaz", "siyah", "gri"], HEP, ["günlük", "spor"]),
    ("klasik ayakkabı", "ayakkabı", ["siyah", "kahverengi"], HEP, ["iş", "şık"]),
    ("mont", "mont", ["siyah", "lacivert", "gri"], ["kış"], ["günlük"]),
]
YALNIZ_VARSA = {"etek", "elbise"}  # giymeyen birine önerilmesin

Roller = dict[str, list[Parca]]
Kombin = tuple[set[Durum], list[Parca]]


def _rollere_ayir(parcalar: list[Parca]) -> Roller:
    roller: Roller = {r: [] for r in ROL.values()}
    for p in parcalar:
        if p["tur"] in ROL:
            roller[ROL[p["tur"]]].append({**p, "durumlar": durumlar(p)})
    return roller


def _kombinler(r: Roller) -> Iterator[Kombin]:
    """Üst + alt + ayakkabı ya da elbise + ayakkabı; renkleri uyan ve aynı yerde giyilebilenler."""
    ikililer = [([e], e["durumlar"]) for e in r["elbise"]]
    ikililer += [
        ([u, a], u["durumlar"] & a["durumlar"]) for u in r["üst"] for a in r["alt"] if renk_uyar(u, a)
    ]
    for parcalar, ortak in ikililer:
        for ay in r["ayakkabı"]:
            nerede = ortak & ay["durumlar"]
            if nerede and all(renk_uyar(p, ay) for p in parcalar):
                yield nerede, [*parcalar, ay]


def _kislik_var(r: Roller) -> bool:
    return any("kış" in k["mevsimler"] for k in r["katman"])


def _say(kombinler: list[Kombin]) -> Counter[Durum]:
    return Counter(d for nerede, _ in kombinler for d in nerede)


def _kissiz(kombinler: list[Kombin]) -> list[Kombin]:
    return [(n, p) for nerede, p in kombinler if (n := {d for d in nerede if d[0] != "kış"})]


def _parca_ekle(r: Roller, eski: list[Kombin], aday: Parca) -> list[Kombin]:
    """Aday dolaba girince kurulabilecek, içinde adayın olduğu kombinler."""
    rol = ROL[aday["tur"]]
    if rol == "katman":  # yalnızca kışlık katman hiç yokken işe yarar
        kis = [({d for d in nerede if d[0] == "kış"}, p) for nerede, p in eski]
        return [(n, [*p, aday]) for n, p in kis if n and all(renk_uyar(aday, x) for x in p)]
    yalniz = {**r, rol: [aday]}
    if rol in ("üst", "alt"):
        yalniz["elbise"] = []
    elif rol == "elbise":
        yalniz["üst"] = []
    return list(_kombinler(yalniz))


def _cumleler(gruplar: dict[str, list[Durum]]) -> list[str]:
    """Aynı şeyin söyleneceği yer ve mevsimleri tek cümlede toplar: "Yazın ve kışın okul için …"."""
    cumleler = []
    for metin, liste in gruplar.items():
        mevsimler: dict[tuple[Yer, ...], list[str]] = defaultdict(list)
        for m in HEP:
            if yerler := tuple(y for y in YETER if (m, y) in liste):
                mevsimler[yerler].append(MEVSIMDE[m])
        for yerler, ne_zaman in mevsimler.items():
            nereye = "" if len(yerler) == len(YETER) else f"{birlestir(list(yerler))} için "
            c = f"{birlestir(ne_zaman)} {nereye}{metin}"
            cumleler.append(c[0].upper() + c[1:])
    return cumleler


def _ornek(r: Roller, yeni: list[Kombin], acilan: list[Durum], once: Counter[Durum]) -> dict[str, Any]:
    """En çok ihtiyaç olan yer için, oraya en çok yakışan parçalarla bir kombin."""
    mevsim, yer = min(acilan, key=lambda d: once[d])
    parcalar = max(
        (p for nerede, p in yeni if (mevsim, yer) in nerede),
        key=lambda p: sum(TARZLAR[yer][0] in x["tarzlar"] for x in p),
    )
    if mevsim == "kış" and not any(ROL[p["tur"]] == "katman" for p in parcalar):
        mont = [
            k
            for k in r["katman"]
            if (mevsim, yer) in k["durumlar"] and all(renk_uyar(k, p) for p in parcalar)
        ]
        parcalar = [*mont[:1], *parcalar]
    return {
        "baslik": f"{MEVSIMDE[mevsim].capitalize()} {yer} için örnek",
        "parcalar": [{k: p[k] for k in ("id", "tur", "renkler", "fotograf_id")} for p in parcalar if p["id"]],
    }


def _cevap(sonuc: str, baslik: str, nedenler: list[str], **ek: Any) -> dict[str, Any]:
    return {"sonuc": sonuc, "baslik": baslik, "nedenler": nedenler, "oneri": None, "ornek": None, **ek}


def _mevsimi_eksik(r: Roller, eski: list[Kombin], aday: Parca, acilan: list[Durum]) -> list[str]:
    """Aynı türden parça yalnızca mevsimi yanlış girildiği için sayılmıyor olabilir; almadan önce söylenir."""
    for p in r[ROL[aday["tur"]]]:
        if p["tur"] != aday["tur"]:
            continue
        her_mevsim = {**p, "mevsimler": HEP}
        yeni = _say(_parca_ekle(r, eski, {**her_mevsim, "durumlar": durumlar(her_mevsim)}))
        if ne_zaman := [MEVSIMDE[m] for m in HEP if any(d[0] == m and yeni[d] for d in acilan)]:
            ad = f"{' ve '.join(p['renkler'])} {p['tur']}"
            return [f"Dolabında {ad} var. {birlestir(ne_zaman).capitalize()} da giyiyorsan mevsimini düzelt."]
    return []


def bul(dolap: list[Parca]) -> dict[str, Any]:
    r = _rollere_ayir(dolap)
    eski = list(_kombinler(r))
    kislik = _kislik_var(r)
    once = _say(eski if kislik else _kissiz(eski))
    az = [(m, y) for m in HEP for y in YETER if once[m, y] < YETER[y]]
    if not az:
        return _cevap(
            "alma", "Bir şey alma", ["Her mevsimde, gideceğin her yer için yeterince kombinin var."]
        )

    en_iyi: tuple[tuple[int, int], dict[str, Any], Parca, list[Kombin], list[Durum]] | None = None
    for ad, tur, renkler, mevsimler, tarzlar in KATALOG:
        if (tur in YALNIZ_VARSA and not any(p["tur"] == tur for p in dolap)) or (
            ROL[tur] == "katman" and kislik
        ):
            continue
        aday = {"id": 0, "tur": tur, "renkler": renkler[:1], "mevsimler": mevsimler, "tarzlar": tarzlar}
        yeni = _parca_ekle(r, eski, {**aday, "durumlar": durumlar(aday)})
        if ROL[tur] != "katman" and not kislik:
            yeni = _kissiz(yeni)
        artis = _say(yeni)
        acilan = [d for d in az if artis[d]]
        # Zaten yeten yerlere kattığı sayılmaz: yazlık üst eksikse gömlek, kışın da giyiliyor diye öne geçmez.
        kapatan = sum(not nerede.isdisjoint(acilan) for nerede, _ in yeni)
        puan = (sum(min(artis[m, y], YETER[y] - once[m, y]) for m, y in acilan), kapatan)
        if not acilan or (en_iyi and puan <= en_iyi[0]):
            continue
        # Önerip sonra "Bunu alayım mı?" ekranında "bekle" dememek için aynı kurala sorulur.
        uygun = [k for k in renkler if karar_ver({**aday, "renkler": [k]}, dolap)["karar"] == "al"]
        if uygun:
            oneri = {"ad": ad, "renkler": uygun, "mevsimler": mevsimler, "tarzlar": tarzlar}
            en_iyi = (puan, oneri, aday, yeni, acilan)

    gruplar: dict[str, list[Durum]] = defaultdict(list)
    if en_iyi:
        (_, kapatan), oneri, aday, yeni, acilan = en_iyi
        for d in acilan:
            gruplar[f"yalnızca {once[d]} kombinin var." if once[d] else "hiç kombinin yok."].append(d)
        if oneri["ad"] == "mont":
            nedenler = ["Kışın üstüne giyecek mont, ceket ya da yeleğin yok."]
        else:
            nedenler = [*_cumleler(gruplar), f"Bu parçayla {kapatan} kombin kurabilirsin."]
            nedenler += _mevsimi_eksik(r, eski, aday, acilan)
        if {y for _, y in acilan} == {"iş görüşmesi"}:
            nedenler.append("Yakında iş görüşmen yoksa almana gerek yok.")
        baslik = (
            "Şart değil ama işine yarar:" if all(once[d] for d in acilan) else "En çok işine yarayacak parça:"
        )
        return _cevap("al", baslik, nedenler, oneri=oneri, ornek=_ornek(r, yeni, acilan, once))

    if yok := [g for g in ("üst", "alt", "ayakkabı") if not r[g] and not (r["elbise"] and g != "ayakkabı")]:
        nedenler = [f"Kombin kurmak için dolabında {birlestir(yok)} eksik."]
        if not kislik:
            nedenler.append("Kışın bir de mont gerekir.")
        return _cevap("yetmez", "Tek parça yetmiyor", nedenler)
    for d in az:
        eksik = [g for g in ("üst", "alt", "ayakkabı") if not any(d in p["durumlar"] for p in r[g])]
        if any(d in e["durumlar"] for e in r["elbise"]):
            eksik = [g for g in eksik if g == "ayakkabı"]
        if d[0] == "kış" and not kislik:
            eksik.append("mont")
        if not once[d] and eksik:
            gruplar[f"giyecek {birlestir(eksik)} yok."].append(d)
    if {y for _, y in az} == {"iş görüşmesi"}:  # günlük dolabı tam olan kişi üç parça almaya itilmesin
        ek = ["Yakında iş görüşmen yoksa bir şey almana gerek yok."]
        return _cevap("alma", "Günlük dolabın yeterli", _cumleler(gruplar) + ek)
    if gruplar:
        return _cevap("yetmez", "Tek parça yetmiyor", _cumleler(gruplar))
    return _cevap("alma", "Bir şey alma", ["Tek bir parça almak dolabına yeni bir şey katmıyor."])


@yol.get("")
def eksik(kullanici_id: Kullanici, b: Db) -> dict[str, Any]:
    dolap = dolabi_oku(b, kullanici_id)
    if not dolap:
        raise HTTPException(409, "Dolabın boş. Önce birkaç parça ekle, sonra neyin eksik olduğuna bakalım.")
    return bul(dolap)
