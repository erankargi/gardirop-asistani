# Gardırop asistanı

Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

Hedeflenen iki soru:

- **Bugün ne giysem?** Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir.
- **Bunu alayım mı?** Dolapta benzeri var mı bakar, "al" ya da "bekle" der.

**Durum:** Parça ekleme, dolap, "Bugün ne giysem?", "Bunu alayım mı?", "Dolabımda ne eksik?", "Unutulan parçalar", "Haftalık plan" ve "Bu kombini bende kur" kendi bilgisayarında çalışıyor, yayında değil. Otomatik testlerde Gemini'nin cevabı ve kıyafetin kesilmesi sahte; gerçek kesime gözle bakıldı, ölçülmedi. Gerçek Gemini'yle uygulama içinde iki ayna fotoğrafı denendi; iPhone'da Safari henüz denenmedi.

## Şu an ne yapıyor?

1. Ayna fotoğrafı, galeriden görsel ya da ekran görüntüsü seçersin. Ayna fotoğrafı telefonda kırpılmadan yüklenmez.
2. Gemini parçaları, renklerini, mevsimlerini ve tarzlarını önerir. Sen düzeltip onaylarsın.
3. Dolapta aynı türde ve ortak renkte parça varsa "Bu, şu parça mı?" diye sorar. Evet dersen yeni parça açılmaz, fotoğraf ona eklenir.
4. Ayna fotoğrafındaki parçalar o gün giyilmiş sayılır.
5. Dolaptaki parçayı sonradan düzeltebilir ya da silebilirsin. Yıkamadaki parçayı "kirliye at" diye işaretlersen kombinde önerilmez; yıkananların işaretini tek tek ya da hepsini birden kaldırırsın.
6. "Bugün ne giysem?" ekranında gideceğin yeri seçersin. Kod, İstanbul'un havasına ve yere uyan parçaları seçer (o tarzda parça yoksa en yakınını alıp bunu söyler); kombini Gemini kurar; kod sonucun kurallara uyduğunu kontrol eder. Kombini, kendi fotoğraflarından kesilen parçalar tek figüre giydirilmiş olarak görürsün. "Bunu giyiyorum" dersen giyme sayısı artar. Parçanın kendi ekranında ya da "Unutulan parçalar"da "Bununla kombin öner" dersen kombinde o parça mutlaka olur.
7. "Bunu alayım mı?" ekranında ürünün görselini ya da kabinde çektiğin fotoğrafı verirsin. Gemini ürünü tanır, kod dolabınla karşılaştırıp "al" ya da "bekle" der ve nedenini yazar. Sorulan ürün, sen eklemeden dolaba girmez.
8. "Dolabımda ne eksik?" ekranı, dolaba hangi tek parça girerse en çok işe yarayacağını söyler. Eksik yoksa "bir şey alma" der.
9. "Unutulan parçalar" ekranı, bugünün havasında giyebileceğin ama en az 30 gündür giydiğini kaydetmediğin parçaları hatırlatır. Yalnızca parçanın giyilebileceği mevsimin günleri sayılır; mont, yazın giyilmedi diye unutulmuş sayılmaz. Geçmiş günlerin gerçek havası saklanmadığı için burada aya bakılır.
10. "Haftalık plan" ekranında önümüzdeki 5 gün için gideceğin yerleri seçersin; o günlerin hava tahminine göre kombinler Gemini'ye tek istekle kurdurulur. Kod her günü kurallara göre denetler; kurala uymayan ya da kaçınılabilecek tekrar olan günleri bir kez daha sorar. Tekrar yine kalırsa bunu ekranda yazar. Günü gelen kombin "Bugün ne giysem?"de çıkar.
11. "Bu kombini bende kur" ekranında beğendiğin kombinin görselini verirsin. Gemini görseldeki parçaları tanır, kod her birinin dolabındaki en yakınını bulur ve neyin farklı olduğunu yazar. Görsel dolaba eklenmez.

"Al" ya da "bekle" kararını yapay zekâ değil, kurallar verir:

| Durum | Karar |
|---|---|
| Dolaptakilerle ürünün içinde olduğu bir kombin kurulamıyor | Bekle; öbür satırlara bakılmaz |
| Aynı tür ve renkte, ortak mevsimi ve tarzı olan parça var | Bekle |
| Böyle tek parça var ama son 30 günde en az 8 kez giyilmiş | Al |
| Benzeri yok | Al |

Beyaz, krem ve bej tek renk sayılır, mavi ile açık mavi de öyle.

