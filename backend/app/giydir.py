"""Kesilmiş parçaları tek figürün üstüne giydirir. Eksik görünen kumaş, görünen kısımdan tamamlanır."""

from typing import Any, NamedTuple

import numpy as np
import numpy.typing as npt
from PIL import Image, ImageChops, ImageColor, ImageDraw, ImageFilter, ImageOps

from .kesim import Maske, bolgeler, daralt, genislet

C = 3  # figür 320x620 birim, her birim 3 piksel
EN, BOY, ORTA = 320, 620, 160
MANKEN = "#e1e7e4"
RENK_KODU = {
    "siyah": "#1c1c1e", "beyaz": "#ffffff", "krem": "#f3e9d2", "gri": "#9a9da1", "lacivert": "#1d2b53",
    "mavi": "#2f6fd6", "açık mavi": "#a9cdf0", "turkuaz": "#35b5b0", "yeşil": "#3f8a4f", "sarı": "#f1c933",
    "turuncu": "#ec7f2b", "kırmızı": "#cf2f2f", "pembe": "#ee7fae", "lila": "#c9aee8", "mor": "#6f3fa0",
    "kahverengi": "#6d4a32", "bej": "#d8c3a0",
}  # fmt: skip
# Tür: (üst kenarın yeri, boyu). Genişlik fotoğraftaki orandan gelir.
YERI = {
    "tişört": (96, 206), "polo": (96, 206), "gömlek": (94, 214), "uzun kollu": (94, 214),
    "sweatshirt": (90, 218), "pantolon": (280, 290), "eşofman": (280, 290), "şort": (280, 152),
    "etek": (280, 166), "elbise": (94, 372),
    "ceket": (86, 246), "mont": (84, 240), "yelek": (86, 236),
}  # fmt: skip
GOVDE = [(132, 104), (146, 114), (160, 117), (174, 114), (188, 104), (212, 113), (223, 134), (217, 306),
         (103, 306), (97, 134), (108, 113)]  # fmt: skip
# Şort, etek ve elbisenin altında görünen bacaklar.
BACAK = [((126, 156, 154, 134), (426, 426, 578, 578)), ((194, 164, 166, 186), (426, 426, 578, 578))]
UZUN_KOL = [(110, 113), (95, 124), (86, 146), (63, 284), (89, 290), (113, 180)]
KISA_KOL = [(110, 113), (93, 124), (82, 146), (72, 194), (104, 202), (113, 164)]
UZUN_ALTLAR = ("pantolon", "eşofman")
ALTLAR = (*UZUN_ALTLAR, "şort", "etek")
USTLER = ("tişört", "polo", "gömlek", "uzun kollu", "sweatshirt")
KATMANLAR = ("ceket", "mont", "yelek")
KOLLU = ("ceket", "mont")  # içteki üstün kollarını örter
DAR = 0.6  # eni boyunun bundan azıysa üstün yalnızca mont aralığı görünüyordur
SIRA = ("ayakkabı", *ALTLAR, *USTLER, "elbise", *KATMANLAR, "şapka")

Piksel = npt.NDArray[np.uint8]


class Giysi(NamedTuple):
    tur: str
    renkler: list[str]
    kesim: Image.Image | None
    tekler: tuple[
        tuple[float, float], ...
    ] = ()  # ayakkabının her tekinin kesimde kapladığı en, önde duran önce


Konum = tuple[Image.Image, tuple[int, int]]


def _boyla(i: Image.Image, en: float | None = None, boy: float | None = None) -> Image.Image:
    oran = en * C / i.width if en else (boy or i.height) * C / i.height
    return i.resize((max(1, round(i.width * oran)), max(1, round(i.height * oran))), Image.Resampling.LANCZOS)


def _orta(i: Image.Image, y: float) -> Konum:
    return i, (round(ORTA * C - i.width / 2), round(y * C))


def _yumusak(a: npt.NDArray[Any], r: float) -> npt.NDArray[np.float32]:
    resim = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    return np.asarray(resim.filter(ImageFilter.GaussianBlur(r)), np.float32)


def _dalga(n: npt.NDArray[np.int64], boy: int) -> npt.NDArray[np.int64]:
    """0,1,..,boy-1,boy-1,..,1,0,0,1..: kumaş aynalanarak çoğalır, ek yeri belli olmaz."""
    k = n % (2 * boy)
    return np.where(k < boy, k, 2 * boy - 1 - k)


def puruzsuz(i: Image.Image) -> Image.Image:
    """Kesimin basamaklı kenarını düzeltir: modelin maskesi fotoğraftan çok daha küçük."""
    a = np.asarray(i).copy()
    kenar = np.clip((_yumusak(a[..., 3], 3) - 128) * 2.2 + 100, 0, 255)
    a[..., 3] = np.where(a[..., 3] > 0, kenar, 0).astype(np.uint8)
    return Image.fromarray(a)


