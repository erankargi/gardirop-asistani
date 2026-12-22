# Gardırop asistanı

Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

- **Bugün ne giysem?** Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir.
- **Bunu alayım mı?** Dolapta benzeri var mı bakar, "al" ya da "bekle" der.

**Durum:** Başlangıç aşamasında. Uygulama kodu henüz yok, yapay zekânın kıyafet tanıması ve kombin önerisi denendi.

## Klasörler

| Yer | İçinde ne var? |
|---|---|
| `PLAN.md` | Özellikler, adımlar, ekranlar, tablolar ve kurallar |
| `deneme/` | Gemini ile kıyafet tanıma denemesi |

## İlk ölçüm

30 fotoğrafta tür ve ana renk soruldu.

| Model | Tür | Renk | İkisi birden |
|---|---|---|---|
| Gemini 3.5 Flash-Lite | 29/30 | 29/30 | 28/30 |
| Gemini 3.8 Flash | – | – | Ölçülemedi: ücretsiz katmanda günde 20 istek |

Küçük bir deneme: fotoğrafların çoğu düz zeminde tek parça, ayna fotoğrafı yok. Renklerin doğru cevapları elle yazıldı, bazı parçalarda birden fazla renk kabul edildi.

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

Fotoğraflar [clothing-dataset](https://github.com/alexeygrigorev/clothing-dataset) setinden (CC0-1.0).
