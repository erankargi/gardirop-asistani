# Bir adım ne zaman bitti sayılır?

# 1. adım: parça ekleme ve dolap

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

## B. Yayındaki sürüm (ertelendi)

11. iPhone'da Safari'den açılıyor, ana ekrana ekleniyor, 1-10 arası orada da çalışıyor.
12. Hazır dolaplı demo hesabına girilebiliyor, o hesapla fotoğraf yüklenemiyor.

## Ölçüm

Mevsim ve tarz 29 görselde ölçüldü, sonuç README'de. Ayna fotoğrafı henüz ölçülmedi; etiketlenmiş fotoğraflarla ölçülür, rakam o zaman yazılır.

# 2. adım, ilk parça: "Bugün ne giysem?"

Durum: 13-18 otomatik testlerde geçiyor. Bu testlerde Gemini'nin ve hava durumunun cevabı, 19'da kıyafetin kesilmesi de sahte. Gerçek kesime 21 fotoğraftan kurulan 13 kombinde gözle bakıldı, ne kadar doğru kestiği ölçülmedi. Gerçek Gemini'yle 10 kombin istendi, 7'sinde hava da gerçekti; sonuç README'de.

13. Gideceğim yeri seçiyorum, hava durumu kendiliğinden geliyor. Gelmezse sıcak, ılık ya da soğuk diye kendim seçiyorum.
14. Kombinde yalnızca benim dolabımdaki, o havaya uygun parçalar var: bir üst, bir alt (ya da bir elbise) ve bir ayakkabı. Soğukta mont, ceket ya da yelek de var, sıcakta yok.
15. Uygun parça yoksa neyin eksik olduğunu söylüyor. O tarzda parça yok ama yakını varsa onu seçip bunu yazıyor.
16. "Başka öner" dersem o gün aynı yer için aynı kombini vermiyor. Dün giydiğim üst ve altı, aynı tarzda başka seçenek varken önermiyor. Başka yere bakıp dönünce ilk kombin duruyor.
17. "Bunu giyiyorum" deyince parçaların giyme sayısı bir artıyor. Aynı gün ayna fotoğrafı da eklersem iki kez sayılmıyor. Yanlış bastıysam geri alabiliyorum.
18. Gemini cevap vermezse anlaşılır bir uyarı çıkıyor. Her istek kaydediliyor.
19. Kombini, kendi fotoğraflarımdan kesilen parçalar tek figürün üstünde olacak şekilde bir bütün olarak görüyorum. Görsel hazırlanamazsa yerine çizim çıkıyor.

# 3. adım, ilk parça: "Bunu alayım mı?"

Durum: 20-24 otomatik testlerde geçiyor, bu testlerde Gemini'nin cevabı sahte. Gerçek Gemini'yle 10 ürün soruldu; sonuç README'de.

20. Ürünün görselini verince "al" ya da "bekle" diyor ve nedenini yazıyor. Dolabımda benzeri varsa fotoğrafını ve kaç kez giydiğimi gösteriyor.
21. Tek bir benzeri varsa ve onu son 30 günde en az 8 kez giydiysem ikincisine "al" diyor.
22. Dolabımda ürünle giyilecek uygun parça yoksa "bekle" diyor ve neyin eksik olduğunu yazıyor.
23. Sorduğum ürün ben eklemeden dolabıma girmiyor, giyilmiş sayılmıyor. Kabindeki ayna fotoğrafını kırpmadan gönderemiyorum. Yeni bir ürün sorunca eskisinin görseli siliniyor.
24. Yalnızca benim dolabıma bakıyor. Gemini cevap vermezse ya da yanılırsa bilgileri kendim giriyorum.

# 3. adım, ikinci parça: "Dolabımda ne eksik?"

Durum: 25-28 otomatik testlerde geçiyor. Bu ekran Gemini kullanmıyor.

25. Dolabıma en çok işe yarayacak tek parçayı nedeniyle söylüyor: hangi mevsimde ve nereye giderken kombin kuramıyorum? Yanına giyeceğim parçalardan bir örnek gösteriyor.
26. Her mevsim ve yer için yeterince kombinim varsa "bir şey alma" diyor. Yalnızca iş görüşmesi eksikse günlük dolabımın yeterli olduğunu söylüyor.
27. Tek parça yetmiyorsa nelerin eksik olduğunu yazıyor. Etek ve elbiseyi yalnızca dolabında olana öneriyor.
28. Yalnızca benim dolabıma bakıyor. Önerdiği parçayı aynı renk, mevsim ve tarzla "Bunu alayım mı?" ekranında sorunca "al" diyor.

# 2. adım, ikinci parça: "Kirlide"

