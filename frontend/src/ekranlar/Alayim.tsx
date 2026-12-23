import { useEffect, useRef, useState } from 'react'
import { adayYaz } from '../aday'
import { api, fotografAdresi, kesimAdresi, type Benzer, type Cevap, type Kaynak } from '../api'
import { adi, dolu, type Ozellikler } from '../kiyafet'
import { FotografSec } from './Ekle'
import { Baslik, Benekler, OzellikFormu } from './ortak'

const BASLIK = 'Bunu alayım mı?'
const KAYNAKLAR: { kaynak: Kaynak; ad: string; not: string }[] = [
  { kaynak: 'ekran', ad: 'Ürünün görseli', not: 'Mağaza sayfasının ekran görüntüsü ya da mağazada çektiğin fotoğraf.' },
  { kaynak: 'ayna', ad: 'Üstümde denedim', not: 'Kabindeki ayna fotoğrafı. Önce yüzünü dışarıda bırakıp kırparsın.' },
]
const BOS: Ozellikler = { tur: '', renkler: [], mevsimler: [], tarzlar: [] }

export default function Alayim({ fotografId }: { fotografId?: number }) {
  if (!fotografId) return <FotografSec aday baslik={BASLIK} kaynaklar={KAYNAKLAR} />
  return <Sonuc fotografId={fotografId} />
}

