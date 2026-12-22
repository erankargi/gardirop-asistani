"""30 kıyafet fotoğrafını Gemini'ye tanıtır, cevapları etiketler.csv ile karşılaştırır.

Çalıştırma:  python3 dene.py            (iki model, 30 fotoğraf)
             python3 dene.py --ilk 2    (önce 2 fotoğrafla kısa deneme)
Yarıda kalırsa aynı komutla kaldığı yerden devam eder.
Anahtar panodan alınır, ekranda görünmez ve hiçbir dosyaya yazılmaz.
"""
import argparse, base64, csv, json, re, subprocess, time, urllib.error, urllib.request
from pathlib import Path

KLASOR = Path(__file__).parent
ADRES = "https://generativelanguage.googleapis.com/v1beta/interactions"
MODELLER = ["gemini-3.5-flash-lite", "gemini-3.8-flash"]
TURLER = ["tişört", "polo", "gömlek", "uzun kollu", "sweatshirt", "ceket", "yelek", "mont",
          "pantolon", "şort", "etek", "elbise", "ayakkabı", "şapka", "diğer"]
RENKLER = ["siyah", "beyaz", "krem", "gri", "lacivert", "mavi", "açık mavi", "turkuaz", "yeşil",
           "sarı", "turuncu", "kırmızı", "pembe", "lila", "mor", "kahverengi", "bej"]
ALANLAR = ["model", "no", "beklenen_tur", "tur", "beklenen_renk", "renk", "tur_dogru", "renk_dogru",
           "saniye", "hata"]
SORU = ("Fotoğraftaki kıyafetin türünü ve ana rengini listelerden seç. Arka planı, baskıyı ve ince "
        "çizgiyi sayma. Parça iki büyük renk bloğundan oluşuyorsa ya da iki renk eşit dağılmışsa "
        "iki renk yaz, yoksa tek renk yaz.")
SEMA = {
    "type": "object",
    "properties": {
        "tur": {"type": "string", "enum": TURLER},
        "renkler": {"type": "array", "items": {"type": "string", "enum": RENKLER},
                    "minItems": 1, "maxItems": 2},
    },
    "required": ["tur", "renkler"],
}


def renk_dogru(beklenen, cevap):
    """'a|b': ilk renk bunlardan biri olmalı. 'a+b': iki renk de yazılmalı, sıra önemsiz."""
    if "+" in beklenen:
        return set(cevap) == set(beklenen.split("+"))
    return bool(cevap) and cevap[0] in beklenen.split("|")


def anahtar_oku():
    """Anahtarı panodan alır, ekrana yazmaz, sonra panoyu temizler."""
    anahtar = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout.strip()
    if not re.fullmatch(r"(AQ\.|AIza)[0-9A-Za-z_.-]{20,}", anahtar):
        raise SystemExit("Panoda Gemini anahtarı yok. AI Studio'da anahtarın kopyala simgesine bas, "
                         "sonra bu komutu yeniden çalıştır.")
    subprocess.run(["pbcopy"], input="", text=True)
    print("Anahtar panodan alındı, pano temizlendi. Deneme başlıyor.", flush=True)
    return anahtar


def cevabi_ayikla(yanit):
    metin = "".join(p.get("text", "") for a in yanit.get("steps", []) if a.get("type") == "model_output"
                    for p in a.get("content", []) if p.get("type") == "text")
    return json.loads(metin)


def istek_gonder(anahtar, model, girdi, sema):
    govde = {
        "model": model, "store": False, "input": girdi,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": sema},
    }
    istek = urllib.request.Request(ADRES, json.dumps(govde).encode(), {
        "x-goog-api-key": anahtar, "Content-Type": "application/json", "Api-Revision": "2026-05-20"})
    for deneme in range(3):
        try:
            with urllib.request.urlopen(istek, timeout=60) as y:
                return cevabi_ayikla(json.load(y))
        except urllib.error.HTTPError as h:
            if h.code in (429, 500, 503) and deneme < 2:
                time.sleep(10 * (deneme + 1))
                continue
            raise RuntimeError(f"HTTP {h.code}: {h.read().decode(errors='replace')[:300]}") from None


