import { expect, test, type Page } from '@playwright/test'

const PANTOLON = { tur: 'pantolon', renkler: ['siyah'], mevsimler: ['bahar', 'kış'], tarzlar: ['günlük', 'iş'] }
const CEKET = { tur: 'ceket', renkler: ['siyah'], mevsimler: ['bahar', 'kış'], tarzlar: ['iş', 'şık'] }
const foto = (no: string) => `../deneme/fotograflar/${no}.jpg`

const gemini = (page: Page, data: object) => page.request.post('/api/test/gemini', { data })

async function hesapAc(page: Page) {
  await page.goto('/')
  await page.getByRole('button', { name: 'Hesabım yok' }).click()
  await page.getByLabel('E-posta').fill(`e2e-${Date.now()}-${Math.random()}@ornek.test`)
  await page.getByLabel('Şifre').fill('deneme-sifre')
  await page.getByRole('button', { name: 'Hesap aç' }).click()
  await expect(page.getByText('Dolabın boş')).toBeVisible()
}

async function sec(page: Page, kaynak: string, no: string) {
  await page.getByRole('link', { name: 'Parça ekle' }).click()
  await page.getByLabel(kaynak).setInputFiles(foto(no))
}

async function kirp(page: Page) {
  const k = (await page.getByAltText('Seçtiğin fotoğraf').boundingBox())!
  await page.mouse.move(k.x + k.width * 0.2, k.y + k.height * 0.2)
  await page.mouse.down()
  await page.mouse.move(k.x + k.width * 0.8, k.y + k.height * 0.7, { steps: 5 })
  await page.mouse.up()
}

test('ayna fotoğrafı: kırp, tanı, düzelt, onayla, aynı parçayı bağla', async ({ page }) => {
  await hesapAc(page)

  // 2: galeriden ekle, öneriyi düzelt
  await gemini(page, { parcalar: [{ ...PANTOLON, renkler: ['lacivert'] }] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await expect(page.getByRole('checkbox', { name: 'lacivert pantolon' })).toBeChecked()
  await expect(page.getByLabel('Tür')).toHaveCount(0) // öneri özet olarak gelir
  await page.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'siyah', exact: true }).click()
  await page.getByRole('button', { name: 'lacivert', exact: true }).click()
  await page.screenshot({ path: 'node_modules/.tmp/onay.png', fullPage: true })
  await page.getByRole('button', { name: 'Dolaba ekle' }).click()
  await expect(page.getByRole('link', { name: 'siyah pantolon' })).toContainText('Henüz giyilmedi')

  // 3: ayna fotoğrafı kırpılmadan ilerlemez, sunucuya kırpılmış hâli gider
  await gemini(page, { parcalar: [PANTOLON, CEKET] })
  await sec(page, 'Ayna fotoğrafı', '28')
  const devam = page.getByRole('button', { name: 'Kırp ve devam et' })
  await expect(page.getByAltText('Seçtiğin fotoğraf')).toBeVisible()
  await expect(devam).toBeDisabled()
  await expect(page.getByRole('button', { name: 'Kırpmadan devam et' })).toHaveCount(0)
  await kirp(page)
  await page.screenshot({ path: 'node_modules/.tmp/kirp.png' })
  await devam.click()
  const giden = page.getByAltText('Yüklediğin fotoğraf')
  await expect(giden).toBeVisible()
  const boy = await giden.evaluate((r: HTMLImageElement) => [r.naturalWidth, r.naturalHeight])
  const asil = await page.evaluate(async (d) => {
    const r = new Image()
    r.src = d
    await r.decode()
    return [r.naturalWidth, r.naturalHeight]
  }, `data:image/jpeg;base64,${(await import('node:fs')).readFileSync(foto('28')).toString('base64')}`)
  expect(Math.abs(boy[0] - asil[0] * 0.6)).toBeLessThan(5)
  expect(Math.abs(boy[1] - asil[1] * 0.5)).toBeLessThan(5)

  // 4 ve 5: iki parça ayrı listelenir; benzer soru cevaplanmadan kaydedilmez
  const ekle = page.getByRole('button', { name: '2 parçayı dolaba ekle' })
  await expect(ekle).toBeDisabled()
  await page.screenshot({ path: 'node_modules/.tmp/benzer.png', fullPage: true })
  await page.getByRole('radio', { name: 'Evet, bu' }).check()
  await page.getByRole('checkbox', { name: 'siyah ceket' }).uncheck() // 4: benim olmayanı çıkarabilirim
  await expect(page.getByRole('button', { name: 'Dolaba ekle' })).toBeEnabled()
  await page.getByRole('checkbox', { name: 'siyah ceket' }).check()
  await ekle.click()

  // 6: ikisi de bir kez giyildi, pantolon ikinci kez açılmadı
  await expect(page.getByRole('listitem')).toHaveCount(2)
  await expect(page.getByRole('link', { name: 'siyah pantolon' })).toContainText('1 kez giyildi')
  await expect(page.getByRole('link', { name: 'siyah ceket' })).toContainText('1 kez giyildi')

  // 7: filtre ve detay
  await page.getByLabel('Tür').selectOption('ceket')
  await expect(page.getByRole('listitem')).toHaveCount(1)
  await page.getByLabel('Mevsim').selectOption('yaz')
  await expect(page.getByText('Bu filtreye uyan parça yok')).toBeVisible()
  await page.getByRole('button', { name: 'Filtreyi temizle' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(2)
  await page.screenshot({ path: 'node_modules/.tmp/dolap.png' })
  await page.getByRole('link', { name: 'siyah pantolon' }).click()
  await expect(page.getByText('1 kez, en son')).toBeVisible()
  await expect(page.locator('.serit img')).toHaveCount(2)
  await page.screenshot({ path: 'node_modules/.tmp/detay.png' })

  // 10: sonradan düzelt, vazgeç, sil
  await page.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'gri', exact: true }).click()
  await expect(page.getByRole('heading', { name: 'siyah ve gri pantolon' })).toBeVisible()
  await page.getByRole('button', { name: 'Vazgeç' }).click()
  await expect(page.getByRole('heading', { name: 'siyah pantolon', exact: true })).toBeVisible()
  await page.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'siyah', exact: true }).click()
  await expect(page.getByRole('button', { name: 'Kaydet' })).toBeDisabled() // renksiz kaydedilmez
  await page.getByRole('button', { name: 'gri', exact: true }).click()
  await page.screenshot({ path: 'node_modules/.tmp/duzelt.png', fullPage: true })
  await page.getByRole('button', { name: 'Kaydet' }).click()
  await expect(page.getByRole('button', { name: 'Parçayı sil' })).toBeVisible()
  await page.reload()
  await expect(page.getByRole('heading', { name: 'gri pantolon' })).toBeVisible()
  page.once('dialog', (d) => d.dismiss())
  await page.getByRole('button', { name: 'Parçayı sil' }).click()
  await expect(page.getByRole('heading', { name: 'gri pantolon' })).toBeVisible()
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Parçayı sil' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(1)
  await expect(page.getByRole('link', { name: 'siyah ceket' })).toContainText('1 kez giyildi')
})

