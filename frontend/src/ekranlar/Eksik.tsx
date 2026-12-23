import { useCallback, useEffect, useState } from 'react'
import { api, type ApiHatasi, type Eksik as Cevap } from '../api'
import { adi } from '../kiyafet'
import { Baslik, Benekler, ParcaResmi } from './ortak'

export default function Eksik() {
  const [cevap, setCevap] = useState<Cevap>()
  const [hata, setHata] = useState<ApiHatasi>()
  const bak = useCallback(() => {
    api.eksik().then((c) => { setCevap(c); setHata(undefined) }, setHata)
  }, [])
  useEffect(bak, [bak])

  const oneri = cevap?.oneri
  return (
    <main>
      <Baslik>Dolabımda ne eksik?</Baslik>
      {!cevap && !hata && <p role="status">Dolabına bakılıyor…</p>}
      {hata && (
        <>
          <p role="alert">{hata.message}</p>
          {hata.durum === 409 ? <a className="ana" href="#/ekle">Parça ekle</a> : <button onClick={bak}>Tekrar dene</button>}
        </>
      )}
      {cevap && (
        <section className="cevap" aria-label="Cevap">
          {oneri ? (
            <>
              <p>{cevap.baslik}</p>
              <h2 className="karar al">{oneri.ad[0].toLocaleUpperCase('tr') + oneri.ad.slice(1)}</h2>
              <p>Mevsim: {oneri.mevsimler.join(', ')}</p>
              <p>Tarz: {oneri.tarzlar.join(', ')}</p>
              <p className="renkler">
                Renk seçeneklerin:
                {oneri.renkler.map((r) => <span key={r}><Benekler renkler={[r]} /> {r}</span>)}
              </p>
              <h3>Neden?</h3>
            </>
          ) : (
            <h2 className={`karar ${cevap.sonuc === 'alma' ? 'al' : 'bekle'}`}>{cevap.baslik}</h2>
          )}
          {cevap.nedenler.map((n) => <p key={n}>{n}</p>)}
          {cevap.ornek && (
            <>
              <h3>{cevap.ornek.baslik}</h3>
              <p>Yeni parçanın yanına dolabından:</p>
              <ul className="yatay">
                {cevap.ornek.parcalar.map((p) => (
                  <li key={p.id}>
                    <a href={`#/parca/${p.id}`}><ParcaResmi parca={p} /><span>{adi(p)}</span></a>
                  </li>
                ))}
              </ul>
            </>
          )}
          <div className="alt">
            {oneri && <a className="ikinci" href="#/alayim">Bir ürün buldum, ona bak</a>}
            <a className="ikinci" href="#/ekle">{oneri ? 'Bende var, dolabıma ekle' : 'Parça ekle'}</a>
            <small>Yalnızca dolabına eklediğin parçalara bakar.</small>
          </div>
        </section>
      )}
    </main>
  )
}