def sor(anahtar, model, foto):
    return istek_gonder(anahtar, model, [
        {"type": "text", "text": SORU},
        {"type": "image", "mime_type": "image/jpeg", "data": base64.b64encode(foto.read_bytes()).decode()},
    ], SEMA)


def oku(dosya):
    if not dosya.exists():
        return []
    with open(dosya, encoding="utf-8") as f:
        return [s for s in csv.DictReader(f) if not s["hata"]]


def kaydet(dosya, satirlar):
    with open(dosya, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ALANLAR)
        w.writeheader()
        w.writerows(satirlar)


def ozet(satirlar, toplam):
    for model in dict.fromkeys(s["model"] for s in satirlar):
        m = [s for s in satirlar if s["model"] == model and not s["hata"]]
        tur = [str(s["tur_dogru"]) == "True" for s in m]
        renk = [str(s["renk_dogru"]) == "True" for s in m]
        print(f"{model}: {len(m)}/{toplam} fotoğraf cevaplandı. Tür {sum(tur)}, renk {sum(renk)}, "
              f"ikisi birden {sum(t and r for t, r in zip(tur, renk))} doğru.")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ilk", type=int, default=None)
    p.add_argument("--bekle", type=float, default=5, help="istekler arası saniye")
    a = p.parse_args()
    dosya = KLASOR / ("sonuclar.csv" if a.ilk is None else "sonuclar_kisa.csv")
    with open(KLASOR / "etiketler.csv", encoding="utf-8") as f:
        parcalar = list(csv.DictReader(f))[:a.ilk]
    satirlar = oku(dosya)  # biten cevaplar yeniden sorulmaz
    biten = {(s["model"], s["no"]) for s in satirlar}
    kalan = [(m, x) for m in MODELLER for x in parcalar if (m, x["no"]) not in biten]
    anahtar = anahtar_oku() if kalan else None
    print(f"{len(biten)} cevap hazır, {len(kalan)} istek kaldı.", flush=True)
    ust_uste, ilk_istek = {}, True
    for model, x in kalan:
        if ust_uste.get(model, 0) >= 2:
            continue  # model yoğun, kalanları sonraya bırak
        basla, c, hata = time.time(), {}, ""
        try:
            c = sor(anahtar, model, KLASOR / x["dosya"])
        except Exception as h:
            hata = str(h)
            if ilk_istek and hata.startswith(("HTTP 400", "HTTP 401", "HTTP 403")):
                raise SystemExit(f"İlk istek reddedildi, durdum. {hata}")
        ilk_istek = False
        ust_uste[model] = ust_uste.get(model, 0) + 1 if hata else 0
        s = dict(model=model, no=x["no"], beklenen_tur=x["tur"], tur=c.get("tur", ""),
                 beklenen_renk=x["renk"], renk="+".join(c.get("renkler", [])),
                 tur_dogru=c.get("tur") == x["tur"], renk_dogru=renk_dogru(x["renk"], c.get("renkler", [])),
                 saniye=round(time.time() - basla, 1), hata=hata)
        satirlar.append(s)
        kaydet(dosya, satirlar)
        durum = "HATA " + hata[:120] if hata else "" if s["tur_dogru"] and s["renk_dogru"] else "<-- farklı"
        print(model, x["no"], s["tur"], s["renk"], durum, flush=True)
        if ust_uste[model] >= 2:
            print(f"{model} üst üste cevap vermedi, kalanları bırakıyorum. Sonra aynı komutla devam edebilirsin.")
        time.sleep(a.bekle)
    print()
    ozet(satirlar, len(parcalar))


if __name__ == "__main__":
    main()