test('asistan yoğunken fotoğraf kaybolmaz, elle girilir', async ({ page }) => {
  await hesapAc(page)
  await gemini(page, { yogun: true })
  await sec(page, 'Ekran görüntüsü', '26')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await expect(page.getByRole('alert')).toContainText('yoğun')
  await expect(page.getByRole('button', { name: 'Tekrar dene' })).toBeVisible()

  await page.getByRole('link', { name: 'Dolabıma dön' }).click() // yarıda bırakıp geri dön
  await page.getByRole('link', { name: '1 fotoğraf onayını bekliyor' }).click()
  await page.getByRole('button', { name: 'Parçayı kendim gireyim' }).click()
  await expect(page.getByRole('button', { name: 'Dolaba ekle' })).toBeDisabled()
  await page.getByLabel('Tür').selectOption('şapka')
  for (const d of ['mavi', 'yaz', 'spor']) await page.getByRole('button', { name: d, exact: true }).click()
  await page.getByRole('button', { name: 'Tekrar dene' }).click()
  await expect(page.getByRole('checkbox', { name: 'mavi şapka' })).toBeChecked() // elle girilen durur
  await page.route('**/benzerler', (r) => r.abort())
  await page.getByLabel('Tür').selectOption('diğer')
  await expect(page.getByText('benzer parçalara bakılamadı')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Dolaba ekle' })).toBeDisabled()
  await page.unroute('**/benzerler')
  await page.getByLabel('Tür').selectOption('şapka')
  await page.getByRole('button', { name: 'Dolaba ekle' }).click()
  await expect(page.getByRole('link', { name: 'mavi şapka' })).toBeVisible()

  await page.request.post('/api/cikis') // oturum başka yerde bitti
  await page.getByLabel('Tür').selectOption('şapka')
  await expect(page.getByRole('button', { name: 'Giriş yap', exact: true })).toBeVisible()
  await page.screenshot({ path: 'node_modules/.tmp/giris.png' })
})

test('bugün ne giysem: öner, başka öner, giy, geri al', async ({ page }) => {
  await hesapAc(page)
  await expect(page.getByRole('link', { name: 'Bugün ne giysem?' })).toHaveCount(0) // boş dolapta kombin olmaz
  const g = { mevsimler: ['bahar', 'kış'], tarzlar: ['günlük'] }
  const parcalar = [
    ['22', 'sweatshirt', 'beyaz'], ['05', 'pantolon', 'mavi'], ['12', 'ayakkabı', 'siyah'], ['28', 'ceket', 'siyah'], ['15', 'uzun kollu', 'lacivert'],
  ]
  for (const [no, tur, renk] of parcalar) {
    await gemini(page, { parcalar: [{ ...g, tur, renkler: [renk] }] })
    await sec(page, 'Galeriden görsel', no)
    await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
    await page.getByRole('button', { name: 'Dolaba ekle' }).click()
    await expect(page.getByRole('link', { name: `${renk} ${tur}` })).toBeVisible()
  }
  await page.screenshot({ path: 'node_modules/.tmp/dolap-cubuk.png' })

  // 13 ve 14: hava kendiliğinden gelir, yer seçilmeden sorulmaz
  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await expect(page.getByText('İstanbul: hissedilen 6° ile 11° arası, yağmur bekleniyor.')).toBeVisible()
  const oner = page.getByRole('button', { name: 'Kombin öner' })
  await expect(oner).toBeDisabled()
  await page.screenshot({ path: 'node_modules/.tmp/bugun-bos.png' })
  await page.getByRole('button', { name: 'okul' }).click()
  await oner.click()
  const kombin = page.getByRole('region', { name: 'Önerilen kombin' })
  await expect(kombin.getByRole('listitem')).toHaveText(['ceket siyah', 'sweatshirt beyaz', 'pantolon mavi', 'ayakkabı siyah']) // figürdeki gibi üstten alta
  const figur = (ad: string) => kombin.getByRole('img', { name: `Üstünde: ${ad}`, exact: true })
  await expect(figur('siyah ceket, beyaz sweatshirt, mavi pantolon, siyah ayakkabı')).toBeVisible()
  await expect(figur('siyah ceket, beyaz sweatshirt, mavi pantolon, siyah ayakkabı')).toBeInViewport({ ratio: 1 }) // ekran kombine kayar
  const kucukler = kombin.locator('li img')
  await expect(kucukler.first()).toHaveAttribute('src', /kesim/) // küçük fotoğraf da yalnızca o parçayı gösterir
  await expect.poll(() => kucukler.evaluateAll((l) => l.every((r) => (r as HTMLImageElement).naturalWidth > 0))).toBe(true)
  await page.screenshot({ path: 'node_modules/.tmp/bugun.png', fullPage: true })
  const boyut = page.viewportSize()!
  await page.setViewportSize({ width: 320, height: 568 }) // en dar telefon: yazılar karttan taşmaz
  expect(await kombin.locator('.giyili').evaluate((k) => k.scrollWidth - k.clientWidth)).toBe(0)
  await page.screenshot({ path: 'node_modules/.tmp/bugun-dar.png' })
  await page.setViewportSize(boyut)

  // 16: başkası gelir, üçüncü yoksa söyler ve eldekini korur
  await page.getByRole('button', { name: 'Başka öner' }).click()
  await expect(kombin.getByRole('listitem').nth(1)).toHaveText('uzun kollu lacivert')
  await expect(figur('siyah ceket, lacivert uzun kollu, mavi pantolon, siyah ayakkabı')).toBeVisible()
  await page.getByRole('button', { name: 'Başka öner' }).click()
  await expect(page.getByRole('alert')).toContainText('başka bir kombin çıkmadı')
  await expect(kombin.getByRole('listitem').nth(1)).toHaveText('uzun kollu lacivert')

  // 17: giyildi sayılır, sayfa yenilenince durur, geri alınır
  await page.getByRole('button', { name: 'Bunu giyiyorum' }).click()
  await expect(page.getByText('Bugün giydiğin olarak kaydedildi.')).toBeVisible()
  // Bu görsel geç gelsin: aşağıda parça düzeltilince eski görsel yenisi sanılmamalı
  await page.route('**/gorsel', async (r) => {
    const eski = await r.fetch()
    await new Promise((bitti) => setTimeout(bitti, 4000))
    await r.fulfill({ response: eski }).catch(() => {})
  }, { times: 1 })
  await page.reload()
  await expect(page.getByText('Bugün giydiğin olarak kaydedildi.')).toBeVisible()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await expect(page.getByRole('link', { name: 'lacivert uzun kollu' })).toContainText('1 kez giyildi')
  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('button', { name: 'Geri al' }).click()
  await expect(page.getByRole('button', { name: 'Bunu giyiyorum' })).toBeVisible()

  // 19: fotoğraflı hâli hazırlanamazsa çizim kalır, yeniden denenir. Parça düzeltilince yeniden kesilir
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('link', { name: 'lacivert uzun kollu' }).click()
  await page.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'gri', exact: true }).click()
  await page.getByRole('button', { name: 'lacivert', exact: true }).click()
  await page.getByRole('button', { name: 'Kaydet' }).click()
  await expect(page.getByRole('button', { name: 'Düzelt' })).toBeVisible() // kayıt bitmeden geçilirse eski renk gelir
  await gemini(page, { gorsel_yok: true })
  await page.goto('/#/bugun')
  await expect(kombin.getByRole('img', { name: 'Çizim: siyah ceket, gri uzun kollu, mavi pantolon, siyah ayakkabı', exact: true })).toBeVisible()
  await expect(kombin.getByText('Fotoğraflı hâli hazırlanamadı.')).toBeVisible()
  await expect(kombin.locator('li img').first()).toHaveAttribute('src', /fotograflar/) // kesilmiş hâli yoksa fotoğraf durur
  await page.screenshot({ path: 'node_modules/.tmp/bugun-cizim.png' })
  await gemini(page, {})
  await kombin.getByRole('button', { name: 'Tekrar dene' }).click()
  await expect(figur('siyah ceket, gri uzun kollu, mavi pantolon, siyah ayakkabı')).toBeVisible()

  // 15: başka yer seçilince eski kombin görünmez; uygun parça yoksa neyin eksik olduğu yazar
  await page.getByRole('button', { name: 'iş görüşmesi' }).click()
  await expect(kombin).toHaveCount(0)
  await oner.click()
  await expect(page.getByRole('alert')).toContainText('uygun üst, alt ve ayakkabı yok')
  await page.getByRole('button', { name: 'akşam yemeği' }).click()
  await oner.click()
  await expect(page.getByText('günlük tarzından seçtim')).toBeVisible()
  await page.screenshot({ path: 'node_modules/.tmp/bugun-not.png', fullPage: true })

  // 16: başka yere bakıp dönünce ilk kombin durur
  await page.getByRole('button', { name: 'okul' }).click()
  await expect(kombin.getByRole('listitem').nth(1)).toHaveText('uzun kollu gri')

  // 13: hava sayfa açıldıktan sonra kesilirse elle seçim açılır; hava değişince eski kombin kalkar
  await gemini(page, { hava_yok: true })
  await page.getByRole('button', { name: 'Başka öner' }).click()
  await expect(page.getByText('Havayı kendin seç')).toBeVisible()
  await page.getByRole('button', { name: 'soğuk' }).click()
  await expect(kombin).toBeVisible()
  await page.getByRole('button', { name: 'ılık' }).click()
  await expect(kombin).toHaveCount(0)

  // 13 ve 18: hava gelmezse elle seçilir; asistan yoğunsa uyarı çıkar, seçimler durur
  await gemini(page, { hava_yok: true, yogun: true })
  await page.reload()
  await page.getByRole('button', { name: 'yürüyüş' }).click()
  await expect(oner).toBeDisabled()
  await page.getByRole('button', { name: 'soğuk' }).click()
  await oner.click()
  await expect(page.getByText('Asistan şu an yoğun')).toBeVisible()
  await expect(page.getByRole('button', { name: 'yürüyüş', pressed: true })).toBeVisible()
  await page.screenshot({ path: 'node_modules/.tmp/bugun-hata.png' })
})

