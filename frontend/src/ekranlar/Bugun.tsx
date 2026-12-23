import { useEffect, useRef, useState } from 'react'
import { api, ApiHatasi, fotografAdresi, type Hava, type HavaSinifi, type Kombin, type ParcaDetayi } from '../api'
import { adi, havaYaz, YERLER } from '../kiyafet'
import KombinGorseli from './KombinGorseli'
import { Baslik, Secenekler } from './ortak'

const HAVALAR: HavaSinifi[] = ['sıcak', 'ılık', 'soğuk']

/** `parcaId`: kombinde mutlaka olacak parça. */
export default function Bugun({ parcaId }: { parcaId?: number }) {
  const [parca, setParca] = useState<ParcaDetayi>()
  const [hava, setHava] = useState<Hava>()
  const [havaYok, setHavaYok] = useState(false)
  const [elle, setElle] = useState<HavaSinifi>() // yalnızca hava durumu alınamazsa
  const [yer, setYer] = useState('')
  const [kombinler, setKombinler] = useState<Kombin[]>([]) // bugün, her yer için en fazla bir tane
  const [durum, setDurum] = useState<'aciliyor' | 'dusunuyor' | 'kaydediyor' | 'hazir'>('aciliyor')
  const [hata, setHata] = useState('')
  const kart = useRef<HTMLElement>(null)
  const [yeni, setYeni] = useState<number>() // az önce önerilen kombin; ekran ona kayar

  const [secenek, setSecenek] = useState<{ yerler: string[]; neden: string | null }>() // seçilen parçayla olabilecekler

  useEffect(() => {
    if (yeni) kart.current?.scrollIntoView({ block: 'start' })
  }, [yeni])

  useEffect(() => {
    api.hava().then(setHava, () => setHavaYok(true))
    if (parcaId) api.parca(parcaId).then(setParca, (h: Error) => setHata(h.message))
    api.bugunku(parcaId).then(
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
  }, [parcaId])

  const havaBelli = Boolean(havaYok ? elle : hava)
  useEffect(() => {
    if (!parcaId || !havaBelli) return
    let guncel = true
    api.yerler(parcaId, havaYok ? elle : undefined).then(
      (s) => guncel && setSecenek(s),
      (h: Error) => guncel && setHata(h.message),
    )
    return () => { guncel = false }
  }, [parcaId, havaBelli, havaYok, elle])

  const degistir = (k: Kombin) => setKombinler((l) => [k, ...l.filter((x) => x.yer !== k.yer)])

  async function oner(istemedigi?: number) {
    setDurum('dusunuyor')
    setHata('')
    try {
      const k = await api.kombin(yer, havaYok ? elle : undefined, istemedigi, parcaId)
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
      if (giyildi) degistir({ ...k, giyildi })
      else setKombinler(await api.bugunku(parcaId)) // bu arada parçası kirliye atılan kombin artık gösterilmez
    } catch (h) {
      setHata((h as Error).message)
      // Sayfa dünden açık kalmış: eski kombinler gider, bugün için yenisi istenir.
      if (h instanceof ApiHatasi && h.durum === 409) setKombinler([])
    }
    setDurum('hazir')
  }

  const bekliyor = durum !== 'hazir'
  const hazir = Boolean(yer && havaBelli && (!parcaId || secenek?.yerler.includes(yer)))
  const kombin = kombinler.find((k) => k.yer === yer && (!havaYok || !elle || k.hava === elle))
  const gosterilen = durum === 'dusunuyor' ? undefined : kombin
  const uyari = hata && <p role="alert">{hata}</p>

  return (
    <main>
      <Baslik geri={Boolean(parcaId)}>{parcaId ? 'Bununla ne giysem?' : 'Bugün ne giysem?'}</Baslik>
      {parca && (
        <p className="secili">
          <img src={fotografAdresi(parca.fotograflar[0])} alt="" />
          {secenek?.neden ? <span><b>{adi(parca)}</b></span> : <span>Kombinde <b>{adi(parca)}</b> mutlaka olacak.</span>}
        </p>
      )}
      {!havaYok && <p className="hava">{hava ? `${hava.sehir}: ${havaYaz(hava)}` : 'Hava durumuna bakılıyor…'}</p>}
      {havaYok && (
        <>
          <p role="alert">Hava durumu alınamadı. Havayı kendin seç.</p>
          <Secenekler ad="Hava nasıl?" secili={elle ? [elle] : []} degerler={HAVALAR} kapali={bekliyor} sec={(d) => setElle(d as HavaSinifi)} />
        </>
      )}
      {secenek?.neden && <p role="alert">{secenek.neden}</p>}
      {(!parcaId || Boolean(secenek?.yerler.length)) && <Secenekler ad="Nereye gidiyorsun?" secili={[yer]} degerler={secenek?.yerler ?? YERLER} kapali={bekliyor} sec={(d) => { setYer(d); setHata('') }} />}
      {!gosterilen && durum !== 'dusunuyor' && !secenek?.neden && (
        <button className="ana oner" disabled={bekliyor || !hazir} onClick={() => oner()}>Kombin öner</button>
      )}
      {durum === 'dusunuyor' && <p role="status" className="taniyor">Asistan dolabına bakıyor…</p>}
      {!gosterilen && uyari}

      {gosterilen && (
        <section ref={kart} className="kombin" aria-label="Önerilen kombin">
          <h2>{gosterilen.yer} için</h2>
          <div className="giyili">
            <KombinGorseli key={gosterilen.id} kombin={gosterilen} />
          </div>
          <p className="neden">{gosterilen.neden}</p>
          {!havaYok && hava && !gosterilen.giyildi && hava.sinif !== gosterilen.hava && (
            <p className="not">Bu kombin {gosterilen.hava} havaya göre kuruldu, bugün hava {hava.sinif}. "Başka öner" diyebilirsin.</p>
          )}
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
      {!parcaId && !bekliyor && (
        <p className="yan"><a href="#/hafta">Haftalık plan</a><a href="#/unutulan">Unutulan parçalar</a><a href="#/benzet">Beğendiğin kombini dolabından kur</a></p>
      )}
    </main>
  )
}
