import { useEffect, useState } from 'react'
import { api, fotografAdresi, type ParcaDetayi } from '../api'
import { adi, dolu, type Ozellikler } from '../kiyafet'
import { Baslik, Benekler, OzellikFormu } from './ortak'

const gunYaz = (g: string) =>
  new Date(`${g}T12:00:00`).toLocaleDateString('tr-TR', { day: 'numeric', month: 'long', year: 'numeric' })

export default function Detay({ id }: { id: number }) {
  const [parca, setParca] = useState<ParcaDetayi>()
  const [taslak, setTaslak] = useState<Ozellikler>() // doluysa düzeltme açık
  const [bekliyor, setBekliyor] = useState(false)
  const [hata, setHata] = useState('')
  useEffect(() => { api.parca(id).then(setParca, (h: Error) => setHata(h.message)) }, [id])

  async function dene(is: () => Promise<void>) {
    setBekliyor(true)
    setHata('')
    try {
      await is()
    } catch (h) {
      setHata((h as Error).message)
    }
    setBekliyor(false)
  }
  const kaydet = () =>
    dene(async () => {
      await api.duzelt(id, taslak!)
      setParca({ ...parca!, ...taslak })
      setTaslak(undefined)
    })
  const isaretle = (kirli: boolean) =>
    dene(async () => {
      await api.kirliyiIsaretle(id, kirli)
      setParca({ ...parca!, kirli })
    })
  function sil() {
    const soru = 'Bu parça dolabından silinsin mi? Giyme kayıtları ve yalnızca bu parçaya ait fotoğraflar da silinir, geri alınamaz.'
    if (!window.confirm(soru)) return
    void dene(async () => {
      await api.sil(id)
      window.location.hash = '/'
    })
  }

  return (
    <main>
      <Baslik>Parça</Baslik>
      {parca && (
        <>
          <div className="serit">
            {parca.fotograflar.map((f, i) => <img key={f} src={fotografAdresi(f)} alt={`${i + 1}. fotoğraf`} />)}
          </div>
          <h2><Benekler renkler={(taslak ?? parca).renkler} /> {adi(taslak ?? parca)}</h2>
          {taslak ? (
            <section className="parca" aria-label="Parçayı düzelt">
              <OzellikFormu deger={taslak} degisti={(ek) => setTaslak({ ...taslak, ...ek })} />
            </section>
          ) : (
            <dl>
              <dt>Giyildi</dt>
              <dd>{parca.giyme_sayisi} kez{parca.son_giyme && `, en son ${gunYaz(parca.son_giyme)}`}</dd>
              <dt>Mevsim</dt>
              <dd>{parca.mevsimler.join(', ')}</dd>
              <dt>Tarz</dt>
              <dd>{parca.tarzlar.join(', ')}</dd>
            </dl>
          )}
          {parca.kirli && !taslak && <p role="status" className="uyari">Kirlide. Yıkanana kadar kombinde önerilmez.</p>}
        </>
      )}
      {hata && <p role="alert">{hata}</p>}
      {parca && (
        <div className="alt">
          {taslak ? (
            <>
              {!dolu(taslak) && <small>Tür, renk, mevsim ve tarz seçili olmalı.</small>}
              <button className="ana" disabled={bekliyor || !dolu(taslak)} onClick={kaydet}>Kaydet</button>
              <button className="sade" disabled={bekliyor} onClick={() => setTaslak(undefined)}>Vazgeç</button>
            </>
          ) : (
            <>
              <button disabled={bekliyor} onClick={() => isaretle(!parca.kirli)}>{parca.kirli ? 'Yıkandı' : 'Kirliye at'}</button>
              <button disabled={bekliyor} onClick={() => setTaslak(parca)}>Düzelt</button>
              <button className="sade sil" disabled={bekliyor} onClick={sil}>Parçayı sil</button>
            </>
          )}
        </div>
      )}
    </main>
  )
}
