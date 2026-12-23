# 1. adım ne zaman bitti sayılır?

Durum: liste onaylandı. A bölümünün 10 maddesi otomatik testlerde geçiyor (`backend/tests`, `frontend/e2e`); bu testlerde Gemini'nin cevabı sahte. Gerçek Gemini'yle iki ayna fotoğrafı da uygulama içinden eklendi: parçalar ayrı ayrı listelendi, dolaptaki sweatshirt eşleştirildi, aynı gün iki kez giyilmiş sayılmadı. B bölümüne başlanmadı.

## A. Kendi bilgisayarında çalışan sürüm

1. Kayıt olup giriş yapabiliyorum. Başka bir hesapla girince ilk hesabın parçaları ve fotoğrafları görünmüyor.
2. Galeriden görsel ya da ekran görüntüsü ekleyince asistan türü, rengi, mevsimi ve tarzı öneriyor. Düzeltebiliyorum, onaylamadan dolaba girmiyor.
3. Ayna fotoğrafında kırpmadan ilerleyemiyorum. Sunucuya yalnızca kırpılmış hâli gidiyor.
4. Ayna fotoğrafında birden fazla parça varsa hepsi ayrı ayrı listeleniyor, benim olanları seçiyorum.
5. Dolapta aynı tür ve renkte parça varsa "Bu, şu parça mı?" diye soruyor. Evet dersem yeni parça açılmıyor, fotoğraf ona ekleniyor.
6. Ayna fotoğrafı giyme sayısını 1 artırıyor. Galeri ve ekran görüntüsü artırmıyor.
7. Dolabımı tür, renk ve mevsime göre filtreleyebiliyorum. Parçanın fotoğraflarını ve kaç kez giyildiğini görüyorum.
8. Gemini cevap vermezse ya da günlük sınır dolarsa fotoğraf kaybolmuyor, bilgileri elle girebiliyorum.
9. Gemini'ye giden her istek kaydediliyor: süre, hata, benim düzeltip düzeltmediğim.
10. Dolaptaki parçayı sonradan düzeltebiliyor ya da silebiliyorum. Silince yalnızca o parçaya ait fotoğraflar da siliniyor.

## B. Yayındaki sürüm

11. iPhone'da Safari'den açılıyor, ana ekrana ekleniyor, 1-10 arası orada da çalışıyor.
12. Hazır dolaplı demo hesabına girilebiliyor, o hesapla fotoğraf yüklenemiyor.

## Ölçüm

Mevsim ve tarz 29 görselde ölçüldü, sonuç README'de. Ayna fotoğrafı henüz ölçülmedi; etiketlenmiş fotoğraflarla ölçülür, rakam o zaman yazılır.