test('bunu alayım mı: benzeri varsa bekle, yoksa al, sonra dolaba ekle', async ({ page }) => {
  await hesapAc(page)
  const AYAKKABI = { tur: 'ayakkabı', renkler: ['siyah'], mevsimler: ['bahar', 'kış'], tarzlar: ['günlük', 'iş'] }
  const GOMLEK = { tur: 'gömlek', renkler: ['beyaz'], mevsimler: ['bahar', 'kış'], tarzlar: ['iş'] }
  await gemini(page, { parcalar: [PANTOLON, CEKET, AYAKKABI, GOMLEK] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: '4 parçayı dolaba ekle' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(4)

  // 20: benzeri var
  const cevap = page.getByRole('region', { name: 'Cevap' })
  const soru = async (kaynak: string, no: string) => {
    await page.getByLabel(kaynak).setInputFiles(foto(no))
    await expect(page.getByAltText('Seçtiğin fotoğraf')).toBeVisible()
  }
  await page.screenshot({ path: 'node_modules/.tmp/dolap-alt.png' })
  await page.getByRole('link', { name: 'Bunu alayım mı?' }).click()
  await gemini(page, { parcalar: [CEKET] })
  await soru('Ürünün görseli', '28')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await expect(cevap.getByRole('heading', { name: 'Bekle' })).toBeVisible()
  await expect(cevap.getByRole('listitem')).toHaveCount(1)
  const kucuk = cevap.locator('li img') // kesilmiş hâli henüz yok, fotoğraf görünür
  await expect.poll(() => kucuk.evaluate((r: HTMLImageElement) => r.naturalWidth)).toBeGreaterThan(0)
  await page.screenshot({ path: 'node_modules/.tmp/alayim-bekle.png', fullPage: true })

  // asistan yanılmış: rengi düzeltince yeniden karşılaştırır
  await cevap.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'kahverengi', exact: true }).click()
  await page.getByRole('button', { name: 'siyah', exact: true }).click()
  await page.getByRole('button', { name: 'Dolabımla karşılaştır' }).click()
  await expect(cevap.getByRole('heading', { name: 'Al', exact: true })).toBeVisible()
  await expect(cevap).toContainText('bununkinden farklı')

  // 23: üstünde denerken kırpma zorunlu; birden fazla parça varsa hangisi olduğu sorulur
  await cevap.getByRole('link', { name: 'Başka ürün sor' }).click()
  await gemini(page, { parcalar: [PANTOLON, { ...GOMLEK, renkler: ['kırmızı'] }] })
  await soru('Üstümde denedim', '28')
  await expect(page.getByRole('button', { name: 'Kırpmadan devam et' })).toHaveCount(0)
  await kirp(page)
  await page.getByRole('button', { name: 'Kırp ve devam et' }).click()
  await expect(page.getByRole('button', { name: 'siyah pantolon' })).toBeVisible()
  await expect(cevap).toHaveCount(0)
  await page.getByRole('button', { name: 'kırmızı gömlek' }).click()
  await expect(cevap.getByRole('heading', { name: 'Al', exact: true })).toBeVisible()
  await expect(cevap).toContainText('1 alt, 1 ayakkabı')
  await page.screenshot({ path: 'node_modules/.tmp/alayim-al.png', fullPage: true })

  // dolapta ve bekleyenlerde görünmez; alınca eklenir, giyilmiş sayılmaz
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(4)
  await expect(page.getByText('onayını bekliyor')).toHaveCount(0)
  await page.goBack()
  await page.getByRole('button', { name: 'kırmızı gömlek' }).click()
  await cevap.getByRole('button', { name: 'Düzelt' }).click()
  await page.getByRole('button', { name: 'pembe', exact: true }).click()
  await page.getByRole('button', { name: 'kırmızı', exact: true }).click()
  await page.getByRole('button', { name: 'Dolabımla karşılaştır' }).click()
  await cevap.getByRole('link', { name: 'Aldım, dolabıma ekle' }).click()
  await expect(page.getByRole('checkbox', { name: 'pembe gömlek' })).toBeChecked() // düzeltmesi durur
  await expect(page.getByRole('checkbox', { name: 'siyah pantolon' })).not.toBeChecked()
  const adres = page.url().replace('onay', 'alayim')
  await page.getByRole('button', { name: 'Dolaba ekle' }).click()
  await expect(page.getByRole('link', { name: 'pembe gömlek' })).toContainText('Henüz giyilmedi')
  await page.goto(adres)
  await expect(page.getByText('Bu ürün artık dolabında')).toBeVisible() // kendi benzeri sayılmaz
})

