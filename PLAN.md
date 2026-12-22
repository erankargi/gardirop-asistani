# Gardırop asistanı: proje planı

Plan tarihi: 17 Aralık 2026. **Durum:** parça tanıma denendi (22 Aralık, `deneme/`), uygulama kodu yazılmadı.

> Dolabındakileri daha iyi kullanmanı sağlayan ve gereksiz alışverişi önleyen asistan.

## Teknoloji kararları

**Ana kural: ücret yok.** Hiçbir servise kart eklenmeyecek. Ücretsiz sınırlar 17 Aralık 2026'da servislerin sayfalarından bakıldı, değişebilir.

| Konu | Karar | Bilinmesi gereken |
|---|---|---|
| **Uygulama** | React ile telefona göre tasarlanmış web uygulaması, Vercel'de | iPhone'da Safari'den ana ekrana eklenir |
| **Demo hesabı** | Aynı uygulamada hazır dolaplı hesap | CV'ye bakan kişi için; fotoğraf yüklenemez |
| **Backend** | FastAPI, Render'da | Ücretsiz hâlinde 512 MB bellek, ilk açılış yavaş olabilir |
| **Veritabanı ve fotoğraflar** | Supabase (PostgreSQL) | 500 MB veri, 1 GB dosya; 1 hafta kullanılmazsa durur |
| **Hava durumu** | Open-Meteo | Denendi, anahtarsız çalıştı, 7 günlük tahmin veriyor. Ticari olmayan kullanım, günde 10.000 istekten az |
| **Model** | Gemini ücretsiz katman; testle seçilecek | Adaylar: 3.5 Flash-Lite ve 3.8 Flash. Gönderilenleri Google kullanabilir, çalışanları görebilir |
| **Embedding (3. adım)** | Gemini Embedding 2 | Görsel de kabul ediyor, ücretsiz katmanı var. Denenmedi |

**Mobil uygulama yapılmayacak.** Ücretsiz Apple hesabıyla iPhone'a kurulan uygulama 7 günde bir yenilenmek zorunda, App Store ücretli. Backend ayrı olduğu için sonradan eklenebilir.

**Ücretsiz sınırı aşmamak için:** fotoğraf küçültülüp gönderilir, her fotoğraf bir kez tanıtılır ve sonucu saklanır, hava durumu günde bir kez alınır. Model kolayca değiştirilebilecek şekilde yazılır.

## Özellikler

| Özellik | Ne yapar? |
|---|---|
| **Parça ekleme** | Ayna fotoğrafı, galeriden görsel ya da ekran görüntüsü. Asistan parçaları tanır, kullanıcı onaylar |
| **Bugün ne giysem?** | Havaya ve gidilecek yere göre dolaptaki parçalardan kombin önerir |
| **Haftalık plan** | Pazar akşamı 5 günün kombinini hazırlar |
| **Unutulan parçalar** | Uzun süredir giyilmeyen parçayı hatırlatır, onunla kombin önerir |
| **Kirlide** | Yıkamadaki parça işaretlenir, kombinde önerilmez |
| **Bunu alayım mı?** | Benzer parçalara, giyme sayısına ve uyumlu parça sayısına bakıp "al" ya da "bekle" der |
| **Eksik parça** | Dolaba en çok kombin katacak parçayı söyler. Eksik yoksa "bir şey alma" der |
| **Bu kombini bende kur** | Beğenilen kombinin ekran görüntüsünü dolaptaki en yakın parçalarla kurar |

## Adımlar

| Adım | Ne çıkar? | Teknoloji |
|---|---|---|
| **1** | Üç yolla parça ekleme, tanıma, dolabım, izleme kaydı; uygulama yayında | React, FastAPI, PostgreSQL, LLM, prompt, Docker, test |
| **2** | Kombin önerisi, haftalık plan, unutulan parçalar, kirlide | SQL, LLM, hava durumu |
| **3** | "Bunu alayım mı?", eksik parça, bu kombini bende kur | Embedding, pgvector |
| **4** | Sohbetle kullanım | Fonksiyon çağırma, ajan |