function Sonuc({ fotografId }: { fotografId: number }) {
  const [bulunan, setBulunan] = useState<Ozellikler[]>([])
  const [aday, setAday] = useState<Ozellikler>()
  const [no, setNo] = useState<number | null>(null) // Gemini'nin kaçıncı önerisi; elle girildiyse boş
  const [acik, setAcik] = useState(false) // özellikler elle düzeltiliyor
  const [cevap, setCevap] = useState<Cevap>()
  const [durum, setDurum] = useState<'taniyor' | 'bakiyor' | 'hazir'>('taniyor')
  const [hata, setHata] = useState('')
  const [taninamadi, setTaninamadi] = useState(false)
  const [dolapta, setDolapta] = useState(false)
  const basladi = useRef(false)

  async function bak(o: Ozellikler, oneriNo: number | null) {
    setAday(o)
    setNo(oneriNo)
    adayYaz(fotografId, { no: oneriNo, ozellikler: o })
    setDurum('bakiyor')
    setHata('')
    setCevap(undefined)
    try {
      setCevap(await api.alayim(o))
      setAcik(false)
    } catch (h) {
      setHata((h as Error).message)
      if (o.tur === 'diğer') setAcik(true)
    }
    setDurum('hazir')
  }

  async function tanit() {
    setDurum('taniyor')
    setHata('')
    setTaninamadi(false)
    let mesaj = 'Asistan bu görselde kıyafet bulamadı. Bilgileri kendin girebilirsin.'
    try {
      const y = await api.tani(fotografId)
      setBulunan(y.parcalar)
      if (y.onaylandi) {
        setDolapta(true)
        return setDurum('hazir')
      }
      if (y.parcalar.length === 1) return await bak(y.parcalar[0], 0)
      if (y.parcalar.length > 1) return setDurum('hazir') // hangisini sorduğunu kendisi seçer
      if (y.hata) {
        mesaj = y.hata
        setTaninamadi(true)
      }
    } catch (h) {
      mesaj = (h as Error).message
      setTaninamadi(true)
    }
    setHata(mesaj)
    setAday((a) => a ?? BOS)
    setAcik(true)
    setDurum('hazir')
  }
  useEffect(() => {
    if (basladi.current) return // geliştirme modunda iki kez çalışıp Gemini'ye iki istek gitmesin
    basladi.current = true
    void tanit()
  })

  async function sil() {
    if (!window.confirm('Bu görsel silinsin mi?')) return
    try {
      await api.vazgec(fotografId)
      window.location.hash = '/'
    } catch (h) {
      setHata((h as Error).message)
    }
  }

  const bekliyor = durum !== 'hazir'
  return (
    <main>
      <Baslik>{BASLIK}</Baslik>
      <img className="buyuk" src={fotografAdresi(fotografId)} alt="Sorduğun ürün" />
      {durum === 'taniyor' && <p role="status" className="taniyor">Asistan ürüne bakıyor…</p>}
      {durum === 'bakiyor' && <p role="status" className="taniyor">Dolabınla karşılaştırılıyor…</p>}
      {hata && <p role="alert">{hata}</p>}
      {!bekliyor && taninamadi && <button onClick={tanit}>Tekrar dene</button>}
      {!bekliyor && hata && aday && !acik && <button onClick={() => bak(aday, no)}>Tekrar dene</button>}
      {dolapta && <p>Bu ürün artık dolabında. <a href="#/alayim">Başka ürün sor</a></p>}

      {!dolapta && bulunan.length > 1 && (
        <div className="secenekler" role="group" aria-label="Hangisini soruyorsun?">
          <span>Hangisini soruyorsun?</span>
          {bulunan.map((o, i) => (
            <button key={i} type="button" disabled={bekliyor} aria-pressed={aday !== undefined && i === no} onClick={() => bak(o, i)}>
              <Benekler renkler={o.renkler} /> {adi(o)}
            </button>
          ))}
        </div>
      )}

      {aday && acik && (
        <section className="parca" aria-label="Ürünün bilgileri">
          <OzellikFormu deger={aday} degisti={(ek) => setAday({ ...aday, ...ek })} />
          <button className="ana" disabled={bekliyor || !dolu(aday)} onClick={() => bak(aday, no)}>Dolabımla karşılaştır</button>
        </section>
      )}

      {cevap && !acik && (
        <section className="cevap" aria-label="Cevap">
          <h2 className={`karar ${cevap.karar}`}>{cevap.karar === 'al' ? 'Al' : 'Bekle'}</h2>
          <div className="ozet">
            <span><Benekler renkler={aday!.renkler} /> {cevap.ad} · {aday!.mevsimler.join(', ')} · {aday!.tarzlar.join(', ')}</span>
            <button type="button" onClick={() => setAcik(true)}>Düzelt</button>
          </div>
          {cevap.nedenler.map((n) => <p key={n}>{n}</p>)}
          {cevap.benzerler.length > 0 && (
            <>
              <h3>Dolabındaki benzerleri</h3>
              <ul className="yatay">
                {cevap.benzerler.map((b) => (
                  <li key={b.id}>
                    <a href={`#/parca/${b.id}`}>
                      <ParcaResmi parca={b} />
                      <span>{adi(b)}</span>
                      <small>{b.giyme_sayisi ? `${b.giyme_sayisi} kez giyildi` : 'Henüz giyilmedi'}</small>
                    </a>
                  </li>
                ))}
              </ul>
            </>
          )}
          <h3>Dolabında buna uyanlar</h3>
          <p>{cevap.uyum.map((u) => `${u.sayi} ${u.gorev}`).join(', ')}</p>
          <div className="alt">
            <a className="ikinci" href="#/alayim">Başka ürün sor</a>
            <a className="ikinci" href={`#/onay/${fotografId}`}>Aldım, dolabıma ekle</a>
          </div>
        </section>
      )}
      {!bekliyor && !dolapta && (
        <div className="alt">
          <button className="sade" onClick={sil}>Görseli sil</button>
          <small>Dolabına eklemezsen bu görsel, yeni bir ürün sorduğunda silinir.</small>
        </div>
      )}
    </main>
  )
}

/** Varsa kesilmiş hâli, yoksa fotoğrafın tamamı. */
function ParcaResmi({ parca }: { parca: Benzer }) {
  const [kesikYok, setKesikYok] = useState(false)
  if (kesikYok) return <img src={fotografAdresi(parca.fotograf_id)} alt="" />
  return <img className="kesik" src={kesimAdresi(parca.id)} alt="" onError={() => setKesikYok(true)} />
}
