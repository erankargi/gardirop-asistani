# Gardırop asistanı

Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

- **Bugün ne giysem?** Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir.
- **Bunu alayım mı?** Dolapta benzeri var mı bakar, "al" ya da "bekle" der.

**Durum:** Başlangıç aşamasında. Uygulama kodu henüz yok, yapay zekânın kıyafet tanıması deneniyor.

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

## Denemeyi çalıştırma

macOS ve Python 3 yeterli, ek paket gerekmez. Gemini anahtarını kopyala, sonra çalıştır. Program anahtarı panodan alır, hiçbir dosyaya yazmaz.

```bash
python3 deneme/dene.py
```

Fotoğraflar [clothing-dataset](https://github.com/alexeygrigorev/clothing-dataset) setinden (CC0-1.0).
