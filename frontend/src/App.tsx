import { useCallback, useEffect, useState, useSyncExternalStore } from 'react'
import { api, ApiHatasi } from './api'
import Alayim from './ekranlar/Alayim'
import Benzet from './ekranlar/Benzet'
import Bugun from './ekranlar/Bugun'
import Detay from './ekranlar/Detay'
import Dolabim from './ekranlar/Dolabim'
import Ekle from './ekranlar/Ekle'
import Eksik from './ekranlar/Eksik'
import Giris from './ekranlar/Giris'
import Hafta from './ekranlar/Hafta'
import Onay from './ekranlar/Onay'
import Unutulan from './ekranlar/Unutulan'

const dinle = (f: () => void) => {
  window.addEventListener('hashchange', f)
  return () => window.removeEventListener('hashchange', f)
}

type Oturum =
  | { durum: 'bakiliyor' }
  | { durum: 'yok' }
  | { durum: 'var'; eposta: string }
  | { durum: 'hata'; mesaj: string }

export default function App() {
  const adres = useSyncExternalStore(dinle, () => window.location.hash.slice(1) || '/')
  const [oturum, setOturum] = useState<Oturum>({ durum: 'bakiliyor' })

  const kontrolEt = useCallback(() => {
    api.ben().then(
      (k) => setOturum({ durum: 'var', eposta: k.eposta }),
      (h: ApiHatasi) => setOturum(h.durum === 401 ? { durum: 'yok' } : { durum: 'hata', mesaj: h.message }),
    )
  }, [])
  useEffect(kontrolEt, [kontrolEt])
  useEffect(() => {
    const bitti = () => setOturum({ durum: 'yok' })
    window.addEventListener('oturum-bitti', bitti)
    return () => window.removeEventListener('oturum-bitti', bitti)
  }, [])
  useEffect(() => {
    window.scrollTo(0, 0) // yeni Chrome bir değer döndürüyor; effect'ten dışarı verilmemeli
  }, [adres])

  if (oturum.durum === 'bakiliyor') return <main className="orta">Dolabın açılıyor…</main>
  if (oturum.durum === 'hata')
    return (
      <main className="orta">
        <p role="alert">{oturum.mesaj}</p>
        <button onClick={kontrolEt}>Tekrar dene</button>
      </main>
    )
  if (oturum.durum === 'yok')
    return (
      <Giris
        girildi={(eposta) => {
          window.location.hash = '/'
          setOturum({ durum: 'var', eposta })
        }}
      />
    )

  const cikildi = () => setOturum({ durum: 'yok' })
  const [, sayfa, no] = adres.split('/')
  if (sayfa === 'ekle') return <Ekle />
  if (sayfa === 'alayim') return <Alayim key={no} fotografId={Number(no) || undefined} />
  if (sayfa === 'benzet') return <Benzet key={no} fotografId={Number(no) || undefined} />
  if (sayfa === 'eksik') return <Eksik />
  if (sayfa === 'bugun') return <Bugun key={no} parcaId={Number(no) || undefined} />
  if (sayfa === 'hafta') return <Hafta />
  if (sayfa === 'unutulan') return <Unutulan />
  if (sayfa === 'onay' && Number(no)) return <Onay key={no} fotografId={Number(no)} />
  if (sayfa === 'parca' && Number(no)) return <Detay key={no} id={Number(no)} />
  return <Dolabim eposta={oturum.eposta} cikildi={cikildi} />
}
