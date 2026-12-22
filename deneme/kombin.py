"""Örnek dolaptan 10 farklı gün için kombin önerir ve fotoğraflı sayfa açar.

Önce kod havaya, yere, kirli ve dün giyilen parçalara göre eler. Sonra Gemini kombini
kurar. En son kod kuralları kontrol eder; uymazsa Gemini'ye nedenini yazıp bir kez daha sorar.

Çalıştırma: Gemini anahtarını kopyala, sonra  python3 kombin.py
"""
import csv, html, json, subprocess, time

from dene import KLASOR, anahtar_oku, istek_gonder

MODEL = "gemini-3.5-flash-lite"
YERLER = {"okul": {"günlük"}, "arkadaşlarla kahve": {"günlük"}, "iş görüşmesi": {"iş"},
          "yürüyüş": {"spor"}, "akşam yemeği": {"şık"}}
GUNLER = [
    dict(derece=30, gok="güneşli", yer="okul"),
    dict(derece=27, gok="güneşli", yer="iş görüşmesi"),
    dict(derece=25, gok="parçalı bulutlu", yer="yürüyüş"),
    dict(derece=20, gok="bulutlu", yer="okul"),
    dict(derece=19, gok="güneşli", yer="arkadaşlarla kahve", dun=["03", "06"]),
    dict(derece=17, gok="yağmurlu", yer="akşam yemeği"),
    dict(derece=15, gok="rüzgârlı", yer="yürüyüş"),
    dict(derece=12, gok="yağmurlu", yer="okul", kirli=["07", "15"]),
    dict(derece=9, gok="bulutlu", yer="iş görüşmesi"),
    dict(derece=6, gok="rüzgârlı", yer="arkadaşlarla kahve"),
]
SORU = ("Sen bir kombin asistanısın. Yalnızca listedeki parçalardan tek bir kombin kur. "
        "Tam bir üst, bir alt ve bir ayakkabı seç. Katman (yelek, ceket) ve şapka isteğe bağlı, en fazla "
        "birer tane. Hava 14 derecenin altındaysa katman zorunlu, 24 derece ve üstündeyse katman seçme. "
        "Renkler ve tarz uyumlu olsun. Nedenini Türkçe, tek kısa cümleyle yaz.")


def hava_sinifi(derece):
    return "sıcak" if derece >= 24 else "ılık" if derece >= 14 else "soğuk"


def ele(dolap, gun):
    """Havaya ve yere uymayan, kirlide olan ya da dün giyilen parçaları çıkarır."""
    disarida = set(gun.get("kirli", [])) | set(gun.get("dun", []))
    return [p for p in dolap if hava_sinifi(gun["derece"]) in p["hava"].split("|")
            and YERLER[gun["yer"]] & set(p["tarz"].split("|")) and p["no"] not in disarida]


def kontrol(secilen, uygun, gun):
    """Kombindeki kural hatalarını döndürür; boş liste sorun yok demek."""
    rol = {p["no"]: p["rol"] for p in uygun}
    hata = [f"{n} uygun listede yok" for n in secilen if n not in rol]
    if len(set(secilen)) != len(secilen):
        hata.append("aynı parça iki kez yazılmış")
    say = {r: sum(rol.get(n) == r for n in set(secilen)) for r in ("üst", "alt", "ayakkabı", "katman", "şapka")}
    hata += [f"{r} sayısı {say[r]}, 1 olmalı" for r in ("üst", "alt", "ayakkabı") if say[r] != 1]
    hata += [f"{r} sayısı {say[r]}, en fazla 1 olmalı" for r in ("katman", "şapka") if say[r] > 1]
    if hava_sinifi(gun["derece"]) == "soğuk" and not say["katman"]:
        hata.append("hava soğuk, katman yok")
    if hava_sinifi(gun["derece"]) == "sıcak" and say["katman"]:
        hata.append("hava sıcak, katman var")
    return hata


def oner(anahtar, uygun, gun, sor=istek_gonder):
    """Kombin ister; ilk cevap kurala uymazsa hatayı yazıp bir kez daha sorar."""
    sema = {"type": "object", "required": ["parcalar", "neden"], "properties": {
        "parcalar": {"type": "array", "items": {"type": "string", "enum": [p["no"] for p in uygun]},
                     "minItems": 3, "maxItems": 5},
        "neden": {"type": "string"}}}
    metin = (f"{SORU}\n\nHava: {gun['derece']} derece, {gun['gok']}\nGidilecek yer: {gun['yer']}\n\nParçalar:\n"
             + "\n".join(f"{p['no']} | {p['rol']} | {p['ad']}" for p in uygun))
    ilk = None
    for deneme in (1, 2):
        c = sor(anahtar, MODEL, [{"type": "text", "text": metin}], sema)
        hatalar = kontrol(c["parcalar"], uygun, gun)
        ilk = hatalar if ilk is None else ilk
        if not hatalar:
            break
        metin += f"\n\nÖnceki cevabın {c['parcalar']} kurala uymadı: {'; '.join(hatalar)}. Düzelt."
    return dict(c, hatalar=hatalar, ilk_hatalar=ilk, deneme=deneme)


