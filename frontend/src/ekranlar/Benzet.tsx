import { useEffect, useRef, useState } from 'react'
import { api, fotografAdresi, type Benzet as Cevap, type Kaynak } from '../api'
import { adi, dolu, type Ozellikler } from '../kiyafet'
import { FotografSec } from './Ekle'
import KombinGorseli from './KombinGorseli'
import { Baslik, Benekler, OzellikFormu, ParcaResmi } from './ortak'

const BASLIK = 'Bu kombini bende kur'
const KAYNAKLAR: { kaynak: Kaynak; ad: string; not: string }[] = [
  { kaynak: 'ekran', ad: 'Beğendiğin kombin', not: 'Ekran görüntüsü ya da galerinden bir görsel. Birden çok kişi varsa sonraki adımda yalnızca birini seç.' },
]
const BOS: Ozellikler = { tur: '', renkler: [], mevsimler: [], tarzlar: [] }

export default function Benzet({ fotografId }: { fotografId?: number }) {
  if (!fotografId) return <FotografSec aday hedef="benzet" baslik={BASLIK} kaynaklar={KAYNAKLAR} />
  return <Sonuc fotografId={fotografId} />
}

interface Secim {
  parcalar: Ozellikler[]
  secili?: number[] // boşsa seçimi sunucu yapar
  ekle?: number // seçime katılacak parça
}

