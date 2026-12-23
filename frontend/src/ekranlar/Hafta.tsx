import { useEffect, useState } from 'react'
import { api, ApiHatasi, type Hafta as Cevap, type PlanGunu } from '../api'
import { adi, gunAdi, havaYaz, YERLER } from '../kiyafet'
import KombinGorseli from './KombinGorseli'
import { Baslik, ParcaResmi } from './ortak'

const haftaSonu = (g: string) => [0, 6].includes(new Date(`${g}T12:00:00`).getDay())

export default function Hafta() {
  const [gunler, setGunler] = useState<PlanGunu[]>()
  const [secim, setSecim] = useState<Record<string, string>>({}) // gün → gidilecek yer; boşsa plan yok
  const [hatalar, setHatalar] = useState<Record<string, string>>({})
  const [bekleyen, setBekleyen] = useState<string[]>([]) // asistanın üzerinde çalıştığı günler
  const [hata, setHata] = useState('')
  const [figur, setFigur] = useState('') // figürü açık olan gün
  const [deneme, setDeneme] = useState(0)

  useEffect(() => {
    api.hafta().then(
      ({ gunler: l }) => {
        // Hiç plan yoksa hafta içi "okul" seçili gelir; değiştirmesi seçmesinden kolay.
        const bos = l.every((g) => !g.kombin)
        setGunler(l)
        setSecim(Object.fromEntries(l.map((g) => [g.gun, g.kombin?.yer ?? (bos && !haftaSonu(g.gun) ? 'okul' : '')])))
      },
      (h: Error) => setHata(h.message),
    )
  }, [deneme])

  const degisen = (gunler ?? []).filter((g) => secim[g.gun] !== (g.kombin?.yer ?? ''))
  const calisiyor = bekleyen.length > 0
  const dugme = degisen.every((g) => hatalar[g.gun])
    ? 'Kurulamayan günü tekrar dene'
    : gunler?.some((g) => g.kombin) ? 'Değişiklikleri uygula' : 'Haftayı hazırla'

  async function hazirla(istenen: { gun: string; yer: string | null; yenile?: boolean }[]) {
    setBekleyen(istenen.filter((i) => i.yer).map((i) => i.gun))
    setHata('')
    try {
      const c: Cevap = await api.haftayiHazirla(istenen)
      setGunler(c.gunler)
      // Sayfa açıkken gün değiştiyse listeye yeni gün girer.
      setSecim((eski) => Object.fromEntries(c.gunler.map((g) => [g.gun, eski[g.gun] ?? g.kombin?.yer ?? ''])))
      setHatalar((eski) => ({
        ...Object.fromEntries(Object.entries(eski).filter(([g]) => !istenen.some((i) => i.gun === g))),
        ...c.hatalar,
      }))
      setFigur('')
    } catch (h) {
      setHata((h as Error).message)
      if (h instanceof ApiHatasi && h.durum === 409) setDeneme((d) => d + 1) // gün değişmiş: günler yeniden alınır
    }
    setBekleyen([])
  }

  return (
    <main>
      <Baslik geri>Haftalık plan</Baslik>
      {!gunler && !hata && <p role="status">Hava tahminine bakılıyor…</p>}
      {!gunler && hata && (
        <>
          <p role="alert">{hata}</p>
          <button onClick={() => { setHata(''); setDeneme((d) => d + 1) }}>Tekrar dene</button>
        </>
      )}
      {gunler && <p>Önümüzdeki 5 gün nereye gideceğini seç, kombinler İstanbul'un hava tahminine göre hazırlansın. Günü gelen kombin "Bugün ne giysem?"de çıkar.</p>}
      {gunler?.map(({ gun, hava, kombin, uyarilar }) => (
        <section key={gun} className="gun" aria-label={gunAdi(gun)}>
          <h2>{gunAdi(gun)}</h2>
          <p className="hava">{hava ? `${hava.sinif}, ${havaYaz(hava)}` : 'Hava tahmini alınamadı.'}</p>
          <select
            aria-label={`${gunAdi(gun)} nereye gidiyorsun?`} value={secim[gun]} disabled={calisiyor}
            onChange={(e) => {
              setSecim({ ...secim, [gun]: e.target.value })
              setHatalar({ ...hatalar, [gun]: '' })
            }}
          >
            <option value="">Plan yok</option>
            {YERLER.map((y) => <option key={y}>{y}</option>)}
          </select>
          {bekleyen.includes(gun) && <p role="status">Kombin hazırlanıyor…</p>}
          {hatalar[gun] && <p role="alert">{hatalar[gun]}</p>}
          {kombin && secim[gun] !== kombin.yer && !bekleyen.includes(gun) && <p><small>Kayıtlı plan: {kombin.yer}</small></p>}
          {kombin && !bekleyen.includes(gun) && (
            <div className={secim[gun] === kombin.yer ? undefined : 'eskidi'}>
              {figur === gun ? (
                <div className="giyili"><KombinGorseli kombin={kombin} /></div>
              ) : (
                <ul className="dizi">
                  {kombin.parcalar.map((p) => (
                    <li key={p.id}><a href={`#/parca/${p.id}`}><ParcaResmi parca={p} />{adi(p)}</a></li>
                  ))}
                </ul>
              )}
              <p>{kombin.neden}</p>
              {[...uyarilar, ...kombin.notlar].map((n) => <p key={n} className="not">{n}</p>)}
              {secim[gun] === kombin.yer && (
                <div className="ikili">
                  <button onClick={() => setFigur(figur === gun ? '' : gun)}>{figur === gun ? 'Parçaları göster' : 'Üstümde göster'}</button>
                  <button disabled={calisiyor} onClick={() => hazirla([{ gun, yer: kombin.yer, yenile: true }])}>Başka öner</button>
                </div>
              )}
            </div>
          )}
        </section>
      ))}
      {gunler && (degisen.length > 0 || hata) && (
        <nav className="sabit plan">
          {hata && <p role="alert">{hata}</p>}
          {degisen.length > 0 && (
            <button className="ana" disabled={calisiyor} onClick={() => hazirla(degisen.map((g) => ({ gun: g.gun, yer: secim[g.gun] || null })))}>
              {calisiyor ? 'Asistan haftana bakıyor…' : dugme}
            </button>
          )}
        </nav>
      )}
    </main>
  )
}
