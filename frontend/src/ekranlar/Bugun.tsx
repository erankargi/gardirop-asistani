import { useEffect, useRef, useState } from 'react'
import { api, ApiHatasi, fotografAdresi, type Hava, type HavaSinifi, type Kombin } from '../api'
import { adi, YERLER } from '../kiyafet'
import KombinGorseli from './KombinGorseli'
import { Baslik, Benekler, Secenekler } from './ortak'

const HAVALAR: HavaSinifi[] = ['sıcak', 'ılık', 'soğuk']

const havaYaz = (h: Hava) => {
  const derece = h.en_dusuk === h.en_yuksek ? `${h.en_dusuk}°` : `${h.en_dusuk}° ile ${h.en_yuksek}° arası`
  return `${h.sehir}: hissedilen ${derece}, ${h.yagis >= 50 ? (h.kar ? 'kar' : 'yağmur') + ' bekleniyor' : 'yağış beklenmiyor'}.`
}

export default function Bugun() {
  const [hava, setHava] = useState<Hava>()
  const [havaYok, setHavaYok] = useState(false)
  const [elle, setElle] = useState<HavaSinifi>() // yalnızca hava durumu alınamazsa
  const [yer, setYer] = useState('')
  const [kombinler, setKombinler] = useState<Kombin[]>([]) // bugün, her yer için en fazla bir tane
  const [durum, setDurum] = useState<'aciliyor' | 'dusunuyor' | 'kaydediyor' | 'hazir'>('aciliyor')
  const [hata, setHata] = useState('')
  const kart = useRef<HTMLElement>(null)
  const [yeni, setYeni] = useState<number>() // az önce önerilen kombin; ekran ona kayar

  useEffect(() => {
    if (yeni) kart.current?.scrollIntoView({ block: 'start' })
  }, [yeni])

  useEffect(() => {
    api.hava().then(setHava, () => setHavaYok(true))
    api.bugunku().then(
      (l) => {
        setKombinler(l)
        if (l.length) setYer(l[0].yer)
        setDurum('hazir')
      },
      (h: Error) => {
        setHata(h.message)
        setDurum('hazir')
      },
    )
  }, [])

  const degistir = (k: Kombin) => setKombinler((l) => [k, ...l.filter((x) => x.yer !== k.yer)])

  async function oner(istemedigi?: number) {
    setDurum('dusunuyor')
    setHata('')
    try {
      const k = await api.kombin(yer, havaYok ? elle : undefined, istemedigi)
      degistir(k)
      setYeni(k.id)
    } catch (h) {
      if (h instanceof ApiHatasi && h.durum === 502) setHavaYok(true) // hava sonradan kesildi, elle seçilir
      else setHata((h as Error).message)
    }
    setDurum('hazir')
  }

  async function giy(k: Kombin, giyildi: boolean) {
    setDurum('kaydediyor')
    setHata('')
    try {
      await (giyildi ? api.giydim(k.id) : api.giymedim(k.id))
      degistir({ ...k, giyildi })
    } catch (h) {
      setHata((h as Error).message)
      // Sayfa dünden açık kalmış: eski kombinler gider, bugün için yenisi istenir.
      if (h instanceof ApiHatasi && h.durum === 409) setKombinler([])
    }
    setDurum('hazir')
  }

  const bekliyor = durum !== 'hazir'
  const hazir = Boolean(yer && (havaYok ? elle : hava))
  const kombin = kombinler.find((k) => k.yer === yer && (!havaYok || !elle || k.hava === elle))
  const gosterilen = durum === 'dusunuyor' ? undefined : kombin
  const uyari = hata && <p role="alert">{hata}</p>

  return (
    <main>
      <Baslik>Bugün ne giysem?</Baslik>
      {!havaYok && <p className="hava">{hava ? havaYaz(hava) : 'Hava durumuna bakılıyor…'}</p>}
      {havaYok && (
        <>
          <p role="alert">Hava durumu alınamadı. Havayı kendin seç.</p>
          <Secenekler ad="Hava nasıl?" secili={elle ? [elle] : []} degerler={HAVALAR} kapali={bekliyor} sec={(d) => setElle(d as HavaSinifi)} />
        </>
      )}
      <Secenekler ad="Nereye gidiyorsun?" secili={[yer]} degerler={YERLER} kapali={bekliyor} sec={(d) => { setYer(d); setHata('') }} />
      {!gosterilen && durum !== 'dusunuyor' && (
        <button className="ana oner" disabled={bekliyor || !hazir} onClick={() => oner()}>Kombin öner</button>
      )}
      {durum === 'dusunuyor' && <p role="status" className="taniyor">Asistan dolabına bakıyor…</p>}
      {!gosterilen && uyari}

      {gosterilen && (
        <section ref={kart} className="kombin" aria-label="Önerilen kombin">
          <h2>{gosterilen.yer} için</h2>
          <div className="giyili">
            <KombinGorseli key={gosterilen.id} kombin={gosterilen} />
            <ul>
              {gosterilen.parcalar.map((p) => (
                <li key={p.id}>
                  <a href={`#/parca/${p.id}`}>
                    <img src={fotografAdresi(p.fotograf_id)} alt="" />
                    <span><Benekler renkler={p.renkler} /> {adi(p)}</span>
                  </a>
                </li>
              ))}
            </ul>
          </div>
          <p className="neden">{gosterilen.neden}</p>
          {gosterilen.notlar.map((n) => <p key={n} className="not">{n}</p>)}
          {uyari /* düğmelerin yanında: sayfanın altındayken görülsün */}
          <div className="alt">
            {gosterilen.giyildi ? (
              <>
                <p role="status">Bugün giydiğin olarak kaydedildi.</p>
                <button className="sade" disabled={bekliyor} onClick={() => giy(gosterilen, false)}>Geri al</button>
              </>
            ) : (
              <>
                <button className="ana" disabled={bekliyor} onClick={() => giy(gosterilen, true)}>Bunu giyiyorum</button>
                <button disabled={bekliyor || !hazir} onClick={() => oner(gosterilen.id)}>Başka öner</button>
              </>
            )}
          </div>
        </section>
      )}
    </main>
  )
}