function Sonuc({ fotografId }: { fotografId: number }) {
  const anahtar = `benzet-${fotografId}` // parçaya bakıp dönünce düzeltmeler dursun
  const [secim, setSecim] = useState<Secim>({ parcalar: [] }) // son başarılı cevabın seçimi
  const [istenen, setIstenen] = useState<Secim>() // gönderilen seçim; olmazsa yeniden denenir
  const [cevap, setCevap] = useState<Cevap>()
  const [taslak, setTaslak] = useState<{ no: number; deger: Ozellikler }>() // düzeltilen ya da elle eklenen parça
  const [durum, setDurum] = useState<'taniyor' | 'bakiyor' | 'hazir'>('taniyor')
  const [hata, setHata] = useState('')
  const [tekrar, setTekrar] = useState<'tani' | 'kur'>()
  const basladi = useRef(false)

  async function kur(s: Secim) {
    setIstenen(s)
    setDurum('bakiyor')
    setHata('')
    setTekrar(undefined)
    try {
      const c = await api.benzet(s.parcalar, s.secili, s.ekle)
      const yeni: Secim = { parcalar: s.parcalar, secili: c.parcalar.flatMap((p, i) => (p.secili ? [i] : [])) }
      const ayni = (a: Cevap, b: Cevap) => a.kombin.map((p) => p.id).join() === b.kombin.map((p) => p.id).join()
      setCevap((eski) => (eski && ayni(eski, c) ? { ...c, kombin: eski.kombin } : c)) // figür boşuna yeniden istenmesin
      setSecim(yeni)
      setTaslak(undefined)
      sessionStorage.setItem(anahtar, JSON.stringify(yeni))
    } catch (h) {
      setHata((h as Error).message)
      setTekrar('kur')
    }
    setDurum('hazir')
  }

  async function tanit() {
    setDurum('taniyor')
    setHata('')
    setTekrar(undefined)
    let mesaj = 'Asistan bu görselde kıyafet bulamadı. Parçaları kendin ekleyebilirsin.'
    try {
      const y = await api.tani(fotografId)
      if (y.parcalar.length) return await kur({ parcalar: y.parcalar })
      if (y.hata) {
        mesaj = y.hata
        setTekrar('tani')
      }
    } catch (h) {
      mesaj = (h as Error).message
      setTekrar('tani')
    }
    setHata(mesaj)
    setDurum('hazir')
  }

  async function basla() {
    const kayitli = sessionStorage.getItem(anahtar)
    await (kayitli ? kur(JSON.parse(kayitli) as Secim) : tanit())
  }

  useEffect(() => {
    if (basladi.current) return // geliştirme modunda iki kez çalışıp Gemini'ye iki istek gitmesin
    basladi.current = true
    void basla()
  })

  const { parcalar, secili = [] } = secim
  const isaretli = (durum === 'bakiyor' && istenen) || secim

  function isaretle(no: number) {
    if (secili.includes(no)) return kur({ parcalar, secili: secili.filter((n) => n !== no) })
    return kur({ parcalar, secili, ekle: no })
  }

  function taslagiKaydet({ no, deger }: { no: number; deger: Ozellikler }) {
    const yeni = no < parcalar.length ? parcalar.map((p, i) => (i === no ? deger : p)) : [...parcalar, deger]
    return kur({ parcalar: yeni, secili, ekle: no })
  }

  async function sil() {
    if (!window.confirm('Bu görsel silinsin mi?')) return
    try {
      await api.vazgec(fotografId)
      sessionStorage.removeItem(anahtar)
      window.location.hash = '/bugun'
    } catch (h) {
      setHata((h as Error).message)
    }
  }

  function vazgec() {
    setTaslak(undefined)
    setHata('')
    setTekrar(cevap ? undefined : 'tani')
  }

  const bekliyor = durum !== 'hazir'
  const uyari = (
    <>
      {hata && <p role="alert">{hata}</p>}
      {!bekliyor && tekrar && !taslak && <button onClick={() => (tekrar === 'kur' && istenen ? kur(istenen) : tanit())}>Tekrar dene</button>}
    </>
  )
  const form = taslak && (
    <section className="parca" aria-label="Parçanın bilgileri">
      <OzellikFormu deger={taslak.deger} degisti={(ek) => setTaslak({ ...taslak, deger: { ...taslak.deger, ...ek } })} />
      {hata && uyari}
      <div className="ikili">
        <button disabled={bekliyor} onClick={vazgec}>Vazgeç</button>
        <button className="ana" disabled={bekliyor || !dolu(taslak.deger)} onClick={() => taslagiKaydet(taslak)}>Tamam</button>
      </div>
    </section>
  )

  return (
    <main>
      <Baslik geri>{BASLIK}</Baslik>
      <img className="buyuk" src={fotografAdresi(fotografId)} alt="Beğendiğin kombin" />
      {durum === 'taniyor' && <p role="status" className="taniyor">Asistan görseldeki parçalara bakıyor…</p>}
      {durum === 'bakiyor' && !cevap && <p role="status" className="taniyor">Dolabında en yakınları aranıyor…</p>}
      {!cevap && !taslak && uyari}

      {cevap && (
        <section className="cevap" aria-label="Dolabından en yakını">
          <h2>Dolabından en yakını</h2>
          {cevap.kombin.length === 0 && (
            <p>{secili.length ? 'Seçili parçaların dolabında karşılığı yok.' : 'Aşağıdan en az bir parça seç.'}</p>
          )}
          {cevap.kombin.length > 0 && (cevap.eksik.length ? (
            <ul className="yatay">
              {cevap.kombin.map((p) => (
                <li key={p.id}><a href={`#/parca/${p.id}`}><ParcaResmi parca={p} /><span>{adi(p)}</span></a></li>
              ))}
            </ul>
          ) : (
            <div className="giyili">
              <KombinGorseli key={cevap.kombin.map((p) => p.id).join()} kombin={{ parcalar: cevap.kombin }} />
            </div>
          ))}
          {cevap.eksik.length > 0 && (
            <p className="not">Bu kombine uyan temiz {cevap.eksik.join(' ve ')} bulamadım, kombin eksik kalıyor.</p>
          )}
          {cevap.eklenen.length > 0 && <p className="not">Kombin tamamlansın diye ekledim: {cevap.eklenen.join(', ')}.</p>}
          {cevap.mevsimler.length > 0 && <p>{cevap.mevsimler.length === 3 ? 'Her mevsim giyilir.' : `Giyilebileceği mevsim: ${cevap.mevsimler.join(', ')}`}</p>}

          <h3>Görseldeki parçalar</h3>
          <ul className="esler">
            {cevap.parcalar.map((e, i) => (
              <li key={i} className={e.secili || taslak?.no === i ? undefined : 'kapali'}>
                <label>
                  <input type="checkbox" checked={Boolean(isaretli.secili?.includes(i)) || isaretli.ekle === i} disabled={bekliyor || !e.kombine_girer} onChange={() => isaretle(i)} />
                  <Benekler renkler={parcalar[i].renkler} /> <b>{adi(parcalar[i])}</b>
                </label>
                <button className="sade" disabled={bekliyor} aria-label={`${adi(parcalar[i])}: düzelt`} onClick={() => { setHata(''); setTekrar(undefined); setTaslak({ no: i, deger: parcalar[i] }) }}>Düzelt</button>
                {e.notlar.length > 0 && <p>{e.notlar.join(' ')}</p>}
                {taslak?.no === i && form}
              </li>
            ))}
          </ul>
          {!taslak && (hata || tekrar) && <div className="yapisik">{uyari}</div>}
        </section>
      )}
      {(cevap || taslak || (!bekliyor && tekrar !== 'kur')) && (taslak?.no === parcalar.length ? form : (
        <button className="hepsi" disabled={bekliyor || parcalar.length >= 12} onClick={() => { setHata(''); setTaslak({ no: parcalar.length, deger: BOS }) }}>
          {parcalar.length ? 'Görseldeki başka parçayı ekle' : 'Parçaları kendim gireceğim'}
        </button>
      ))}
      {!bekliyor && (
        <div className="alt">
          <a className="ikinci" href="#/benzet">Başka kombin dene</a>
          <button className="sade" onClick={sil}>Görseli sil</button>
          <small>Bu görsel dolabına eklenmez. Buraya ya da "Bunu alayım mı?"ya yeni görsel verdiğinde silinir.</small>
        </div>
      )}
    </main>
  )
}
