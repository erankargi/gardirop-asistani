import { useCallback, useEffect, useState } from 'react'
import { api, type Unutulan as Parca } from '../api'
import { adi, gunYaz } from '../kiyafet'
import { Baslik, ParcaResmi } from './ortak'

const ILK = 5

export default function Unutulan() {
  const [parcalar, setParcalar] = useState<Parca[]>()
  const [hepsi, setHepsi] = useState(false)
  const [hata, setHata] = useState('')
  const bak = useCallback(() => {
    api.unutulan().then((l) => { setParcalar(l); setHata('') }, (h: Error) => setHata(h.message))
  }, [])
  useEffect(bak, [bak])

  return (
    <main>
      <Baslik>Unutulan parçalar</Baslik>
      {!parcalar && !hata && <p role="status">Dolabına bakılıyor…</p>}
      {hata && (
        <>
          <p role="alert">{hata}</p>
          <button onClick={bak}>Tekrar dene</button>
        </>
      )}
      {parcalar?.length === 0 && (
        <p>Şu an unutulan parçan yok. Mevsimi olduğu hâlde 30 gün giydiğini kaydetmediğin parçayı burada hatırlatırım.</p>
      )}
      {parcalar && parcalar.length > 0 && <p>Şu sıralar giyebileceğin, ama en az 30 gündür giydiğine dair kayıt olmayan parçalar:</p>}
      <ul className="unutulan">
        {parcalar?.slice(0, hepsi ? undefined : ILK).map((p) => (
          <li key={p.id}>
            <a href={`#/parca/${p.id}`} aria-label={adi(p)}><ParcaResmi parca={p} /></a>
            <div>
              <b>{adi(p)}</b>
              <small>{p.son_giyme ? `Son kayıt: ${gunYaz(p.son_giyme)}` : 'Henüz giyme kaydı yok.'}</small>
              <a className="ikinci" href={`#/bugun/${p.id}`}>Bununla kombin öner</a>
            </div>
          </li>
        ))}
      </ul>
      {parcalar && parcalar.length > ILK && !hepsi && (
        <button className="hepsi" onClick={() => setHepsi(true)}>Hepsini göster ({parcalar.length})</button>
      )}
    </main>
  )
}
