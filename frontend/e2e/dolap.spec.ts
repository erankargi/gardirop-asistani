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
