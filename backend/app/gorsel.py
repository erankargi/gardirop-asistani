"""Kombini gerçek fotoğraflardan tek figürde gösterir. Gemini yeri bulur, kesim keser, giydir giydirir."""

import io
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image

from . import ayar
from .gemini import AsistanHatasi, YerBulucu, Yerler, yeniden_dene, yer_bulucu
from .giris import Kullanici
from .giydir import DAR, KATMANLAR, USTLER, Giysi, aynala, giydir, puruzsuz
from .kesim import Kesici, kesici, saglam_yari
from .veritabani import Baglanti, havuz, tek

yol = APIRouter(prefix="/api/kombinler")

# Aynı fotoğraf aynı anda iki kez sorulup kesilmesin.
_kilitler: defaultdict[int, Lock] = defaultdict(Lock)


def _kesim_yolu(dosya: str, parca_id: int) -> Path:
    return ayar.FOTOGRAF_KLASORU / f"{Path(dosya).stem}-{parca_id}.webp"


def dosyalari_sil(dosya: str) -> None:
    """Fotoğrafı ve ondan kesilen bütün parçaları siler."""
    (ayar.FOTOGRAF_KLASORU / dosya).unlink(missing_ok=True)
    for kesim in ayar.FOTOGRAF_KLASORU.glob(f"{Path(dosya).stem}-*.webp"):
        kesim.unlink(missing_ok=True)


def kesimi_sil(dosya: str, parca_id: int) -> None:
    _kesim_yolu(dosya, parca_id).unlink(missing_ok=True)


def yeniden_kesilsin(b: Baglanti, parca_id: int) -> None:
    """Gemini parçayı türü ve rengiyle arar; bunlar düzeltilince eski kesim geçersizdir."""
    b.execute(
        """UPDATE fotograf SET yerler = NULL
           WHERE id IN (SELECT fotograf_id FROM parca_fotograf WHERE parca_id = %s)""",
        (parca_id,),
    )


def _adlar(b: Baglanti, fotograf_id: int) -> dict[int, str]:
    parcalar = b.execute(
        """SELECT p.id, p.tur, p.renkler FROM parca p JOIN parca_fotograf pf ON pf.parca_id = p.id
           WHERE pf.fotograf_id = %s ORDER BY p.id""",
        (fotograf_id,),
    ).fetchall()
    return {p["id"]: f"{' ve '.join(p['renkler'])} {p['tur']}" for p in parcalar}


def _kes(fotograf_id: int, kullanici_id: int, yer_bul: YerBulucu, kes: Kesici) -> None:
    """Fotoğraftaki bütün parçaları bir kerede keser; daha önce kesildiyse bir şey yapmaz."""

    def kaydet(sure: float, hata: str | None) -> None:
        with havuz.connection() as b:
            b.execute(
                """INSERT INTO model_istegi (kullanici_id, fotograf_id, model, sure_ms, hata, amac)
                   SELECT %s, id, %s, %s, %s, 'yer' FROM fotograf WHERE id = %s""",
                (kullanici_id, ayar.GEMINI_MODELI, round(sure * 1000), hata, fotograf_id),
            )

    with _kilitler[fotograf_id]:
        for _ in range(3):
            with havuz.connection() as b:
                foto = tek(b, "SELECT dosya, yerler FROM fotograf WHERE id = %s", (fotograf_id,))
                adlar = _adlar(b, fotograf_id)
            if not foto or foto["yerler"] is not None or not adlar:
                return
            jpeg = (ayar.FOTOGRAF_KLASORU / foto["dosya"]).read_bytes()
            yerler = yeniden_dene(lambda j=jpeg, a=adlar: yer_bul(j, a), kaydet)  # type: ignore[misc]
            with Image.open(io.BytesIO(jpeg)) as acik:
                kesimler = kes(acik.convert("RGB"), yerler)
            with havuz.connection() as b:
                # Kilit silmeyi ve düzeltmeyi bekletir; parçalar ondan sonra yeniden okunur.
                if not tek(b, "SELECT 1 FROM fotograf WHERE id = %s FOR UPDATE", (fotograf_id,)):
                    return
                simdi = _adlar(b, fotograf_id)
                if any(adlar.get(no) != ad for no, ad in simdi.items()):
                    continue  # bu sırada parça düzeltildi: yeni türü ve rengiyle yeniden kesilir
                for no in simdi:
                    if no in kesimler:
                        # Başka istek yarım dosya okumasın: önce yan ada yazılır, sonra yerine konur.
                        gecici = _kesim_yolu(foto["dosya"], no).with_suffix(".yeni")
                        kesimler[no].save(gecici, "WEBP", quality=90)
                        gecici.replace(_kesim_yolu(foto["dosya"], no))
                    else:
                        kesimi_sil(foto["dosya"], no)
                b.execute(
                    "UPDATE fotograf SET yerler = %s::jsonb WHERE id = %s",
                    (yerler.model_dump_json(), fotograf_id),
                )
                return


def webp(resim: Image.Image, basliklar: dict[str, str]) -> Response:
    cikti = io.BytesIO()
    resim.save(cikti, "WEBP", quality=88)
    return Response(cikti.getvalue(), media_type="image/webp", headers=basliklar)


