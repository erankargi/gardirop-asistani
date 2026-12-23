# Gardırop asistanı

Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

Hedeflenen iki soru:

- **Bugün ne giysem?** Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir.
- **Bunu alayım mı?** Dolapta benzeri var mı bakar, "al" ya da "bekle" der.

**Durum:** Parça ekleme ve dolap ekranları kendi bilgisayarında çalışıyor, henüz yayında değil. Otomatik testlerde Gemini'nin cevabı sahte. Gerçek Gemini'yle uygulama içinde iki ayna fotoğrafı denendi; iPhone'da Safari henüz denenmedi. "Bugün ne giysem?" ve "Bunu alayım mı?" yazılmadı; kombin önerisi ayrı bir denemede ölçüldü.

## Şu an ne yapıyor?

1. Ayna fotoğrafı, galeriden görsel ya da ekran görüntüsü seçersin. Ayna fotoğrafı telefonda kırpılmadan yüklenmez.
2. Gemini parçaları, renklerini, mevsimlerini ve tarzlarını önerir. Sen düzeltip onaylarsın.
3. Dolapta aynı türde ve ortak renkte parça varsa "Bu, şu parça mı?" diye sorar. Evet dersen yeni parça açılmaz, fotoğraf ona eklenir.
4. Ayna fotoğrafındaki parçalar o gün giyilmiş sayılır.
5. Dolaptaki parçayı sonradan düzeltebilir ya da silebilirsin.

Gemini yoğunsa uygulama birkaç saniye arayla üç kez daha dener. Yine olmazsa fotoğraf kaybolmaz, bilgiler elle girilir. Seçilen görsel tanıma için Gemini'ye gider; ücretsiz katmanda Google bunu kullanabilir.

## Çalıştırma

Apple Silicon Mac, Python 3.15, Node 20.19, Google Chrome ve Homebrew ile kurulmuş PostgreSQL 17 gerekir. İlk seferde önce `basla.sh` çalışmalı, paketleri o kurar.

```bash
bash basla.sh             # uygulamayı http://localhost:5173 adresinde açar
bash scripts/kontrol.sh   # bütün testler, tip kontrolü ve lint
```

Asistanın çalışması için Gemini anahtarını kopyalayıp `basla.sh`'ı çalıştır. Anahtarı panodan bir kez alır, macOS Anahtar Zinciri'ne kaydeder ve panoyu temizler.

## Klasörler

| Yer | İçinde ne var? |
|---|---|
| `PLAN.md` | Özellikler, adımlar, ekranlar, tablolar ve kurallar |
| `KABUL.md` | 1. adımın bitmiş sayılması için gerekenler |
| `backend/` | FastAPI sunucusu, PostgreSQL tabloları ve testleri |
| `frontend/` | React ile telefona göre yazılmış ekranlar |
| `deneme/` | Kıyafet tanıma ve kombin denemeleri |

## Kıyafet tanıma denemesi

30 fotoğrafta tür ve ana renk soruldu.

| Model | Tür | Renk | İkisi birden |
|---|---|---|---|
| Gemini 3.5 Flash-Lite | 29/30 | 29/30 | 28/30 |
| Gemini 3.8 Flash | – | – | Ölçülemedi: ücretsiz katmanda günde 20 istek |

Küçük bir deneme: fotoğrafların çoğu düz zeminde tek parça, ayna fotoğrafı yok. Uygulamanın kendi sorusu aşağıda ayrıca ölçüldü. Renklerin doğru cevapları elle yazıldı, bazı parçalarda birden fazla renk kabul edildi.

## Mevsim ve tarz denemesi

Uygulamanın kendi sorusu, örnek dolaptaki 29 görselde çalışan uygulama üzerinden denendi. Bir parça, bütün değerleri doğru cevapla birebir aynıysa doğru sayıldı.

| Soru | Mevsim | Tarz | Fazladan yazılan tarz |
|---|---|---|---|
| Tanım yok | 20/29 | 16/29 | 13 |
| Mevsim ve tarz tanımlı | 27/29 | 19/29 | 6 |

Soru aynı görsellere bakılarak iki kez düzeltildi; yeni fotoğraflarda sonuç daha düşük çıkabilir. Doğru cevaplar elle yazıldı ve tarz kişiye göre değişir, bu yüzden uygulama öneriyi onaylatmadan kaydetmez. Ayna fotoğrafı ölçülmedi, yalnızca iki tanesi denendi.

## Kombin denemesi

Örnek dolaptan 10 farklı hava ve yer için kombin istendi. Önce kod uygun parçaları eledi, Gemini 3.5 Flash-Lite kombini kurdu, kod kuralları kontrol etti.

- 10 kombinin 10'u ilk denemede kurallara uydu, 10'u da mantıklı bulundu.
- Değerlendiren tek kişiydi, parçaların hava ve tarz bilgisi elle yazıldı.
- Zayıf yanı: her gün ayrı sorulduğu için aynı parçalara yöneliyor. İki günün kombini aynı çıktı.

## Denemeyi çalıştırma

macOS ve Python 3 yeterli, ek paket gerekmez. Gemini anahtarını kopyala, sonra çalıştır. Program anahtarı panodan alır, hiçbir dosyaya yazmaz.

```bash
python3 deneme/dene.py     # kıyafet tanıma
python3 deneme/kombin.py   # kombin önerisi
```

Mevsim ve tarz denemesi için önce uygulama açık olmalı:

```bash
backend/.venv/bin/python deneme/ozellik.py --ad deneme
```

Fotoğraflar [clothing-dataset](https://github.com/alexeygrigorev/clothing-dataset) setinden (CC0-1.0).
