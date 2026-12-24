# Gardırop asistanı: proje planı

**Durum:** 1. adımın kendi bilgisayarında çalışan bölümü, 2. adım ("Bugün ne giysem?", "Kirlide", "Unutulan parçalar", "Haftalık plan") ve 3. adım ("Bunu alayım mı?", "Dolabımda ne eksik?", "Bu kombini bende kur") yazıldı. Yayına alma ertelendi (`KABUL.md`, B bölümü).

> Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

## Teknoloji kararları

**Ana kural: ücret yok.** Hiçbir servise kart eklenmeyecek. Ücretsiz sınırlar servislerin sayfalarından bakıldı, değişebilir.

| Konu | Karar | Bilinmesi gereken |
|---|---|---|
| **Uygulama** | React ile telefona göre tasarlanmış web uygulaması, Vercel'de | iPhone'da Safari'den ana ekrana eklenir |
| **Demo hesabı** | Aynı uygulamada hazır dolaplı hesap | CV'ye bakan kişi için; fotoğraf yüklenemez |
| **Backend** | FastAPI, Render'da | Ücretsiz hâlinde 512 MB bellek, ilk açılış yavaş olabilir |
| **Veritabanı ve fotoğraflar** | Supabase (PostgreSQL) | 500 MB veri, 1 GB dosya; 1 hafta kullanılmazsa durur |
| **Hava durumu** | Open-Meteo | Denendi, anahtarsız çalıştı, 7 günlük tahmin veriyor. Ticari olmayan kullanım, günde 10.000 istekten az |
| **Model** | Gemini 3.5 Flash-Lite, ücretsiz katman | 30 fotoğrafın 28'inde tür ve rengi doğru bildi. Sınırı günde 500 istek; 3.8 Flash'ta 20 olduğu için o elendi. Gönderilenleri Google kullanabilir, çalışanları görebilir |

**Mobil uygulama yapılmayacak.** Ücretsiz Apple hesabıyla iPhone'a kurulan uygulama 7 günde bir yenilenmek zorunda, App Store ücretli. Backend ayrı olduğu için sonradan eklenebilir.

**Ücretsiz sınırı aşmamak için:** fotoğraf küçültülüp gönderilir, her fotoğraf bir kez tanıtılır ve sonucu saklanır, hava durumu bir saat saklanır. Model kolayca değiştirilebilecek şekilde yazılır.

## Özellikler

| Özellik | Ne yapar? |
|---|---|
| **Parça ekleme** | Ayna fotoğrafı, galeriden görsel ya da ekran görüntüsü. Asistan parçaları tanır, kullanıcı onaylar |
| **Bugün ne giysem?** | Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir |
| **Haftalık plan** | Yarından başlayarak 5 günün kombinini hazırlar |
| **Unutulan parçalar** | Uzun süredir giyilmeyen parçayı hatırlatır, onunla kombin önerir |
| **Kirlide** | Yıkamadaki parça işaretlenir, kombinde önerilmez |
| **Bunu alayım mı?** | Benzer parçalara, giyme sayısına ve uyumlu parça sayısına bakıp "al" ya da "bekle" der |
| **Eksik parça** | Kombin kurulamayan mevsim ve yerleri en çok kapatan parçayı söyler. Eksik yoksa "bir şey alma" der |
| **Bu kombini bende kur** | Beğenilen kombinin ekran görüntüsünü dolaptaki en yakın parçalarla kurar |

## Adımlar

| Adım | Ne çıkar? | Teknoloji |
|---|---|---|
| **1** | Üç yolla parça ekleme, tanıma, dolabım, izleme kaydı; uygulama yayında | React, FastAPI, PostgreSQL, LLM, prompt, Docker, test |
| **2** | Kombin önerisi, haftalık plan, unutulan parçalar, kirlide | SQL, LLM, hava durumu |
| **3** | "Bunu alayım mı?", eksik parça, bu kombini bende kur | LLM, SQL, kod kuralları |
| **4** | Sohbetle kullanım | Fonksiyon çağırma, ajan |