test('bunu alayım mı: asistan yoğunken elle girilir', async ({ page }) => {
  await hesapAc(page)
  await gemini(page, { parcalar: [PANTOLON] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: 'Dolaba ekle' }).click()
  await gemini(page, { yogun: true })
  await page.getByRole('link', { name: 'Bunu alayım mı?' }).click()
  await page.getByLabel('Ürünün görseli').setInputFiles(foto('07'))
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await expect(page.getByRole('alert')).toContainText('yoğun')
  await page.getByLabel('Tür').selectOption('pantolon')
  for (const d of ['siyah', 'kış', 'günlük']) await page.getByRole('button', { name: d, exact: true }).click()
  await page.route('**/api/alayim', (r) => r.abort(), { times: 1 }) // bağlantı koptu
  await page.getByRole('button', { name: 'Dolabımla karşılaştır' }).click()
  await expect(page.getByRole('alert')).toContainText('Bağlantı kurulamadı')
  await page.getByRole('button', { name: 'Dolabımla karşılaştır' }).click()
  await expect(page.getByRole('heading', { name: 'Bekle' })).toBeVisible()
  await page.getByRole('link', { name: 'Aldım, dolabıma ekle' }).click() // elle girilen de taşınır
  await expect(page.getByRole('checkbox', { name: 'siyah pantolon' })).toBeChecked()
  await page.goBack()
  await expect(page.getByRole('alert')).toContainText('yoğun')
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Görseli sil' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(1)
})