def aynala(i: Image.Image, orta: float, sol: bool) -> Image.Image:
    """Sağlam yarıyı ortasından aynalar. `sol`: sağlam olan sol yarı."""
    k = round(i.width * orta)
    yari = i.crop((0, 0, k, i.height)) if sol else ImageOps.mirror(i.crop((k, 0, i.width, i.height)))
    a = np.asarray(yari).copy()
    # Öbür yarıdan ortada kalan ince şerit, açık yakanın içinde çizgi gibi görünür.
    dolu = a[:, ::-1, 3] > 128
    serit = np.where(dolu.all(1), a.shape[1], np.argmin(dolu, 1))
    a[(serit < 0.25 * a.shape[1])[:, None] & (np.arange(a.shape[1])[::-1] <= serit[:, None]), 3] = 0
    # Telefonun düz alt kenarı açık yakada köşe bırakır: açıklık aşağı doğru V gibi kapanır.
    bosluk = np.where((a[..., 3] > 128).any(1), np.argmax(a[:, ::-1, 3] > 128, 1), 0)
    bel = round(0.6 * i.height)
    acik = np.nonzero(bosluk[:bel])[0]
    if len(acik) and not bosluk[bel]:  # belde de açıksa önü boydan boya açıktır
        son, g = int(acik[-1]), int(bosluk[acik[-1]])
        for y in range(son + 1, min(i.height, son + 1 + 2 * g)):
            a[y, a.shape[1] - round(g - (y - son) / 2) :, 3] = 0
    yari = Image.fromarray(a)
    tam = Image.new("RGBA", (2 * yari.width, i.height))
    tam.paste(yari, (0, 0))
    tam.paste(ImageOps.mirror(yari), (yari.width, 0))
    return tam


def _yaka(i: Image.Image) -> Image.Image:
    """Fotoğraf yakadan kesilmişse üst kenar düz kalır: boyun yeri açılır, omuzlara doğru eğim verilir."""
    a = np.asarray(i).copy()
    h, w = a.shape[:2]
    dolu = np.nonzero(a[2, :, 3] > 128)[0]
    if len(dolu) < 0.12 * w:
        return i
    uzak = np.abs(np.arange(w) - w / 2)
    en, boy = 28 * C, 27 * C
    boyun = boy * np.sqrt(np.clip(1 - (uzak / en) ** 2, 0, 1))
    omuz = 0.3 * np.clip(uzak - en - 4 * C, 0, None)
    omuz = np.where(omuz < 14 * C, omuz, 14 * C)
    a[np.arange(h)[:, None] < np.maximum(boyun, omuz)[None], 3] = 0
    a[..., 3] = np.minimum(a[..., 3], _yumusak(a[..., 3], 1.2))
    return Image.fromarray(a)


def _ton(i: Image.Image, oran: float) -> tuple[int, int, int, int]:
    """Kumaşın ortanca renginin koyusu."""
    a = np.asarray(i)
    kumas = a[a[..., 3] > 200][:, :3]
    r, g, b = (np.median(kumas, 0) if len(kumas) else np.zeros(3)) * oran
    return int(r), int(g), int(b), 255


def _on_bosluk(m: Maske) -> tuple[npt.NDArray[np.int64], npt.NDArray[np.int64]]:
    """Açık montun iki yarısının arası: her satırda boşluğun ilk ve son sütunu, boşluk yoksa -1."""
    h, w = m.shape
    ilk, son = np.full(h, -1), np.full(h, -1)
    b0, b1 = round(0.2 * w), round(0.8 * w)
    for y in range(h):
        bos = np.nonzero(~m[y, b0:b1])[0] + b0
        if not len(bos):
            continue
        ara = max(np.split(bos, np.nonzero(np.diff(bos) > 1)[0] + 1), key=len)
        if len(ara) < 0.5 * w and m[y, : ara[0]].any() and m[y, ara[-1] + 1 :].any():
            ilk[y], son[y] = ara[0], ara[-1]
    return ilk, son


def _on_kenar(i: Image.Image) -> Image.Image:
    """Açık montun ön kenarları kesimde tırtıklı çıkar: eğri uydurulur, taşan silinir, eksik kumaşla dolar."""
    a = np.asarray(i).copy()
    h, w = a.shape[:2]
    ilk, son = _on_bosluk(a[..., 3] > 128)
    ys = np.arange(h)
    var = (son - ilk > 0.03 * w) & (ys > 0.16 * h)  # yakanın kendi biçimi var, ona dokunulmaz
    if var.sum() < 0.45 * h:
        return i
    orta = round(float(np.median((ilk + son)[var] / 2)))
    for kenar, yon in ((ilk - 1, 1), (w - 2 - son, -1)):  # sağ yarı aynalanır, ikisi de sol gibi işlenir
        k = var
        egri = kenar.astype(float)
        for _ in range(6):
            egri = np.polyval(np.polyfit(ys[k], kenar[k], 3), ys)
            fark = np.abs(egri - kenar)
            k = var & (fark < max(h / 120, 1.6 * float(np.median(fark[var]))))
        yari = a[:, ::yon]
        sinir = orta if yon == 1 else w - 1 - orta
        for y in ys[var]:
            e, c = int(kenar[y]), int(np.clip(egri[y], 1, sinir))
            yari[y, c + 1 : sinir + 1, 3] = 0
            if e < c < e + 0.1 * w:  # daha büyüğü tırtık değil, eksik kumaştır
                xs = np.arange(max(0, e - 4), c + 1)
                yari[y, xs] = yari[y, np.clip(2 * (e - 5) - xs, 0, w - 1)]
    a[..., 3] = np.minimum(a[..., 3], _yumusak(a[..., 3], 1.5))
    return Image.fromarray(a)


