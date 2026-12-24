"""Parçayı fotoğraftan keser. Yerini Gemini gösterir, kenarını bilgisayarda çalışan SAM 2.1 modeli bulur."""

import threading
from collections.abc import Callable
from functools import cache
from typing import Any

import numpy as np
import numpy.typing as npt
import onnxruntime as ort
from PIL import Image, ImageFilter

from . import ayar
from .gemini import Engel, Yer, Yerler

Logit = npt.NDArray[np.float32]
Maske = npt.NDArray[np.bool_]
Piksel = npt.NDArray[np.uint8]

IZGARA = 256  # modelin maske çözünürlüğü
KUCUK = 150  # fotoğraf boyunun binde kaçından kısa parça yakından kesilir
KENAR_PAYI = 15  # Gemini'nin kutusu binde bu kadar şaşabilir
GUVEN = 0.4  # modelin puanı x kutuyla uyumu bunun altındaysa kesim kullanılmaz
_kilit = threading.Lock()  # iki istek aynı anda modeli çalıştırıp belleği şişirmesin


@cache
def _model(ad: str) -> Any:
    secenek = ort.SessionOptions()
    secenek.log_severity_level = 3
    dosya = ayar.MODEL_KLASORU / f"{ad}_q4f16.onnx"
    return ort.InferenceSession(str(dosya), secenek, providers=["CPUExecutionProvider"])


def _kodla(resim: Image.Image) -> list[Any]:
    a = np.asarray(resim.resize((1024, 1024), Image.Resampling.BILINEAR), np.float32) / 255
    a = (a - np.array([0.485, 0.456, 0.406])) / np.array([0.229, 0.224, 0.225])
    cikti: list[Any] = _model("vision_encoder").run(
        None, {"pixel_values": a.transpose(2, 0, 1)[None].astype(np.float32)}
    )
    return cikti


def _kutu_uyumu(m: Maske, kutu: list[int]) -> float:
    """Maskeyi saran kutuyla Gemini'nin kutusunun kesişimi / birleşimi: 1 aynısı, 0 hiç."""
    if not m.any():
        return 0.0
    ys, xs = np.nonzero(m)
    y0, x0, y1, x1 = (v * 1000 / IZGARA for v in (ys.min(), xs.min(), ys.max() + 1, xs.max() + 1))
    ortak = max(0, min(y1, kutu[2]) - max(y0, kutu[0])) * max(0, min(x1, kutu[3]) - max(x0, kutu[1]))
    toplam = (y1 - y0) * (x1 - x0) + (kutu[2] - kutu[0]) * (kutu[3] - kutu[1]) - ortak
    return float(ortak / toplam) if toplam > 0 else 0.0


def _bul(kod: list[Any], yer: Yer) -> tuple[Logit, float]:
    """Parçanın 256x256 olasılık haritası (sıfırdan büyükse parça) ve modelin güveni."""
    k = 1.024  # Gemini 0-1000, model 0-1024 kullanır
    y0, x0, y1, x1 = yer.kutu
    puan, maske, _ = _model("prompt_encoder_mask_decoder").run(
        None,
        {
            "input_points": np.array([(x * k, y * k) for y, x in yer.noktalar], np.float32).reshape(
                1, 1, -1, 2
            ),
            "input_labels": np.ones((1, 1, len(yer.noktalar)), np.int64),
            "input_boxes": np.array([[[x0 * k, y0 * k, x1 * k, y1 * k]]], np.float32),
            **{f"image_embeddings.{n}": kod[n] for n in range(3)},
        },
    )
    # Model üç aday verir. Sınırları Gemini'nin kutusuna en çok uyan seçilir.
    uyum = [float(puan[0, 0, n]) * _kutu_uyumu(maske[0, 0, n] > 0, yer.kutu) for n in range(3)]
    en_iyi = int(np.argmax(uyum))
    harita: Logit = maske[0, 0, en_iyi].astype(np.float32)
    p = KENAR_PAYI
    s = [round(v * IZGARA / 1000) for v in (y0 - p, x0 - p, y1 + p, x1 + p)]
    kutu = np.zeros_like(harita, bool)
    kutu[max(0, s[0]) : s[2], max(0, s[1]) : s[3]] = True
    harita[~kutu] = -10
    return harita, uyum[en_iyi]