def giysi_oku(p: dict[str, Any]) -> Giysi:
    """`p`: parçanın id, tur ve renkler alanları ile fotoğrafının dosya adı ve yerler alanı."""
    kesim = _kesim_yolu(p["dosya"], p["id"])
    if not kesim.exists():
        return Giysi(p["tur"], p["renkler"], None)
    with Image.open(kesim) as acik:
        resim = puruzsuz(acik.convert("RGBA"))
    if p["yerler"] and p["tur"] == "ayakkabı":
        kutular = [y.kutu for y in Yerler.model_validate(p["yerler"]).parcalar if y.no == p["id"]]
        if kutular:
            sol, sag = min(k[1] for k in kutular), max(k[3] for k in kutular)
            kutular.sort(key=lambda k: -k[2])  # altı en aşağıda olan tek öndedir
            tekler = tuple(((k[1] - sol) / (sag - sol), (k[3] - sol) / (sag - sol)) for k in kutular)
            return Giysi(p["tur"], p["renkler"], resim, tekler)
    if p["yerler"] and p["tur"] in (*USTLER, *KATMANLAR) and resim.width >= DAR * resim.height:
        with Image.open(ayar.FOTOGRAF_KLASORU / p["dosya"]) as foto:
            en = resim.width * 1000 / foto.width
        yari = saglam_yari(Yerler.model_validate(p["yerler"]), p["id"], en)
        tam = aynala(resim, *yari) if yari else resim
        if tam.width >= DAR * tam.height:
            resim = tam
    return Giysi(p["tur"], p["renkler"], resim)


def figur(
    parcalar: list[dict[str, Any]], kullanici_id: int, yer_bul: YerBulucu, kes: Kesici | None, yeniden: bool
) -> Response:
    """204: bu kombin fotoğraflardan kurulamıyor, ekranda çizim kalır.

    Kesilemeyen parçaların numaraları `X-Kesilemeyen` başlığında gider; ekran bunu söyler.
    `yeniden`: onların fotoğrafları bir daha sorulur.
    """
    if kes is None or not parcalar:
        return Response(status_code=204)
    if yeniden:
        eksik = {p["fotograf_id"] for p in parcalar if not _kesim_yolu(p["dosya"], p["id"]).exists()}
        with havuz.connection() as b:
            b.execute("UPDATE fotograf SET yerler = NULL WHERE id = ANY (%s)", (list(eksik),))
    try:
        # Aynı anda en fazla üç istek: ücretsiz sınır dakikalık.
        with ThreadPoolExecutor(3) as havuzcuk:
            isler = [
                havuzcuk.submit(_kes, f, kullanici_id, yer_bul, kes)
                for f in {p["fotograf_id"] for p in parcalar}
            ]
        for i in isler:
            i.result()
    except AsistanHatasi:
        # Kesilen fotoğraflar kayıtlı kaldı; yeniden denenince yalnızca eksikler sorulur.
        raise HTTPException(503, "Fotoğraflı görünüm şimdi hazırlanamadı.") from None
    with havuz.connection() as b:  # yerler az önce bulunmuş olabilir, bu yüzden burada okunur
        yerler = {
            f["id"]: f["yerler"]
            for f in b.execute(
                "SELECT id, yerler FROM fotograf WHERE id = ANY (%s)", ([p["fotograf_id"] for p in parcalar],)
            )
        }
    giysiler = {p["id"]: giysi_oku({**p, "yerler": yerler.get(p["fotograf_id"])}) for p in parcalar}
    kesilemeyen = ",".join(str(n) for n, g in giysiler.items() if g.kesim is None)
    # Parça düzeltilince görsel de değişir, bu yüzden tarayıcıda saklanmaz.
    basliklar = {"Cache-Control": "no-store", "X-Kesilemeyen": kesilemeyen}
    resim = giydir(list(giysiler.values()))
    if resim is None:
        return Response(status_code=204, headers=basliklar)
    return webp(resim, basliklar)


@yol.get("/{kombin_id}/gorsel")
def gorsel(
    kombin_id: int,
    kullanici_id: Kullanici,
    yer_bul: Annotated[YerBulucu, Depends(yer_bulucu)],
    kes: Annotated[Kesici | None, Depends(kesici)],
    yeniden: bool = False,
) -> Response:
    with havuz.connection() as b:
        if not tek(b, "SELECT 1 FROM kombin WHERE id = %s AND kullanici_id = %s", (kombin_id, kullanici_id)):
            raise HTTPException(404, "Kombin bulunamadı.")
        parcalar = b.execute(
            """SELECT p.id, p.tur, p.renkler, f.id AS fotograf_id, f.dosya
               FROM kombin_parca kp JOIN parca p ON p.id = kp.parca_id
               JOIN parca_kapak k ON k.parca_id = p.id JOIN fotograf f ON f.id = k.fotograf_id
               WHERE kp.kombin_id = %s""",
            (kombin_id,),
        ).fetchall()
    return figur(parcalar, kullanici_id, yer_bul, kes, yeniden)
