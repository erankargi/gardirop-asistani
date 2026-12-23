# Gardırop asistanı

Ne yapılacağı `PLAN.md`'de, bir adımın ne zaman bittiği `KABUL.md`'de.

- Kontrol: `bash scripts/kontrol.sh`. PostgreSQL kapalıysa: `brew services run postgresql@17`.
- Ücret yok: hiçbir servise kart eklenmez, ücretli katman açılmaz.
- Gemini anahtarı yalnızca macOS Anahtar Zinciri'nde. Dosyaya, komuta ya da sohbete yazılmaz.
- Testler gerçek Gemini'ye gitmez: ücretsiz sınır günde 500 istek.
- `sql/` altındaki dosyalar bir kez çalışır. `main`'e girmiş dosya değiştirilmez, yeni numarayla eklenir.
- Her sorgu `kullanici_id` ile süzülür; yeni adres `test_1` ve `test_giris` listelerine eklenir.
- Ayna fotoğrafının aslı sunucuya hiçbir koşulda gitmez.
- `.md` dosyalarına tarih yazılmaz.