def bolgeler(m: Maske) -> list[Maske]:
    """Birbirine değmeyen bölgeler, büyükten küçüğe."""
    kalan = m.copy()
    sonuc = []
    for y, x in zip(*np.nonzero(m), strict=True):
        if not kalan[y, x]:
            continue
        bolge = np.zeros_like(m)
        yigin = [(int(y), int(x))]
        kalan[y, x] = False
        while yigin:
            a, b = yigin.pop()
            bolge[a, b] = True
            for i, j in ((a + 1, b), (a - 1, b), (a, b + 1), (a, b - 1)):
                if 0 <= i < m.shape[0] and 0 <= j < m.shape[1] and kalan[i, j]:
                    kalan[i, j] = False
                    yigin.append((i, j))
        sonuc.append(bolge)
    return sorted(sonuc, key=lambda b: -int(b.sum()))


def genislet(m: Maske, r: int) -> Maske:
    """Maskeyi her yöne r piksel büyütür. Pillow'un filtresi büyük r'de çok yavaş kaldığı için toplamla."""
    for eksen in (0, 1):
        t = np.cumsum(np.pad(m, [(r + 1, r) if e == eksen else (0, 0) for e in (0, 1)]), eksen, np.int32)
        n = t.shape[eksen]
        m = np.take(t, range(2 * r + 1, n), eksen) > np.take(t, range(n - 2 * r - 1), eksen)
    return m


def daralt(m: Maske, r: int) -> Maske:
    return ~genislet(~m, r)


def _temizle(harita: Logit) -> Logit:
    """İnce saçakları ve ana parçadan kopuk küçük lekeleri siler."""
    m = genislet(daralt(harita > 0, 1), 1)
    hepsi = bolgeler(m)
    kalan = np.zeros_like(m)
    for b in hepsi:
        if b.sum() >= 0.12 * hepsi[0].sum():
            kalan |= b
    return np.where(genislet(kalan, 1), harita, np.minimum(harita, -4)).astype(np.float32)


def _buyut(harita: Logit, boyut: tuple[int, int]) -> Logit:
    return np.asarray(Image.fromarray(harita).resize(boyut, Image.Resampling.BICUBIC), np.float32)