"Dolabımda ne eksik?" ekranında da yapay zekâ yok:

- Üst, alt ve ayakkabıdan (ya da elbise ve ayakkabıdan) kurulabilecek bütün kombinler her mevsim ve yer için sayılır. İki farklı canlı renk birlikte sayılmaz. Kış için dolapta bir mont, ceket ya da yelek de olmalı.
- Okul için 5, iş görüşmesi için 1, öbür yerler için 2 kombin yeterli sayılır. Kombin hiç yok değil de azsa öneri "şart değil" diye sunulur.
- 14 parçalık hazır listeden bu eksikleri en çok kapatan önerilir. "Bunu alayım mı?" ekranının "bekle" diyeceği parça önerilmez.
- Tek parça yetmiyorsa nelerin eksik olduğu yazılır. Tek eksik iş görüşmesiyse "günlük dolabın yeterli" denir. Etek ve elbise yalnızca dolabında olana önerilir.

"Bu kombini bende kur" ekranında eşleştirmeyi de kurallar yapar:

- Her parça, dolaptaki aynı görevdeki temiz parçalarla karşılaştırılır: üst üstle, ayakkabı ayakkabıyla. Tür, renk, tarz ve mevsim farkına puan verilir, en düşük puanlı seçilir.
- Her mevsim ayrı denenir; önce eksiği en az olan, sonra en yakını alınır. Böylece kışlık montun yanına yazlık şort gelmez. Daha yakın bir parça bu yüzden seçilmediyse ekranda yazar.
- Görselde ayakkabı ya da başka bir gerekli parça yoksa ya da seçimini kaldırdıysan, renkleri ve tarzı uyanlardan en çok giyileni eklenir ve ekranda yazar.
- Karşılığı bulunamayan ve kirlide daha yakını olan parçalar da yazar.
- Kesim, desen ve kumaş bilinmediği için bunlara bakılmaz. Puanlar elle seçildi, ölçülmedi.

Figür şöyle hazırlanır: Gemini parçanın fotoğraftaki yerini söyler, bilgisayarda çalışan SAM 2.1 modeli kenarlarından keser, kod kesilenleri başsız bir figüre yerleştirir. Fotoğrafta görünmeyen kumaş, görünen kısımdan tamamlanır: dizde biten pantolon uzatılır, elin ve telefonun kapattığı yer doldurulur, yalnızca mont aralığından görünen üst hazır bir kalıba oturtulur; baskısı, kapüşonu ve gerçek kesimi o zaman görünmez. Ayakkabının önden görünen teki eşlenip paçaların altına yerleştirilir; iki tek de yandan çekilmişse ayakkabılar yana bakar. Önü kapalı mont, içindeki görünsün diye ortadan açılır. Parçalar figürün yanında adlarıyla da durur. Montun gölgesinde kalmış açık renkli üstün rengi en aydınlık yerinden, orası da koyuysa kayıtlı renginden alınır.

Ayna fotoğrafında kolun biri telefonu tutuyorsa üstün ya da montun öbür yarısı aynalanır; ortası, başın fotoğraftaki yerinden bulunur. Tek taraftaki logo ya da cep o zaman iki tarafta görünür. En temiz sonucu, düz serilip yukarıdan çekilen ya da mağazanın ürün görselinden eklenen parça verir. İki kol da kalkıksa ya da baş görünmüyorsa aynalanmaz, elin yeri leke bırakabilir.

Üst hiç kesilemezse düz rengiyle gösterilir ve ekranda yazar. Görsel fikir verir, üstündeki duruşu birebir göstermez. Görsel hazırlanırken ya da hazırlanamazsa yerinde parçaların türünü ve rengini gösteren bir çizim durur.

Gemini yoğunsa uygulama birkaç saniye arayla üç kez daha dener. Yine olmazsa fotoğraf kaybolmaz, bilgiler elle girilir. Tanıma ve parçanın yerini bulmak için seçilen görsel, kombin için uygun parçaların türü, rengi ve tarzı ile hava ve gidilecek yer Gemini'ye gider; ücretsiz katmanda Google bunları kullanabilir.

## Çalıştırma

Apple Silicon Mac, Python 3.13, Node 20.19, Google Chrome ve Homebrew ile kurulmuş PostgreSQL 17 gerekir. İlk seferde önce `basla.sh` çalışmalı, paketleri kurar ve kesme modelini (33 MB) indirir.

```bash
bash basla.sh             # uygulamayı http://localhost:5173 adresinde açar
bash scripts/kontrol.sh   # bütün testler, tip kontrolü ve lint
```