def _ac(i: Image.Image) -> Image.Image:
    """Önü kapalı montu açar ki içindeki görünsün: iki yarı, aşağı indikçe yana kayar."""
    a = np.asarray(i)
    h, w = a.shape[:2]
    m, orta = a[..., 3] > 128, w // 2
    for y in range(round(0.35 * h), round(0.8 * h), 4):
        xs = np.nonzero(m[y])[0]
        govde = m[y, w // 4 : w - w // 4]
        if not len(xs) or govde.mean() < 0.96 or abs(xs[0] + xs[-1] - w) > 0.12 * w:
            return i  # zaten açık ya da yandan çekilmiş
    pay = round(0.094 * w)
    acik = np.zeros((h, w + 2 * pay, 4), np.uint8)
    for y in range(h):
        s = round(pay * max(0.0, (y / h - 0.13) / 0.87) ** 0.8)
        acik[y, pay - s : pay - s + orta] = a[y, :orta]
        acik[y, pay + orta + s : pay + w + s] = a[y, orta:]
    return Image.fromarray(acik)


def _astar(i: Image.Image, govde: bool) -> Image.Image:
    """Montun içi: iki yaka ucunun arasında kalan ense. `govde`: açık önünden görünen astar da çizilir."""
    m = np.asarray(i)[..., 3] > 128
    h, w = m.shape
    katman = Image.new("RGBA", i.size)
    ciz = ImageDraw.Draw(katman)
    if govde:
        en, astar = 0, _ton(i, 0.6)
        for y, (x0, x1) in enumerate(zip(*_on_bosluk(m), strict=True)):
            if y > 0.5 * h and (x0 < 0 or x1 - x0 > en + 0.06 * w):
                break  # etek ucu başladı; altında kalan aralık astar değildir
            if x0 >= 0 and y > 0.04 * h:
                ciz.line([(int(x0) - 5, y), (int(x1) + 5, y)], fill=astar)
            en = int(x1 - x0)
    ust = m[: max(4, h // 10)]
    tepe = np.where(ust.any(0), np.argmax(ust, 0), h)
    sol, sag = tepe[: w // 2][::-1], tepe[w // 2 :]
    x0, x1 = w // 2 - 1 - int(np.argmin(sol)), w // 2 + int(np.argmin(sag))
    if sol.min() == h or sag.min() == h or x1 - x0 < 0.05 * w:
        return katman
    u = np.linspace(0, 1, 30)
    ys = sol.min() + (sag.min() - sol.min()) * u + 0.0175 * h * np.sin(np.pi * u)
    ense = list(zip((x0 + (x1 - x0) * u).tolist(), ys.tolist(), strict=True))
    ciz.polygon([*ense, (x1, 0.3 * h), (x0, 0.3 * h)], fill=_ton(i, 0.6 if govde else 0.4))
    ciz.line(ense, fill=_ton(i, 0.8), width=max(1, h // 240))
    return katman


def _yakali(i: Image.Image) -> tuple[Image.Image, Image.Image] | None:
    """Üstün boyun açıklığı: arkada kalan ense ve önde ince yaka bandı. Açıklık yoksa None."""
    m = np.asarray(i)[..., 3] > 128
    h, w = m.shape
    birim = h / 210
    xs = np.arange(max(0, w // 2 - round(26 * birim)), min(w, w // 2 + round(26 * birim)))
    ys = np.where(m.any(0), np.argmax(m, 0), h)[xs]
    if ys.max() >= 0.4 * h:
        return None
    n = max(1, round(3 * birim))
    ys = np.convolve(np.pad(ys, n, mode="edge"), np.ones(2 * n + 1) / (2 * n + 1), "valid")
    tepe = float(min(ys[0], ys[-1]))
    if ys.max() - tepe < 9 * birim:
        return None
    ense = [
        (float(x), tepe + 5 * birim * float(np.sin(np.pi * u)))
        for x, u in zip(xs, np.linspace(0, 1, len(xs)), strict=True)
    ]
    on = list(zip(xs.astype(float).tolist(), ys.tolist(), strict=True))
    arka = Image.new("RGBA", i.size)
    ciz = ImageDraw.Draw(arka)
    ciz.polygon([*ense, *((x, y + birim) for x, y in reversed(on))], fill=_ton(i, 0.5))
    ciz.line(ense, fill=_ton(i, 0.85), width=round(3 * birim))
    bant = Image.new("RGBA", i.size)
    ciz = ImageDraw.Draw(bant)
    ciz.line([(x, y + 1.5 * birim) for x, y in on], fill=_ton(i, 0.93), width=round(4 * birim))
    ciz.line([(x, y + 3.8 * birim) for x, y in on], fill=_ton(i, 0.72), width=max(1, round(0.7 * birim)))
    bant.putalpha(ImageChops.darker(bant.getchannel("A"), i.getchannel("A")))
    return arka, bant


def _bel(i: Image.Image) -> Image.Image:
    """Üst giysinin örttüğü bel boşluğunu, hemen altındaki kumaşı yukarı aynalayarak kapatır."""
    a = np.asarray(i).copy()
    h = i.height // 4
    dolu = np.nonzero(a[h, :, 3] > 200)[0]
    if not len(dolu):
        return i
    # Düz serilip çekilen pantolonun beli zaten tamdır: yanlar basamaksız daralır, üst kenar düzdür.
    m = a[: h + 1, dolu[0] : dolu[-1] + 1, 3] > 128
    n = max(2, h // 10)
    yanlar = [np.argmax(m[h // 8 :, ::yon], 1) for yon in (1, -1)]
    ust = np.argmax(m, 0)[m.shape[1] // 5 : -(m.shape[1] // 5) or None]
    tam_boy = i.height >= 1.5 * i.width  # dizde biten fotoğraf üstte çekilmiştir, beli hep örtülüdür
    if (
        tam_boy
        and ust.max() < 0.15 * h
        and max(np.abs(k[n:] - k[:-n]).max() for k in yanlar) < 0.05 * m.shape[1]
    ):
        return i
    for x in range(int(dolu[0]), int(dolu[-1]) + 1):
        ys = np.nonzero(a[: 2 * h, x, 3] > 200)[0]  # uzun üst, belin epey altına inebilir
        if len(ys) and ys[0] > 0:
            ilk = min(int(ys[0]) + 3, i.height - 1)
            a[:ilk, x] = a[np.minimum(2 * ilk - np.arange(ilk), i.height - 1), x]
            a[:ilk, x, 3] = 255
    return Image.fromarray(a)


def _uzat(i: Image.Image) -> Image.Image:
    """Dizde biten fotoğrafta bacakları, görünen kumaşla paçaya kadar uzatır."""
    ust = _boyla(i, en=124)
    a = np.asarray(ust, np.float32)
    h, w = a.shape[:2]
    toplam = YERI["pantolon"][1] * C
    bitis = min(round(0.86 * h), toplam - 60)  # en alttaki satırlarda zemin karışmış olabilir
    sonuc = np.zeros((toplam, w, 4), np.float32)
    sonuc[:bitis] = a[:bitis]
    orta = w // 2
    band = a[bitis - h // 3 : bitis]
    ince = np.clip(band[..., :3] - _yumusak(band[..., :3], 2), -7, 7)  # yalnızca dokuma, leke değil
    dalga = len(band) - 1 - _dalga(np.arange(toplam - bitis), len(band))
    for yan in (slice(0, orta), slice(orta, w)):
        dolu = np.nonzero((band[-12:, yan, 3] > 200).mean(0) > 0.5)[0] + yan.start
        if len(dolu) < 10:
            continue
        s0, s1 = int(dolu[0]) + 2, int(dolu[-1]) - 2
        pay = (band[:, s0:s1, 3:] > 200).astype(np.float32)
        # Yandan yana gölge korunur, boyuna leke tekrarlamasın diye ortalaması alınır.
        serit = (band[:, s0:s1, :3] * pay).sum(0) / np.maximum(pay.sum(0), 1)
        son = band[-8:, s0:s1, :3].mean(0)
        sol = yan.start == 0
        ic0 = s1 if sol else s0
        ic1 = orta - 9 * C if sol else orta + 9 * C
        dis0 = s0 if sol else s1
        dis1 = dis0 + (3 * C if sol else -3 * C)
        # Cepteki el kalçada çıkıntı bırakır: yan dikiş, bacağın geldiği yerden düz iner.
        sonuc[:bitis, slice(0, s0) if sol else slice(s1, w), 3] = 0
        for y in range(bitis, toplam):
            u = (y - bitis) / (toplam - bitis)
            ic, dis = ic0 + (ic1 - ic0) * u, dis0 + (dis1 - dis0) * u
            x0, x1 = (dis, ic) if sol else (ic, dis)
            xs = np.arange(int(x0), int(x1))
            sx = np.clip(((xs - x0) / (x1 - x0) * (s1 - s0)).astype(int), 0, s1 - s0 - 1)
            sy = int(dalga[y - bitis])
            gecis = min(1.0, (y - bitis) / (12 * C))
            renk = son[sx] * (1 - gecis) + serit[sx] * gecis
            sonuc[y, xs, :3] = renk * (1 - 0.12 * u) + ince[sy, s0 + sx] * pay[sy, sx]
            sonuc[y, xs, 3] = 255
            if toplam - 10 * C <= y < toplam - 9 * C:  # paça dikişi
                sonuc[y, xs, :3] *= 0.86
            t = np.abs((xs - x0) / (x1 - x0) * 2 - 1)
            sonuc[y, xs[toplam - y < 5 * C * t**4], 3] = 0  # paçanın köşeleri yuvarlak
    sonuc[..., 3] = _yumusak(sonuc[..., 3], 1.2)
    return Image.fromarray(np.clip(sonuc, 0, 255).astype(np.uint8))


ACIK = 200  # beyaz, krem ve açık mavinin parlaklığı bunun üstünde
GOLGE = 60  # açık renkli kumaş kayıtlı renginden bu kadar koyuysa gölgede çekilmiştir
DUZ = 4  # kumaş karesinde izin verilen parlaklık oynaması; üstünde fermuar ya da kıvrım çıkıyor


def _kumas(i: Image.Image, renk: str) -> Piksel | None:
    """Kesimdeki en büyük düz kumaş karesi: fermuarsız, yakasız. Gölgesi alınır ki çoğalınca leke yapmasın."""
    a = np.asarray(_boyla(i, boy=206))
    m = np.pad(np.cumsum(np.cumsum(a[..., 3] > 250, 0, np.int64), 1), ((1, 0), (1, 0)))
    parlak = _yumusak(a[..., :3], 2).mean(-1)
    en_duz: tuple[float, int, int, int] | None = None
    for boy in (110, 80, 54, 36):
        for y in range(0, a.shape[0] - boy, 8):
            for x in range(0, a.shape[1] - boy, 4):
                if m[y + boy, x + boy] - m[y, x + boy] - m[y + boy, x] + m[y, x] < 0.99 * boy * boy:
                    continue
                fark = float(parlak[y : y + boy, x : x + boy].std())
                if en_duz is None or fark < en_duz[0]:
                    en_duz = (fark, y, x, boy)
        if en_duz and en_duz[0] < DUZ:
            break
    if en_duz is None:
        return None
    _, y, x, boy = en_duz
    kare = a[y : y + boy, x : x + boy, :3].astype(np.float32)
    ton = kare.mean((0, 1))
    beklenen = float(np.mean(ImageColor.getrgb(RENK_KODU.get(renk, "#000000"))))
    # Beyaz ya da krem kumaş koyu çıktıysa montun gölgesindedir: aydınlık yerinin rengi alınır.
    # Koyu renklerde bakılmaz; antrasit de "gri"dir, gölgede sanılmasın.
    if a[a.shape[0] // 2 :, :, 3].max() > 250 and beklenen > ACIK and beklenen - ton.mean() > GOLGE:
        alt = a[a.shape[0] // 2 :]  # yakada içteki tişört de görünebilir
        kumas = alt[alt[..., 3] > 250][:, :3].astype(np.float32)
        isik = kumas.mean(1)
        ton = np.median(kumas[isik >= np.percentile(isik, 75)], 0)
        if beklenen - ton.mean() > 1.5 * GOLGE:  # orası da gölgede: parçanın kayıtlı rengi kullanılır
            return None
    duz = ton + (kare - _yumusak(kare, 10)) * 0.8
    return np.clip(duz, 0, 255).astype(np.uint8)


def _kalip(g: Giysi, montlu: bool) -> Konum:
    """Üstün tamamı görünmüyorsa hazır kalıbı parçanın kendi kumaşıyla, o da yoksa rengiyle doldurur."""
    kumas = _kumas(g.kesim, g.renkler[0]) if g.kesim else None
    kalip = Image.new("L", (EN * C, BOY * C), 0)
    ciz = ImageDraw.Draw(kalip)
    kol = KISA_KOL if g.tur in ("tişört", "polo") else UZUN_KOL
    parcalar = [GOVDE] if montlu else [kol, [(EN - x, y) for x, y in kol], GOVDE]
    if kumas is None:
        zemin = Image.new("RGB", kalip.size, RENK_KODU.get(g.renkler[0], "#9a9da1"))
    else:
        ys = _dalga(np.arange(BOY * C), kumas.shape[0])
        xs = _dalga(np.arange(EN * C) - ORTA * C + kumas.shape[1] // 2, kumas.shape[1])
        zemin = Image.fromarray(kumas[ys][:, xs])
    golge = Image.new("L", kalip.size, 0)
    for p in parcalar:
        nokta = [(x * C, y * C) for x, y in p]
        ciz.polygon(nokta, fill=255)
        ImageDraw.Draw(golge).line([*nokta, nokta[0]], fill=110, width=2 * C)
    # Yanlara doğru koyulaşır; düz kesilmiş kâğıt gibi durmasın.
    uzak = np.abs(np.arange(EN * C) - ORTA * C) / (62 * C)
    yan = (np.clip(uzak, 0, 1.3) ** 3 * 38).astype(np.uint8)
    zemin.paste("black", mask=Image.fromarray(np.broadcast_to(yan, (BOY * C, EN * C)).copy()))
    zemin.paste("black", mask=golge.filter(ImageFilter.GaussianBlur(2 * C)))
    zemin.putalpha(kalip.filter(ImageFilter.GaussianBlur(1.5)))
    x0, y0, x1, y1 = kalip.getbbox() or (0, 0, *kalip.size)
    return zemin.crop((x0, y0, x1, y1)), (x0, y0)


def _temiz_tek(i: Image.Image, bolge: Maske) -> Image.Image:
    """Ayakkabının bir teki, kenarındaki ip ve paça kalıntısı gibi ince çıkıntılar olmadan."""
    a = np.asarray(i).copy()
    yer = np.asarray(Image.fromarray(bolge).resize(i.size, Image.Resampling.NEAREST))
    m = genislet(yer, max(1, i.width // 100)) & (a[..., 3] > 128)
    r = max(1, round(0.05 * float(np.ptp(np.nonzero(m)[1]))))
    m = np.pad(m, r + 1)
    acik = genislet(daralt(m, r), r + 1)[r + 1 : -r - 1, r + 1 : -r - 1]
    if acik.any():
        a[~acik, 3] = 0
    a[~genislet(yer, max(1, i.width // 100)), 3] = 0
    tek = puruzsuz(Image.fromarray(a))
    return tek.crop(tek.getchannel("A").point(lambda v: 255 * (v > 128)).getbbox())


def _bitisik(g: Giysi) -> bool:
    """Fotoğrafta iki tek var ama üst üste durdukları için tek parça kesilmiş."""
    if g.kesim is None or len(g.tekler) < 2:
        return False
    b = bolgeler(np.asarray(g.kesim.resize((120, 120)))[..., 3] > 128)
    return len(b) == 1 or bool(b[1].sum() < 0.1 * b[0].sum())


def _tek(g: Giysi) -> Image.Image | None:
    """Çiftten figüre en uygun tek, burnu sola bakacak şekilde. Tekler ayrılamıyorsa None."""
    i = g.kesim
    if i is None:
        return None
    if _bitisik(g):  # öndeki tek bütün görünür, arkadaki onun ardında kalır
        x0, x1 = g.tekler[0]
        i = i.crop((round(x0 * i.width), 0, round(x1 * i.width), i.height))
    b = bolgeler(np.asarray(i.resize((120, 120)))[..., 3] > 128)
    b = [m for m in b if m.sum() >= 0.25 * b[0].sum()][:2]
    if not b:
        return None
    if (
        len(b) == 1 and not g.tekler and 0.95 < i.width / i.height <= 1.35
    ):  # önden çekilmiş, birbirine değen bir çift
        return None

    def dolu(m: Maske) -> float:
        ys, xs = np.nonzero(m)
        return float(m.sum() / ((np.ptp(ys) + 1) * (np.ptp(xs) + 1)))

    saglam = [m for m in b if dolu(m) > 0.55] or b[:1]  # öbür teki yarım kesilmiş olabilir
    tekler = [_temiz_tek(i, m) for m in saglam]
    tek = min(tekler, key=lambda t: t.width / t.height)  # figür önden durduğu için önden görünen teki
    a = np.asarray(tek)[..., 3] > 128
    if tek.height < 8 or not a.any():  # kesimden geriye ayakkabı denecek bir şey kalmamış
        return None
    ust, alt = a[: tek.height // 2], a[tek.height // 2 :]
    burun = float(np.nonzero(alt)[1].mean() - np.nonzero(ust)[1].mean())
    return ImageOps.mirror(tek) if burun > 0 else tek


def _tek_eni(tek: Image.Image) -> float:
    return 64 if tek.width > 1.35 * tek.height else 46  # yandan görünen tek daha uzundur


def _pacalar(alt: Konum | None) -> list[tuple[int, int]]:
    """Ayakkabıların oturacağı iki yer: paçaların alt ucunun ortası. Pantolon yoksa mankenin bilekleri."""
    bilekler = [(145 * C, 586 * C), (175 * C, 586 * C)]
    if alt is None:
        return bilekler
    a = np.asarray(alt[0].getchannel("A")) > 128
    h = a.shape[0]
    satir = np.diff(np.pad(a[round(0.93 * h)].astype(int), 1))
    araliklar = sorted(
        zip(np.nonzero(satir > 0)[0], np.nonzero(satir < 0)[0], strict=True), key=lambda s: s[0] - s[1]
    )
    if not araliklar:
        return bilekler
    if len(araliklar) == 1 or np.diff(araliklar[1])[0] < 0.4 * np.diff(araliklar[0])[0]:
        x0, x1 = araliklar[0]  # paçalar birbirine değiyor
        araliklar = [(x0, (x0 + x1) // 2), ((x0 + x1) // 2, x1)]
    yerler = []
    for x0, x1 in sorted(araliklar[:2]):
        son = int(np.nonzero(a[:, (x0 + x1) // 2])[0][-1])
        yerler.append((int(x0 + x1) // 2 + alt[1][0], son + alt[1][1]))
    return yerler


def _ayakkabi(g: Giysi, i: Image.Image, pacalar: list[tuple[int, int]]) -> Konum:
    tek = _tek(g)
    if tek is None:
        i = _boyla(i, en=134)
        if i.height > 80 * C:
            i = _boyla(i, boy=80)
        boy = i.height / C
        return _orta(i, min(604 - boy, 560))
    tek = _boyla(tek, en=_tek_eni(tek))
    # Üstü paçanın altında kalır; iki tek aynı zemine basar.
    y = min(604 * C - tek.height, *(p[1] - 9 * C for p in pacalar))
    katman = Image.new("RGBA", (EN * C, tek.height))
    (sol, _), (sag, _) = pacalar
    ust = np.asarray(tek)[: tek.height // 4, :, 3] > 128
    pay = round(float(np.nonzero(ust)[1].mean()))  # burun dışa baktığı için bilek tekin ortasında değildir
    katman.paste(tek, (min(sol - pay, ORTA * C - tek.width - C), 0))
    katman.paste(ImageOps.mirror(tek), (max(sag + pay - tek.width, ORTA * C + C), 0))
    return katman, (0, y)


def _yarim(g: Giysi) -> bool:
    return g.tur in USTLER and (g.kesim is None or g.kesim.width < DAR * g.kesim.height)


def tek_basina(g: Giysi) -> Image.Image | None:
    """Kombinin yanındaki ve listedeki küçük görsel. Eksik görünen yer, figürdeki gibi tamamlanır."""
    i = g.kesim
    if i is None:
        return None
    if g.tur == "ayakkabı":
        tek = None if _bitisik(g) else _tek(g)
        if tek is None:
            return i
        cift = Image.new("RGBA", (round(2.12 * tek.width), tek.height))
        cift.paste(tek, (0, 0))
        cift.paste(ImageOps.mirror(tek), (cift.width - tek.width, 0))
        return cift
    if g.tur in ALTLAR:
        i = _bel(i)
        return _uzat(i) if g.tur in UZUN_ALTLAR and i.height < 1.5 * i.width else i
    if g.tur in KATMANLAR:
        duz = _on_kenar(i)
        ic = _astar(duz, govde=True)
        if ic.getbbox() is None:
            return duz
        ic.alpha_composite(duz)
        return ic
    if _yarim(g):
        i = _kalip(g, False)[0]
    yaka = _yakali(i) if g.tur in USTLER else None
    if yaka is None:
        return i
    arka, bant = yaka
    arka.alpha_composite(i)
    arka.alpha_composite(bant)
    return arka


def _yerlestir(g: Giysi, montlu: bool, pacalar: list[tuple[int, int]]) -> Konum | None:
    i = g.kesim
    if _yarim(g):
        return _kalip(g, montlu)
    if i is None:
        return None
    if g.tur == "ayakkabı":
        return _ayakkabi(g, i, pacalar)
    if g.tur == "şapka":
        i = _boyla(i, en=64)
        return _orta(i, max(8, 80 - i.height / C))  # baş yok: yakanın hemen üstünde durur
    y, boy = YERI[g.tur]
    if g.tur in UZUN_ALTLAR and i.height < 1.5 * i.width:
        return _orta(_uzat(_bel(i)), y)
    if y == YERI["pantolon"][0]:
        i = _bel(i)
    i = _boyla(i, boy=boy)
    if i.width > 300 * C:
        i = _boyla(i, en=300)
    if g.tur in USTLER or g.tur in KATMANLAR:
        i = _yaka(i)
    if g.tur in KATMANLAR:
        i = _on_kenar(_ac(i))
    return _orta(i, y)


def _ust_eni(yerler: list[Konum | None]) -> tuple[int, int]:
    """Üst giysilerin bel hizasında kapladığı aralık; kollar sayılmaz."""
    y = 276 * C
    dolu = np.zeros(EN * C, bool)
    for yer in yerler:
        if yer and yer[1][1] < 200 * C and yer[1][1] + yer[0].height > y:
            tam = Image.new("L", (EN * C, 1))
            tam.paste(
                yer[0].getchannel("A").crop((0, y - yer[1][1], yer[0].width, y - yer[1][1] + 1)),
                (yer[1][0], 0),
            )
            dolu |= np.asarray(tam)[0] > 128
    if not dolu[ORTA * C]:
        return 100 * C, 220 * C
    bos = np.nonzero(~dolu)[0]
    sol, sag = bos[bos < ORTA * C], bos[bos > ORTA * C]
    return int(sol[-1]) if len(sol) else 0, int(sag[0]) if len(sag) else EN * C


def _beli_daralt(i: Image.Image, x: int, bel: tuple[int, int]) -> Image.Image:
    """Alt giysi üstün altından çıkar gibi dursun: yanları üstün eninden başlayıp aşağı doğru açılır."""
    a = np.asarray(i).copy()
    y = np.arange(a.shape[0])[:, None]
    xs = np.arange(a.shape[1])[None] + x
    acil = 2 * C + np.clip(y - 26 * C, 0, None) * 1.3
    a[(xs < bel[0] + 4 * C - acil) | (xs > bel[1] - 4 * C + acil), 3] = 0
    a[..., 3] = np.minimum(a[..., 3], _yumusak(a[..., 3], 1.2))
    return Image.fromarray(a)


def _montun_icinde(i: Image.Image, mont: Image.Image) -> Image.Image:
    """İçteki üst montun dışına taşmaz: her satırda montun iki kenarı arasında kalan yeri görünür."""
    m = np.asarray(mont)[..., 3] > 128
    a = np.asarray(i).copy()
    ara = np.logical_or.accumulate(m, 1) & np.logical_or.accumulate(m[:, ::-1], 1)[:, ::-1]
    pay = 5 * C  # omuz eğimi yatıktır; pay bırakılmazsa üstünden ince bir çizgi görünür
    ara[:, pay:-pay] &= ara[:, : -2 * pay] & ara[:, 2 * pay :]
    a[~ara, 3] = 0
    return Image.fromarray(a)


def _sahneye(yer: Konum) -> Image.Image:
    katman = Image.new("RGBA", (EN * C, BOY * C))
    katman.paste(yer[0], yer[1])
    return katman


def _yer_golgesi(ayak: Image.Image) -> Image.Image:
    """Ayakkabının altındaki yumuşak gölge: figür havada durmasın."""
    x0, _, x1, alt = ayak.getchannel("A").point(lambda v: 255 * (v > 128)).getbbox() or (0, 0, 0, 0)
    golge = Image.new("L", ayak.size, 0)
    ImageDraw.Draw(golge).ellipse([x0 - 14 * C, alt - 9 * C, x1 + 14 * C, alt + 5 * C], fill=70)
    sonuc = Image.new("RGBA", ayak.size)
    sonuc.putalpha(golge.filter(ImageFilter.GaussianBlur(5 * C)))
    return sonuc


def giydir(giysiler: list[Giysi]) -> Image.Image | None:
    """Kombin görseli, başsız. Alt, elbise ya da ayakkabının kesimi yoksa None: ekranda çizim kalır."""
    turler = {g.tur for g in giysiler}
    if not turler <= set(SIRA) or "ayakkabı" not in turler or not turler & {*ALTLAR, "elbise"}:
        return None
    montlu = any(g.tur in KOLLU for g in giysiler)
    pantolon = next((g for g in giysiler if g.tur in UZUN_ALTLAR), None)
    pacalar = _pacalar(_yerlestir(pantolon, False, []) if pantolon else None)
    sirali = sorted(giysiler, key=lambda g: SIRA.index(g.tur))
    yerler = [_yerlestir(g, montlu and g.tur in USTLER, pacalar) for g in sirali]
    sahne = Image.new("RGBA", (EN * C, BOY * C), "white")
    if turler & {"şort", "etek", "elbise"}:
        for x, y in BACAK:
            ImageDraw.Draw(sahne).polygon([(a * C, b * C) for a, b in zip(x, y, strict=True)], fill=MANKEN)
    bel = _ust_eni(yerler)
    mont = next((y for g, y in zip(sirali, yerler, strict=True) if y and g.tur in KATMANLAR), None)
    for g, yer in zip(sirali, yerler, strict=True):
        if yer is None:
            return None
        i, konum = yer
        if konum[1] == YERI["pantolon"][0] * C:  # bel, kısa duran üstün yanlarından taşmasın
            i = _beli_daralt(i, konum[0], bel)
        katman = _sahneye((i, konum))
        yaka = _yakali(i) if g.tur in (*USTLER, "elbise") else None
        arka, bant = [_sahneye((y, konum)) for y in yaka] if yaka else (None, None)
        if g.tur == "ayakkabı":
            sahne.alpha_composite(_yer_golgesi(katman))
        if mont and g.tur in (*USTLER, "elbise"):
            sahne.alpha_composite(_sahneye((_astar(mont[0], govde=False), mont[1])))
            if montlu and g.tur in USTLER:
                katman = _montun_icinde(katman, _sahneye(mont))
                arka = arka and _montun_icinde(arka, _sahneye(mont))
        if arka:
            sahne.alpha_composite(arka)
        golge = Image.new("RGBA", sahne.size)
        golge.putalpha(katman.getchannel("A").point(lambda v: v * 2 // 5))
        sahne.alpha_composite(golge.filter(ImageFilter.GaussianBlur(7)), (0, 5))
        sahne.alpha_composite(katman)
        if bant:
            sahne.alpha_composite(bant)
    # Yanlardaki ve üstteki boşluk kırpılır ki telefonda figür büyük görünsün.
    dolu = ImageChops.difference(sahne.convert("RGB"), Image.new("RGB", sahne.size, "white")).getbbox()
    assert dolu  # noqa: S101
    x0, x1 = dolu[0], dolu[2]
    yari = max(116 * C, ORTA * C - x0, x1 - ORTA * C)
    return sahne.convert("RGB").crop((ORTA * C - yari, max(0, dolu[1] - 4 * C), ORTA * C + yari, 614 * C))