def sayfa(sonuclar, dolap):
    ad = {p["no"]: p["ad"] for p in dolap}
    kart = ""
    for i, s in enumerate(sonuclar, 1):
        g = s["gun"]
        ek = "".join(f" · {b}: {', '.join(ad[n] for n in g[k])}" for k, b in (("kirli", "kirlide"), ("dun", "dün giyildi")) if k in g)
        if g["derece"] < 10:
            ek += " · dolapta mont yok"
        if s.get("hata"):
            govde = f"<p class=h>Cevap alınamadı: {html.escape(s['hata'][:200])}</p>"
        else:
            govde = "<div class=p>" + "".join(
                f"<figure><img src='fotograflar/{n}.jpg' alt=''><figcaption>{html.escape(ad.get(n, n))}</figcaption></figure>"
                for n in s["parcalar"]) + f"</div><p>{html.escape(s['neden'])}</p>"
            if s["hatalar"]:
                govde += f"<p class=h>Kurala uymadı: {html.escape('; '.join(s['hatalar']))}</p>"
            govde += (f"<label><input type=radio name=g{i} value=giyerim> Mantıklı</label>"
                      f"<label><input type=radio name=g{i} value=giymem> Olmamış</label>")
        kart += (f"<section><h2>{i}. {g['derece']}°, {html.escape(g['gok'])} · {html.escape(g['yer'])}</h2>"
                 f"<small>{html.escape(ek.lstrip(' ·'))}</small>{govde}</section>")
    return """<!doctype html><html lang=tr><meta charset=utf-8><meta name=viewport content="width=device-width">
<title>Kombin denemesi</title><style>
body{font:16px system-ui;max-width:900px;margin:24px auto;padding:0 16px 90px;color:#1b1b1b;background:#fff}
section{border:1px solid #d5d5d5;border-radius:10px;padding:14px 16px;margin:16px 0}h2{font-size:18px;margin:0}
small{color:#555}.p{display:flex;gap:10px;flex-wrap:wrap;margin-top:10px}figure{margin:0;width:140px}
img{width:140px;height:170px;object-fit:contain;background:#f0f0f0;border-radius:6px}figcaption{font-size:13px}
.h{color:#a40000}label{margin-right:20px;cursor:pointer}
footer{position:fixed;bottom:0;left:0;right:0;background:#fff;border-top:1px solid #d5d5d5;padding:12px;text-align:center}
button{font:inherit;padding:8px 16px;cursor:pointer}</style><h1>Kombin denemesi</h1>
<p>Her kombin için o havada, o yere böyle gidilir mi diye bak ve işaretle. Bitince alttaki düğmeyle kopyalayıp sohbete yapıştır.</p>
""" + kart + """<footer><button id=k>Cevaplarımı kopyala</button> <span id=d></span></footer><script>
document.getElementById('k').onclick=async()=>{const c=[...document.querySelectorAll('input:checked')]
.map(x=>x.name.slice(1)+(x.value=='giyerim'?' mantıklı':' olmamış')).join(', ');
const d=document.getElementById('d');if(!c){d.textContent='Önce işaretle';return}
try{await navigator.clipboard.writeText(c);d.textContent='Kopyalandı'}catch(e){d.textContent=c}}</script></html>"""


def main():
    with open(KLASOR / "dolap.csv", encoding="utf-8") as f:
        dolap = list(csv.DictReader(f))
    anahtar = anahtar_oku()
    sonuclar = []
    for i, gun in enumerate(GUNLER, 1):
        try:
            s = oner(anahtar, ele(dolap, gun), gun)
        except Exception as h:
            s = {"hata": str(h)}
            if i == 1 and s["hata"].startswith(("HTTP 400", "HTTP 401", "HTTP 403")):
                raise SystemExit(f"İlk istek reddedildi, durdum. {s['hata']}")
        sonuclar.append(dict(s, gun=gun))
        print(i, gun["derece"], gun["yer"], s.get("parcalar", ""), s.get("hata", "")[:150] or s["hatalar"] or "kurallara uygun", flush=True)
        time.sleep(5)
    (KLASOR / "kombinler.json").write_text(json.dumps(sonuclar, ensure_ascii=False, indent=1), encoding="utf-8")
    (KLASOR / "kombinler.html").write_text(sayfa(sonuclar, dolap), encoding="utf-8")
    cevap = [s for s in sonuclar if not s.get("hata")]
    print(f"\n{len(cevap)}/{len(GUNLER)} gün cevaplandı. İlk denemede kurala uyan {sum(not s['ilk_hatalar'] for s in cevap)}, "
          f"sonunda uyan {sum(not s['hatalar'] for s in cevap)}.")
    subprocess.run(["open", str(KLASOR / "kombinler.html")])


if __name__ == "__main__":
    main()