Asistanın çalışması için Gemini anahtarını kopyalayıp `basla.sh`'ı çalıştır. Anahtarı panodan bir kez alır, macOS Anahtar Zinciri'ne kaydeder ve panoyu temizler.

## Klasörler

| Yer | İçinde ne var? |
|---|---|
| `PLAN.md` | Özellikler, adımlar, ekranlar, tablolar ve kurallar |
| `KABUL.md` | Adımların bitmiş sayılması için gerekenler |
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

Uygulamaya eklendikten sonra 24 parçalık gerçek bir dolapla 10 kombin daha istendi: 7'si o günün gerçek havasıyla, 3'ü elle seçilen havayla. 10'u da ilk cevapta kurallara uydu. Bu kombinleri kimse puanlamadı, cevapları repoda saklanmadı.

## "Bunu alayım mı?" denemesi

24 parçalık gerçek bir dolaba, `deneme/fotograflar` içindeki 10 ürün gerçek Gemini'yle soruldu. 4'üne "bekle", 6'sına "al" dedi. Cevaplar puanlanmadı, sonuçlar repoda saklanmadı. Kabin yolu tek bir ayna fotoğrafıyla denendi: sorulan sweatshirt'ün dolaptaki aynısını buldu.

- Zayıf yanı: siyah spor ayakkabıyı, ikisi de günlük giyildiği için siyah klasik ayakkabılara benzer saydı.
- Fotoğrafların kendisini karşılaştırmak (Gemini Embedding 2) da denendi. 30 deneme fotoğrafı, aynı dolabın fotoğraflarından kesilmiş 26 parça görüntüsüyle karşılaştırıldı. Aynı türdekilerin ortanca benzerliği 0,58, farklı türdekilerin 0,56 çıktı; pembe bluza en yakın parça siyah tişört oldu. Bu yüzden benzerlik, onaylanan tür, renk, mevsim ve tarza göre bulunuyor.

## "Dolabımda ne eksik?" denemesi

Aynı dolapta yazın iş görüşmesi için hiç kombin kurulamadığını buldu ve gömlek önerdi. Gömlek eklenmiş gibi yeniden sorulunca "bir şey alma" dedi. Aynı dolabın parça çıkarılmış altı hâli de denendi: montlar çıkınca mont, ayakkabılar çıkınca spor ayakkabı önerdi. Bunlar puanlanmadı, sonuçlar repoda saklanmadı.

Zayıf yanları:

- Yalnızca dolaba eklenen parçaları bilir ve herkesin beş yere de gittiğini varsayar.
- "Bunu alayım mı?" yalnızca sorulan ürüne bakar. Dolap yeterli olsa bile benzeri olmayan bir ürüne "al" diyebilir.
- "Bugün ne giysem?" önce yere en uygun tarza baktığı ve renkleri Gemini'ye bıraktığı için kombin sayısı orada farklı çıkabilir.

## Haftalık plan ve "Bu kombini bende kur" denemesi

24 parçalık gerçek dolabın bir kopyasında, gerçek Gemini ve gerçek hava tahminiyle birer kez denendi. Kombinleri kimse puanlamadı, cevaplar repoda saklanmadı.

- **Haftalık plan:** 5 günün kombini tek istekle geldi, hepsi ilk cevapta kurallara uydu. Üst ve alt art arda iki gün tekrar etmedi. Beş gün de soğuktu, başka havada denenmedi.
- **Kirlide ve unutulan parçalar:** İstenen 5 kombinde kirlideki hiçbir parça seçilmedi, istenen parça hep kombindeydi.
- **Bu kombini bende kur:** Dolaptaki parçaların göründüğü 6 görsel soruldu. Görseldeki parçalara karşılık seçilen 23 parçanın 17'si görseldeki parçanın kendisiydi, 6'sı aynı türde ve aynı ya da yakın renkte bir başkası. Dolapta birbirine benzeyen iki siyah mont varsa hangisi olduğunu ayırt edemiyor.

Bu kolay bir denemeydi: aynı görseller parçalar dolaba eklenirken de kullanılmıştı. Dolapta olmayan kıyafetlerin göründüğü bir görsel henüz denenmedi.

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

Kesme modeli: Meta'nın [SAM 2.1 tiny](https://huggingface.co/onnx-community/sam2.1-hiera-tiny-ONNX) modeli (Apache 2.0).

Fotoğraflar [clothing-dataset](https://github.com/alexeygrigorev/clothing-dataset) setinden (CC0-1.0).