**Sonraya kalanlar:** bavul hazırlama, yıkama etiketi okuma, yüzü otomatik silme, MCP (Claude'dan dolaba ulaşma; ürün için şart değil).
**Eklenmeyecekler:** LangGraph ve çoklu ajan (bu projede çözdükleri bir sorun yok), embedding ve pgvector (denendi, benzer parçayı ayıramadı; sonuç README'de), giyme başına maliyet.

**Bitiş çizgisi 3. adım.** Oraya kadarki özellikler çalışınca proje CV'ye girer. 4. adım (sohbet) sonradan eklenir.

## İlk sürümün ekranları

| Ekran | Ne yapar? |
|---|---|
| **Giriş** | Herkes sadece kendi dolabını görür |
| **Dolabım** | Parçaları listeler; tür, renk ve mevsime göre filtreler |
| **Ekle** | Ayna fotoğrafı, galeri ya da ekran görüntüsü seçilir |
| **Kırpma** | Ayna fotoğrafında zorunlu, diğerlerinde isteğe bağlı |
| **Onay** | Bulunan parçaları gösterir: "Hangileri senin? Bu, şu montun mu?" |
| **Parça detayı** | Fotoğraflar, bilgiler, kaç kez giyildiği |

## Tablolar

| Tablo | İçinde ne var? | Adım |
|---|---|---|
| **kullanici** | E-posta, şifrenin hash'i | 1 |
| **parca** | Tür, renk, mevsim, tarz (günlük, spor, iş, şık) | 1 (kirlide 2. adımda; marka ve fiyat sonra) |
| **fotograf** | Dosya yolu, kaynağı (ayna, galeri, ekran görüntüsü), tarih | 1 |
| **parca_fotograf** | Hangi parça hangi fotoğrafta (çoka çok) | 1 |
| **giyme** | Hangi parça hangi gün giyildi | 1 |
| **model_istegi** | Hangi model, ne kadar sürdü, hata verdi mi, kullanıcı sonucu düzeltti mi | 1 |
| **kombin** | Tarih, nereye, hava, giyildi mi ya da istenmedi mi | 2 (beğenilmeme nedeni sonra) |
| **kombin_parca** | Kombindeki parçalar (çoka çok) | 2 |

## Kurallar
- **Giyme sayısı:** Ayna fotoğrafı "bugün giydim" diye kaydedilir. Galeri ve ekran görüntüsü sayıyı artırmaz.
- **Kayıt tek dokunuş olmalı:** Akşam "bugün bunu mu giydin?" diye sorulur. Bildirimle mi yoksa uygulama açılınca mı sorulacağı seçilmedi; iPhone'da web bildirimi denenmedi.
- **Aynı parça:** Asistan emin değilse sorar. Tür ve renge göre aday gösterir.
- **Kombin:** Önce kod eler (hava, mevsim, kirlide, son giyilenler), yapay zekâ birleştirir, kod parçaların gerçekten dolapta olduğunu kontrol eder.
- **Gizlilik:** Ayna fotoğrafını kullanıcı telefonda kendisi kırpar, bu adım atlanamaz. Yüz, oda ve arkadaki kişiler dışarıda kalır. Sadece kırpılmış hâli yüklenir, aslı telefonda kalır.
- **Marka görselleri:** README'de ve herkese açık demoda kullanılmaz, orada kendi çektiğimiz fotoğraflar olur.
- **Bunu alayım mı?** Kararı kurallar verir: aynı tür, yakın renk, ortak mevsim ve tarz varsa "bekle". Kurallar README'de.
- **Eksik parça:** Bunu da kurallar bulur, model kullanılmaz. Önerdiği parçaya "Bunu alayım mı?" ekranı da "al" der.
- **Bu kombini bende kur:** Görseli Gemini tanır, en yakın parçayı kurallar bulur. Kurallar README'de.

## İzleme
Gemini'ye giden her istek `model_istegi` tablosuna yazılır: süre, hata ve kullanıcının düzeltmesi. Gerçek kullanımda parçaların kaçının doğru tanındığı buradan görülür.

## Ölçüm
Tür ve renk 30, mevsim ve tarz 29 fotoğrafta denendi, sonuç README'de. Ayna fotoğrafı etiketlenmiş fotoğraflarla ölçülecek; rakam o zaman yazılacak.

## Sıradaki işler
1. Kombin beğenilmediğinde nedenini sormak.
2. Ayna fotoğrafı tanımayı ölçmek.

**Ertelendi:** yayına alma (`KABUL.md`, B bölümü).

## Çalışma düzeni
- `scripts/kontrol.sh` bütün kontrolleri tek komutla çalıştırır: test, tip kontrolü, lint, gizli anahtar taraması.
- Claude commit atmak isteyince aynı komut kendiliğinden çalışır. Hata varsa ya da gizli dosya ekleniyorsa commit durur.
- Aynı kontroller her PR'da CI'da çalışır. Birleştirmeyi Eran yapar.

**Denenmeyenler:** kırpma ekranının gerçek iPhone'da kullanımı, iPhone'da web bildirimi, Render ve Supabase kurulumu.