test('dolabımda ne eksik: önerir, tamamlanınca bir şey alma der', async ({ page }) => {
  await hesapAc(page)
  await page.goto('/#/eksik')
  await page.getByRole('link', { name: 'Parça ekle' }).click() // boş dolapta yol gösterir
  await page.goto('/#/')
  const HEP = ['yaz', 'bahar', 'kış']
  const p = (tur: string, renk: string, tarzlar = ['günlük', 'iş']) => ({ tur, renkler: [renk], mevsimler: HEP, tarzlar })
  const ekle = async (no: string, parcalar: object[]) => {
    await gemini(page, { parcalar })
    await sec(page, 'Galeriden görsel', no)
    await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
    await page.getByRole('button', { name: /dolaba ekle/i }).click()
    await expect(page.getByRole('link', { name: 'Bugün ne giysem?' })).toBeVisible()
  }
  await ekle('07', [p('pantolon', 'siyah'), p('ayakkabı', 'siyah'), p('tişört', 'beyaz', ['günlük'])])
  await ekle('28', [p('eşofman', 'gri', ['günlük']), p('pantolon', 'mavi', ['günlük']), p('mont', 'siyah')])

  await page.getByRole('link', { name: 'Bunu alayım mı?' }).click()
  await page.getByRole('link', { name: 'Dolabımda ne eksik?' }).click()
  const cevap = page.getByRole('region', { name: 'Cevap' })
  await expect(cevap.getByRole('heading', { name: 'Gömlek' })).toBeVisible()
  await expect(cevap).toContainText('iş görüşmesi için hiç kombinin yok')
  await expect(cevap.getByRole('listitem')).toHaveCount(2)
  await page.screenshot({ path: 'node_modules/.tmp/eksik.png', fullPage: true })

  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await ekle('19', [p('gömlek', 'beyaz')])
  await page.goto('/#/eksik')
  await expect(cevap.getByRole('heading', { name: 'Bir şey alma' })).toBeVisible()

  await page.route('**/api/eksik', (r) => r.abort(), { times: 1 }) // bağlantı koptu
  await page.reload()
  await page.getByRole('button', { name: 'Tekrar dene' }).click()
  await expect(cevap).toBeVisible()
})

