import { useEffect, useState } from 'react'
import { api, fotografAdresi, type Parca } from '../api'
import { adi, MEVSIMLER, RENKLER, TURLER } from '../kiyafet'
import { Benekler } from './ortak'

const BOS = { tur: '', renk: '', mevsim: '' }
const FILTRELER = [
  { ad: 'tur', etiket: 'Tür', degerler: TURLER },
  { ad: 'renk', etiket: 'Renk', degerler: Object.keys(RENKLER) },
  { ad: 'mevsim', etiket: 'Mevsim', degerler: MEVSIMLER },
] as const

export default function Dolabim({ eposta, cikildi }: { eposta: string; cikildi: () => void }) {
  const [filtre, setFiltre] = useState(BOS)
  const [parcalar, setParcalar] = useState<Parca[]>()
  const [bekleyen, setBekleyen] = useState<{ id: number }[]>([])
  const [unutulan, setUnutulan] = useState(0)
  const [hata, setHata] = useState('')
  const suzuluyor = Object.values(filtre).some(Boolean)
  const bos = parcalar?.length === 0 && !suzuluyor
  const kirli = parcalar?.filter((p) => p.kirli).length ?? 0
  const [kirliAcik, setKirliAcik] = useState(false)
  const yalnizKirli = kirliAcik && kirli > 0 && !suzuluyor

  useEffect(() => {
    let gecerli = true // hızlı filtre değişiminde eski cevap yenisinin üstüne yazmasın
    api.parcalar(filtre).then(
      (p) => { if (gecerli) { setParcalar(p); setHata('') } },
      (h: Error) => { if (gecerli) setHata(h.message) },
    )
    return () => { gecerli = false }
  }, [filtre])
  useEffect(() => { api.bekleyen().then(setBekleyen, () => {}) }, [])
  useEffect(() => { api.unutulan().then((l) => setUnutulan(l.length), () => {}) }, [])

  /** `id` verilmezse hepsi yıkandı. */
  async function yikandi(id?: number) {
    if (!id && kirli > 1 && !window.confirm(`Kirlideki ${kirli} parçanın hepsi yıkandı mı?`)) return
    try {
      await (id ? api.kirliyiIsaretle(id, false) : api.hepsiYikandi())
      setParcalar((l) => l?.map((p) => (!id || p.id === id ? { ...p, kirli: false } : p)))
      if (!id || kirli === 1) setKirliAcik(false)
      setHata('')
    } catch (h) {
      setHata((h as Error).message)
    }
  }

  return (
    <main>
      <header className="ust">
        <h1>Dolabım</h1>
        <button className="sade" title={eposta} onClick={() => api.cikis().then(cikildi, (h: Error) => setHata(h.message))}>
          Çıkış
        </button>
      </header>
      {parcalar && !bos && <a className="ikinci ekle" href="#/ekle">Parça ekle</a>}
      {bekleyen.length > 0 && (
        <a className="uyari" href={`#/onay/${bekleyen[0].id}`}>
          {bekleyen.length} fotoğraf onayını bekliyor. <b>Devam et</b>
        </a>
      )}
      {unutulan > 0 && (
        <a className="yan" href="#/unutulan">Unutulmuş olabilecek {unutulan} parça</a>
      )}
      <div className="filtre">
        {FILTRELER.map((f) => (
          <select
            key={f.ad} aria-label={f.etiket} value={filtre[f.ad]} className={filtre[f.ad] && 'dolu'}
            onChange={(e) => setFiltre({ ...filtre, [f.ad]: e.target.value })}
          >
            <option value="">{f.etiket}</option>
            {f.degerler.map((d) => <option key={d}>{d}</option>)}
          </select>
        ))}
      </div>
      {hata && <p role="alert">{hata}</p>}
      {kirli > 0 && !suzuluyor && (
        <div className="uyari kirliler">
          <span>{kirli} parça kirlide.</span>
          <button className="sade" onClick={() => setKirliAcik(!yalnizKirli)}>{yalnizKirli ? 'Kapat' : 'Göster'}</button>
          <button className="sade" onClick={() => yikandi()}>Hepsi yıkandı</button>
        </div>
      )}
      {parcalar?.length === 0 && (
        <div className="bos">
          {suzuluyor ? (
            <>
              <p>Bu filtreye uyan parça yok.</p>
              <button onClick={() => setFiltre(BOS)}>Filtreyi temizle</button>
            </>
          ) : (
            <p>Dolabın boş. Bir fotoğraf ekle, asistan parçaları senin yerine tanısın.</p>
          )}
        </div>
      )}
      <ul className="izgara">
        {parcalar?.filter((p) => !yalnizKirli || p.kirli).map((p) => (
          <li key={p.id}>
            <a href={`#/parca/${p.id}`} className={p.kirli ? 'kirli' : undefined}>
              <img src={fotografAdresi(p.fotograf_id)} alt="" loading="lazy" />
              <span><Benekler renkler={p.renkler} /> {adi(p)}</span>
              <small>{p.kirli && <b>Kirlide · </b>}{p.giyme_sayisi ? `${p.giyme_sayisi} kez giyildi` : 'Henüz giyilmedi'}</small>
            </a>
            {yalnizKirli && <button onClick={() => yikandi(p.id)} aria-label={`${adi(p)} yıkandı`}>Yıkandı</button>}
          </li>
        ))}
      </ul>
      <nav className="sabit">
        {bos ? (
          <a className="ana" href="#/ekle">Parça ekle</a>
        ) : (
          <>
            <a className="ikinci" href="#/alayim">Bunu alayım mı?</a>
            <a className="ana" href="#/bugun">Bugün ne giysem?</a>
          </>
        )}
      </nav>
    </main>
  )
}