**Sonraya kalanlar:** bavul hazırlama, yıkama etiketi okuma, yüzü otomatik silme, MCP (Claude'dan dolaba ulaşma; ürün için şart değil).
**Eklenmeyecekler:** LangGraph ve çoklu ajan (bu projede çözdükleri bir sorun yok), giyme başına maliyet.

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
| **parca** | Tür, renk, mevsim, tarz (günlük, spor, şık), marka, fiyat, temiz/kirlide | 1 (kirlide: 2) |
| **fotograf** | Dosya yolu, kaynağı (ayna, galeri, ekran görüntüsü), tarih | 1 |
| **parca_fotograf** | Hangi parça hangi fotoğrafta (çoka çok) | 1 |
| **giyme** | Hangi parça hangi gün giyildi | 1 |
| **model_istegi** | Hangi model, ne kadar sürdü, hata verdi mi, kullanıcı sonucu düzeltti mi | 1 |
| **kombin** | Tarih, nereye, beğenildi mi, beğenilmediyse nedeni | 2 |
| **kombin_parca** | Kombindeki parçalar (çoka çok) | 2 |

## Kurallar
- **Giyme sayısı:** Ayna fotoğrafı "bugün giydim" diye kaydedilir. Galeri ve ekran görüntüsü sayıyı artırmaz.
- **Kayıt tek dokunuş olmalı:** Akşam "bugün bunu mu giydin?" diye sorulur. Bildirimle mi yoksa uygulama açılınca mı sorulacağı seçilmedi; iPhone'da web bildirimi denenmedi.
- **Aynı parça:** Asistan emin değilse sorar. İlk sürümde tür ve renge göre aday gösterir, benzerlik arama 3. adımda gelir.
- **Kombin:** Önce kod eler (hava, mevsim, kirlide, son giyilenler), yapay zekâ birleştirir, kod parçaların gerçekten dolapta olduğunu kontrol eder.
- **Gizlilik:** Ayna fotoğrafını kullanıcı telefonda kendisi kırpar, bu adım atlanamaz. Yüz, oda ve arkadaki kişiler dışarıda kalır. Sadece kırpılmış hâli yüklenir, aslı telefonda kalır.
- **Marka görselleri:** README'de ve herkese açık demoda kullanılmaz, orada kendi çektiğimiz fotoğraflar olur.

## İzleme
Gemini'ye giden her istek `model_istegi` tablosuna yazılır: süre, hata ve kullanıcının düzeltmesi. Gerçek kullanımda parçaların kaçının doğru tanındığı buradan görülür.

## Ölçüm
Parça tanımanın doğruluğu etiketlenmiş fotoğraflarla ölçülecek (örneğin 100 fotoğrafta tür ve renk). Henüz ölçüm yok, rakam test yapılınca yazılacak.

## Sıradaki işler
1. Google AI Studio'dan Gemini API anahtarı almak (Eran alacak; anahtar sohbete yazılmaz, repoya konmaz).
2. 5-10 kıyafet görseliyle iki modeli karşılaştırmak. Aynı parçanın iki farklı fotoğrafı da olsun. Ücretsiz katman kullanılacağı için görsellerde kişisel bilgi olmasın.
3. Sonuç iyiyse repo ve 1. adım.

## Repo açılınca kurulacaklar
- Kısa bir `CLAUDE.md`: sadece koddan anlaşılmayan bilgiler ve test komutu.
- Kod değişmeden önce, "bitti" ne demek onu anlatan az sayıda kabul testi. Eran okuyup onaylar.
- Bütün kontrolleri çalıştıran tek komut: test, tip kontrolü, lint.
- Commit kontrolü (hook): Claude commit atmak isteyince bu komut kendiliğinden çalışır. Hata varsa ya da `.env` gibi gizli dosya ekleniyorsa commit durur, Claude nedeni düzeltip yeniden dener.
- Aynı kontroller her PR'da CI'da çalışır. Birleştirmeyi Eran yapar.
- Bu klasördeki `.claude/settings.json` güvenlik kuralları repoya da konur.

**Denenmeyenler:** Gemini'nin kıyafet tanıması, tarayıcıda kırpma ekranı, iPhone'da web bildirimi, Render ve Supabase kurulumu.
