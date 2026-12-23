import { useEffect, useRef, useState } from 'react'
import { adayOku } from '../aday'
import { api, fotografAdresi, type Benzer } from '../api'
import { adi, dolu, MEVSIMLER, TARZLAR, type Ozellikler } from '../kiyafet'
import { Baslik, Benekler, OzellikFormu } from './ortak'

interface Taslak extends Ozellikler {
  anahtar: number
  oneriNo: number | null
  benim: boolean
  acik: boolean
  benzerler: Benzer[]
  /** Benzer araması sürüyor ya da olmadı; ikisinde de soru sorulmadan kaydedilmez. */
  arama?: 'suruyor' | 'olmadi'
  /** undefined: henüz cevaplanmadı, null: yeni parça, sayı: dolaptaki parça */
  ayniParca: number | null | undefined
}

const BOS: Ozellikler = { tur: '', renkler: [], mevsimler: [], tarzlar: [] }

export default function Onay({ fotografId }: { fotografId: number }) {
  const [taslaklar, setTaslaklar] = useState<Taslak[]>([])
  const [durum, setDurum] = useState<'taniyor' | 'hazir' | 'kaydediyor'>('taniyor')
  const [hata, setHata] = useState('')
  const [tekrarOlur, setTekrarOlur] = useState(false)
  const basladi = useRef(false)
  const sayac = useRef(0)

  const yeni = (o: Ozellikler, oneriNo: number | null, benzerler: Benzer[] = []): Taslak => ({
    ...o, anahtar: sayac.current++, oneriNo, benim: true, acik: oneriNo === null, benzerler, ayniParca: undefined,
  })

  async function tanit() {
    setDurum('taniyor')
    setHata('')
    setTekrarOlur(false)
    try {
      const y = await api.tani(fotografId)
      let oneriler = y.parcalar.map(({ benzerler, ...o }, i) => yeni(o, i, benzerler))
      const aday = adayOku(fotografId)
      let elle: Taslak[] = []
      if (aday) {
        // Yalnızca aldığı ürün, düzelttiği hâliyle seçili gelir; fotoğraftaki öbür parçalar kapalıdır.
        const alinan = yeni(aday.ozellikler, aday.no, await api.benzerler(fotografId, aday.ozellikler))
        oneriler = oneriler.map((t) => (t.oneriNo === aday.no ? alinan : { ...t, benim: false }))
        if (aday.no === null) elle = [{ ...alinan, acik: false }]
      }
      setTaslaklar((l) => {
        const girilen = l.filter((t) => t.oneriNo === null) // elle girilenler silinmez
        return [...oneriler, ...(girilen.length ? girilen : elle)]
      })
      if (y.hata) {
        setHata(y.hata)
        setTekrarOlur(true)
      } else if (!y.parcalar.length) setHata('Asistan bu fotoğrafta kıyafet bulamadı. Bilgileri kendin girebilirsin.')
    } catch (h) {
      setHata((h as Error).message)
      setTekrarOlur(true)
    }
    setDurum('hazir')
  }
  useEffect(() => {
    if (basladi.current) return // geliştirme modunda iki kez çalışıp Gemini'ye iki istek gitmesin
    basladi.current = true
    void tanit()
  })

  function guncelle(anahtar: number, ek: Partial<Taslak>) {
    setTaslaklar((l) => l.map((t) => (t.anahtar === anahtar ? { ...t, ...ek } : t)))
  }

  async function ozellikDegisti(t: Taslak, ek: Partial<Ozellikler>) {
    const son = { ...t, ...ek }
    guncelle(t.anahtar, ek)
    if (!('tur' in ek || 'renkler' in ek)) return
    const aranir = Boolean(son.tur && son.renkler.length)
    guncelle(t.anahtar, { benzerler: [], ayniParca: undefined, arama: aranir ? 'suruyor' : undefined })
    if (!aranir) return
    // Arama için mevsim ve tarz önemsiz; boşlarsa geçici bir değer gönderilir.
    const sonuc: Partial<Taslak> = await api
      .benzerler(fotografId, {
        ...son,
        mevsimler: son.mevsimler.length ? son.mevsimler : MEVSIMLER,
        tarzlar: son.tarzlar.length ? son.tarzlar : TARZLAR,
      })
      .then((benzerler) => ({ benzerler, arama: undefined }), () => ({ arama: 'olmadi' as const }))
    setTaslaklar((l) =>
      l.map((x) => (x.anahtar === t.anahtar && x.tur === son.tur && x.renkler === son.renkler ? { ...x, ...sonuc } : x)),
    )
  }

  async function kaydet() {
    setDurum('kaydediyor')
    setHata('')
    try {
      await api.onayla(
        fotografId,
        secilen.map((t) => ({
          tur: t.tur, renkler: t.renkler, mevsimler: t.mevsimler, tarzlar: t.tarzlar,
          oneri_no: t.oneriNo, mevcut_parca_id: t.ayniParca ?? null,
        })),
      )
      window.location.hash = '/'
    } catch (h) {
      setHata((h as Error).message)
      setDurum('hazir')
    }
  }

  async function vazgec() {
    if (!window.confirm('Bu fotoğraf silinsin mi?')) return
    try {
      await api.vazgec(fotografId)
      window.location.hash = '/'
    } catch (h) {
      setHata((h as Error).message)
    }
  }

  const secilen = taslaklar.filter((t) => t.benim)
  const eksik = secilen.some((t) => !dolu(t))
  const araniyor = secilen.some((t) => t.arama === 'suruyor')
  const aranamadi = secilen.some((t) => t.arama === 'olmadi')
  const cevapsiz = secilen.some((t) => t.benzerler.length > 0 && t.ayniParca === undefined)

  return (
    <main>
      <Baslik>Hangileri senin?</Baslik>
      <img className="buyuk" src={fotografAdresi(fotografId)} alt="Yüklediğin fotoğraf" />
      {durum === 'taniyor' && <p role="status" className="taniyor">Asistan parçalara bakıyor…</p>}
      {hata && <p role="alert">{hata}</p>}
      {durum !== 'taniyor' && tekrarOlur && <button onClick={tanit}>Tekrar dene</button>}

      {taslaklar.map((t, i) => (
        <section key={t.anahtar} className={t.benim ? 'parca' : 'parca kapali'} aria-label={`${i + 1}. parça`}>
          <label className="benim">
            <input type="checkbox" checked={t.benim} onChange={(e) => guncelle(t.anahtar, { benim: e.target.checked })} />
            <Benekler renkler={t.renkler} /> <b>{adi(t) || 'Yeni parça'}</b>
          </label>
          {t.benim && (
            <>
              {t.acik ? (
                <OzellikFormu deger={t} degisti={(ek) => ozellikDegisti(t, ek)} />
              ) : (
                <div className="ozet">
                  <span>{t.mevsimler.join(', ')} · {t.tarzlar.join(', ')}</span>
                  <button type="button" onClick={() => guncelle(t.anahtar, { acik: true })}>Düzelt</button>
                </div>
              )}
              {t.arama === 'olmadi' && (
                <p role="alert">
                  Dolabındaki benzer parçalara bakılamadı.{' '}
                  <button type="button" onClick={() => ozellikDegisti(t, { tur: t.tur })}>Tekrar bak</button>
                </p>
              )}
              {t.benzerler.length > 0 && (
                <fieldset className="benzer">
                  <legend>Bu, dolabındaki şu parça mı?</legend>
                  {t.benzerler.map((b) => (
                    <label key={b.id}>
                      <input
                        type="radio" name={`ayni-${t.anahtar}`} checked={t.ayniParca === b.id}
                        onChange={() => guncelle(t.anahtar, { ayniParca: b.id })}
                      />
                      <img src={fotografAdresi(b.fotograf_id)} alt={adi(b)} />
                      Evet, bu
                    </label>
                  ))}
                  <label>
                    <input
                      type="radio" name={`ayni-${t.anahtar}`} checked={t.ayniParca === null}
                      onChange={() => guncelle(t.anahtar, { ayniParca: null })}
                    />
                    Hayır, yeni parça
                  </label>
                </fieldset>
              )}
            </>
          )}
        </section>
      ))}

      {durum !== 'taniyor' && (
        <>
          <button onClick={() => setTaslaklar([...taslaklar, yeni(BOS, null)])}>Parçayı kendim gireyim</button>
          <div className="alt">
            {(eksik || cevapsiz) && (
              <small>{eksik ? 'Tür, renk, mevsim ve tarz seçili olmalı.' : '"Bu, şu parça mı?" sorusunu cevapla.'}</small>
            )}
            <button
              className="ana" onClick={kaydet}
              disabled={durum === 'kaydediyor' || !secilen.length || eksik || cevapsiz || araniyor || aranamadi}
            >
              {secilen.length > 1 ? `${secilen.length} parçayı dolaba ekle` : 'Dolaba ekle'}
            </button>
            <button className="sade" onClick={vazgec}>Fotoğraftan vazgeç</button>
          </div>
        </>
      )}
    </main>
  )
}
