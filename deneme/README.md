# Gardırop denemesi

Fotoğraflar: https://github.com/alexeygrigorev/clothing-dataset (CC0-1.0). 5.403 kayıttan seçilen 30 fotoğraf (seed 42), sayı tür başına elle belirlendi.

- `etiketler.csv`: doğru cevaplar. Renkler fotoğraflara bakılarak, Gemini çalıştırılmadan önce yazıldı.
- `kontrol.html`: fotoğrafları etiketleriyle gösterir.
- `dene.py`: Gemini denemesi, sonucu `sonuclar.csv` dosyasına yazar.

Not: 3.5 Flash-Lite cevapları terminal çıktısından aktarıldı, süreleri kaydedilmedi. 3.8 Flash ölçülemedi: önce servis yoğundu, sonra ücretsiz katmanın günde 20 istek sınırı doldu.

## Mevsim ve tarz denemesi

- `ozellik.py`: uygulamanın kendi sorusunu `dolap.csv`'deki 29 parçada dener. Uygulama açık olmalı.
- `ozellik_sonuclari.csv`: üç ölçüm. `once`: tanım yok; `sonra`: ilk tanımlar (22 mevsim, 20 tarz, ama bir şorta "eşofman" dedi); `son`: uygulamadaki soru.

Türde `son` ölçümde bir hata var: fermuarlı kapüşonluya (23) "ceket" dedi. 08 numaranın eski etiketi "pantolon", çünkü o zaman listede "eşofman" yoktu.

## Kombin denemesi

- `dolap.csv`: 29 parçalık örnek dolap. Çocuk ayakkabısı (09) çıkarıldı; hava ve tarz bilgisi elle yazıldı.
- `kombin.py`: 10 farklı gün için kombin önerir, kuralları kontrol eder, `kombinler.html` sayfasını açar.
- `test_kombin.py`: `python3 -m unittest discover deneme`
