import { useState, type FormEvent } from 'react'
import { api } from '../api'

export default function Giris({ girildi }: { girildi: (eposta: string) => void }) {
  const [yeni, setYeni] = useState(false)
  const [hata, setHata] = useState('')
  const [bekliyor, setBekliyor] = useState(false)

  async function gonder(e: FormEvent<HTMLFormElement>) {
    e.preventDefault()
    const f = new FormData(e.currentTarget)
    setBekliyor(true)
    setHata('')
    try {
      const k = await (yeni ? api.kayit : api.giris)(String(f.get('eposta')), String(f.get('sifre')))
      girildi(k.eposta)
    } catch (h) {
      setHata((h as Error).message)
      setBekliyor(false)
    }
  }

  return (
    <main className="giris">
      <h1>Dolabım</h1>
      <p>Dolabındakileri daha iyi kullan, gereksiz alışverişi bırak.</p>
      <form onSubmit={gonder}>
        <label>
          E-posta
          <input name="eposta" type="email" autoComplete="email" required maxLength={254} />
        </label>
        <label>
          Şifre
          <input
            name="sifre" type="password" required minLength={8} maxLength={128}
            autoComplete={yeni ? 'new-password' : 'current-password'} aria-describedby="sifre-not"
          />
        </label>
        {yeni && <small id="sifre-not">En az 8 karakter.</small>}
        {hata && <p role="alert">{hata}</p>}
        <button className="ana" disabled={bekliyor}>{yeni ? 'Hesap aç' : 'Giriş yap'}</button>
      </form>
      <button className="sade" onClick={() => { setYeni(!yeni); setHata('') }}>
        {yeni ? 'Hesabım var, giriş yap' : 'Hesabım yok, yeni hesap aç'}
      </button>
    </main>
  )
}