test('kirlide: işaretlenen parça önerilmez, yıkanınca döner', async ({ page }) => {
  await hesapAc(page)
  const p = (tur: string, renk: string) => ({ tur, renkler: [renk], mevsimler: ['yaz', 'bahar', 'kış'], tarzlar: ['günlük'] })
  await gemini(page, { parcalar: [p('tişört', 'beyaz'), p('pantolon', 'siyah'), p('ayakkabı', 'siyah'), p('mont', 'siyah')] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: '4 parçayı dolaba ekle' }).click()

  const tisort = page.getByRole('link', { name: 'beyaz tişört' })
  await tisort.click()
  await page.getByRole('button', { name: 'Kirliye at' }).click()
  await expect(page.getByRole('status')).toContainText('Kirlide')
  await page.screenshot({ path: 'node_modules/.tmp/kirli-detay.png', fullPage: true })
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await expect(tisort).toContainText('Kirlide')
  await expect(page.getByText('1 parça kirlide.')).toBeVisible()
  await page.screenshot({ path: 'node_modules/.tmp/kirli-dolap.png' })

  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('button', { name: 'okul' }).click()
  await page.getByRole('button', { name: 'Kombin öner' }).click()
  await expect(page.getByRole('alert')).toContainText('Kirlide olanlar: beyaz tişört')
  await page.screenshot({ path: 'node_modules/.tmp/kirli-bugun.png' })

  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('link', { name: 'siyah pantolon' }).click()
  await page.getByRole('button', { name: 'Kirliye at' }).click()
  await expect(page.getByRole('button', { name: 'Yıkandı' })).toBeVisible()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('link', { name: 'siyah mont' }).click()
  await page.getByRole('button', { name: 'Kirliye at' }).click()
  await page.getByRole('button', { name: 'Yıkandı' }).click() // yanlış basmış, parçanın içinden geri alır
  await expect(page.getByRole('button', { name: 'Kirliye at' })).toBeVisible()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('button', { name: 'Göster' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(2)
  await page.screenshot({ path: 'node_modules/.tmp/kirli-liste.png' })
  await page.getByRole('button', { name: 'beyaz tişört yıkandı' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(1)
  await page.getByRole('button', { name: 'Hepsi yıkandı' }).click()
  await expect(page.getByText('parça kirlide')).toHaveCount(0)
  await expect(page.getByRole('listitem')).toHaveCount(4)
  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('button', { name: 'okul' }).click()
  await page.getByRole('button', { name: 'Kombin öner' }).click()
  const kart = page.getByRole('region', { name: 'Önerilen kombin' })
  await expect(kart).toBeVisible()

  // giydi, akşam kirliye attı, sonra geri aldı: kirli parçalı kombin yeniden önerilmiş gibi durmaz
  await kart.getByRole('button', { name: 'Bunu giyiyorum' }).click()
  await expect(kart.getByText('kaydedildi')).toBeVisible()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await tisort.click()
  await page.getByRole('button', { name: 'Kirliye at' }).click()
  await expect(page.getByRole('button', { name: 'Yıkandı' })).toBeVisible()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await kart.getByRole('button', { name: 'Geri al' }).click()
  await expect(kart).toHaveCount(0)
})

test('unutulan parçalar: hatırlatır, onunla kombin kurar, giyince listeden çıkar', async ({ page }) => {
  await hesapAc(page)
  const p = (tur: string, renk: string) => ({ tur, renkler: [renk], mevsimler: ['yaz', 'bahar', 'kış'], tarzlar: ['günlük'] })
  await gemini(page, { parcalar: [p('tişört', 'beyaz'), p('gömlek', 'mavi'), p('pantolon', 'siyah'), p('ayakkabı', 'siyah'), p('mont', 'siyah'), { ...p('şort', 'bej'), mevsimler: ['yaz'] }] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: '6 parçayı dolaba ekle' }).click()

  await page.getByRole('link', { name: /bej şort/ }).click() // hava soğuk: baştan söylenir, yer sorulmaz
  await page.getByRole('link', { name: 'Bununla kombin öner' }).click()
  await expect(page.getByRole('alert')).toContainText('bugünkü havaya uygun değil')
  await expect(page.getByRole('button', { name: 'Kombin öner' })).toHaveCount(0)
  await expect(page.getByText('0', { exact: true })).toHaveCount(0)
  await page.screenshot({ path: 'node_modules/.tmp/unutulan-neden.png' })
  await page.getByRole('button', { name: 'Geri dön' }).click()
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()

  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('link', { name: 'Unutulan parçalar' }).click()
  await expect(page.getByText('Şu an unutulan parçan yok')).toBeVisible()

  await page.request.post('/api/test/eskit')
  await page.getByRole('link', { name: 'Dolabıma dön' }).click()
  await page.getByRole('link', { name: 'Unutulmuş olabilecek 5 parça' }).click()
  await page.screenshot({ path: 'node_modules/.tmp/unutulan.png' })
  await page.getByRole('listitem').filter({ hasText: 'mavi gömlek' }).getByRole('link', { name: 'Bununla kombin öner' }).click()
  await expect(page.getByText('mavi gömlek mutlaka olacak')).toBeVisible()
  await page.getByRole('button', { name: 'okul' }).click()
  await expect(page.getByRole('button', { name: 'iş görüşmesi' })).toHaveCount(0) // tarzı uymayan yer hiç sorulmaz
  await page.getByRole('button', { name: 'Kombin öner' }).click()
  const kart = page.getByRole('region', { name: 'Önerilen kombin' })
  await expect(kart).toContainText('gömlek mavi')
  await page.screenshot({ path: 'node_modules/.tmp/unutulan-kombin.png', fullPage: true })
  await kart.getByRole('button', { name: 'Bunu giyiyorum' }).click()
  await expect(kart.getByText('kaydedildi')).toBeVisible()

  await page.getByRole('button', { name: 'Geri dön' }).click()
  await expect(page.getByRole('listitem')).toHaveCount(1) // yalnızca giymediği tişört kaldı
  await expect(page.getByRole('listitem')).toContainText('beyaz tişört')
})

test('haftalık plan: günleri seçer, hazırlar, tek günü değiştirir, kaldırır; asistan yoğunken plan durur', async ({ page }) => {
  await hesapAc(page)
  const p = (tur: string, renk: string) => ({ tur, renkler: [renk], mevsimler: ['yaz', 'bahar', 'kış'], tarzlar: ['günlük'] })
  const parcalar = [p('tişört', 'beyaz'), p('gömlek', 'mavi'), p('pantolon', 'siyah'), p('pantolon', 'bej'), p('ayakkabı', 'siyah'), p('mont', 'siyah')]
  await gemini(page, { parcalar })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: '6 parçayı dolaba ekle' }).click()

  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('link', { name: 'Haftalık plan' }).click()
  const gun = page.locator('.gun')
  await expect(gun).toHaveCount(5)
  for (let i = 0; i < 5; i++) await gun.nth(i).getByRole('combobox').selectOption(i === 2 ? 'iş görüşmesi' : i === 4 ? '' : 'okul')
  await page.screenshot({ path: 'node_modules/.tmp/hafta-bos.png' })
  await page.getByRole('button', { name: 'Haftayı hazırla' }).click()
  await expect(gun.nth(0)).toContainText('beyaz tişört')
  await expect(gun.nth(1)).toContainText('mavi gömlek')
  await expect(gun.nth(2).getByRole('alert')).toContainText('uygun') // iş tarzında parça yok
  await expect(gun.nth(4).locator('.dizi')).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Kurulamayan günü tekrar dene' })).toBeVisible()
  await page.screenshot({ path: 'node_modules/.tmp/hafta.png', fullPage: true })

  await page.reload() // plan kaybolmaz
  await expect(gun.nth(1)).toContainText('mavi gömlek')
  await expect(gun.nth(1).getByRole('combobox')).toHaveValue('okul')
  await expect(page.getByRole('button', { name: /uygula|hazırla/ })).toHaveCount(0)
  await gun.nth(0).getByRole('button', { name: 'Üstümde göster' }).click()
  await expect(gun.nth(0).locator('.figur')).toBeVisible()
  await gun.nth(0).getByRole('button', { name: 'Başka öner' }).click()
  await expect(gun.nth(0)).toContainText('bej pantolon')

  await gun.nth(1).getByRole('combobox').selectOption('')
  await page.getByRole('button', { name: 'Değişiklikleri uygula' }).click()
  await expect(gun.nth(1).locator('.dizi')).toHaveCount(0)
  await expect(gun.nth(0).locator('.dizi')).toHaveCount(1)

  await gemini(page, { yogun: true })
  await gun.nth(3).getByRole('combobox').selectOption('yürüyüş')
  await page.getByRole('button', { name: 'Değişiklikleri uygula' }).click()
  await expect(page.getByRole('alert')).toContainText('yoğun')
  await expect(gun.nth(3)).toContainText('Kayıtlı plan: okul')
  await page.screenshot({ path: 'node_modules/.tmp/hafta-hata.png' })
})

test('bu kombini bende kur: en yakınları bulur, parça değiştirilir ve düzeltilir, asistan yoğunken elle girilir', async ({ page }) => {
  await hesapAc(page)
  const HEP = ['yaz', 'bahar', 'kış']
  const p = (tur: string, renk: string) => ({ tur, renkler: [renk], mevsimler: HEP, tarzlar: ['günlük'] })
  await gemini(page, { parcalar: [p('sweatshirt', 'beyaz'), p('gömlek', 'mavi'), p('pantolon', 'siyah'), p('ayakkabı', 'siyah')] })
  await sec(page, 'Galeriden görsel', '07')
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await page.getByRole('button', { name: /dolaba ekle/i }).click()

  await page.getByRole('link', { name: 'Bugün ne giysem?' }).click()
  await page.getByRole('link', { name: 'Beğendiğin kombini dolabından kur' }).click()
  await gemini(page, { parcalar: [p('uzun kollu', 'krem'), p('gömlek', 'açık mavi'), p('pantolon', 'lacivert'), p('şapka', 'kırmızı')] })
  await page.getByLabel('Beğendiğin kombin').setInputFiles(foto('28'))
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  const cevap = page.getByRole('region', { name: 'Dolabından en yakını' })
  const figur = (ad: string) => cevap.getByRole('img', { name: `Üstünde: ${ad}`, exact: true })
  await expect(figur('beyaz sweatshirt, siyah pantolon, siyah ayakkabı')).toBeVisible()
  await expect(cevap).toContainText('Sende: beyaz sweatshirt. Türü farklı, rengi yakın.')
  await expect(cevap).toContainText('Kombin tamamlansın diye ekledim: siyah ayakkabı.')
  await expect(cevap).toContainText('Dolabında bu kombine uyan temiz şapka bulamadım.')
  await page.screenshot({ path: 'node_modules/.tmp/benzet.png', fullPage: true })
  await page.setViewportSize({ width: 320, height: 568 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBe(0)
  await page.setViewportSize({ width: 390, height: 844 })

  await expect(cevap).toContainText('Seçersen şunun yerine geçer: krem uzun kollu.')
  await page.route('**/api/benzet', (r) => r.abort(), { times: 1 }) // bağlantı koptu: eski seçim durur
  await cevap.getByRole('checkbox', { name: 'açık mavi gömlek' }).click()
  await expect(page.getByRole('alert')).toBeInViewport()
  await expect(cevap.getByRole('checkbox', { name: 'açık mavi gömlek' })).not.toBeChecked()
  await page.screenshot({ path: 'node_modules/.tmp/benzet-hata.png' })
  await page.getByRole('button', { name: 'Tekrar dene' }).click() // öbür üstün yerine geçer
  await expect(figur('mavi gömlek, siyah pantolon, siyah ayakkabı')).toBeVisible()
  await expect(cevap.getByRole('checkbox', { name: 'krem uzun kollu' })).not.toBeChecked()

  await page.getByRole('button', { name: 'açık mavi gömlek: düzelt' }).click()
  await page.getByLabel('Tür').selectOption('sweatshirt')
  await page.screenshot({ path: 'node_modules/.tmp/benzet-duzelt.png', fullPage: true })
  await page.getByRole('button', { name: 'Tamam' }).click()
  await expect(cevap.getByRole('checkbox', { name: 'açık mavi sweatshirt' })).toBeChecked()
  await cevap.locator('.giyili').getByRole('link', { name: 'siyah pantolon' }).click()
  await page.getByRole('button', { name: 'Geri dön' }).or(page.getByRole('link', { name: 'Dolabıma dön' })).first().waitFor()
  await page.goBack()
  await expect(cevap.getByRole('checkbox', { name: 'açık mavi sweatshirt' })).toBeChecked() // düzeltme durur

  await gemini(page, { yogun: true })
  await page.getByRole('link', { name: 'Başka kombin dene' }).click()
  await page.getByLabel('Beğendiğin kombin').setInputFiles(foto('19'))
  await page.getByRole('button', { name: 'Kırpmadan devam et' }).click()
  await expect(page.getByRole('alert')).toContainText('yoğun', { timeout: 15000 })
  await page.getByRole('button', { name: 'Parçaları kendim gireceğim' }).click()
  await page.getByLabel('Tür').selectOption('gömlek')
  for (const d of ['mavi', 'bahar', 'günlük']) await page.getByRole('button', { name: d, exact: true }).click()
  await page.route('**/api/benzet', (r) => r.abort(), { times: 1 }) // girilen bilgi kaybolmaz
  await page.getByRole('button', { name: 'Tamam' }).click()
  await expect(page.getByRole('alert')).toContainText('Bağlantı kurulamadı')
  await page.getByRole('button', { name: 'Tamam' }).click()
  await expect(cevap).toContainText('Sende: mavi gömlek. Türü ve rengi aynı.')
  await expect(page.getByRole('alert')).toHaveCount(0)
  page.once('dialog', (d) => d.accept())
  await page.getByRole('button', { name: 'Görseli sil' }).click()
  await expect(page.getByRole('heading', { name: 'Bugün ne giysem?' })).toBeVisible()
})