Durum: 29-32 otomatik testlerde geçiyor, bu testlerde Gemini'nin cevabı sahte. Gerçek Gemini'yle 2 kombin istendi; sonuç README'de.

29. Bir parçayı kirliye atınca kombinde önerilmiyor, "Yıkandı" deyince geri dönüyor. "Hepsi yıkandı" bütün işaretleri tek seferde kaldırıyor.
30. Temiz parça kalmadıysa "yok" demiyor, kirlide olanları yazıyor. Kirli olduğu için seçemediği parça varsa onu da yazıyor.
31. Önerilen kombinin bir parçasını giymeden kirliye atarsam o kombin artık gösterilmiyor. Giydiğim kombin duruyor.
32. Yalnızca kendi parçamı işaretleyebiliyorum. Kirlideki parça "Bunu alayım mı?" ve "Dolabımda ne eksik?" ekranlarında dolabımda sayılıyor.

# 2. adım, üçüncü parça: "Unutulan parçalar"

Durum: 33-35 otomatik testlerde geçiyor, bu testlerde Gemini'nin ve hava durumunun cevabı sahte. Gerçek Gemini'yle 3 kombin istendi; sonuç README'de.

33. Mevsimi olduğu hâlde en az 30 gündür giydiğimi kaydetmediğim parçaları gösteriyor, en uzun süredir bekleyen başta. Bugünün havasına uymayan ve kirlide olan parça çıkmıyor. Yalnızca benim dolabıma bakıyor.
34. "Bununla kombin öner" deyince o parça kombinde mutlaka oluyor. Yalnızca o parçayla kombin kurulabilecek yerleri soruyor; hiç yoksa nedenini baştan yazıyor. Başka kombin kalmadıysa Gemini'ye sormadan söylüyor.
35. Parçayı giydiğimi kaydedince listeden çıkıyor.

# 2. adım, dördüncü parça: "Haftalık plan"

Durum: 36-40 otomatik testlerde geçiyor, bu testlerde Gemini'nin ve hava durumunun cevabı sahte. Gerçek Gemini'yle bir kez denendi; sonuç README'de.

36. Yarından başlayarak 5 günden istediklerime yer seçiyorum. Hepsi Gemini'ye tek istekle soruluyor, her günün kendi hava tahminine bakılıyor. Sayfa kapanınca plan kaybolmuyor ve yalnızca ben görüyorum.
37. Kurala uymayan gün bir kez daha soruluyor. Üst, alt ya da elbise art arda iki gün, aynı kombin iki ayrı gün geliyorsa ve dolapta başkası varsa o gün de yeniden soruluyor. Tekrar yine kalırsa o günün altında yazıyor. Bugün giydiğim ya da bugün için önerilen, yarının planında hesaba katılıyor.
38. Bir günün kombini kurulamazsa nedeni o günün altında yazıyor, öbür günler kaydediliyor. Gemini çalışmazsa eski plan duruyor.
39. Yalnızca değiştirdiğim gün yeniden soruluyor. Plandan sonra parça kirliye atılır, silinir ya da tahmin değişirse o günün altında yazıyor.
40. Günü gelen kombin "Bugün ne giysem?"de kendiliğinden çıkıyor; parçası silinmiş ya da kirlideyse çıkmıyor. Plandan çıkardığım kombin o gün yeniden önerilebiliyor.

# 3. adım, üçüncü parça: "Bu kombini bende kur"

Durum: 41-44 otomatik testlerde geçiyor, bu testlerde Gemini'nin cevabı sahte. Gerçek Gemini'yle bir kez denendi; sonuç README'de.

41. Beğendiğim kombinin görselini verince her parçanın dolabımdaki en yakınını buluyor, tek figürde gösteriyor ve neyin farklı olduğunu yazıyor. Seçtiği parçaların hepsi aynı mevsimde giyilebiliyor; daha yakını bu yüzden seçilmediyse söylüyor.
42. Dolabımda karşılığı olmayan parçayı söylüyor. Kirlideki parçayı seçmiyor ama daha yakınsa yazıyor. Görselde olmayan ayakkabı gibi gerekli parçayı kendisi ekleyip bunu belirtiyor.
43. Her görevden bir parça seçiliyor. Öbürünü seçersem onun yerine geçiyor. Yanlış tanınan parçayı düzeltebiliyor, Gemini cevap vermezse parçaları kendim girebiliyorum. Bağlantı koparsa girdiğim kaybolmuyor.
44. Yalnızca benim dolabıma bakıyor. Görsel dolabıma girmiyor, giyilmiş sayılmıyor, yeni görsel verince siliniyor.
