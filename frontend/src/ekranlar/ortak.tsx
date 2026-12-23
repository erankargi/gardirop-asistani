import { useState } from 'react'
import { fotografAdresi, kesimAdresi, type Benzer } from '../api'
import { degistir, MEVSIMLER, RENKLER, TARZLAR, TURLER, type Ozellikler } from '../kiyafet'

export function Benekler({ renkler }: { renkler: string[] }) {
  return (
    <span className="benekler" aria-hidden="true">
      {renkler.map((r) => <i key={r} style={{ background: RENKLER[r] }} />)}
    </span>
  )
}

/** `geri`: Dolabım yerine gelinen ekrana döner. */
export function Baslik({ children, geri }: { children: string; geri?: boolean }) {
  return (
    <header className="ust">
      {geri && history.length > 1
        ? <button className="geri" aria-label="Geri dön" onClick={() => history.back()}>‹</button>
        : <a className="geri" href="#/" aria-label="Dolabıma dön">‹</a>}
      <h1>{children}</h1>
    </header>
  )
}

/** Onay ve parça detayı ekranlarının ortak formu. */
export function OzellikFormu({ deger, degisti }: { deger: Ozellikler; degisti: (ek: Partial<Ozellikler>) => void }) {
  return (
    <>
      <label className="satir">
        Tür
        <select value={deger.tur} onChange={(e) => degisti({ tur: e.target.value })}>
          <option value="" disabled>Seç</option>
          {TURLER.map((x) => <option key={x}>{x}</option>)}
        </select>
      </label>
      <Secenekler
        ad="Renk" not="en fazla iki" secili={deger.renkler} degerler={Object.keys(RENKLER)} renkli
        sec={(d) => degisti({ renkler: degistir(deger.renkler, d, 2) })}
      />
      <Secenekler
        ad="Mevsim" secili={deger.mevsimler} degerler={MEVSIMLER}
        sec={(d) => degisti({ mevsimler: degistir(deger.mevsimler, d) })}
      />
      <Secenekler
        ad="Tarz" secili={deger.tarzlar} degerler={TARZLAR}
        sec={(d) => degisti({ tarzlar: degistir(deger.tarzlar, d) })}
      />
    </>
  )
}

interface SecenekOzellikleri {
  ad: string
  not?: string
  secili: string[]
  degerler: string[]
  renkli?: boolean
  kapali?: boolean
  sec: (deger: string) => void
}

export function Secenekler({ ad, not, secili, degerler, renkli, kapali, sec }: SecenekOzellikleri) {
  return (
    <div className="secenekler" role="group" aria-label={ad}>
      <span>{ad}{not && <small> ({not})</small>}</span>
      {degerler.map((d) => (
        <button key={d} type="button" disabled={kapali} aria-pressed={secili.includes(d)} onClick={() => sec(d)}>
          {renkli && <Benekler renkler={[d]} />} {d}
        </button>
      ))}
    </div>
  )
}

/** Varsa kesilmiş hâli, yoksa fotoğrafın tamamı. */
export function ParcaResmi({ parca }: { parca: Benzer }) {
  const [kesikYok, setKesikYok] = useState(false)
  if (kesikYok) return <img src={fotografAdresi(parca.fotograf_id)} alt="" />
  return <img className="kesik" src={kesimAdresi(parca.id)} alt="" onError={() => setKesikYok(true)} />
}