def _delikler(m: Maske) -> Maske:
    """Parçanın içinde kalan küçük boşluklar: fermuar, düğme, ip."""
    kucuk = np.asarray(Image.fromarray(~m).resize((m.shape[1] // 4 + 1, m.shape[0] // 4 + 1), 0))
    dolgu = np.zeros_like(kucuk)
    for b in bolgeler(np.pad(kucuk, 1, constant_values=True))[1:]:
        if b.sum() < 0.02 * (kucuk.size - kucuk.sum()):
            dolgu |= b[1:-1, 1:-1]
    buyuk = np.asarray(Image.fromarray(dolgu).resize(m.shape[::-1], 0))
    sonuc: Maske = genislet(buyuk, 4) & ~m & genislet(m, 12)
    return sonuc & _arasi(m)


def _arasi(m: Maske) -> Maske:
    """Her satırda ya da sütunda parçanın iki kenarı arasında kalan yer."""

    def satir(a: Maske) -> Maske:
        return np.logical_or.accumulate(a, 1) & np.logical_or.accumulate(a[:, ::-1], 1)[:, ::-1]

    sonuc: Maske = satir(m) | satir(m.T).T
    return sonuc


def _bulanik(a: npt.NDArray[Any], r: float) -> Logit:
    return np.asarray(Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.GaussianBlur(r)), np.float32)


def _doldur(renkli: Piksel, m: Maske, delik: Maske) -> Piksel:
    """Elin ya da telefonun örttüğü yeri çevresindeki kumaşın rengi ve dokusuyla kapatır."""
    sonuc = renkli.astype(np.float32)
    if not delik.any():
        return renkli
    # Renk yavaş değişir: çeyrek boyutta hesaplanıp büyütülür.
    kucuk = (max(1, m.shape[1] // 4), max(1, m.shape[0] // 4))
    k_renk = np.asarray(Image.fromarray(renkli * m[..., None]).resize(kucuk, Image.Resampling.BOX))
    k_pay = np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize(kucuk, Image.Resampling.BOX))
    k_taban = np.zeros((*k_pay.shape, 3), np.float32)
    bos = np.ones(k_pay.shape, bool)
    for r in (2, 4, 8, 18, 40):
        pay = _bulanik(k_pay, r) / 255
        yeni = bos & (pay > 0.12)
        k_taban[yeni] = (_bulanik(k_renk, r) / np.maximum(pay, 1e-3)[..., None])[yeni]
        bos &= ~yeni
    k_taban = _bulanik(np.clip(k_taban, 0, 255), 1.5)
    taban = np.asarray(
        Image.fromarray(k_taban.astype(np.uint8)).resize(m.shape[::-1], Image.Resampling.BICUBIC), np.float32
    )
    doku = renkli - _bulanik(renkli, 5)
    ys, xs = np.nonzero(delik)
    ic = daralt(m, 8)
    son = m.shape[0] - 1
    # Doku, deliğin altındaki sağlam kumaştan alınır.
    kay = next((d for d in range(20, son, 10) if ic[np.minimum(ys + d, son), xs].mean() > 0.75), 0)
    yy = np.minimum(ys + kay, son)
    sonuc[ys, xs] = taban[ys, xs] + doku[yy, xs] * ic[yy, xs][:, None]
    return np.clip(sonuc, 0, 255).astype(np.uint8)


def _yakindan(resim: Image.Image, yer: Yer) -> Maske | None:
    """Ayakkabı gibi küçük parçayı çevresiyle büyütüp ayrıca keser; bütün fotoğrafta ayrıntısı kaybolur."""
    w, h = resim.size
    y0, x0, y1, x1 = (v * b / 1000 for v, b in zip(yer.kutu, (h, w, h, w), strict=True))
    y0 -= 0.35 * (y1 - y0)  # Gemini'nin kutusu ayakkabının üstünü dışarıda bırakabiliyor
    en = round(2 * max(y1 - y0, x1 - x0))
    sol, ust = round((x0 + x1 - en) / 2), round((y0 + y1 - en) / 2)
    kare = resim.crop((sol, ust, sol + en, ust + en))
    kutu = [round(v * 1000 / en) for v in (y0 - ust, x0 - sol, y1 - ust, x1 - sol)]
    harita, puan = _bul(_kodla(kare), Yer(kutu=kutu, noktalar=[]))
    if puan < GUVEN:
        return None
    m = _buyut(_temizle(harita), kare.size) > 0.4
    tam = np.zeros((h, w), bool)
    ty, tx = max(0, ust), max(0, sol)
    parca = m[ty - ust : h - ust, tx - sol : w - sol]
    tam[ty : ty + parca.shape[0], tx : tx + parca.shape[1]] = parca
    return tam


def _yutulmus(kucuk: Maske, buyuk: Maske) -> bool:
    """Küçük kesim aslında büyük parçanın bir bölümü mü? Gemini montun içindeki sweatshirt'ün kutusunu
    montun üstüne taşırırsa model montun yarısını sweatshirt sanır; o yer montta kalmalıdır."""
    ortak = int((kucuk & buyuk).sum())
    return ortak > 0.95 * int(kucuk.sum()) and ortak > 0.15 * int(buyuk.sum())


def kes(resim: Image.Image, yerler: Yerler) -> dict[int, Image.Image]:
    """Parça numarası -> saydam zeminli kesim. Güvenilir kesilemeyen parça sonuçta yer almaz."""
    kucukler = {y.no for y in yerler.parcalar if y.kutu[2] - y.kutu[0] < KUCUK}
    haritalar: dict[int, Logit] = {}
    orten = np.full((IZGARA, IZGARA), -10, np.float32)  # önünde duran: yeri kumaşla kapatılır
    bas = orten.copy()  # yakadan çıkan baş: kesilir, yeri boş kalır
    maskeler: dict[int, Maske] = {}
    with _kilit:
        kod = _kodla(resim)
        for yer in (*yerler.parcalar, *yerler.engeller):
            if yer.no in kucukler:  # ayakkabının iki teki ayrı kayıttır, burada birleşir
                yakin = _yakindan(resim, yer)
                if yakin is not None:
                    maskeler[yer.no] = maskeler.get(yer.no, yakin) | yakin
                continue
            harita, puan = _bul(kod, yer)
            if puan < GUVEN or not (harita > 0).any():
                continue
            if isinstance(yer, Engel) and yer.ad == "baş":
                bas = np.maximum(bas, harita)
            elif isinstance(yer, Engel):
                orten = np.maximum(orten, harita)
            else:
                haritalar[yer.no] = np.maximum(haritalar.get(yer.no, harita), harita)
    # Üst üste binen yer küçük parçanındır: montun içindeki kazak kazakta kalır.
    ilk = {n: h > 0 for n, h in haritalar.items()}
    sira = sorted(haritalar, key=lambda n: int(ilk[n].sum()))
    for i, n in enumerate(sira):
        for kucuk in sira[:i]:
            alan, kapsayan = (kucuk, n) if _yutulmus(ilk[kucuk], ilk[n]) else (n, kucuk)
            haritalar[alan] = np.minimum(haritalar[alan], np.maximum(-haritalar[kapsayan], -4))
        haritalar[n] = np.minimum(haritalar[n], np.maximum(-np.maximum(orten, bas), -4))
        maskeler[n] = _buyut(_temizle(haritalar[n]), resim.size) > 0.4
    renkli = np.asarray(resim)
    birim = max(2, resim.width // 100)
    onunde = genislet(_buyut(orten, resim.size) > 0, birim) & ~(_buyut(bas, resim.size) > 0)
    sonuc = {}
    for no, m in maskeler.items():
        if m.sum() < 400:
            continue
        delik = np.zeros_like(m)
        if no not in kucukler:
            delik = onunde & ~m & (_arasi(m) | daralt(genislet(m, 8 * birim), 8 * birim))
            delik |= daralt(genislet(m | delik, birim), birim) & ~m
            delik |= _delikler(m | delik)
        dolu = m | delik
        kesim = Image.fromarray(_doldur(renkli, m, delik))
        kenar = Image.fromarray(daralt(dolu, 1).astype(np.uint8) * 255)
        kesim.putalpha(kenar.filter(ImageFilter.GaussianBlur(1.2)))
        ys, xs = np.nonzero(dolu)
        sonuc[no] = kesim.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))
    return sonuc


def saglam_yari(yerler: Yerler, no: int, en: float) -> tuple[float, bool] | None:
    """Ayna fotoğrafında kolun biri telefonu tutuyorsa öbür yarı sağlamdır.

    Gövdenin ortasını (kesimin eninin oranı olarak) ve sağlam yarının solda olup olmadığını verir.
    `en`: kesimin eni, fotoğrafın binde kaçı. Telefon ya da baş görünmüyorsa, iki kol da kalkıksa
    ya da kesim Gemini'nin kutusundan farklı çıktıysa None.
    """
    kutu = next((p.kutu for p in yerler.parcalar if p.no == no), None)
    bas = next((e.kutu for e in yerler.engeller if e.ad == "baş"), None)
    telefon = [e.kutu for e in yerler.engeller if e.ad == "telefon"]
    if kutu is None or bas is None or not telefon:
        return None
    y0, x0, y1, x1 = kutu
    eksen = (bas[1] + bas[3]) / 2
    orta = (eksen - x0) / max(1, x1 - x0)
    # Baş kenardaysa yandan çekilmiştir; eni tutmuyorsa kolun bir bölümü kesilememiştir.
    if not 0.25 < orta < 0.75 or abs(en / max(1, x1 - x0) - 1) > 0.1:
        return None
    # Telefon çoğu zaman ortadadır, tarafı onu tutan el söyler. Aşağı sarkan el giysiyi kapatmaz.
    eller = [
        e.kutu
        for e in yerler.engeller
        if e.ad not in ("baş", "telefon")
        and max(e.kutu[1], x0) < min(e.kutu[3], x1)
        and (e.kutu[0] + e.kutu[2]) / 2 < y0 + 0.7 * (y1 - y0)
    ]
    sol = sag = False
    for _, a, _, b in eller or telefon:
        sol |= eksen - a > 0.2 * (b - a)
        sag |= b - eksen > 0.2 * (b - a)
    return (orta, sag) if sol != sag else None


Kesici = Callable[[Image.Image, Yerler], dict[int, Image.Image]]


def kesici() -> Kesici | None:
    """Model inmemişse None. Testlerde sahtesiyle değiştirilir."""
    return kes if (ayar.MODEL_KLASORU / "vision_encoder_q4f16.onnx").exists() else None
